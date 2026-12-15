"""Exercise paper supervision, mandate rotation, missed checks and local disaster recovery."""
import argparse
import json
from pathlib import Path

from quant_engine.paper.drill import rehearse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, help="Optional raw v2 USD daily archive")
    args = parser.parse_args()
    print(json.dumps(rehearse(args.snapshot), sort_keys=True))


if __name__ == "__main__":
    main()
