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
