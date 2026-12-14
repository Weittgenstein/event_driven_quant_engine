"""Real worker process loss and reconnect with the same host permissions."""
from datetime import datetime, timedelta, timezone
import json
import sqlite3
import subprocess
import sys

import pytest

from quant_engine import qah
from quant_engine.experiments.registry import ExperimentBusy
from quant_engine.lab import service, synthetic_tools
from quant_engine.mission_store import MissionStore
from quant_engine.qah import Budget, Scripted, cancel_mission, create_mission, mission_status, resume_mission


KILL = """
import os, sys
from quant_engine.lab import LabTools
from quant_engine.experiments import Registry
from quant_engine.qah import resume_mission, Scripted
root, mid, point = sys.argv[1:]
call, dispatch = LabTools.call, LabTools._dispatch

def crash_call(self, payload):
    if payload["operation"] == "run" and point == "before":
        os._exit(23)
    receipt = call(self, payload)
    if payload["operation"] == "run" and point == "after":
        os._exit(23)
    return receipt

def crash_dispatch(self, db, event, request, deadline):
    result = dispatch(self, db, event, request, deadline)
    if request.operation == "run" and point == "committed":
        os._exit(23)
    return result

batch, attempt = Registry.run_batch, Registry._attempt

def crash_registry(self, *a, **kw):
    result = batch(self, *a, **kw)
    if point == "registry":
        os._exit(23)
    return result

def crash_partial(self, *a, **kw):
    result = attempt(self, *a, **kw)
    if point == "partial":
        os._exit(23)
    return result

Registry.run_batch, Registry._attempt = crash_registry, crash_partial
LabTools.call, LabTools._dispatch = crash_call, crash_dispatch
resume_mission(root, mid, Scripted())
"""


def interrupt(root, point):
    mid = create_mission(root, Scripted())
    child = subprocess.run([sys.executable, "-c", KILL, str(root), mid, point], timeout=30)
    assert child.returncode == 23
    status = mission_status(root, mid)
    assert status["phase"] == "intent" and status["steps"] == 2
    return mid


@pytest.mark.parametrize("point", ["before", "registry", "committed", "after"])
def test_process_death_and_exactly_one_effect(tmp_path, point):
    mid = interrupt(tmp_path, point)
    path = MissionStore(tmp_path, mid).path
    lab = synthetic_tools(path / "lab", caller_id="qah")
    assert len(lab.events()) == (1 if point == "before" else 2)
    report = resume_mission(tmp_path, mid, Scripted())
    assert report["status"] == "completed" and report["mission_id"] == mid
    assert report["attempts"] == 12 and report["calls"] == len(lab.events()) == 6
    assert [a["id"] for a in report["evidence"]] == list(range(1, 13))
    assert sum(a["attempts"] for a in lab.events()) == 12
    trace = [json.loads(line) for line in (path / "trace.jsonl").read_text().splitlines()]
    assert sum(e.get("recovered", False) for e in trace) == int(point != "before")
    with sqlite3.connect(next(path.rglob("registry.sqlite3"))) as db:
        assert db.execute("SELECT count(*) FROM runs").fetchone() == (12,)
    assert resume_mission(tmp_path, mid, Scripted()) == mission_status(tmp_path, mid) == report
    assert len(lab.events()) == 6


def test_cancellation_during_call_and_after_commit(tmp_path, monkeypatch):
    mid = create_mission(tmp_path, Scripted())
    call = service.LabTools.call

    def cancel(self, payload):
        result = call(self, payload)
        if payload["operation"] == "run":
            assert cancel_mission(tmp_path, mid)["cancel_requested"]
        return result

    monkeypatch.setattr(service.LabTools, "call", cancel)
    report = resume_mission(tmp_path, mid, Scripted())
    assert report["status"] == "cancelled" and report["attempts"] == report["calls"] == 2
    assert cancel_mission(tmp_path, mid) == report


@pytest.mark.parametrize("point", ["before", "after"])
def test_cancel_while_worker_absent(tmp_path, point):
    mid = interrupt(tmp_path, point)
    cancel_mission(tmp_path, mid)
    report = resume_mission(tmp_path, mid, Scripted())
    assert report["status"] == "cancelled"
    assert report["attempts"] == (0 if point == "before" else 2)
    assert report["calls"] == (1 if point == "before" else 2)


def test_expiry_or_budget_across_idle_time(tmp_path, monkeypatch):
    now = datetime.now(timezone.utc)
    expiring = create_mission(tmp_path, Scripted(), expires_at=now+timedelta(seconds=20))
    limited = create_mission(tmp_path, Scripted(), budget=Budget(seconds=25.))
    for mid in (expiring, limited):
        assert resume_mission(tmp_path, mid, Scripted(), max_steps=1)["calls"] == 1
    monkeypatch.setattr(qah, "time", lambda: now.timestamp()+30)
    assert resume_mission(tmp_path, expiring, Scripted())["status"] == "expired"
    assert resume_mission(tmp_path, limited, Scripted())["status"] == "budget_exhausted"


def test_reconnect_preserves_constraints_and_one_writer(tmp_path):
    mid = create_mission(tmp_path, Scripted(), budget=Budget(calls=2))
    with MissionStore(tmp_path, mid).writer(), pytest.raises(ExperimentBusy):
        resume_mission(tmp_path, mid, Scripted())
    with pytest.raises(ValueError, match="Adapter"):
        resume_mission(tmp_path, mid, Scripted(["stop"]))
    with pytest.raises(PermissionError):
        resume_mission(tmp_path, mid, Scripted(), read_only=True)
    for i in [1, 2]:
        step = resume_mission(tmp_path, mid, Scripted(), max_steps=1)
        assert step["steps"] == step["calls"] == i
    report = resume_mission(tmp_path, mid, Scripted())
    assert report["status"] == "budget_exhausted" and report["attempts"] == 2
    assert report["steps"] == 3 and report["calls"] == 2


@pytest.mark.parametrize("mid", ["../", "m_../../tmp", "", None, "m_"+"0"*32])
def test_invalid_reconnect(tmp_path, mid):
    with pytest.raises(ValueError):
        mission_status(tmp_path, mid)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("table", ["checkpoint", "log", "events"])
def test_tamper_rejected_before_new_effect(tmp_path, table):
    mid = create_mission(tmp_path, Scripted())
    resume_mission(tmp_path, mid, Scripted(), max_steps=1)
    store = MissionStore(tmp_path, mid)
    lab = next(store.path.rglob("lab.sqlite3"))
    if table == "events":
        with sqlite3.connect(lab) as db:
            db.execute("UPDATE events SET attempts=1")
        assert resume_mission(tmp_path, mid, Scripted())["status"] == "evidence_mismatch"
    else:
        with sqlite3.connect(store.database) as db:
            db.execute("UPDATE checkpoint SET state='{}'" if table == "checkpoint" else "DELETE FROM log WHERE seq=2")
        with pytest.raises(ValueError):
            resume_mission(tmp_path, mid, Scripted())
    with sqlite3.connect(lab) as db:
        assert db.execute("SELECT count(*) FROM events").fetchone() == (1,)


def test_recovery_lost_or_conflicting_receipt(tmp_path):
    mid = interrupt(tmp_path, "after")
    store = MissionStore(tmp_path, mid)
    payload = store.load()["request"]
    tools = synthetic_tools(store.path / "lab", caller_id="qah")
    with pytest.raises(ValueError):
        tools.recover(dict(payload, limit=4))
    with pytest.raises(ValueError):
        synthetic_tools(store.path / "lab", caller_id="qah", read_only=True).recover(payload)
    with sqlite3.connect(next(store.path.rglob("lab.sqlite3"))) as db:
        db.execute("UPDATE recovery SET checksum='bad' WHERE event_id=2")
    report = resume_mission(tmp_path, mid, Scripted())
    assert report["status"] == "unknown_effect" and report["attempts"] == 2
    assert len(tools.events()) == 2


def test_partial_registry_batch_never_redispatched(tmp_path):
    mid = interrupt(tmp_path, "partial")
    report = resume_mission(tmp_path, mid, Scripted())
    assert report["status"] == "unknown_effect" and report["attempts"] == 1
    assert resume_mission(tmp_path, mid, Scripted()) == report
    with sqlite3.connect(next(tmp_path.rglob("registry.sqlite3"))) as db:
        assert db.execute("SELECT count(*) FROM runs").fetchone() == (1,)


def test_missing_return_after_commit_recovers_without_retry(tmp_path, monkeypatch):
    call = service.LabTools.call

    def lost(self, request):
        receipt = call(self, request)
        if request["operation"] == "replay":
            raise ConnectionError("lost return")
        return receipt

    monkeypatch.setattr(service.LabTools, "call", lost)
    report = qah.run_mission(tmp_path, Scripted())
    assert report["status"] == "completed"
    assert report["attempts"] == 12 and report["calls"] == 6


def test_bad_cached_result_on_interrupted_event(tmp_path):
    mid = interrupt(tmp_path, "committed")
    with sqlite3.connect(next(tmp_path.rglob("lab.sqlite3"))) as db:
        db.execute("UPDATE actions SET result_hash='bad' WHERE operation='run'")
    report = resume_mission(tmp_path, mid, Scripted())
    assert report["status"] == "unknown_effect" and report["attempts"] == 2
