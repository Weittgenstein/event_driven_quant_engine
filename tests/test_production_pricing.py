from copy import deepcopy
import shutil

import numpy as np
import pytest

from qfe_infra.economics import production_pricing as model
from qfe_infra.economics.julia_bridge import DEPOT


@pytest.mark.parametrize("strike", [True, float("-inf"), -.01])
def test_reject_invalid_strike(strike):
    with pytest.raises(ValueError):
        model.calibration(strike=strike)


def test_reject_invalid_probabilities_with_unchanged_marginal_mass():
    p = model.calibration()
    p["probability"][3] += .055
    p["probability"][5] -= .045
    with pytest.raises(ValueError, match="conditional"):
        model._probability(p)


@pytest.fixture(scope="module")
def study():
    if not shutil.which("julia") or not (DEPOT/"packages/JSON").is_dir():
        pytest.skip("CE1 Julia environment required")
    return model.production_pricing_study()


def test_issuer_household_and_wacc_timing(study):
    meta, tables = study
    flat, risky = meta["diagnostics"]
    df = tables["equilibria"].loc["flat"]
    np.testing.assert_allclose(df.consumption, 3.)
    assert flat["phase32_wacc"] == pytest.approx(1/.95-1)
    pv = sum(.95**t*df.distribution[i] for t, i in enumerate((0, 1, 3, 7)))
    assert df.distribution[0] < 0
    assert flat["cum_value"] == pytest.approx(pv, abs=1e-12)
    assert flat["cum_value"] < df.stock[0]
    assert risky["phase32_wacc"] is None
    for case in (flat, risky):
        assert case["planner_error"] < 1e-6 and max(case["errors"].values()) < 1e-9


def test_replicate_holdout_and_check_strike_does_not_enter_firm_choice(study):
    meta, tables = study
    df = tables["equilibria"].loc["risky"]
    claim = df.payment.copy()
    for j in [2, 1, 0]:
        child = df[df.parent == j]
        spread = child.distribution + child.stock
        shares = np.diff(claim.loc[child.index])[0]/np.diff(spread)[0]
        units = claim.loc[child.index[0]]-shares*spread.iloc[0]
        claim[j] = shares*df.stock[j]+units*df.bond[j]
    assert claim[0] == pytest.approx(meta["diagnostics"][1]["holdout"], abs=1e-12)
    _, high = model.production_pricing_study(strike=1.)
    new = high["equilibria"]
    assert not new.claim.any()
    cols = ["investment", "capital", "stock", "bond", "sdf", "consumption"]
    assert new[cols].equals(tables["equilibria"][cols])


def test_reject_changed_production_prices_or_claim(study):
    meta, tables = study
    p = meta["parameters"]
    frame = tables["equilibria"].loc["risky"].reset_index()
    row = dict(name="risky", iteration=5, rows=frame[list(model.COLUMNS)].values.tolist())
    model._check(p, p["cases"][1], row)
    for col in range(len(model.COLUMNS)):
        bad = deepcopy(row)
        bad["rows"][1][col] += .001
        with pytest.raises(ValueError):
            model._check(p, p["cases"][1], bad)
