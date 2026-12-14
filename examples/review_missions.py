"""Pair self-review with independent review using identical task and total resource ceilings."""
import argparse
import json
from pathlib import Path
from uuid import uuid4

from quant_engine.coordination import ReviewPair
from quant_engine.qah import Budget, LocalModel
from quant_engine.research_mission import ResearchPolicy, ResearchTask, run_research


def study(folder, model_path=None):
    budget = Budget(steps=12, tokens=4096, calls=10, attempts=12, seconds=90)
    tasks = [ResearchTask(), ResearchTask(dataset="synthetic_107", horizon=1, direction="negative")]
    rows = []
    for task in tasks:
        for mode in ("single", "isolated"):
            def make():
                return LocalModel(model_path) if model_path else ResearchPolicy()
            pair = ReviewPair(make(), make() if mode == "isolated" else None)
            summary = run_research(folder, pair, task=task, budget=budget)
            if (summary["mode"] != mode or summary["budget"] != budget.model_dump()
                    or summary["calls"] > budget.calls or summary["attempts"] > budget.attempts
                    or summary["steps"] > budget.steps):
                raise ValueError("Audit mismatch")
            rows.append({k: summary.get(k) for k in (
                "mission_id", "task", "mode", "status", "steps", "calls", "attempts", "tokens",
                "elapsed_seconds", "model_cost_usd", "researcher", "reviewer", "handoff_sha256",
                "proposed_conclusion", "review", "conflict", "conclusion")})
    return dict(kind="synthetic validation only", budget=budget.model_dump(), runs=rows,
                completed={mode: sum(r["mode"] == mode and r["status"] == "completed" for r in rows)
                           for mode in ("single", "isolated")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, help="Optional trusted SmolLM2 GGUF for both roles")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/reviews"))
    args = parser.parse_args()
    folder = args.output_dir / uuid4().hex
    result = study(folder, args.model)
    path = folder/"comparison.json"
    path.write_text(json.dumps(result, indent=2, allow_nan=False))
    print(path.resolve())
    raise SystemExit(int(any(r["status"] != "completed" for r in result["runs"])))
