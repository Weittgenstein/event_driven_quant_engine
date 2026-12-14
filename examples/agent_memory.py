"""Controlled evidence-recall comparison. No model calls or external data."""
from datetime import timedelta
import json
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from quant_engine.qah import Observation
from quant_engine.research_memory import CUTOFF, Evidence, ResearchMemory


def fixture():
    for i in range(24):
        yield Evidence(mission_id="study", source_id=f"s{i:02}", revision=1, observed_at=CUTOFF,
                       published_at=CUTOFF, available_at=CUTOFF, received_at=CUTOFF+timedelta(seconds=i),
                       topic="MOM_252_21" if i < 8 else "REV_5", horizon=5,
                       finding="contradiction" if i == 0 else "computed")


def compare(path, byte_limit=520):
    store = ResearchMemory(path)
    records = list(fixture())
    store.record(records)
    goal = {r.ref for r in records if r.topic == "MOM_252_21"}
    state = Observation(actions=("show",), pending=4, succeeded=2, failed=0, calls_left=5,
                        attempts_left=10, tokens_left=2500, steps_left=5, seconds_left=60.,
                        permissions=("show",))
    runs = {}
    for mode in ("fixed", "retrieve", "compact", "combined"):
        start = perf_counter()
        view = store.assemble("study", cutoff=CUTOFF, as_of=CUTOFF+timedelta(minutes=1),
                              topic="MOM_252_21", mode=mode, byte_limit=byte_limit, base=state)
        elapsed = perf_counter()-start
        refs = {ref for line in view.evidence for ref in line.split()[1:]}
        if "s00@1" not in refs or not refs <= {r.ref for r in records}:
            raise ArithmeticError("Invalid evidence selection")
        runs[mode] = dict(bytes=len(view.model_dump_json().encode()), references=len(refs),
                          recall=len(refs & goal)/len(goal), seconds=elapsed, view=view.model_dump())
    return runs


if __name__ == "__main__":
    path = Path("outputs/qah-memory") / uuid4().hex
    path.mkdir(parents=True)
    (path / "summary.json").write_text(json.dumps(compare(path / "memory.sqlite3"), indent=2))
    print(path)
