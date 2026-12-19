from copy import deepcopy
import importlib.util
import shutil

import numpy as np
import pytest

from qfe_infra.economics import product_market as io
from qfe_infra.economics.julia_bridge import DEPOT


def test_ownership_changes_internalized_substitution_and_single_product_limit():
    split = io.bertrand([2., 2.], [1., 1.], ["A", "B"], 1.5)
    merged = io.bertrand([2., 2.], [1., 1.], ["A", "A"], 1.5)
    assert min(merged["price"]) > max(split["price"])
    assert sum(merged["share"]) + merged["outside"] == pytest.approx(1.)
    assert merged["markup"][0]*1.5*merged["outside"] == pytest.approx(1.)
    assert split["markup"][1]*1.5*(1-split["share"][1]) == pytest.approx(1.)


@pytest.mark.parametrize("costs, owners, slope", [
    ([1.], ["A"], 0.), ([1.], ["A"], True), ([1.], [""], 1.), ([1.], ["A", "B"], 1.),
    ([-1.], ["A"], 1.), ([np.inf], ["A"], 1.), ([1., 1.], ["A"], 1.)])
def test_invalid_market(costs, owners, slope):
    with pytest.raises(ValueError):
        io.bertrand([2.], costs, owners, slope)


def test_do_not_extrapolate_from_invalid_or_weak_shifts():
    p = io.calibration()
    for label in ["invalid", "weak"]:
        d = io._panel(p, label)
        result = io.identify(d, exclusion_valid=label != "invalid")
        assert result["alpha"] is None
        assert (result["partial_r_squared"] > .9) == (label == "invalid")
        with pytest.raises(ValueError, match="unidentified"):
            io._scenarios(p, d, result)
    d["instrument"] = 0.
    assert io.identify(d, exclusion_valid=True)["alpha"] is None
    d.loc[0, "outside"] += .01
    with pytest.raises(ValueError, match="shares"):
        io.identify(d, exclusion_valid=True)
    for column in ("market", "product"):
        with pytest.raises(ValueError, match="keys"):
            io.identify(d.assign(**{column: None}), exclusion_valid=True)


def test_iv_against_complete_factorial_and_optional_pyblp():
    p = io.calibration()
    d = io._panel(p, "strong")
    result = io.identify(d, exclusion_valid=True)
    assert result["alpha"] == pytest.approx(1.25, abs=1e-12)
    assert result["ols_alpha"] < 1.2
    if importlib.util.find_spec("pyblp") is not None:
        assert io._pyblp(d, result["alpha"])["error"] < 1e-8


@pytest.fixture(scope="module")
def report():
    if not shutil.which("julia") or not (DEPOT/"packages/JSON").is_dir():
        pytest.skip("CE1 Julia environment required")
    return io.product_market_study()


def test_issuer_cost_shock_is_aggregated_once_and_entry_option(report):
    meta, tables = report
    assert meta["diagnostics"]["break_even"] == pytest.approx([210.06875, 95.])
    assert [r["operated"] for r in meta["entry"]] == [3, 1]
    assert meta["diagnostics"]["elasticity"] == pytest.approx(2.5)
    assert max(meta["diagnostics"]["passthrough_error"].values()) < 1e-7
    products = tables["products"].reset_index()
    firms = tables["issuers"]
    assert len(products) == 24 and len(firms) == 8
    for (q, scenario, firm), row in firms.iterrows():
        goods = products[(products.scenario == scenario) & (products.owner == firm)]
        gross = (goods.price-goods.cost) @ goods.units
        assert row.profit == pytest.approx(gross-meta["parameters"]["fixed_costs"][firm])
    change = firms.loc["2025Q1", "shock"].profit-firms.loc["2025Q1", "baseline"].profit
    assert change.A < 0 < change.B


def test_reject_tampered_effects_and_exit_decision(report):
    meta, _ = report
    p = meta["parameters"]
    # Reconstruct the raw Julia format from the retained report and independent market equations.
    data = dict(entry=meta["entry"], single=meta["single"], markets=[])
    for case in p["cases"]:
        eq = io.bertrand(case["quality"], case["costs"], p["owners"], p["alpha"])
        s = eq["share"]
        rows = np.column_stack([eq["price"], s, s*case["size"], eq["markup"]*s*case["size"]])
        jac = -p["alpha"]*(np.diag(s)-np.outer(s, s))
        data["markets"].append(dict(region=case["region"], name=case["name"], iterations=1,
                                    outside=eq["outside"], products=rows.tolist(), derivative=jac.tolist()))
    io.verify(p, data)
    for field in ["products", "derivative"]:
        bad = deepcopy(data)
        bad["markets"][0][field][0][-1] += .001
        with pytest.raises(ValueError):
            io.verify(p, bad)
    bad = deepcopy(data)
    bad["entry"][1]["operated"] = 3
    with pytest.raises(ValueError):
        io.verify(p, bad)
