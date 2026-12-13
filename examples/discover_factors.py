"""Preregister factor discovery, freeze validation and optionally replay the holdout."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from quant_engine.experiments import Registry, SearchSpace
from quant_engine.experiments.discovery import DiscoveryPlan
from quant_engine.experiments.holdout import freeze, open_holdout
from quant_engine.research.demo import demo
from quant_engine.universe import MarketPanel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/discovery"))
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--snapshot", type=Path)
    source.add_argument("--seed", type=int, help="Synthetic data seed (default 42)")
    parser.add_argument("--train-end")
    parser.add_argument("--validation-end")
    parser.add_argument("--budget", type=int, default=12)
    parser.add_argument("--search-seed", type=int, default=13)
    parser.add_argument("--baseline", default="REV_5")
    parser.add_argument("--horizon", type=int, default=5)
    parser.add_argument("--embargo", type=int, default=2)
    parser.add_argument("--refit-every", type=int, default=20)
    parser.add_argument("--minimum", type=int, default=5)
    parser.add_argument("--min-days", type=int, default=20)
    parser.add_argument("--max-features", type=int, default=3)
    parser.add_argument("--block-size", type=int, default=10)
    parser.add_argument("--draws", type=int, default=999)
    parser.add_argument("--k", type=int, default=2)
    parser.add_argument("--slippage-bps", type=float, default=5.)
    parser.add_argument("--open-holdout", action="store_true",
                        help="After freezing, replay both prespecified accounts on the test period")
    args = parser.parse_args()
    try:
        with TemporaryDirectory() as tmp:
            root = args.snapshot or Path(tmp)
            seed = 42 if args.seed is None else args.seed
            panel = (MarketPanel.from_snapshot(root) if args.snapshot else
                     demo(root, seed=seed, count=12, periods=300))
            if args.minimum > len(panel.symbols):
                raise ValueError("Cross-sectional minimum exceeds the universe size")
            days = panel.sessions
            db = Registry(args.output_dir)
            plan = DiscoveryPlan(baseline=args.baseline, horizon=args.horizon, embargo=args.embargo,
                                 refit_every=args.refit_every, minimum=args.minimum,
                                 min_days=args.min_days, max_features=args.max_features,
                                 block_size=args.block_size, draws=args.draws,
                                 k=args.k, slippage_bps=args.slippage_bps)
            key = plan.declare(
                db, panel, SearchSpace(args.budget, args.search_seed),
                hypothesis=f"Does adding price and volume formulas improve on {args.baseline}?",
                train_end=args.train_end or days[int(.6 * len(days)) - 1],
                validation_end=args.validation_end or days[int(.8 * len(days)) - 1],
                source_kind="snapshot" if args.snapshot else "synthetic",
                data_seed=None if args.snapshot else seed)
            print(freeze(db, key) / "summary.json", flush=True)
            if args.open_holdout:
                print(open_holdout(db, key, panel, root) / "summary.json")
    except (ValueError, KeyError, RuntimeError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
