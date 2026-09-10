"""Synthetic prices only; run after installing the local package."""

from pathlib import Path

from quant_engine import Backtest, BacktestConfig
from quant_engine.strategies import MovingAverageCrossStrategy


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    config = BacktestConfig(root / "examples" / "data", ("DEMO",))
    result = Backtest(config, strategy=MovingAverageCrossStrategy,
                      strat_params_dict={"short_window": 2, "long_window": 4}).simulate_trading()
    print(result.metrics)
    print(result.orders.to_string(index=False))
    print(result.save(root / "outputs"))

