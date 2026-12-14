"""Run an offline preregistered QAH task or reconnect to a previous mission."""
import argparse
import json

from quant_engine.qah import LocalModel, resume_mission
from quant_engine.research_mission import ResearchPolicy, ResearchTask, start_research


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model", help="Local SmolLM2 Instruct GGUF")
    cli.add_argument("--root", default="outputs/research_missions")
    cli.add_argument("--resume")
    cli.add_argument("--max-steps", type=int)
    cli.add_argument("--direction", choices=["positive", "negative"], default="positive")
    cli.add_argument("--horizon", choices=[1, 5], type=int, default=5)
    args = cli.parse_args()
    model = LocalModel(args.model) if args.model else ResearchPolicy()
    mission = args.resume or start_research(args.root, model, task=ResearchTask(
        direction=args.direction, horizon=args.horizon))
    report = resume_mission(args.root, mission, model, max_steps=args.max_steps)
    print(json.dumps({k: v for k, v in report.items() if k != "evidence"}, indent=2))
    raise SystemExit(int(report["status"] not in {"completed", "running"}))
