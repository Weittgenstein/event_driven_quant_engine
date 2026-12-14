"""Audit a local ticker snapshot against dated security facts, without network access."""
import argparse
import json
from pathlib import Path

from quant_engine.datasets.history import SecurityHistory
from quant_engine.universe.historical import audit_universe, djia_sample, historical_universe


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True, help="US equity snapshot directory")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--history", type=Path, help="JSON array for SecurityHistory.read")
    source.add_argument("--djia-sample", action="store_true",
                        help="2022–24 AAPL, MSFT and AMZN survivor subset only")
    parser.add_argument("--as-of", help="Last included session in YYYY-MM-DD form")
    parser.add_argument("--min-history", type=int, default=20)
    parser.add_argument("--output", type=Path, help="Write a new JSON file in addition to stdout")
    args = parser.parse_args(argv)
    history = djia_sample() if args.djia_sample else SecurityHistory.read(args.history)
    panel = historical_universe(args.snapshot, history, min_history=args.min_history, as_of=args.as_of)
    report = {
        "scope": "djia_three_survivors" if args.djia_sample else "user_supplied",
        "inputs": {k: panel.metadata[k] for k in ("vendor", "exchange", "sources",
                                                "security_history", "coverage")},
        "audit": audit_universe(panel, as_of=panel.sessions[-1]),
    }
    payload = json.dumps(report, sort_keys=True, indent=2, allow_nan=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as out:
            out.write(payload+"\n")
    print(payload)


if __name__ == "__main__":
    main()
