"""Replicate published portfolios and compare monthly market and three-factor pricing errors."""
import argparse
from pathlib import Path
from zipfile import BadZipFile

from quant_engine.asset_pricing.empirical import Design, run_empirical, save_empirical, synthetic
from quant_engine.asset_pricing.french import read_french


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--french", type=Path, help="Local French ZIP directory. Default is synthetic.")
    parser.add_argument("--start", help="First included month for --french (default 1963-07)")
    parser.add_argument("--end", help="Last included month for --french (default 2024-12)")
    parser.add_argument("--daily-audit", action="store_true", help="Also check the daily file separately")
    parser.add_argument("--beta-window", type=int, default=60)
    parser.add_argument("--price-window", type=int, default=60)
    parser.add_argument("--release-gap", type=int, default=1)
    parser.add_argument("--block", type=int, default=12)
    parser.add_argument("--draws", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=2401)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/empirical_pricing"))
    args = parser.parse_args(argv)
    if not args.french and (args.daily_audit or args.start or args.end):
        parser.error("Monthly boundaries and the daily audit require --french")
    try:
        design = Design(beta_window=args.beta_window, price_window=args.price_window,
                        release_gap=args.release_gap, block=args.block, draws=args.draws, seed=args.seed)
        if args.french:
            sample = read_french(args.french, start=args.start or "1963-07",
                                 end=args.end or "2024-12", daily=args.daily_audit)
        else:
            sample = synthetic()
        destination = save_empirical(run_empirical(sample, design=design), args.output_dir)
    except (ValueError, OSError, BadZipFile) as exc:
        parser.error(str(exc))
    print((destination / "summary.json").resolve())


if __name__ == "__main__":
    main()
