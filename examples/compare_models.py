"""Select, refit, predict, reconcile and compare on a common OOS period."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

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
    parser.add_argument("--risk", action="store_true", help="Include optimized accounts")
    parser.add_argument("--risk-window", type=int, default=60)
    parser.add_argument("--risk-minimum", type=int, default=40)
    parser.add_argument("--risk-aversion", type=float, default=5.)
    parser.add_argument("--max-volatility", type=float)
    parser.add_argument("--max-sector", type=float)
    parser.add_argument("--sector-history", type=Path)
    quarterly.add_options(parser)
    args = parser.parse_args()
    if (args.max_sector is not None or args.sector_history or args.max_volatility is not None) and not args.risk:
        parser.error("Sector and volatility options require --risk")
    if args.snapshot and args.max_sector is not None and not args.sector_history:
        parser.error("Supply dated --sector-history for a snapshot sector cap")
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
        if args.risk:
            from quant_engine.risk.optimizer import Limits
            from quant_engine.risk.report import save_risk_study
            from quant_engine.risk.study import compare_risk

            sectors = None
            if args.sector_history:
                sectors = pd.read_csv(args.sector_history, index_col="datetime", dtype=str)
                sectors.index = pd.to_datetime(sectors.index, utc=True)
            elif args.max_sector is not None:
                groups = [f"group{i % 5}" for i in range(len(panel.symbols))]
                sectors = pd.DataFrame([groups] * len(days), index=days, columns=panel.symbols)
                source += " · 合成行业"
            limits = Limits(budget=.9, max_weight=.2, max_sector=args.max_sector,
                            max_volatility=args.max_volatility)
            study = compare_risk(config, run, engine, weights=weights, k=args.k,
                                 frequency=args.frequency, limits=limits, sectors=sectors,
                                 window=args.risk_window, minimum=args.risk_minimum,
                                 half_life=20, risk_aversion=args.risk_aversion)
            folder = save_risk_study(study, args.output_dir, source=source)
        else:
            study = compare_models(config, run, engine, weights=weights, k=args.k,
                                   frequency=args.frequency, cash_reserve=.1, max_weight=.3)
            folder = save_model_comparison(study, args.output_dir, source=source)
        if financials:
            financials.audit.to_csv(folder / "statements.csv")
        print(run.settings["selected"])
        print(study.summary.T.to_string())
        print(study.references.metrics if args.risk else study.metrics)
        print(folder / "report.html")


if __name__ == "__main__":
    main()
