"""Run the starter factor library on synthetic bars or a US daily snapshot."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from quant_engine.factors import Factor, FactorEngine, operators as op
from quant_engine.universe import MarketPanel


def synthetic_panel(directory, periods=80):
    dates = pd.bdate_range("2024-01-02", periods=periods)
    t = np.arange(len(dates))
    for symbol, slope in (("AAA", 0.15), ("BBB", -0.05), ("CCC", 0.02)):
        price = 100 + slope * t + np.sin(t / 3)
        pd.DataFrame({
            "datetime": dates, "open": price + slope, "high": price + 1, "low": price - 1,
            "close": price, "volume": 100_000 + (50 + 100 * slope) * t,
        }).to_csv(directory / f"{symbol}.csv", index=False)
    return MarketPanel.from_csv(directory, ["AAA", "BBB", "CCC"])


def momentum_rank(inputs):
    momentum = op.compound_returns(inputs["returns"], 20)
    return op.rank(momentum, eligible=inputs["eligible"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--as-of", help="Inclusive cutoff in YYYY-MM-DD format")
    parser.add_argument("--rank", action="store_true", help="Also rank eligible 20-session momentum")
    args = parser.parse_args()
    if args.snapshot:
        panel = MarketPanel.from_snapshot(args.snapshot)
    else:
        with TemporaryDirectory() as tmp:
            panel = synthetic_panel(Path(tmp))
    engine = FactorEngine(panel)
    names = ["MOM_20", "MOM_60", "REV_5", "VOL_20", "ILLIQ_20"]
    if args.rank:
        engine.registry.register(Factor("MOM_RANK_20", ("returns", "eligible"), 21, momentum_rank))
        names.append("MOM_RANK_20")
    day = pd.Timestamp(args.as_of, tz="UTC") if args.as_of else panel.sessions[-1]
    result = engine.compute(names, as_of=day)
    print("Eligible rows with values per factor")
    print(result.count().to_string())
    print("Requested close")
    print(result.loc[result.index.get_level_values("datetime") == day].to_string())
