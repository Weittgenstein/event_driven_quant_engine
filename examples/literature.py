"""Preregister the two-paper weekly reversal study without running or opening any trial."""
import argparse
import json
from pathlib import Path

from quant_engine.literature import study


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/literature"))
    parser.add_argument("--model", action="append", type=Path, default=[], help="Trusted local ChatML GGUF")
    args = parser.parse_args()
    path = study(args.output_dir, models=args.model, allow_declaration=True)/"results.json"
    print(path.resolve())
    report = json.loads(path.read_text())
    if (report["unavailable"] or not report["registration"]
            or any(not r["accepted"] for r in report["results"] if not r["planner"])):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
