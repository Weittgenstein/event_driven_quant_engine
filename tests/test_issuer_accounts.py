from dataclasses import replace
from datetime import date

import pandas as pd
import pytest

from qfe_infra.corporate.accounting import Account, Transactions, benchmark, rebuild, reconcile, require_balanced, snapshot
from qfe_infra.fundamentals import Statement, fingerprint


def test_three_statements_from_journal_and_hand_calculation():
    opening, original, amended = benchmark()
    for row, expected in zip((original, amended), (
            (15, 20, -10, -2, 28, 85, 40, 73, 113, 13),
            (17, 22, -12, -2, 28, 87, 40, 75, 115, 15)), strict=True):
        assert (row.net_income, row.operating_cash_flow, row.investing_cash_flow, row.financing_cash_flow,
                row.cash, row.equipment, row.liabilities, row.equity, row.assets, row.retained_earnings) == expected
        assert row.capex == -row.investing_cash_flow
        assert set(require_balanced(row, opening).values()) == {0}
        assert row.record()["published_at"] == row.published_at.isoformat()
    assert amended.cash == original.cash and amended.equity - original.equity == 2
    mixed = replace(amended, net_income=original.net_income, cash_costs=original.cash_costs,
                    operating_income=original.operating_income)
    assert reconcile(mixed, opening)["balance_sheet"] == 0
    with pytest.raises(ValueError, match="retained_earnings"):
        require_balanced(mixed, opening)


@pytest.mark.parametrize("name, identity", [("assets", "balance_sheet"), ("cash", "cash_roll_forward"),
                                           ("retained_earnings", "retained_earnings"),
                                           ("capex", "investing_cash_flow"), ("equipment", "equipment"),
                                           ("operating_cash_flow", "operating_cash_flow")])
def test_one_dollar_error(name, identity):
    opening, original, _ = benchmark()
    wrong = replace(original, **{name: getattr(original, name) + 1})
    assert abs(reconcile(wrong, opening)[identity]) == 1
    with pytest.raises(ValueError, match=identity):
        require_balanced(wrong, opening)


def test_amendment_and_delayed_old_delivery_do_not_rewrite_history():
    opening, first, amendment = benchmark()
    early = amendment.known_at - pd.Timedelta(microseconds=1)
    assert amendment.published_at < early
    visible = snapshot([amendment, first, opening], early)
    assert visible == [opening, first]
    assert fingerprint(visible) == fingerprint([first, opening])
    assert snapshot([amendment, first], amendment.known_at) == [amendment]
    assert snapshot([replace(first, available_at=amendment.known_at + pd.Timedelta(days=10)),
                     amendment], "2024-12-31T12:00Z") == [amendment]
    missing = replace(amendment, net_income=None, dividends=None)
    assert snapshot([first, missing], amendment.known_at)[0].net_income is None
    assert reconcile(missing, opening)["financing_cash_flow"] is None
    assert reconcile(replace(missing, dividends=0), opening)["financing_cash_flow"] == -2
    assert snapshot([first], "2024-04-15T11:59Z") == []
    with pytest.raises(ValueError, match="timezone"):
        snapshot([first], "2024-05-01")
    with pytest.raises(ValueError, match="ambiguous"):
        snapshot([first, replace(first, filing_id="dupe")], early)


def test_previous_period_and_cash_definition_are_not_interchangeable():
    opening, first, _ = benchmark()
    assert reconcile(replace(first, cash_total=42), opening)["cash_change"] is None
    for previous in (replace(opening, symbol="OTHER"), replace(opening, quarter=3), first):
        with pytest.raises(ValueError, match="adjacent"):
            reconcile(first, previous)
    old = Statement("A", "1", 2020, 2, date(2020, 6, 30), "2020-07-02T00:00Z", "2020-07-01T00:00Z",
                    revenue=1, assets=3, liabilities=1, equity=2)
    assert snapshot([old], old.known_at) == [old]
    assert require_balanced(old) == {"balance_sheet": 0}


def test_rebuild_different_ledger_and_invalid_inputs():
    opening, _, _ = benchmark()
    options = dict(period_end=date(2024, 3, 31), filing_id="alt",
                   published_at="2024-05-01T00:00Z", available_at="2024-05-02T00:00Z")
    alternate = rebuild(opening, Transactions(3, 5, 0, 1, 0), **options)
    assert isinstance(alternate, Account)
    assert alternate.net_income == -2 and alternate.cash == 17 and alternate.equity == 58
    for bad in (-1, 0.5, True):
        with pytest.raises(ValueError):
            Transactions(1, 2, 3, bad, 0)
    for bad in (Transactions(1, 1, 81, 0, 0), Transactions(1, 50, 2, 1, 2)):
        with pytest.raises(ValueError):
            rebuild(opening, bad, **options)
    for bad in (float("nan"), float("inf"), True, -1):
        with pytest.raises(ValueError):
            replace(opening, dividends=bad)
