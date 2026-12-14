"""Replay dated synthetic notifications through durable, host-bound QAH missions."""
import argparse
from datetime import timedelta
import json
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from quant_engine.experiments.archive import digest
from quant_engine.qah import Scripted, create_mission, mission_status, resume_mission
from quant_engine.research_memory import CUTOFF
from quant_engine.wake import Release, Subscription, route


def events():
    for revision, age in [(1, 45), (1, 45), (1, 7200), (2, 15)]:
        stamp = CUTOFF-timedelta(seconds=age)
        yield Release(source="fixture", topic="validation", observed_at=CUTOFF-timedelta(days=2 if age > 120 else 1),
                      revision=revision, published_at=stamp-timedelta(seconds=10), available_at=stamp,
                      received_at=CUTOFF, content_sha256=digest(["release", revision]))


def replay(root):
    def create(topic):
        sub = Subscription(source="fixture", topic=topic, steps_per_wake=4, max_age_seconds=120, max_wakes=2)
        return create_mission(root, Scripted(), subscription=sub)

    target, other = create("validation"), create("filings")
    rows = []
    for i, event in enumerate(events()):
        start = perf_counter()
        result = route(root, [target, other], event, as_of=CUTOFF+timedelta(seconds=i))
        elapsed = (perf_counter()-start)*1000
        if result[target] == "wake":
            resume_mission(root, target, Scripted())
        s = mission_status(root, target)
        rows.append(dict(revision=event.revision, target=result[target], other=result[other],
                         route_ms=elapsed, calls=s["calls"], steps=s["steps"], status=s["status"]))
    idle = mission_status(root, other)
    if ([r["target"] for r in rows] != ["wake", "duplicate", "stale", "wake"]
            or any(r["other"] != "unrelated" for r in rows) or idle["steps"] or idle["wakes"]
            or (s["status"], s["wakes"], s["calls"], s["attempts"]) != ("completed", 2, 6, 12)
            or not s["replay_matched"]):
        raise ValueError("Wrong dispatch or replay")
    return dict(task="scripted synthetic notifications", outcomes=rows, target=target, other=other,
                **{k: s[k] for k in ("wakes", "calls", "attempts", "tokens", "model_cost_usd", "elapsed_seconds")})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/event-missions"))
    root = parser.parse_args().output_dir / uuid4().hex
    summary = replay(root)
    path = root / "summary.json"
    path.write_text(json.dumps(summary, indent=2, allow_nan=False))
    print(path.resolve())


if __name__ == "__main__":
    main()
