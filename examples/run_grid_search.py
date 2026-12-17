from pathlib import Path

from qfe_infra import BacktestConfig
from qfe_infra.optimisation import grid_search
from qfe_infra.strategies import MovingAverageCrossStrategy


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    config = BacktestConfig(root / "examples" / "data", ("DEMO",))
    experiment = grid_search(config, MovingAverageCrossStrategy,
                              {"short_window": [1, 2], "long_window": [3, 4]},
                              output_dir=root / "outputs")
    print(experiment.summary.to_string(index=False))

