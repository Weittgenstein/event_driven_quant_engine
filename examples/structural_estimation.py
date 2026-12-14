"""Run CE6 synthetic recovery or a dated GDP study on an offline FRED archive."""
import argparse
from pathlib import Path

from quant_engine._reports import save_tables
from quant_engine.economics.estimation import recovery_study


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fred", type=Path, help="A191RL1Q225SBEA archive directory")
    parser.add_argument("--as-of", help="Timezone-aware historical cutoff for --fred")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/estimation"))
    args = parser.parse_args()
    try:
        if args.fred:
            from quant_engine.economics.structural_study import vintage_study
            from quant_engine.economics.study import END, archived_gdp
            cutoff = args.as_of or END
            rows, source = archived_gdp([args.fred], cutoff, growth_only=True)
            summary, tables = vintage_study(rows, source, as_of=cutoff)
        else:
            if args.as_of:
                parser.error("--as-of requires --fred")
            summary, tables = recovery_study()
        path = save_tables(args.output_dir, summary, tables)
    except (KeyError, OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print((path / "summary.json").resolve())


if __name__ == "__main__":
    main()
