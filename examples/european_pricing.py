"""Check seeded GBM dynamics and European option prices offline."""
import argparse
from pathlib import Path

from quant_engine.derivatives.study import run_study, save_study


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=160401)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/european-pricing"))
    args = parser.parse_args()
    if args.seed < 0:
        parser.error("Expected nonnegative seed")
    study = run_study(seed=args.seed)
    print(save_study(study, args.output_dir) / "summary.json")
    return 0 if study.summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
