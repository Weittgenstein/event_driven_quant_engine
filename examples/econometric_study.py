"""Run panel inference and a frozen forecast comparison on synthetic or local daily bars."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import quarterly
from evaluate_factors import demo
from quant_engine.econometrics.study import run_study, save_study
from quant_engine.factors import FactorEngine
from quant_engine.ml import FeatureSpec
from quant_engine.universe import MarketPanel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--train-end")
    parser.add_argument("--validation-end")
    parser.add_argument("--horizon", type=int, default=5)
    parser.add_argument("--embargo", type=int, default=2)
    parser.add_argument("--lags", type=int)
    parser.add_argument("--evaluate", choices=["validation", "test"], default="validation")
    parser.add_argument("--factors", nargs="+", default=["MOM_20", "VOL_20", "REV_5"])
    parser.add_argument("--series-symbol", help="Include AR and conditional variance diagnostics")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/econometrics"))
    quarterly.add_options(parser)
    args = parser.parse_args()
    try:
        if args.snapshot:
            panel = MarketPanel.from_snapshot(args.snapshot)
        else:
            with TemporaryDirectory() as tmp:
                panel = demo(Path(tmp))
        filings = quarterly.enrich(panel, args, parser)
        if filings:
            panel = filings.panel
        days = panel.sessions
        spec = FeatureSpec(args.factors, scale="zscore")
        study = run_study(FactorEngine(panel), spec,
                          train_end=args.train_end or days[int(len(days) * .6) - 1],
                          validation_end=args.validation_end or days[int(len(days) * .8) - 1],
                          horizon=args.horizon, embargo=args.embargo, lags=args.lags,
                          evaluate=args.evaluate, series_symbol=args.series_symbol)
        study.summary["source"] = "snapshot" if args.snapshot else "synthetic_seed_42"
        destination = save_study(study, args.output_dir)
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
    print((destination / "summary.json").resolve())


if __name__ == "__main__":
    main()
