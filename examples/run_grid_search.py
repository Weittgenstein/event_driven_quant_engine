from pathlib import Path

from quant_engine import BacktestConfig
from quant_engine.optimisation import grid_search
from quant_engine.strategies import MovingAverageCrossStrategy


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    config = BacktestConfig(root / "examples" / "data", ("DEMO",))
    experiment = grid_search(config, MovingAverageCrossStrategy,
                              {"short_window": [1, 2], "long_window": [3, 4]},
                              output_dir=root / "outputs")
    print(experiment.summary.to_string(index=False))

