"""Exercise the standalone project through public imports, including its independent audit."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import shutil

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("linearmodels")
pytest.importorskip("arch")

PROJECT = Path(__file__).resolve().parents[1] / "examples/policy_to_portfolio"


def script(name):
    spec = spec_from_file_location(name, PROJECT / f"{name}.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


study, audit = script("run"), script("verify")


def test_prefix_stability_and_mature_labels():
    sample = study.events(123)
    pd.testing.assert_frame_equal(sample, study.events(123, 500).iloc[:len(sample)])
    train = sample.iloc[:study.TRAIN]
    close = sample.index[study.TRAIN]
    with pytest.raises(ValueError, match="mature"):
        study.fit(train, close - pd.Timedelta(nanoseconds=1))
    with pytest.raises(ValueError, match="All policy states"):
        study.fit(train.assign(state=0), close)
    prior = train.state.value_counts(normalize=True).sort_index()
    forecasts = study.fit(train, close)
    np.testing.assert_allclose(forecasts["pooled"], np.tile(prior, (3, 1)))
    np.testing.assert_allclose(forecasts["survey"].sum(axis=1), 1.)


def test_future_announcement_cannot_rewrite_existing_orders_or_fills(tmp_path):
    sample = study.events(123)
    test = sample.iloc[study.TRAIN:].copy()
    frozen = study.fit(sample.iloc[:study.TRAIN], test.index[0])

    def ledger():
        study.scenario(tmp_path, study.REFERENCE["reset"], test, frozen, .0002)
        return pd.read_csv(tmp_path / "survey.csv")

    first = ledger()
    i = first.index[first.change.ne(0)][3]
    test.loc[test.index[i], "state"] = (int(test.state.iloc[i])+1) % 3
    changed = ledger()
    pd.testing.assert_frame_equal(first.iloc[:i], changed.iloc[:i])
    before_news = ["forecast", "survey", "target", "change", "fill", "shares", "cash"]
    pd.testing.assert_series_equal(first.loc[i, before_news], changed.loc[i, before_news])
    assert first.realized.iloc[i] != changed.realized.iloc[i]


@pytest.fixture(scope="module")
def example(tmp_path_factory):
    return study.run(tmp_path_factory.mktemp("accounts"), 123, 2.)


def test_six_ledgers_prices_and_decision_costs(example, tmp_path):
    report = audit.summary(audit.verify(example))
    assert report.startswith("# From policy news to a portfolio")
    assert report.count("| survey |") == report.count("| pooled |") == 3
    assert "Synthetic experiment" in report and "120 events" in report
    expensive = study.run(tmp_path, 123, 100.)
    audit.verify(expensive)
    for path in (example, expensive):
        data = json.loads((path / "summary.json").read_text())
        assert len(data["designs"]) == 3
        assert data["responses"]["reset"][2][0] < data["responses"]["fixed"][2][0]
        for result in data["designs"].values():
            survey = result["rules"]["survey"]
            assert result["paired_mse_gap"]["nobs"] == 120
            if path == expensive:
                assert survey["fills"] == 0 and survey["final_nav"] == 100_000.
            else:
                assert survey["fills"] > 0 and survey["slippage"] > 0
    for invalid in (float("nan"), -1., 101.):
        with pytest.raises(ValueError, match="basis points"):
            study.run(tmp_path, 123, invalid)


@pytest.mark.parametrize("field", ["next_session", "target", "fill", "shares", "cash", "nav", "forecast"])
def test_audit_rejects_corrupted_ledgers(example, tmp_path, field):
    copy = shutil.copytree(example, tmp_path / "bad")
    path = copy / "reset/survey.csv"
    data = pd.read_csv(path)
    data.loc[0, field] = data.loc[0, "close"] if field == "next_session" else data.loc[0, field] + 1
    data.to_csv(path, index=False)
    with pytest.raises(ValueError):
        audit.verify(copy)


def test_audit_rejects_omitted_session_and_wrong_price(example, tmp_path):
    copy = shutil.copytree(example, tmp_path / "incomplete")
    path = copy / "events.csv"
    path.write_text("\n".join(path.read_text().splitlines()[:-1]))
    with pytest.raises(ValueError, match="Incomplete"):
        audit.verify(copy)
    copy = shutil.copytree(example, tmp_path / "mispriced")
    path = copy / "summary.json"
    data = json.loads(path.read_text())
    data["designs"]["fixed"]["insurance"] += .01
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="insurance"):
        audit.verify(copy)
