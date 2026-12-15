"""Compare rule, constant and optional local GGUF agents on isolated annual paper accounts."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from quant_engine.mandate_study import run_study
from quant_engine.paper_management import Normal, Rule
from quant_engine.qah import LocalModel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper-account", required=True)
    parser.add_argument("--authorize-paper-agent", action="store_true", required=True,
                        help="Allow this local paper-only rehearsal")
    parser.add_argument("--snapshot", type=Path, help="Raw v2 USD daily snapshot")
    parser.add_argument("--model", type=Path, action="append", default=[], help="Trusted local GGUF file")
    args = parser.parse_args()
    results = []
    arms = [("rule", Rule), ("normal", Normal)]
    arms.extend((f"local_{i}", lambda path=path: LocalModel(path)) for i, path in enumerate(args.model, 1))
    for arm, load in arms:
        with TemporaryDirectory() as root:
            result = run_study(Path(root), load(), paper_account=args.paper_account,
                               paper_orders=args.authorize_paper_agent, snapshot=args.snapshot)
            # Authorization keys vary across runs. Keep the independently audited economic digest.
            del result["audit"]["checksum"]
            results.append(dict(result, arm=arm))
    if len({r["tape_sha256"] for r in results}) != 1:
        raise ValueError("Market tape changed between paper arms")
    print(json.dumps(results, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
