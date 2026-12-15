"""Preregister twelve daily portfolios and test search inflation on the validation prefix."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from quant_engine.experiments import FactorTrial, Registry
from quant_engine.experiments.reliability import ReliabilityPlan, declare, freeze, verify_frozen
from quant_engine.research.demo import demo
from quant_engine.universe import MarketPanel


def register(db, panel, *, paths=500, seed=None):
    # Continuous scores avoid empty top buckets from coarse ranks on tiny universes.
    formulas = {f"{name}_{window}": f"{fn}(returns, {window})"
                for name, fn in (("RISK", "ts_std"), ("DECAY", "decay_linear"))
                for window in (3, 5, 10, 20, 40)}
    trials = [FactorTrial(name, 1) for name in ("REV_5", "MOM_20", *formulas)]
    days = panel.sessions
    return declare(
        db, panel, trials, expressions=formulas, data_seed=seed,
        hypothesis="The best of twelve net top-tercile portfolios has a positive validation Sharpe.",
        source_kind="snapshot" if seed is None else "synthetic",
        train_end=days[len(days)*2//5 - 1], validation_end=days[len(days)*4//5 - 1],
        plan=ReliabilityPlan(paths=paths),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/reliability"))
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--snapshot", type=Path)
    source.add_argument("--seed", type=int)
    parser.add_argument("--paths", type=int, default=500, help="Null paths per scenario")
    parser.add_argument("--declare-only", action="store_true")
    args = parser.parse_args()
    db = Registry(args.output_dir)
    if args.snapshot:
        key = register(db, MarketPanel.from_snapshot(args.snapshot), paths=args.paths)
    else:
        seed = 42 if args.seed is None else args.seed
        with TemporaryDirectory() as tmp:
            panel = demo(Path(tmp), seed=seed, count=12)
        key = register(db, panel, seed=seed, paths=args.paths)
    out = dict(experiment_id=key, holdout="sealed")
    if not args.declare_only:
        path = freeze(db, key)
        result = verify_frozen(db, key, expected_sha256=path.name)
        out.update(report=str(path), diagnostics=result["diagnostics"],
                   rates={k: v["rates"] for k, v in result["nulls"].items()})
    print(json.dumps(out, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
