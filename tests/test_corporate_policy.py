"""Capital budgeting, financing irrelevance, frictions and transfer conservation."""
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from qfe_infra.corporate.policy import Financing, Project, audit_policy, capital_budget, evaluate_project
from qfe_infra.corporate.valuation import value_operations


PROJECT = Project(investment=120, operating_cash=(42, 55, 65), depreciation=(40, 40, 40), rate=.05)
DEBT = Financing(debt=(60, 40, 20, 0))


@pytest.mark.parametrize("rate", [0., .05, .12])
@pytest.mark.parametrize("level", [0., 15., 60., 90.])
def test_fixed_investment_mm_and_per_share_wealth(level, rate):
    project = replace(PROJECT, rate=rate)
    loan = Financing(debt=(level, level * 2 / 3, level / 3, 0))
    all_equity, _ = evaluate_project(project)
    expected = 42 / (1 + rate) + 55 / (1 + rate)**2 + 65 / (1 + rate)**3
    for fraction in (0., .5, 1.):
        report, ledger = evaluate_project(project, replace(loan, repurchase_fraction=fraction))
        assert report["equity_npv"] == pytest.approx(expected - 120, abs=1e-10)
        assert report["equity_npv"] == pytest.approx(all_equity["equity_npv"], abs=1e-10)
        assert report["lender_npv"] == pytest.approx(0., abs=1e-10)
        assert ledger.closing_equity[0] + ledger.debt[0] == pytest.approx(expected)
        # A holder who sells no shares must earn the safe return via price and dividends.
        for t in range(1, 4):
            gross = ledger.price[t] + ledger.dividend[t] / ledger.shares[t - 1]
            assert gross == pytest.approx((1 + rate) * ledger.price[t - 1])
        np.testing.assert_allclose(ledger.price * ledger.retired, ledger.repurchase)
        np.testing.assert_allclose(ledger.price * ledger.shares, ledger.closing_equity)
        assert ledger.price[3] == ledger.repurchase[3] == 0.
        assert ledger.dividend[3] > 0.


def test_random_amortization_and_transfer_conservation():
    rng = np.random.default_rng(148)
    for _ in range(40):
        rate, tax, fee, payout = rng.uniform(0., [.1, .3, .03, 1.])
        project = Project(investment=200, operating_cash=rng.uniform(80, 150, 8),
                          depreciation=[25.] * 8, rate=rate)
        balances = sorted(rng.uniform(0., 40., 8), reverse=True)
        policy = Financing(debt=[*balances, 0.], tax_rate=tax, fee_rate=fee, repurchase_fraction=payout)
        report, book = evaluate_project(project, policy)
        np.testing.assert_allclose(book.tax + book.lender + book.equity + book.fee,
                                   book.operating_cash - book.investment, rtol=0, atol=1e-10)
        assert report["max_absolute_error"] < 1e-9
        assert report["shield_pv"] == pytest.approx(tax * rate * sum(
            x / (1 + rate)**t for t, x in enumerate(balances, 1)), abs=1e-10)


def test_shields_limited_by_taxable_earnings_and_fees_only_at_inception():
    all_equity, _ = evaluate_project(PROJECT, Financing(tax_rate=.25))
    debt, rows = evaluate_project(PROJECT, replace(DEBT, tax_rate=.25))
    combined, ledger = evaluate_project(PROJECT, replace(DEBT, tax_rate=.25, fee_rate=.02))
    assert rows.interest.tolist() == [0., 3., 2., 1.]
    assert rows.shield.tolist() == [0., .5, .5, .25]
    assert rows.tax.tolist() == [0., 0., 3.25, 6.]
    benefit = .5 / 1.05 + .5 / 1.05**2 + .25 / 1.05**3
    assert debt["adjusted_npv"] - all_equity["adjusted_npv"] == pytest.approx(benefit)
    assert ledger.fee.tolist() == [1.2, 0., 0., 0.]
    assert combined["adjusted_npv"] == pytest.approx(debt["adjusted_npv"] - 1.2)
    assert combined["adjusted_npv"] < all_equity["adjusted_npv"]


def test_one_period_match_to_market_value_weight_with_usable_tax_shield():
    # Debt is 60 at issuance. A single payment at maturity leaves no rollover.
    project = Project(investment=100, operating_cash=[130], depreciation=[100], rate=.05)
    policy = Financing(debt=[60, 0], tax_rate=.25)
    report, table = evaluate_project(project, policy)
    price = (130 - 30 * .25 + .25 * 60 * .05) / 1.05
    matched, _ = value_operations([122.5], cost_of_equity=.05, cost_of_debt=.05,
                                  tax_rate=.25, debt_weight=60 / price)
    assert matched["operations"] == pytest.approx(report["adjusted_npv"] + 100)
    assert matched["equity"] == pytest.approx(table.closing_equity[0])
    assert matched["shield_value"] == pytest.approx(report["shield_pv"])


def test_budget_ties_and_no_positive_alternative():
    loss = replace(PROJECT, operating_cash=(5, 10, 15))
    options = {"B": PROJECT, "C": loss, "A": PROJECT}
    assert capital_budget(options, max_outlay=119)[0] is None
    assert capital_budget(options, max_outlay=120)[0] == "A"
    assert capital_budget({"C": loss}, max_outlay=120)[0] is None
    exact = replace(PROJECT, operating_cash=(40, 40, 40), rate=0.)
    assert capital_budget({"break_even": exact}, max_outlay=120)[0] is None


def test_final_payout_rule_when_no_remaining_equity():
    policy = Financing(debt=(40, 40, 40, 0), repurchase_fraction=1.)
    _, rows = evaluate_project(replace(PROJECT, operating_cash=(30., 2., 42.)), policy)
    assert rows.dividend.tolist() == [0., 28., 0., 0.]
    assert not rows.repurchase.any()
    assert rows.shares.eq(100).all()


@pytest.mark.parametrize("field", [
    "equity", "lender", "debt", "tax", "shield", "shares", "price", "dividend", "retired", "repurchase",
])
def test_audit_rejects_corrupted_transfer_or_tender(field):
    policy = replace(DEBT, tax_rate=.25, repurchase_fraction=.5)
    result, ledger = evaluate_project(PROJECT, policy)
    ledger.loc[1, field] += .01
    with pytest.raises(ValueError, match=field):
        audit_policy(PROJECT, policy, result, ledger)


def test_audit_catches_balanced_redistribution_and_double_counted_shield():
    policy = replace(DEBT, tax_rate=.25, repurchase_fraction=.5)
    result, ledger = evaluate_project(PROJECT, policy)
    doubled = result | {"adjusted_npv": result["adjusted_npv"] + result["shield_pv"]}
    with pytest.raises(ValueError, match="adjusted_npv"):
        audit_policy(PROJECT, policy, doubled, ledger)
    with pytest.raises(ValueError, match="ledger"):
        audit_policy(PROJECT, policy, result, ledger.drop(index=2))
    ledger.loc[1, "tax"] += 1
    ledger.loc[1, "equity"] -= 1
    with pytest.raises(ValueError, match="reconciliation"):
        audit_policy(PROJECT, policy, result, ledger)


@pytest.mark.parametrize("invalid", [
    lambda: replace(PROJECT, investment=90), lambda: replace(PROJECT, operating_cash=[10, 12]),
    lambda: replace(PROJECT, depreciation=(130, -10, 0)), lambda: replace(PROJECT, rate=np.nan),
    lambda: replace(DEBT, debt=(20, 30, 0, 0)), lambda: replace(DEBT, debt=(40, 20, 10)),
    lambda: replace(DEBT, shares=True), lambda: replace(DEBT, fee_rate=1.5),
    lambda: replace(DEBT, repurchase_fraction=-.5), lambda: replace(DEBT, tax_rate=np.inf),
    lambda: evaluate_project(PROJECT, Financing(debt=(60, 0))),
    lambda: evaluate_project(PROJECT, Financing(debt=(125, 90, 40, 0))),
    lambda: evaluate_project(PROJECT, Financing(debt=(60, 0, 0, 0))),
])
def test_unsupported_terms_and_default(invalid):
    with pytest.raises(ValueError):
        invalid()


def test_offline_report_all_case_ledgers(tmp_path):
    cmd = [sys.executable, "examples/corporate_policy.py", "--output-dir", str(tmp_path)]
    file = Path(subprocess.check_output(cmd, text=True).strip())
    summary = json.loads(file.read_text())
    assert summary["selected"] == "base"
    project = Project(**summary["project"])
    cases = pd.read_csv(file.with_name("scenarios.csv"), index_col="case")
    ledger = pd.read_csv(file.with_name("ledger.csv"), index_col=["case", "year"])
    assert pd.read_csv(file.with_name("budget.csv")).feasible.tolist() == [True, False, True]
    assert len(cases) == 7 and len(ledger) == 28
    for name, terms in summary["financing"].items():
        error = audit_policy(project, Financing(**terms), cases.loc[name], ledger.loc[name])
        assert error < 1e-9
