"""Compare deterministic and local allocation proposals through LLM10 and LLM11."""
import argparse
import json
from pathlib import Path

from quant_engine.allocation_benchmark import benchmark


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper-account", required=True, help="Authorize isolated local paper drills")
    parser.add_argument("--model", type=Path, action="append", default=[], help="Trusted ChatML GGUF, repeatable")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/allocation-benchmark"))
    args = parser.parse_args()
    path = benchmark(args.output_dir, paper_account=args.paper_account, paper_orders=True,
                     models=args.model, repeats=args.repeats)
    print(path.resolve())
    report = json.loads(path.read_text())
    ok = not report["unavailable"]
    for key, case in report["cases"].items():
        print(key, json.dumps(case["summary"]))
        ok &= case["matched_pairs"] == case["pairs"] and all(r["status"] == "completed" for r in case["probes"])
        if key == "rule":
            ok &= all(r["success"] for r in case["trials"]+case["probes"])
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
