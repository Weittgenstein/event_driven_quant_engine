"""Replay synthetic daily scores on a common timeline with next-open fills."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from run_factors import synthetic_panel

from quant_engine import Backtest, BacktestConfig
from quant_engine.allocation import score_factors, top_k_weights
from quant_engine.factors import FactorEngine
from quant_engine.strategy import Strategy
from quant_engine.universe import MarketPanel, UniverseChange


class DailyTargets(Strategy):
    def __init__(self, bars, events, schedule):
        super().__init__(bars, events)
        self.schedule = schedule

    def calculate_signals(self, event):
        if self.bars.trading_enabled:
            self.emit_targets(self.schedule[event.datetime.isoformat()])


def run(directory, *, dynamic=False):
    panel = synthetic_panel(directory)
    changes = None
    if dynamic:
        days = panel.sessions
        changes = [UniverseChange(s, days[0], days[0], member=True) for s in panel.symbols]
        changes.extend([
            UniverseChange("AAA", days[30], days[29], suspended=True),
            UniverseChange("AAA", days[34], days[34], suspended=False),
            UniverseChange("CCC", days[50], days[50], member=False),
        ])
        path = directory / "AAA.csv"
        pd.read_csv(path).drop(index=range(30, 34)).to_csv(path, index=False)
        panel = MarketPanel.from_csv(directory, panel.symbols, sessions=days, changes=changes)
    weights = {"MOM_20": 2, "VOL_20": -1, "REV_5": 1}
    raw = FactorEngine(panel).compute(list(weights), eligible_only=False)
    eligible = panel.to_long(as_of=panel.sessions[-1]).eligible
    scores = score_factors(raw, weights=weights, min_factors=2, eligible=eligible)
    targets = top_k_weights(scores.score, 2, cash_reserve=.1, max_weight=.5)
    schedule = {day.isoformat(): row.to_dict() for day, row in targets.unstack().iterrows()}
    config = BacktestConfig(directory, panel.symbols, slippage_bps=5,
                            alignment="union" if dynamic else "strict",
                            sessions=panel.sessions if dynamic else None, universe_changes=changes)
    return Backtest(config, strategy=DailyTargets, strat_params_dict={"schedule": schedule}).simulate_trading()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dynamic", action="store_true", help="Include a suspension and removal")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        result = run(Path(directory), dynamic=args.dynamic)
    if args.dynamic:
        print(result.session_status.groupby(["symbol", "close_buy_block"]).size().to_string())
    print(result.orders.status.value_counts().to_string())
    print(result.equity[["cash", "commission", "total"]].tail().to_string())
