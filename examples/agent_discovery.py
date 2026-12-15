"""Compare fixed and local model proposals with paired synthetic replications."""
import argparse
import json
from pathlib import Path

from quant_engine.agent_discovery import study


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", required=True, help="Grant synthetic trials and isolated arithmetic")
    parser.add_argument("--model", action="append", type=Path, default=[], help="Trusted local ChatML GGUF")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/agent_discovery"))
    args = parser.parse_args()
    file = study(args.output_dir, models=args.model, grant=args.run)/"results.json"
    print(file.resolve())
    if any(row["status"] != "completed" for row in json.loads(file.read_text())["planners"]):
        raise SystemExit(2)
