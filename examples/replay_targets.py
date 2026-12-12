"""Replay synthetic daily scores on a common timeline with next-open fills."""

from pathlib import Path
from tempfile import TemporaryDirectory

from run_factors import synthetic_panel

from quant_engine import Backtest, BacktestConfig
from quant_engine.allocation import score_factors, top_k_weights
from quant_engine.factors import FactorEngine
from quant_engine.strategy import Strategy


class DailyTargets(Strategy):
    def __init__(self, bars, events, schedule):
        super().__init__(bars, events)
        self.schedule = schedule

    def calculate_signals(self, event):
        if self.bars.trading_enabled:
            self.emit_targets(self.schedule[event.datetime.isoformat()])


def run(directory):
    panel = synthetic_panel(directory)
    weights = {"MOM_20": 2, "VOL_20": -1, "REV_5": 1}
    raw = FactorEngine(panel).compute(list(weights), eligible_only=False)
    eligible = panel.to_long(as_of=panel.sessions[-1]).eligible
    scores = score_factors(raw, weights=weights, min_factors=2, eligible=eligible)
    targets = top_k_weights(scores.score, 2, cash_reserve=.1, max_weight=.5)
    schedule = {day.isoformat(): row.to_dict() for day, row in targets.unstack().iterrows()}
    config = BacktestConfig(directory, tuple(panel.symbols), alignment="strict", slippage_bps=5)
    return Backtest(config, strategy=DailyTargets, strat_params_dict={"schedule": schedule}).simulate_trading()


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        result = run(Path(directory))
    print(result.orders.status.value_counts().to_string())
    print(result.equity[["cash", "commission", "total"]].tail().to_string())
