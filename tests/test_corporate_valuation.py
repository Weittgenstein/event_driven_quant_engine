"""Dated costs, independent operating and claim values, and equity dilution."""
from dataclasses import replace
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from qfe_infra.corporate import valuation as v


COSTS = dict(cost_of_equity=.10, cost_of_debt=.05, debt_weight=.32, tax_rate=.25)
NOW = "2025-02-28T21:00:00Z"
LATER = "2025-03-04T15:00:00Z"


def _estimates():
    return [v.Estimate(name=k, value=x, observed_at="2025-02-27T21:00:00Z", published_at=NOW,
                       available_at=NOW, source=k)
            for k, x in dict(risk_free=.04, equity_beta=1.2, market_premium=.05, cost_of_debt=.05,
                             tax_rate=.25, debt_weight=.32).items()]


def test_capm_uses_latest_visible_beta_revision_without_rewriting_the_past():
    inputs = _estimates()
    revised = replace(inputs[1], published_at="2025-03-01T00:00:00Z", available_at=LATER,
                      source="revised", value=.7)
    original = v.capital_cost(inputs, as_of=NOW)
    assert original["cost_of_equity"] == pytest.approx(.10)
    assert original["equity_component"] == pytest.approx(.068)
    assert original["debt_component"] == pytest.approx(.012)
    assert original["wacc"] == pytest.approx(.08)
    assert v.capital_cost([revised, *inputs], as_of=NOW) == original
    assert v.capital_cost([replace(revised, published_at=LATER, available_at=NOW), *inputs],
                          as_of=NOW) == original
    assert v.capital_cost([revised, *inputs], as_of="2025-03-04T14:59:59Z")["sources"] == original["sources"]
    current = v.capital_cost([revised, *inputs], as_of=LATER)
    assert current["sources"]["equity_beta"] == "revised"
    assert current["wacc"] == pytest.approx(.68 * .075 + .012)
    with pytest.raises(ValueError, match="Incomplete"):
        v.capital_cost(inputs[1:], as_of=NOW)
    with pytest.raises(ValueError, match="Ambiguous"):
        v.capital_cost([*inputs, inputs[1]], as_of=NOW)
    with pytest.raises(ValueError, match="chronology"):
        replace(inputs[1], observed_at=LATER)
    with pytest.raises(ValueError, match="timezone"):
        v.capital_cost(inputs, as_of="2025-03-01")


def test_from_earnings_to_both_claims_and_direct_discount_sums():
    # EBIT 80, interest 10, tax 25%, depreciation 20, net debt repayment 6.
    net_income = (80 - 10) * .75
    cfo = net_income + 20 - 4
    firm = v.fcff(80 * .75, 25, 20, 4)
    assert firm == cfo + 10 * .75 - 25
    assert v.fcfe(firm, 10, .25, -6) == cfo - 25 - 6
    assert v.fcff(-2, 0, 5, -3) == 6
    for rate in (-.03, 0., .13):
        gross = Decimal(1) + Decimal(str(rate))
        expected = sum(Decimal(x) / gross**i for i, x in enumerate((-35, 18, 27, 68), 1))
        assert v.dcf([-35, 18, 27, 8], rate, terminal_value=60) == pytest.approx(float(expected), abs=1e-12)


@pytest.mark.parametrize("g", [None, -.01, 0., .025])
@pytest.mark.parametrize("weight,tax", [(0., .25), (.4, 0.), (.4, .21)])
def test_forward_cash_and_claim_sums_with_or_without_refinancing(g, weight, tax):
    flows = [55., 31., 49., 40.]
    ke, kd = .13, .045
    result, ledger = v.value_operations(flows, cost_of_equity=ke, cost_of_debt=kd,
                                        tax_rate=tax, debt_weight=weight, terminal_growth=g)
    # Recover the value of a payment stream by direct sums, extending a geometric tail.
    rate = (1 - weight) * ke + weight * kd * (1 - tax)
    flows = np.array(flows + ([] if g is None else [40. * (1 + g)**i for i in range(1, 900)]))
    durations = np.arange(1, len(flows) + 1)
    values = np.array([sum(flows[i:] / (1 + rate)**durations[:len(flows) - i]) for i in range(5)])
    assert result["operations"] == pytest.approx(values[0], abs=2e-11)
    np.testing.assert_allclose(ledger.debt, weight * values[:-1], rtol=0, atol=2e-11)
    np.testing.assert_allclose(ledger.closing_debt, weight * values[1:], rtol=0, atol=2e-11)
    np.testing.assert_allclose(ledger.fcfe + ledger.interest + ledger.debt - ledger.closing_debt,
                               ledger.fcff + ledger.shield, rtol=0, atol=1e-11)
    np.testing.assert_allclose(ledger.fcfe + ledger.closing_equity,
                               (1 + ke) * (1 - weight) * values[:-1], rtol=0, atol=2e-11)
    assert result["equity"] == pytest.approx((1 - weight) * values[0], abs=2e-11)
    assert result["fcfe_value"] == pytest.approx(result["ddm"], abs=2e-11)
    # The first year shield at each origin is fixed by beginning debt.
    ku = result["unlevered_rate"]
    independent = sum(flows / (1 + ku)**durations)
    assert result["unlevered"] == pytest.approx(independent, abs=2e-11)
    assert result["shield_value"] == pytest.approx(values[0] - independent, abs=2e-11)
    assert result["apv"] == pytest.approx(values[0], abs=2e-11)
    if not tax or not weight:
        assert result["shield_value"] == 0


def test_owner_capital_calls_rule_out_the_dividend_model():
    result, ledger = v.value_operations([-20., 80.], **COSTS)
    assert ledger.fcfe.iloc[0] < 0 and result["ddm"] is None
    with pytest.raises(ValueError, match="Negative dividends"):
        v.dividend_value(ledger.fcfe, .10)
    assert v.dividend_value([4., 4.], .10, terminal_growth=0.) == pytest.approx(40)


def test_steady_state_excess_returns_and_zero_growth():
    assert v.stable_value(100, .08, 0., .12) == pytest.approx(1250.)
    for growth in (0., .01, .04, .075):
        assert v.stable_value(100, .08, growth, .08) == pytest.approx(1250.)
    assert v.stable_value(100, .08, .03, .12) == pytest.approx(1500.)
    assert v.stable_value(100, .08, .03, .06) == pytest.approx(1000.)


def test_equity_bridge_and_exercise_proceeds():
    equity = v.equity_value(1500, debt=480, nonoperating_assets=75, other_claims=15)
    for strike in (0., 60., 108., 110.):
        p = v.diluted_price(equity, 10, warrants=2, strike=strike)
        assert 10 * p + 2 * max(0., p - strike) == pytest.approx(equity)
    assert v.equity_value(10, debt=15) == -5


def test_peer_dates_and_negative_earnings():
    period = date(2024, 12, 31)
    peer = v.Peer(issuer="A", enterprise_value=100, ebitda=10, period_end=period,
                  observed_at=NOW, published_at=NOW, available_at=NOW)
    target = dict(issuer="TARGET", period_end=period, ebitda=20., as_of=NOW)
    excluded = [replace(peer, issuer="LOSS", ebitda=-1),
                replace(peer, issuer="OLD", period_end=date(2024, 9, 30)),
                replace(peer, issuer="LATE", available_at=LATER)]
    report = v.comparable_value([peer, replace(peer, issuer="B", enterprise_value=60), *excluded], **target)
    assert report["operations"] == 160.
    assert set(report["excluded"]) == {"LOSS", "OLD"}
    with pytest.raises(ValueError, match="own comparable"):
        v.comparable_value([replace(peer, issuer="TARGET")], **target)
    with pytest.raises(ValueError, match="No comparable"):
        v.comparable_value(excluded, **target)


@pytest.mark.parametrize("invalid", [
    lambda: v.dcf([], .05), lambda: v.dcf([True, 2], .1), lambda: v.dcf([1], -1),
    lambda: v.dcf([1, np.nan], .02), lambda: v.fcff(100, -5, 1, 0),
    lambda: v.fcfe(10, 2, 1.1, 0), lambda: v.wacc(.10, .05, .3, -.1),
    lambda: v.growing_perpetuity(10, .05, .05), lambda: v.stable_value(10, .05, .04, .03),
    lambda: v.equity_value(100, debt=-20), lambda: v.diluted_price(-5, 5),
    lambda: v.diluted_price(100, 0), lambda: v.diluted_price(100, 10, warrants=True),
    lambda: v.value_operations([100], **COSTS, terminal_growth=.08),
    lambda: v.value_operations([100], **(COSTS | {"debt_weight": 1.})),
    lambda: v.value_operations([-5, 1], **COSTS),
])
def test_rejects_undefined_or_inconsistent_inputs(invalid):
    with pytest.raises(ValueError):
        invalid()


def test_offline_report_rebuilds_capital_claims(tmp_path):
    cmd = [sys.executable, "examples/corporate_valuation.py", "--output-dir", str(tmp_path)]
    file = Path(subprocess.check_output(cmd, text=True).strip())
    summary = json.loads(file.read_text())
    assert summary["numpy_financial"] is None
    assert summary["max_absolute_error"] < 1e-9
    assert summary["diluted_price"] == pytest.approx(100)
    flows = pd.read_csv(file.with_name("financing.csv"))
    growth = pd.read_csv(file.with_name("growth.csv"))
    assert growth.operations.tolist() == pytest.approx([1500, 1250, 1000])
    for stream, rate, expected in [(flows.fcff, .08, 1500), (flows.fcfe, .10, 1020)]:
        pv = sum(stream / (1 + rate)**flows.year)
        tail = stream.iloc[-1] * 1.03 / (rate - .03)
        assert pv + tail / (1 + rate)**3 == pytest.approx(expected, abs=1e-10)
