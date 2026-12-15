"""LLM17. Run a single worker and an independent review team on identical evidence."""
import argparse
import json
from pathlib import Path

from quant_engine.team_study import study


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, action="store_true", help="Grant synthetic research and review")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/research_teams"))
    parser.add_argument("--resume", type=Path, help="Existing study with completed research evidence")
    parser.add_argument("--max-steps", type=int, help="New calls per arm before pausing")
    parser.add_argument("--model", type=Path, action="append", default=[], help="Trusted local ChatML GGUF")
    args = parser.parse_args()
    file = study(args.output_dir, models=args.model, grant=args.run, resume=args.resume,
                 max_steps=args.max_steps)/"results.json"
    print(file.resolve())
    for result in json.loads(file.read_text())["results"]:
        if any(result[k]["status"] not in ("completed", "paused") for k in ("single", "team")):
            raise SystemExit(2)
