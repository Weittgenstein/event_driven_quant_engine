"""Compare raw research balances, event-driven replay and a persistent local paper account."""
import argparse
from pathlib import Path

from quant_engine.paper.study import study


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot", type=Path, required=True)
    p.add_argument("--output", type=Path, default=Path("outputs/account-integrity"))
    p.add_argument("--quantity", type=int, default=7)
    p.add_argument("--include-djia", action="store_true", help="Also run the 2022-24 three-survivor subset")
    print(study(**vars(p.parse_args())).resolve())
