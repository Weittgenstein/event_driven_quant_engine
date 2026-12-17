"""QFE Infra command line and offline installation check."""

import argparse
from importlib.resources import as_file, files
import json
import sys

from quant_engine.__main__ import main as backtest

from . import Backtest, BacktestConfig


def main():
    if sys.argv[1:2] != ["demo"]:
        if sys.argv[1:2] in (["-h"], ["--help"]):
            print("Run the bundled example with 'qfe demo' or supply your own CSV files below.\n")
        return backtest()

    parser = argparse.ArgumentParser(prog="qfe demo", description="Replay ten synthetic daily bars offline")
    parser.add_argument("--output-dir", help="Save reports in a new run directory")
    args = parser.parse_args(sys.argv[2:])
    with as_file(files("qfe_infra").joinpath("DEMO.csv")) as path:
        result = Backtest(BacktestConfig(csv_dir=path.parent, symbol_list=("DEMO",))).simulate_trading()
        print(json.dumps(result.metrics, indent=2, allow_nan=False))
        if args.output_dir:
            print(f"Saved to: {result.save(args.output_dir)}")


if __name__ == "__main__":
    raise SystemExit(main())
