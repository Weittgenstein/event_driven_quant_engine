"""python -m quant_engine --csv-dir ... --symbols DEMO --output-dir outputs"""

import argparse
import json
import logging

from .backtest import Backtest
from .config import BacktestConfig
from .strategies import BuyAndHoldStrategy, MovingAverageCrossStrategy


def main():
    parser = argparse.ArgumentParser(description="CSV event-driven cash backtest")
    parser.add_argument("--csv-dir", required=True)
    parser.add_argument("--symbols", nargs="+", required=True)
    parser.add_argument("--instruments", help="JSON contract history keyed by the supplied stable IDs")
    parser.add_argument("--strategy", choices=["buyhold", "mac"], default="buyhold")
    parser.add_argument("--start")
    parser.add_argument("--end")
    parser.add_argument("--capital", type=float, default=100000)
    parser.add_argument("--quantity", type=int, default=100)
    parser.add_argument("--lot-size", type=int, default=1)
    parser.add_argument("--periods-per-year", type=float, default=252)
    parser.add_argument("--warmup-bars", type=int, default=0)
    parser.add_argument("--short-window", type=int, default=2)
    parser.add_argument("--long-window", type=int, default=4)
    parser.add_argument("--data-format", choices=["standard", "hft"], default="standard")
    parser.add_argument("--output-dir")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING)
    config = BacktestConfig(args.csv_dir, tuple(args.symbols), start_date=args.start, end_date=args.end,
                            initial_capital=args.capital, base_quantity=args.quantity, lot_size=args.lot_size,
                            periods_per_year=args.periods_per_year, warmup_bars=args.warmup_bars,
                            data_format=args.data_format)
    strategy = BuyAndHoldStrategy if args.strategy == "buyhold" else MovingAverageCrossStrategy
    params = {} if args.strategy == "buyhold" else {"short_window": args.short_window, "long_window": args.long_window}
    instruments = None
    if args.instruments is not None:
        from .instruments import InstrumentRegistry

        try:
            instruments = InstrumentRegistry.read(args.instruments)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
    try:
        result = Backtest(config, strategy=strategy, strat_params_dict=params,
                          instruments=instruments).simulate_trading()
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result.metrics, indent=2, allow_nan=False))
    if args.output_dir:
        print(f"Saved to: {result.save(args.output_dir)}")


if __name__ == "__main__":
    main()

