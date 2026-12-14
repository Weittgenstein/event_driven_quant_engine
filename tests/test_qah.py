import json

import pytest

from quant_engine.lab import service
from quant_engine.qah import Budget, Scripted, run_mission


def trace(root, report):
    return [json.loads(line) for line in (root / report["run_id"] / "trace.jsonl").read_text().splitlines()]


def test_mission_and_alternative_route(tmp_path):
    first = run_mission(tmp_path, Scripted())
    alternate = Scripted(("declare", "show", "batch", "show", "batch", "show", "remaining",
                          "show", "replay", "show", "finish"))
    second = run_mission(tmp_path, alternate)
    assert first["status"] == second["status"] == "completed"
    assert first["run_id"] != second["run_id"]
    assert first["experiment_id"] == second["experiment_id"]
    assert first["evidence"] == second["evidence"]
    assert (first["succeeded"], first["failed"], first["attempts"]) == (4, 2, 12)
    assert first["calls"] == 6 and second["calls"] == 10
    assert first["model_cost_usd"] == first["tokens"] == 0
    events = trace(tmp_path, first)
    actions = [e for e in events if e["kind"] in ("intent", "receipt")]
    assert [e["kind"] for e in actions] == ["intent", "receipt"] * 6
    for i, (request, receipt) in enumerate(zip(actions[::2], actions[1::2]), 1):
        assert request["request_id"] == receipt["request_id"] == f"call{i}"
        assert receipt["event_id"] == i


@pytest.mark.parametrize("action", ["finish", "replay", "open_holdout", "paper_order", "show", "secret"])
def test_bad_action_never_reaches_tools(tmp_path, action):
    report = run_mission(tmp_path, Scripted([action]))
    assert report["status"] == "invalid_action" and report["calls"] == 0
    assert "secret" not in json.dumps(trace(tmp_path, report))


@pytest.mark.parametrize("limits,calls,attempts", [
    (dict(steps=1), 1, 0), (dict(calls=0), 0, 0), (dict(attempts=1), 1, 0),
    (dict(attempts=11), 4, 6), (dict(seconds=1e-20), 0, 0),
])
def test_budget_stops_before_effect(tmp_path, limits, calls, attempts):
    report = run_mission(tmp_path, Scripted(), budget=Budget(**limits))
    assert report["status"] == "budget_exhausted"
    assert (report["calls"], report["attempts"]) == (calls, attempts)


def test_model_contract_and_tool_denial(tmp_path):
    class Adapter:
        def decide(self, state):
            return self.reply

    model = Adapter()
    for reply, status in [
        (dict(action="declare", tokens=5000), "budget_exhausted"),
        (dict(action="declare", tokens=1, dataset="private"), "invalid_action"),
        (dict(action="stop", tokens=1), "stopped"),
    ]:
        model.reply = reply
        report = run_mission(tmp_path, model)
        assert report["status"] == status and report["calls"] == 0
    denied = run_mission(tmp_path, Scripted(), read_only=True)
    assert denied["status"] == "denied" and denied["calls"] == 1


def test_retry_same_action_once(tmp_path, monkeypatch):
    dispatch = service.LabTools._dispatch
    keys = []

    def busy_once(self, db, event, request, deadline):
        if request.operation == "declare":
            keys.append(request.idempotency_key)
            if len(keys) == 1:
                raise service.ExperimentBusy()
        return dispatch(self, db, event, request, deadline)

    monkeypatch.setattr(service.LabTools, "_dispatch", busy_once)
    report = run_mission(tmp_path, Scripted())
    assert report["status"] == "completed" and report["calls"] == 7
    assert keys == ["step1", "step1"]


def test_no_success_with_corrupt_evidence(tmp_path, monkeypatch):
    call = service.LabTools.call

    def tamper(self, payload):
        receipt = call(self, payload)
        if receipt.operation == "replay":
            receipt.result.attempts.clear()
        return receipt

    monkeypatch.setattr(service.LabTools, "call", tamper)
    report = run_mission(tmp_path, Scripted())
    assert report["status"] == "evidence_mismatch"


@pytest.mark.parametrize("corruption", ["cost", "event", "digest"])
def test_check_final_receipt_against_lab_journal(tmp_path, monkeypatch, corruption):
    call = service.LabTools.call

    def tamper(self, payload):
        receipt = call(self, payload)
        if receipt.operation == "show" and receipt.attempts_used == 12:
            if corruption == "cost":
                return receipt.model_copy(update={"attempts_used": 0})
            if corruption == "event":
                return receipt.model_copy(update={"event_id": 1})
            result = receipt.result.model_copy(update={"embargo": 0})
            return receipt.model_copy(update={"result": result})
        return receipt

    monkeypatch.setattr(service.LabTools, "call", tamper)
    report = run_mission(tmp_path, Scripted())
    assert report["status"] == "evidence_mismatch"
    assert report["attempts"] == 12
