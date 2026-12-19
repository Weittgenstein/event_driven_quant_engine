from dataclasses import asdict, replace
import json

import numpy as np
import pandas as pd
import pytest

from examples.issuer_forecast import synthetic
from qfe_infra.corporate.accounting import Account, benchmark, require_balanced, snapshot
from qfe_infra.corporate.analysis import analyze
from qfe_infra.corporate.forecast import Plan, study
from qfe_infra.corporate.projection import Drivers, ProForma, project
from qfe_infra.fundamentals import Statement

CUTOFF = "2026-01-01T00:00Z"


def test_projection_hand_ledger_and_invalid_inputs():
    opening = benchmark()[0]
    d = Drivers(5., 10., 2., 5, 3, 5, 10, 2, .25)
    one, two = project(opening, [d, replace(d, working_capital=1)])
    assert (one.revenue, one.net_income, one.operating_cash_flow, one.cash, one.assets) == (50, 15, 17, 25, 113)
    assert (two.operating_cash_flow, two.cash, two.equipment, two.equity) == (22, 35, 90, 86)
    assert set(require_balanced(two, one).values()) == {0}
    for invalid in (dict(price=-1), dict(volume=np.nan), dict(overhead=True), dict(tax_rate=1.01)):
        with pytest.raises(ValueError):
            replace(d, **invalid)
    for invalid in (dict(depreciation=81), dict(capex=1000)):
        with pytest.raises(ValueError):
            project(opening, [replace(d, **invalid)])
    with pytest.raises(ValueError):
        project(replace(opening, short_debt=1), [d])
    with pytest.raises(ValueError):
        Plan(CUTOFF, (d,))
    legacy = Statement(opening.symbol, opening.filing_id, opening.fiscal_year, opening.quarter,
                       opening.period_end, opening.published_at, opening.available_at)
    with pytest.raises(ValueError, match="Account"):
        project(legacy, [d])


@pytest.fixture(scope="module")
def sample():
    return synthetic(24)


def test_pro_forma_cannot_become_a_release_or_mature_training_label(sample):
    rows, plans = sample
    assert all(type(row) is Account for row in rows)
    origin = rows[4]
    projected = project(origin, plans[origin.symbol, origin.ordinal].drivers)[0]
    assert isinstance(projected, ProForma)
    for misplaced in (projected, replace(projected, filing_id="different"), Account(**asdict(projected))):
        contaminated = [*rows[:5], misplaced]
        with pytest.raises(ValueError, match="Pro forma"):
            snapshot(contaminated, CUTOFF)
        with pytest.raises(ValueError, match="Pro forma"):
            analyze(contaminated, CUTOFF, nonfinancial=["B"], tax_rate=.25)
        with pytest.raises(ValueError, match="Pro forma"):
            study(iter(contaminated), CUTOFF)


def test_prequential_refit_dates_bands_and_common_set(sample):
    rows, plans = sample
    result = study(rows[::-1], CUTOFF, plans=plans)
    json.dumps(result, allow_nan=False)
    for score, expected in zip(result["scores"], [13, 7], strict=True):
        h = score["horizon"]
        assert score["origins"] == sum(score["excluded"].values()) + expected
        assert all(s["n"] == expected for s in score["first"].values())
        assert score["first"]["tree"]["intervals"] == max(0, expected - 3 - h)
        records = {r["target"]: r for r in result["forecasts"] if r["horizon"] == h}
        labels = {r.ordinal: r.operating_cash_flow for r in rows}
        final = max(records.values(), key=lambda r: r["origin"])
        assert final["points"]["seasonal"] == labels[final["target"]-4]
        assert final["points"]["linked"] == final["projection"][-1]["operating_cash_flow"]
        assert all(q <= final["origin"] and stamp <= final["as_of"] for q, _, stamp in final["training"])
        train = [records[q] for q, _, _ in final["training"]]
        assert train[-1]["target"] == final["origin"]
        x = np.array([t["x"] for t in train])
        y = np.array([labels[t["target"]] / t["scale"] for t in train])
        beta = np.linalg.solve(x.T @ x, x.T @ y)
        assert final["points"]["ols"] == pytest.approx((beta @ final["x"]) * final["scale"])
        for method in score["first"]:
            matched = [r for q, r in records.items() if q in labels and "ols" in r["points"]]
            err = [r["points"][method] - labels[r["target"]] for r in matched]
            assert np.mean(np.abs(err)) == pytest.approx(score["first"][method]["mae"])
            assert np.mean(err) == pytest.approx(score["first"][method]["mean_error"])


def test_future_innovations_and_late_plans_are_unavailable(sample):
    rows, plans = sample
    prefix, early = synthetic(16)
    cutoff = prefix[-1].known_at
    expected = study(prefix, cutoff, plans=early)
    assert study(rows, cutoff, plans=plans) == expected
    full = study(rows, CUTOFF, plans=plans)
    assert [r for r in full["forecasts"] if r["as_of"] <= cutoff.isoformat()] == expected["forecasts"]
    key = "B", prefix[-1].ordinal
    delayed = dict(plans)
    delayed[key] = replace(plans[key], known_at=(cutoff + pd.Timedelta(seconds=1)).isoformat())
    report = study(rows, CUTOFF, plans=delayed)
    assert all(s["excluded"]["missing_plan"] == 1 for s in report["scores"])
    assert all("linked" not in r["points"] for r in report["forecasts"] if r["origin"] == key[1])


def test_revisions_do_not_replace_missing_labels_or_rescore_the_past(sample):
    rows, _ = sample
    stamp = rows[-1].known_at + pd.Timedelta(days=3)
    changed = replace(rows[18], operating_cash_flow=0, filing_id="amend", available_at=stamp, published_at=stamp)
    base = study(rows, CUTOFF)
    amended = study(rows + [changed], CUTOFF)
    assert amended["forecasts"] == base["forecasts"]
    for before, after in zip(base["scores"], amended["scores"], strict=True):
        assert before["first"] == after["first"]
        assert after["changed_latest"]["tree"]["n"] == 1
        assert after["changed_first"] != after["changed_latest"]
    revised = [replace(r, operating_cash_flow=None) if r == rows[18] else r for r in rows] + [changed]
    result = study(revised, CUTOFF)
    assert all(s["excluded"]["missing_first_cash_flow"] == 1 for s in result["scores"])


def test_late_labels_and_issuer_isolation(sample):
    rows, _ = sample
    delayed = replace(rows[11], available_at=rows[15].known_at)
    extra = [replace(r, symbol="Y", operating_cash_flow=0.) for r in rows]
    result = study(rows[:11] + [delayed] + rows[12:] + extra, CUTOFF)
    assert result["scores"][0]["excluded"]["stale_origin"] == 1
    assert result["scores"][2]["first"]["tree"]["mae"] == 0
    for f in result["forecasts"]:
        if f["symbol"] == "B" and f["as_of"] < delayed.known_at.isoformat():
            assert delayed.filing_id not in [t[1] for t in f["training"]]
