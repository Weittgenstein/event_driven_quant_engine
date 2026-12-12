"""Demonstrate staggered membership and a suspension without network access."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from quant_engine.universe import MarketPanel, UniverseChange


def demo(directory):
    dates = pd.date_range("2024-01-02", periods=4, tz="UTC")
    for symbol, prices in (("AAA", [100, 102, 101, 103]), ("BBB", [50, 49, 51])):
        pd.DataFrame({
            "datetime": dates[-len(prices):], "open": prices, "high": prices,
            "low": prices, "close": prices, "volume": 1000,
        }).to_csv(directory / f"{symbol}.csv", index=False)
    changes = [
        UniverseChange("AAA", dates[0], dates[0], member=True),
        UniverseChange("BBB", dates[1], dates[2], member=True),
        UniverseChange("AAA", dates[2], dates[2], suspended=True),
        UniverseChange("AAA", dates[3], dates[3], suspended=False),
    ]
    return MarketPanel.from_csv(directory, ["AAA", "BBB"], changes=changes, min_history=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, help="Use a US equity snapshot instead of demo data")
    parser.add_argument("--as-of", help="Last session to display (YYYY-MM-DD)")
    args = parser.parse_args()
    if args.snapshot:
        panel = MarketPanel.from_snapshot(args.snapshot)
    else:
        with TemporaryDirectory() as tmp:
            panel = demo(Path(tmp))
    day = args.as_of or panel.sessions[-1]
    print(panel.to_long(as_of=day)[["close", "returns", "observed", "member", "suspended",
                                   "tradable", "history_ready", "eligible"]].tail(20).to_string())
    print("Eligible at", day, panel.eligible_symbols(day))
