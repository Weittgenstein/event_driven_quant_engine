"""Select, refit, predict, reconcile and compare on a common OOS period."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import quarterly

from evaluate_factors import demo
from quant_engine import BacktestConfig
from quant_engine.factors import FactorEngine
from quant_engine.ml import FeatureSpec
from quant_engine.ml.comparison import compare_models, save_model_comparison
from quant_engine.ml.models import ModelSpec
from quant_engine.ml.rolling import walk_forward
from quant_engine.universe import MarketPanel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/ml"))
    parser.add_argument("--train-end")
    parser.add_argument("--validation-end")
    parser.add_argument("--horizon", type=int, default=5)
    parser.add_argument("--window", type=int)
    parser.add_argument("--refit-every", type=int, default=20)
    parser.add_argument("--embargo", type=int, default=2)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--frequency", choices=["daily", "weekly", "monthly"], default="weekly")
    quarterly.add_options(parser)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        directory = args.snapshot or Path(tmp)
        panel = MarketPanel.from_snapshot(directory) if args.snapshot else demo(directory)
        source = directory.name if args.snapshot else "合成行情 · 随机种子 42"
        financials = quarterly.enrich(panel, args, parser)
        if financials:
            panel = financials.panel
            source += ' · 时点财报'
        engine = FactorEngine(panel)
        days = panel.sessions
        weights = {"MOM_20": 2, "VOL_20": -1, "REV_5": 1}
        if financials:
            weights.update(ROA_TTM=1, REVENUE_YOY=1, ACCRUALS_TTM=-1)
        features = FeatureSpec(tuple(weights), scale="rank")
        candidates = [ModelSpec("linear"), ModelSpec("ridge", alpha=10),
                      ModelSpec("ridge", alpha=1000), ModelSpec("lasso", alpha=1e-5),
                      ModelSpec("elastic", alpha=1e-5), ModelSpec("forest", trees=50),
                      ModelSpec("boosting", trees=30, depth=2)]
        run = walk_forward(engine, features, candidates, horizon=args.horizon,
                           train_end=args.train_end or days[int(.6 * len(days)) - 1],
                           validation_end=args.validation_end or days[int(.8 * len(days)) - 1],
                           refit_every=args.refit_every, window=args.window, embargo=args.embargo)
        config = BacktestConfig(directory, panel.symbols, alignment="union",
                                slippage_bps=5, max_turnover=.25)
        study = compare_models(config, run, engine, weights=weights, k=args.k,
                               frequency=args.frequency, cash_reserve=.1, max_weight=.3)
        folder = save_model_comparison(study, args.output_dir, source=source)
        if financials:
            financials.audit.to_csv(folder / "statements.csv")
        print(run.settings["selected"])
        print(study.summary.T.to_string())
        print(study.metrics)
        print(folder / "report.html")


if __name__ == "__main__":
    main()
