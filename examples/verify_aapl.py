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

from qfe_infra import Backtest, BacktestConfig
from qfe_infra.datasets.calendar import expected_sessions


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
    entry_day = date(2020, 8, 4)
    entry = Decimal(rows[sessions.index(entry_day)]["open"])
    result = Backtest(BacktestConfig(snapshot, ("AAPL",))).simulate_trading()
    check(result.metadata["data"]["sources"]["AAPL"]["sha256"] == digest, "Replay input changed")
    check(len(result.fills) == 1 and result.fills.iloc[0].direction == "BUY"
          and result.fills.iloc[0].quantity == 100
          and isclose(result.fills.iloc[0].fill_price, float(entry), rel_tol=0, abs_tol=1e-10)
          and result.fills.iloc[0].timeindex.date() == entry_day,
          "Expected one 100-share purchase on August 4")
    check(len(result.corporate_actions) == 2, "Expected two event days")
    check(len(result.equity) == len(rows) + 1, "Wrong snapshot count")
    # Share the verified raw quotes, but derive each balance without using replay outputs.
    initial = Decimal("100000.00")
    cash = initial
    shares = 0
    max_error = 0.0
    for index, (day, row) in enumerate(zip(sessions, rows), start=1):
        dividend = Decimal("0.82") if day == date(2020, 8, 7) else 0
        split = 4 if day == date(2020, 8, 31) else 1
        check(Decimal(row["div_cash"]) == dividend and Decimal(row["split_factor"]) == split,
              f"{day}: unexpected event")
        cash += shares * dividend
        shares *= split
        if day == entry_day:
            shares = 100
            cash -= shares * entry + Decimal("1.30")
        total = cash + shares * Decimal(row["close"])
        equity = result.equity.iloc[index]
        check(equity.name.isoformat() == row["datetime"].replace("Z", "+00:00")
              and result.positions.iloc[index]["AAPL"] == shares, f"{day}: position mismatch")
        for field, expected in (("cash", cash), ("total", total)):
            error = abs(equity[field] - float(expected))
            check(error < 1e-7, f"{day}: {field} mismatch")
            max_error = max(max_error, float(error))
    check(isclose(result.metrics["final_equity"], float(total), rel_tol=0, abs_tol=1e-7),
          "Final equity mismatch")
    check(isclose(result.metrics["total_return"], float(total / initial - 1), rel_tol=0, abs_tol=1e-12),
          "Cumulative return mismatch")
    report = dict(vendor=manifest["vendor"], sha256=digest, sessions=len(rows),
                  max_ledger_error_usd=max_error, expected_final_equity=str(total),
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
