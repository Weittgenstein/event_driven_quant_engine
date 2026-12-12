"""Compare a fixed multi-factor portfolio with a matched equal-weight account."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluate_factors import demo

from quant_engine import BacktestConfig
from quant_engine.comparison import run_comparison, save_comparison
from quant_engine.universe import MarketPanel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/comparisons"))
    parser.add_argument("--frequency", choices=("daily", "weekly", "monthly"), default="weekly")
    parser.add_argument("--max-turnover", type=float, default=.25)
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        directory = args.snapshot or Path(tmp)
        panel = MarketPanel.from_snapshot(directory) if args.snapshot else demo(directory)
        source = (f"{panel.metadata['vendor']} / {directory.name}" if args.snapshot
                  else "合成行情 · 随机种子 42")
        config = BacktestConfig(directory, panel.symbols, alignment="union", sessions=panel.sessions,
                                warmup_bars=20, slippage_bps=5, max_turnover=args.max_turnover)
        study = run_comparison(config, weights={"MOM_20": 2, "VOL_20": -1, "REV_5": 1},
                               min_factors=2, k=args.k, frequency=args.frequency,
                               cash_reserve=.1, max_weight=.3)
        folder = save_comparison(study, args.output_dir, source=source)
        print(study.summary.T.to_string())
        print(folder.resolve() / "report.html")


if __name__ == "__main__":
    main()
