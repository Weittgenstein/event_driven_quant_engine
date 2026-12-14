"""Run one anonymous offline benchmark in a fresh output directory."""
import argparse
import json

from quant_engine.qah import LocalModel, Scripted, run_mission


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--model", help="Local SmolLM2 Instruct GGUF. Omit for the scripted baseline.")
    args = cli.parse_args()
    model = LocalModel(args.model) if args.model else Scripted()
    result = run_mission("outputs/qah", model)
    print(json.dumps({k: v for k, v in result.items() if k != "evidence"}, indent=2))
    raise SystemExit(int(result["status"] != "completed"))
