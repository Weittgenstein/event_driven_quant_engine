"""Bounded allocation intents on one synthetic tape, with two parity checks and a rejection control."""
import argparse
import json
from pathlib import Path
from uuid import uuid4

from quant_engine.accounts.sleeves import journal, metrics, replay, synthetic
from quant_engine.experiments.archive import digest
from quant_engine.portfolio_mission import (Constant, PortfolioModel, resume_portfolio, start_portfolio,
                                            threshold, volatilities)


def compare(root, model_path=None, *, seed=21401):
    days = synthetic(seed)
    baselines, runs = {}, {}
    control = replay(days, lambda ctx: threshold(volatilities(ctx)))
    baselines["threshold"] = dict(metrics=metrics(control), ledger_sha256=digest(journal(control)))
    for rule in ("fixed", "minimum", "expand"):
        ref = replay(days, lambda view: rule)
        baselines[rule] = dict(metrics=metrics(ref), ledger_sha256=digest(journal(ref)))
        model = Constant(rule)
        mid = start_portfolio(root, model, seed=seed, simulation=True)
        resume_portfolio(root, mid, model, max_steps=4, simulation=True)
        result = resume_portfolio(root, mid, model, simulation=True)
        if result["status"] != "completed" or not all(result[k] == v for k, v in baselines[rule].items()):
            raise ValueError("Account parity failure")
        if rule == "expand" and (ref.orders or set(result["rejections"]) != {"gross_limit"}):
            raise ValueError("Risk control failure")
        runs[rule] = result
    if model_path:
        model = PortfolioModel(model_path)
        mid = start_portfolio(root, model, seed=seed, simulation=True)
        result = resume_portfolio(root, mid, model, simulation=True)
        if result["status"] == "completed":
            choices = iter(result["choices"])
            ref = replay(days, lambda view: next(choices))
            if result["ledger_sha256"] != digest(journal(ref)) or result["metrics"] != metrics(ref):
                raise ValueError("Intent replay failure")
        runs["local"] = result
    path = root/"comparison.json"
    path.write_text(json.dumps(dict(kind="synthetic USD cents", rules=baselines, missions=runs),
                               indent=2, allow_nan=False))
    return path, all(s["status"] == "completed" for s in runs.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/portfolio-missions"))
    parser.add_argument("--seed", type=int, default=21401)
    parser.add_argument("--model", type=Path, help="Optional trusted local SmolLM2 GGUF")
    args = parser.parse_args()
    path, success = compare(args.output_dir/uuid4().hex, args.model, seed=args.seed)
    print(path.resolve())
    raise SystemExit(0 if success else 1)
