"""Reconcile an August 2020 AAPL format-2 snapshot against an independent cash ledger."""

import argparse
import csv
from datetime import date
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import json
from math import isclose
from pathlib import Path

from quant_engine import Backtest, BacktestConfig
from quant_engine.datasets.calendar import expected_sessions


def check(condition, message):
    if not condition:
        raise ValueError(message)


def reconcile(snapshot, output_dir):
    manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
    check(manifest["format_version"] == 2 and manifest["exchange"] == "XNAS"
          and manifest["price_basis"] == "raw" and manifest["currency"] == "USD",
          "Expected a format-2 XNAS raw USD snapshot")
    raw = (snapshot / "AAPL.csv").read_bytes()
    digest = sha256(raw).hexdigest()
    check(digest == manifest["files"]["AAPL.csv"]["sha256"], "AAPL.csv checksum mismatch")
    rows = list(csv.DictReader(StringIO(raw.decode("utf-8"))))
    sessions = sorted(expected_sessions("XNAS", date(2020, 8, 3), date(2020, 8, 31)))
    check([r["datetime"] for r in rows] == [f"{d}T00:00:00Z" for d in sessions],
          "Expected all and only August 2020 sessions in order")
    check(Decimal(rows[1]["open"]) == Decimal("436.53"), "Unexpected entry price")
    check(Decimal(rows[-1]["close"]) == Decimal("129.04"), "Unexpected final price")
    result = Backtest(BacktestConfig(snapshot, ("AAPL",))).simulate_trading()
    check(result.metadata["data"]["sources"]["AAPL"]["sha256"] == digest, "Replay input changed")
    check(len(result.fills) == 1 and result.fills.iloc[0].direction == "BUY"
          and result.fills.iloc[0].quantity == 100 and result.fills.iloc[0].fill_price == 436.53
          and result.fills.iloc[0].timeindex.date() == date(2020, 8, 4),
          "Expected one 100-share purchase on August 4")
    check(len(result.corporate_actions) == 2, "Expected two event days")
    check(len(result.equity) == len(rows) + 1, "Wrong snapshot count")
    max_error = 0.0
    for index, (day, row) in enumerate(zip(sessions, rows), start=1):
        # Reference amounts are fixed independently of fills and action fields.
        dividend = day == date(2020, 8, 7)
        split = day == date(2020, 8, 31)
        check(Decimal(row["div_cash"]) == (Decimal("0.82") if dividend else 0)
              and Decimal(row["split_factor"]) == (4 if split else 1), f"{day}: unexpected event")
        shares = 0 if day.day == 3 else (400 if split else 100)
        cash = Decimal("100000") if not shares else Decimal("56345.70")
        if day.day >= 7:
            cash += 82
        total = cash + shares * Decimal(row["close"])
        equity = result.equity.iloc[index]
        check(equity.name.isoformat() == row["datetime"].replace("Z", "+00:00")
              and result.positions.iloc[index]["AAPL"] == shares, f"{day}: position mismatch")
        for field, expected in (("cash", cash), ("total", total)):
            error = abs(equity[field] - float(expected))
            check(error < 1e-7, f"{day}: {field} mismatch")
            max_error = max(max_error, float(error))
    check(isclose(result.metrics["total_return"], 0.080437, rel_tol=0, abs_tol=1e-12),
          "Cumulative return mismatch")
    report = dict(vendor=manifest["vendor"], sha256=digest, sessions=len(rows),
                  max_ledger_error_usd=max_error, expected_final_equity="108043.70",
                  actual_final_equity=result.metrics["final_equity"], status="PASS")
    destination = result.save(output_dir)
    (destination / "reconciliation.json").write_text(json.dumps(report, indent=2) + "\n")
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/phase3d"))
    args = parser.parse_args()
    print(reconcile(args.snapshot, args.output_dir))
