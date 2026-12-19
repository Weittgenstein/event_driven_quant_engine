from copy import deepcopy
from itertools import product
import shutil

import numpy as np
import pytest

from qfe_infra.economics import dynamic_firm as firm
from qfe_infra.economics.julia_bridge import DEPOT


def test_two_period_policies_by_exhaustive_contingent_plans():
    p = firm.calibration()
    c = dict(p["cases"][2], years=2)
    beta, k0, decay = p["beta"], p["capital"], .88
    candidates = [(.28*k0, None)]
    for k1, face, save in product(np.linspace(0., 2.5, 21), c["debt"], c["cash"]):
        inv = k1-decay*k0
        if inv < 0:
            continue
        best = []
        for z in c["productivity"]:
            op = z*k1-.14*k1*k1-.13
            net = save+min(op, .9*op)-face
            operating = (net+beta*decay*k1, face) if net >= -.05 else (-np.inf, 0.)
            estate = .28*k1+save
            liquidating = max(0., estate-face), min(estate, face)
            best.append(operating if operating[0] > liquidating[0] else liquidating)
        (equity, proceeds) = beta*np.array([.15, .85]) @ best
        flow = .04*k0-.14*k0*k0-.13+proceeds-save-.01*face-inv-inv**2
        if flow >= -.05:
            candidates.append((flow+equity, (inv, face, save)))
    value, order = max(candidates)
    _, _, (v, act) = firm._reference(p, c, 20)
    assert v == pytest.approx(value)
    assert act == pytest.approx(order)


@pytest.fixture(scope="module")
def study():
    if not shutil.which("julia") or not (DEPOT/"packages/JSON").is_dir():
        pytest.skip("CE1 Julia environment required")
    return firm.dynamic_firm_study()


def test_recovery_and_loan_pricing_and_retention(study):
    meta, data = study
    p = meta["parameters"]
    nodes = data["paths"].loc[("risky", 320)].sort_index()
    root = nodes.loc[0, 1]
    weak = nodes.loc[1, 2]
    strong = nodes.loc[1, 3]
    assert weak.exit and not strong.exit
    assert weak.repaid == pytest.approx(.28*weak.capital) and weak.owner_flow == 0.
    assert weak.repaid < root.promised == strong.repaid
    assert root.proceeds == pytest.approx(p["beta"]*(.15*weak.repaid+.85*strong.repaid))
    comparison = data["convergence"]
    risk = comparison.loc["risky", 320]
    assert risk.default_probability == pytest.approx(.15+.85*.15**2)
    assert risk.expected_total_saved == pytest.approx(.85**2*.25)
    assert risk.value > comparison.loc["no_saving", 320].value > comparison.loc["no_loan", 320].value
    assert comparison.loc["no_loan", 320].value == pytest.approx(.28*.5)
    assert risk.reference_value_error < .002 and risk.reference_policy_error < 1e-12
    assert comparison.audit_error.max() < 1e-10


def test_ce9_reduction_values_and_binding_multipliers(study):
    _, data = study
    table = data["convergence"]
    for name in ("ce9", "slack"):
        rows = table.loc[name]
        assert rows.value_error.is_monotonic_decreasing and rows.investment_error.is_monotonic_decreasing
        assert rows.shadow_error.is_monotonic_decreasing and not rows.borrowed.any()
        assert rows.loc[5120].value_error < .00012 and rows.loc[5120].shadow_error < .0008
    assert table.loc["ce9", 5120].first_shadow == pytest.approx(.35911, abs=.0008)
    assert not table.loc["slack"].first_shadow.any()


def test_rejects_incomplete_or_tampered_decisions(study):
    meta, data = study
    p = meta["parameters"]
    c = p["cases"][2]
    d = data["paths"].loc["risky", 40].reset_index()
    rows = list(d.itertuples(index=False))
    firm._audit(p, c, 40, rows)
    for field in firm.COLUMNS:
        bad = deepcopy(rows)
        bad[1] = bad[1]._replace(**{field: getattr(bad[1], field)+.01})
        with pytest.raises(ValueError):
            firm._audit(p, c, 40, bad)
    with pytest.raises(ValueError, match="Missing continuation"):
        firm._audit(p, c, 40, rows[:-1])
    with pytest.raises(ValueError, match="Duplicate"):
        firm._audit(p, c, 40, rows+[rows[-1]])
