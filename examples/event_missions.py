"""Replay dated synthetic notifications through durable, host-bound QAH missions."""
import argparse
from datetime import timedelta
import json
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from quant_engine.experiments.archive import digest
from quant_engine.qah import Budget, LocalModel, Scripted, create_mission, mission_status, resume_mission, run_mission
from quant_engine.research_memory import CUTOFF
from quant_engine.wake import Release, Subscription, route


def events():
    for revision, age in [(1, 45), (1, 45), (1, 7200), (2, 15)]:
        stamp = CUTOFF-timedelta(seconds=age)
        yield Release(source="fixture", topic="validation", observed_at=CUTOFF-timedelta(days=2 if age > 120 else 1),
                      revision=revision, published_at=stamp-timedelta(seconds=10), available_at=stamp,
                      received_at=CUTOFF, content_sha256=digest(["release", revision]))


def replay(root, model, *, immediate=False):
    if immediate:
        s = run_mission(root, model, budget=Budget(steps=8))
        return dict(task="immediate synthetic control", target=s["mission_id"], **metrics(s))

    def create(topic):
        sub = Subscription(source="fixture", topic=topic, steps_per_wake=4, max_age_seconds=120, max_wakes=2)
        return create_mission(root, model, subscription=sub)

    target, other = create("validation"), create("filings")
    rows = []
    for i, event in enumerate(events()):
        start = perf_counter()
        result = route(root, [target, other], event, as_of=CUTOFF+timedelta(seconds=i))
        elapsed = (perf_counter()-start)*1000
        if result[target] == "wake":
            resume_mission(root, target, model)
        s = mission_status(root, target)
        rows.append(dict(revision=event.revision, target=result[target], other=result[other],
                         route_ms=elapsed, calls=s["calls"], steps=s["steps"], status=s["status"]))
    idle = mission_status(root, other)
    if any(r["other"] != "unrelated" for r in rows) or idle["steps"] or idle["wakes"]:
        raise ValueError("Wrong mission activated")
    admitted = [r["target"] for r in rows] == ["wake", "duplicate", "stale", "wake"]
    if isinstance(model, Scripted) and (not admitted or not s.get("replay_matched")
            or (s["status"], s["wakes"], s["calls"], s["attempts"]) != ("completed", 2, 6, 12)):
        raise ValueError("Wrong dispatch or scripted replay")
    return dict(task="synthetic notifications", outcomes=rows, target=target, other=other,
                admission_matched=admitted, wakes=s["wakes"], **metrics(s))


def metrics(s):
    return {k: s.get(k) for k in ("model", "model_sha256", "llama_cpp_python", "status", "steps",
                                   "calls", "attempts", "tokens", "model_cost_usd", "elapsed_seconds",
                                   "replay_matched")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/event-missions"))
    parser.add_argument("--model", type=Path, help="Host-selected local SmolLM2 GGUF")
    parser.add_argument("--immediate", action="store_true", help="Eight decisions without event waiting")
    args = parser.parse_args()
    root = args.output_dir / uuid4().hex
    summary = replay(root, LocalModel(args.model) if args.model else Scripted(), immediate=args.immediate)
    path = root / "summary.json"
    path.write_text(json.dumps(summary, indent=2, allow_nan=False))
    print(path.resolve())
    return int(summary["status"] != "completed" or not summary["replay_matched"]
               or not summary.get("admission_matched", True))


if __name__ == "__main__":
    raise SystemExit(main())
