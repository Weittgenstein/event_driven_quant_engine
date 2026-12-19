from dataclasses import replace
from datetime import date

import pandas as pd
import pytest

from qfe_infra.corporate.accounting import benchmark
from qfe_infra.corporate.analysis import analyze
from qfe_infra.fundamentals import Statement

LATE = "2024-05-14T00:00Z"


def result(rows, *, as_of=LATE, tax=0., fraction=0.):
    return analyze(rows, as_of, nonfinancial=["PLANT"], tax_rate=tax, operating_cash_fraction=fraction)[-1]


def test_earnings_quality_dupont_and_classification_effect():
    opening, first, revised = benchmark()
    original = result([opening, first])["metrics"]
    assert original["cash_conversion"] == pytest.approx(20 / 15)
    assert original["cash_after_capex"] == 10
    assert original["accruals_to_assets"] == pytest.approx(-5 / 106.5)
    assert original["net_margin"] == .3
    assert original["asset_turnover"] == pytest.approx(50 / 106.5)
    assert original["equity_multiplier"] == pytest.approx(106.5 / 66.5)
    assert original["dupont"] == pytest.approx(15 / 66.5)
    assert original["roic"] == pytest.approx(15 / 82.5)
    assert original["operating_working_capital"] == 0
    restated = result([opening, first, revised])["metrics"]
    assert restated["cash_after_capex"] == 10 and restated["roe"] == pytest.approx(17 / 67.5)
    assert restated["roic"] == pytest.approx(17 / 83.5)
    including_cash = result([opening, first], fraction=1.)["metrics"]
    assert including_cash["roic"] == pytest.approx(15 / 106.5)
    assert including_cash["change_in_working_capital"] == 8
    assert including_cash["roe"] == original["roe"]


def test_classify_debt_operating_liabilities_and_noncontrolling_interest():
    a, b, _ = benchmark()
    rows = [replace(r, current_liabilities=25, short_debt=5, long_debt=15,
                    current_assets=r.cash + 10, equipment=r.equipment - 10)
            for r in (a, b)]
    x = result(rows, tax=.25, fraction=.5)["metrics"]
    assert x["operating_working_capital"] == 38 - 14 - (25 - 5)
    assert x["financing_debt"] == 20 and x["operating_liabilities"] == 20
    assert x["invested_capital"] == 73 + 20 - 14
    assert x["average_invested_capital"] == (70 + 79) / 2
    assert x["roic"] == pytest.approx((15 * .75) / 74.5)
    consolidated = replace(b, equity=70, total_equity=73, other_equity=-3)
    assert result([a, consolidated])["metrics"]["invested_capital"] == 85
    outside = analyze(rows, LATE, nonfinancial=[], tax_rate=.25)[-1]
    assert "roic" not in outside["metrics"]
    assert outside["exclusions"]["roic"] == "outside_nonfinancial_sample"


def test_no_future_restatement_in_previous_balance_or_ratio_clock():
    a, b, _ = benchmark()
    delayed = replace(a, filing_id="late", published_at="2024-04-20T12:00Z",
                      available_at="2024-05-02T12:00Z", equipment=90, assets=110, liabilities=50, long_debt=50)
    # Independent statements with a restated opening and no equipment movement detail.
    b = replace(b, other_equipment=None)
    before = result([a, b, delayed], as_of="2024-04-30T12:00Z")
    after = result([a, b, delayed])
    assert before == result([a, b])
    assert before["metrics"]["average_assets"] == 106.5
    assert after["metrics"]["average_assets"] == 111.5
    assert after["previous"] == "late" and pd.Timestamp(after["known_at"]) == delayed.known_at


def test_missing_denominators_and_discontinuous_legacy_statements():
    a = Statement("PLANT", "early", 2023, 4, date(2023, 12, 31), "2024-01-15T00:00Z",
                  "2024-01-15T00:00Z", assets=100, liabilities=100, equity=0)
    b = replace(a, filing_id="later", fiscal_year=2024, quarter=1, period_end=date(2024, 3, 31),
                published_at="2024-04-15T00:00Z", revenue=0, net_income=-5, operating_cash_flow=0, capex=0)
    entry = result([a, b])
    x, reasons = entry["metrics"], entry["exclusions"]
    assert x["net_margin"] is x["roe"] is x["dupont"] is x["cash_conversion"] is None
    assert x["cash_after_capex"] == 0 and x["accruals_to_assets"] == -.05
    assert reasons["cash_conversion"] == reasons["roe"] == "nonpositive_denominator"
    assert reasons["roic"] == "missing"
    gap = result([replace(a, quarter=3), b])
    assert gap["previous"] is None and gap["metrics"]["average_assets"] is None
    assert result([a, replace(b, operating_cash_flow=None)])["metrics"]["cash_after_capex"] is None


def test_nonpositive_capital_and_operating_losses():
    a, b, _ = benchmark()
    empty = [replace(r, cash=r.assets, equipment=0, current_assets=r.assets, other_equipment=None,
                     cash_change=None, currency_effect=None, short_debt=0, long_debt=0) for r in (a, b)]
    assert result(empty)["exclusions"]["roic"] == "nonpositive_denominator"
    loss = replace(b, operating_income=-10, other_income=25, cash_costs=None)
    assert result([a, loss], tax=.3)["metrics"]["nopat"] == -10
    with pytest.raises(ValueError, match="classification"):
        result([a, replace(b, short_debt=5)])
    with pytest.raises(ValueError, match="liabilities"):
        result([a, replace(b, long_debt=50)])
    with pytest.raises(ValueError, match="balance_sheet"):
        result([a, replace(b, assets=114)])


@pytest.mark.parametrize("bad", [-.01, 1.01, float("nan"), True])
def test_explicit_fractions(bad):
    with pytest.raises(ValueError):
        result(benchmark(), tax=bad)
    with pytest.raises(ValueError):
        result(benchmark(), fraction=bad)
