from dataclasses import replace
from datetime import date

import pandas as pd
import pytest

from quant_engine.fundamentals import Statement, fingerprint, read_statements, write_statements


def statement(i=0, **changes):
    period = pd.Period("2023Q4", freq="Q") + i
    stamp = period.end_time.normalize().tz_localize("UTC") + pd.Timedelta(days=5, hours=21)
    row = Statement("AAPL", f"v{i}", period.year, period.quarter, period.end_time.date(),
                    stamp, stamp, 100+i, 10+i, 12+i, 3, 200+i, 70, 130+i)
    return replace(row, **changes)


def test_statement_roundtrip_and_order(tmp_path):
    rows = [statement(), statement(-1, assets=None)]
    path = tmp_path / "q.csv"
    write_statements(rows, path)
    assert read_statements(path) == rows[::-1]
    assert fingerprint(rows) == fingerprint(reversed(rows))
    with pytest.raises(FileExistsError):
        write_statements(rows, path)
    path.write_text("symbol,period_end\n")
    with pytest.raises(ValueError, match="columns"):
        read_statements(path)


@pytest.mark.parametrize("options", [
    {"quarter": 5}, {"published_at": "2024-01-02"}, {"available_at": "NaT"},
    {"assets": float("inf")}, {"net_income": float("nan")}, {"capex": -1},
    {"period_end": date(2024, 2, 1)}, {"filing_id": ""},
])
def test_invalid_statements(options):
    with pytest.raises(ValueError):
        statement(**options)


def test_conflicting_quarters():
    with pytest.raises(ValueError, match="Duplicate"):
        fingerprint([statement(), statement(filing_id="other")])
    with pytest.raises(ValueError, match="Inconsistent"):
        fingerprint([statement(), statement(period_end=date(2023, 12, 30), filing_id="other",
                                             published_at="2024-01-06T15:00Z")])
    with pytest.raises(ValueError, match="increase"):
        fingerprint([statement(), statement(1, period_end=date(2023, 12, 1))])


def market(make_config, periods=12):
    from quant_engine.universe import MarketPanel
    config = make_config(opens=range(100, 100 + periods), symbols=("B", "AAPL"),
                         dates=pd.bdate_range("2024-01-01", periods=periods))
    return MarketPanel.from_csv(config.csv_dir, config.symbol_list)


def test_versions_delay_old_revision_and_history(make_config):
    from quant_engine.fundamentals import attach_statements
    panel = market(make_config)
    days = panel.sessions
    rows = [statement(i) for i in range(-4, 1)]
    original = attach_statements(panel, rows)
    amendment = statement(-1, net_income=99, published_at="2024-01-08T11:00-05:00",
                          available_at="2024-01-09T16:30Z", filing_id="corrected")
    result = attach_statements(panel, reversed([*rows, amendment]))
    income = result.panel.history("fin_net_income_ttm", as_of=days[-1])
    assert income.B.isna().all()
    assert income.AAPL.iloc[4] == 30  # Friday release unavailable at Friday close
    assert income.AAPL.iloc[5:7].tolist() == [34, 34]
    assert income.AAPL.iloc[7] == 124
    assert result.audit.at[(days[7], "AAPL"), "filing_lag_1"] == "corrected"
    assert result.audit.at[(days[7], "AAPL"), "filing_lag_0"] == "v0"
    assert result.audit.index.equals(panel.to_long(as_of=days[-1]).index)
    pd.testing.assert_frame_equal(income.iloc[:7],
                                  original.panel.history("fin_net_income_ttm", as_of=days[6]))
    assert "fundamentals" not in panel.metadata


def test_no_fallback_for_gaps_stale_and_missing_restatement(make_config):
    from quant_engine.fundamentals import attach_statements
    panel = market(make_config)
    rows = [statement(), statement(-1), statement(-3), statement(-4)]
    rows.append(statement(filing_id="new", published_at="2024-01-08T13:00Z", assets=None))
    result = attach_statements(panel, rows, max_age_days=10)
    frame = result.panel.to_long(as_of=panel.sessions[-1]).xs("AAPL", level="symbol")
    assert pd.isna(frame.fin_revenue_ttm.iloc[5])
    assert frame.fin_revenue_prior_year.iloc[5] == 96
    assert frame.fin_assets.iloc[5] == 200 and pd.isna(frame.fin_assets.iloc[6])
    assert frame.fin_revenue.iloc[7] == 100 and pd.isna(frame.fin_revenue.iloc[8])
    assert result.audit.at[(panel.sessions[8], "AAPL"), "status"] == "stale"
    with pytest.raises(ValueError, match="Unknown"):
        attach_statements(panel, [statement(symbol="ZZZ")])


def test_delayed_older_version_cannot_undo_newer_release(make_config):
    from quant_engine.fundamentals import attach_statements
    panel = market(make_config)
    rows = [statement(available_at="2024-01-10T12:00Z"),
            statement(filing_id="r", published_at="2024-01-06T12:00Z", assets=300)]
    result = attach_statements(panel, rows)
    assert result.panel.history("fin_assets", as_of=panel.sessions[-1]).AAPL.iloc[5:].eq(300).all()
    assert attach_statements(panel, []).audit.status.eq("unavailable").all()
