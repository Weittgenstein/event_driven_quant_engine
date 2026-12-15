"""LLM15 offline generation, execution and one repair on training data only."""
import argparse
import json
from pathlib import Path

from quant_engine.research_code import study


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", required=True, help="Grant isolated arithmetic only")
    parser.add_argument("--model", action="append", type=Path, default=[], help="Trusted local ChatML GGUF")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/research_code"))
    args = parser.parse_args()
    file = study(args.output_dir, models=args.model, grant=args.execute)/"results.json"
    print(file.resolve())
    report = json.loads(file.read_text())
    if report["unavailable"] or any(not r["accepted"] for r in report["results"] if not r["coder"]):
        raise SystemExit(2)
