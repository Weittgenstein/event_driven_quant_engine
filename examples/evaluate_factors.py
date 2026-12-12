"""Generate an offline train/validation/test report for all built-in factors."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import quarterly

import numpy as np
import pandas as pd

from quant_engine.factors import FactorEngine, FactorStore, preprocess
from quant_engine.research import run_study, save_study
from quant_engine.universe import MarketPanel


def demo(directory):
    rng = np.random.default_rng(42)
    dates = pd.bdate_range("2021-01-04", periods=600)
    symbols = [f"DEMO{i:02d}" for i in range(30)]
    market = rng.normal(0, .006, len(dates))
    for symbol in symbols:
        close = 100 * np.exp(np.cumsum(market + rng.normal(.0001, .015, len(dates))))
        opening = np.r_[100, close[:-1]] * np.exp(rng.normal(0, .004, len(dates)))
        pd.DataFrame(dict(datetime=dates, open=opening, close=close,
                          high=np.maximum(opening, close) * 1.005,
                          low=np.minimum(opening, close) * .995,
                          volume=rng.integers(100_000, 1_000_000, len(dates)))).to_csv(
                              directory / f"{symbol}.csv", index=False)
    return MarketPanel.from_csv(directory, symbols)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, help="US daily export, otherwise synthetic data")
    parser.add_argument("--train-end")
    parser.add_argument("--validation-end")
    parser.add_argument("--horizons", nargs="+", type=int, default=[1, 5, 20])
    parser.add_argument("--primary", type=int, default=5)
    parser.add_argument("--groups", type=int, default=5)
    parser.add_argument("--minimum", type=int, default=5)
    parser.add_argument("--embargo", type=int, default=0)
    parser.add_argument("--min-days", type=int, default=20)
    parser.add_argument("--threshold", type=float, default=.8)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/research"))
    quarterly.add_options(parser)
    args = parser.parse_args()
    if args.snapshot:
        panel = MarketPanel.from_snapshot(args.snapshot)
        source = f"{panel.metadata['vendor']} / {args.snapshot.name}"
    else:
        with TemporaryDirectory() as tmp:
            panel = demo(Path(tmp))
        source = "合成数据 · 30 只股票 · 随机种子 42"
    if len(panel.symbols) < max(args.groups, args.minimum):
        parser.error("Too few symbols for requested groups or minimum IC sample")
    sessions = panel.sessions
    financials = quarterly.enrich(panel, args, parser)
    if financials:
        panel = financials.panel
        source += ' · 时点财报'
    engine = FactorEngine(panel)
    names = [item["name"] for item in engine.registry.catalog()]
    raw = FactorStore().compute(engine, names)
    study = run_study(panel, preprocess(raw),
                      train_end=args.train_end or sessions[int(.6 * len(sessions)) - 1],
                      validation_end=args.validation_end or sessions[int(.8 * len(sessions)) - 1],
                      horizons=args.horizons, primary=args.primary, groups=args.groups,
                      minimum=args.minimum, embargo=args.embargo,
                      threshold=args.threshold, min_days=args.min_days)
    study.settings.update(panel=panel.metadata, definitions=engine.registry.catalog())
    dest = save_study(study, args.output_dir, source=source)
    if financials:
        financials.audit.to_csv(dest / "statements.csv")
    print((dest / "report.html").resolve())
    print(study.split.value_counts().to_string())
    print(study.selection.decision.value_counts().to_string())


if __name__ == "__main__":
    main()
