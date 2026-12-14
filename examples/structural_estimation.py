"""Recover shock parameters from synthetic CE4 and CE5 data."""
import argparse
from pathlib import Path

from quant_engine._reports import save_tables
from quant_engine.economics.estimation import recovery_study


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/estimation"))
    args = parser.parse_args()
    try:
        summary, tables = recovery_study()
        path = save_tables(args.output_dir, summary, tables)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print((path / "summary.json").resolve())


if __name__ == "__main__":
    main()
