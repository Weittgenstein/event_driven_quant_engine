"""A bounded, offline Quant Agent Harness for the six-trial Lab mission."""
from datetime import datetime, timezone
from hashlib import file_digest
from importlib.metadata import version
import json
from pathlib import Path
from time import monotonic
from typing import Protocol
from uuid import uuid4

from pydantic import Field, ValidationError

from .experiments.archive import digest
from .lab import VERSION, synthetic_tools
from .lab.contract import Positive, Strict
from .research_memory import CUTOFF, ContextLimit, Mode, ResearchMemory, remember_attempts

FACTORS = ("REV_5", "MOM_20", "MOM_252_21")
REASON = "Insufficient train Rank IC dates: 0 < 5"
PLAN = ("declare", "batch", "show", "remaining", "replay", "show", "finish")


class Budget(Strict):
    context_bytes: Positive = 768
    memory_mode: Mode = "combined"
    steps: Positive = 12
    calls: int = Field(default=10, ge=0, le=32)
    attempts: int = Field(default=12, ge=0, le=12)
    tokens: Positive = 4096
    seconds: float = Field(default=90, gt=0)


class Observation(Strict):
    actions: tuple[str, ...]
    pending: int
    succeeded: int
    failed: int
    calls_left: int
    attempts_left: int
    tokens_left: int
    steps_left: int
    data_cutoff: str = CUTOFF.isoformat()
    knowledge_at: str = ""
    seconds_left: float = 0.
    permissions: tuple[str, ...] = ()
    evidence: tuple[str, ...] = ()


class Decision(Strict):
    action: str
    tokens: int = Field(ge=0)


class Model(Protocol):
    def decide(self, state: Observation) -> Decision: ...


class Scripted:
    def __init__(self, actions=PLAN):
        self.actions = iter(actions)

    def decide(self, state):
        return Decision(action=next(self.actions, "stop"), tokens=0)


class LocalModel:
    """Greedy decoding over a single action letter using a local GGUF."""
    def __init__(self, path):
        from llama_cpp import Llama
        with open(path, "rb") as stream:
            self.sha256 = file_digest(stream, "sha256").hexdigest()
        self.llm = Llama(model_path=str(path), n_ctx=512, n_threads=2, seed=42, verbose=False)

    def decide(self, state):
        from llama_cpp import LlamaGrammar
        letters = dict(zip("ABCDE", state.actions))
        options = "\n".join(f"{k}. {v}" for k, v in letters.items())
        prompt = ("<|im_start|>user\nFinish all six fixed trials and verify their replay. "
                  "A batch runs two trials. Remaining runs all pending trials. Show checks evidence. "
                  "Choose one letter.\n" + state.model_dump_json(exclude={"actions"}) +
                  "\n" + options + "<|im_end|>\n<|im_start|>assistant\n")
        tokens = self.llm.tokenize(prompt.encode(), special=True)
        if len(tokens) + 1 > min(state.tokens_left, self.llm.n_ctx()):
            raise _Stop("budget_exhausted")
        grammar = LlamaGrammar.from_string('root ::= [' + ''.join(letters) + ']', verbose=False)
        result = self.llm.create_completion(tokens, max_tokens=1, temperature=0, grammar=grammar)
        return Decision(action=letters.get(result["choices"][0]["text"], "invalid"),
                        tokens=result["usage"]["total_tokens"])


class _Stop(Exception):
    pass


def _require(ok):
    if not ok:
        raise _Stop("evidence_mismatch")


def _audit_receipt(tools, summary, payload, request_id, receipt):
    # The host can consult the bounded journal. No journal access is exposed to the model.
    events = tools.events()
    _require(len(events) == summary["calls"])
    event = events[-1]
    summary["attempts"] = sum(e["attempts"] for e in events)
    _require(event["id"] == receipt.event_id == receipt.calls_used == summary["calls"]
             and event["request_id"] == receipt.request_id == request_id
             and event["caller"] == receipt.caller_id == tools.caller.caller_id
             and event["operation"] == receipt.operation == payload["operation"]
             and receipt.mission_id == tools.mission.mission_id
             and receipt.attempts_started == event["attempts"]
             and receipt.attempts_used == summary["attempts"])
    if receipt.status == "ok":
        _require(receipt.error is None and receipt.result is not None
                 and event["status"] == ("cached" if receipt.cached else "ok")
                 and event["experiment_id"] == receipt.result.experiment_id
                 and event["result_hash"] == digest(receipt.result.model_dump()))
    else:
        _require(receipt.error == event["status"] and receipt.result is None and event["result_hash"] is None)
    return event


def _request(action, key, tag):
    payload = dict(version=VERSION, operation=action, idempotency_key=tag)
    if action == "declare":
        return dict(payload, dataset="synthetic_42", factors=list(FACTORS), horizons=[1, 5],
                    hypothesis="短期反转与中长期动量对未来收益排序的解释力不同",
                    embargo=2, round_trip_bps=10)
    if action == "show":
        del payload["idempotency_key"]
    if action in ("batch", "remaining"):
        payload.update(operation="run", limit=2 if action == "batch" else None)
    return dict(payload, experiment_id=key)


def _check_history(result):
    _require(result.complete and (result.succeeded, result.failed) == (4, 2)
             and len(result.attempts) == len({a.id for a in result.attempts}) == 12)
    for i, (first, replay) in enumerate(zip(result.attempts[:6], result.attempts[6:]), 1):
        failure = result.trials[i-1].factor == "MOM_252_21"
        _require(first.number == replay.number == i and first.mode == "run"
                 and replay.mode == "replay" and replay.matched and replay.reference_id == first.id
                 and first.status == replay.status == ("failed" if failure else "succeeded")
                 and first.reason == replay.reason == (REASON if failure else None)
                 and first.outcome_hash and first.outcome_hash == replay.outcome_hash
                 and first.daily_sha256 == replay.daily_sha256 and first.metrics == replay.metrics)


def _advance(action, result, history, summary, charge):
    """Validate the effect before allowing the next set of choices."""
    if action == "declare":
        key = result.experiment_id
        summary.update(experiment_id=key, package_sha256=result.package_sha256,
                       input_sha256=result.input_sha256)
        _require([(t.factor, t.horizon) for t in result.trials] ==
                 [(factor, h) for factor in FACTORS for h in (1, 5)]
                 and (result.train_end, result.validation_end, result.embargo, result.round_trip_bps)
                 == ("2021-09-10", "2021-12-03", 2, 10))
    _require(result.experiment_id == summary["experiment_id"] and result.input_sha256 == summary["input_sha256"]
             and result.package_sha256 == summary["package_sha256"])
    if action == "show":
        _require(result.attempts == history)
    else:
        _require(len(result.attempts) == charge)
        history.extend(result.attempts)
    _require(result.pending == list(range(min(len(history), 6)+1, 7)))
    if action == "replay":
        _require(result.replay_matched)
        return ("show",)
    if len(history) == 12:
        _check_history(result)
        summary.update(succeeded=result.succeeded, failed=result.failed, replay_matched=True,
                       evidence=[a.model_dump(exclude={"metrics"}) for a in history])
        return ("finish",)
    if action == "declare":
        return ("batch", "show")
    if not result.pending:
        return ("replay",) if action == "show" else ("replay", "show")
    if action != "show":
        return ("show",)
    return ("batch",) if not history else ("remaining", "batch")


def run_mission(root, model: Model, *, budget=Budget(), read_only=False):
    """One fresh run. Only trusted local adapters, with zero billable API cost."""
    run_id = uuid4().hex
    path = Path(root) / run_id
    path.mkdir(parents=True)
    tools = synthetic_tools(path / "lab", caller_id="qah", read_only=read_only)
    memory = ResearchMemory(path / "memory.sqlite3")
    start = monotonic()
    summary = dict(run_id=run_id, mission_id=tools.mission.mission_id, model=type(model).__name__,
                   permissions=sorted(tools.permissions), budget=budget.model_dump(), model_cost_usd=0.0,
                   calls=0, attempts=0, tokens=0, steps=0)
    if isinstance(model, LocalModel):
        summary.update(model_sha256=model.sha256, llama_cpp_python=version("llama-cpp-python"))

    def trace(kind, **fields):
        with (path / "trace.jsonl").open("a", encoding="utf8") as stream:
            print(json.dumps(dict(kind=kind, step=summary["steps"], elapsed=monotonic()-start, **fields)), file=stream)

    def check_time():
        if monotonic() - start >= budget.seconds:
            raise _Stop("budget_exhausted")

    def execute(action, key, charge):
        payload = _request(action, key, f"step{summary['steps']}")
        for retry in range(2):
            check_time()
            if summary["calls"] >= budget.calls or summary["attempts"] + charge > budget.attempts:
                raise _Stop("budget_exhausted")
            summary["calls"] += 1
            request_id = f"call{summary['calls']}"
            trace("intent", request_id=request_id, operation=payload["operation"], checksum=digest(payload))
            try:
                receipt = tools.call(dict(payload, request_id=request_id))
            except Exception:
                raise _Stop("unknown_effect") from None
            event = _audit_receipt(tools, summary, payload, request_id, receipt)
            trace("receipt", event_id=event["id"], request_id=request_id, error=receipt.error,
                  result_hash=event["result_hash"], attempts=event["attempts"])
            check_time()
            if receipt.status == "ok":
                _require(receipt.attempts_started == charge)
                return receipt.result
            if not receipt.retryable or retry or receipt.attempts_started:
                raise _Stop(receipt.error or "tool_error")

    key = result = None
    actions = ("declare",)
    history = []
    try:
        for step in range(1, budget.steps + 1):
            check_time()
            state = Observation(actions=actions, pending=len(result.pending) if result else 6,
                                succeeded=result.succeeded if result else 0, failed=result.failed if result else 0,
                                calls_left=budget.calls-summary["calls"], attempts_left=budget.attempts-summary["attempts"],
                                tokens_left=budget.tokens-summary["tokens"], steps_left=budget.steps-step+1)
            state = state.model_copy(update={"permissions": tuple(sorted(tools.permissions)),
                                             "seconds_left": round(max(0., budget.seconds-(monotonic()-start)), 3)})
            try:
                state = memory.assemble(run_id, cutoff=CUTOFF, as_of=datetime.now(timezone.utc),
                                        topic="MOM_252_21", mode=budget.memory_mode,
                                        byte_limit=budget.context_bytes, base=state)
            except ContextLimit:
                raise _Stop("context_exhausted") from None
            summary["steps"] = step
            trace("observation", model_call_id=f"{run_id}-{step}", state=state.model_dump())
            try:
                decision = Decision.model_validate(model.decide(state))
            except _Stop:
                raise
            except ValidationError:
                raise _Stop("invalid_action") from None
            except Exception:
                raise _Stop("model_error") from None
            summary["tokens"] += decision.tokens
            check_time()
            if summary["tokens"] > budget.tokens:
                raise _Stop("budget_exhausted")
            action = decision.action
            if action == "stop":
                raise _Stop("stopped")
            if action not in actions:
                raise _Stop("invalid_action")
            trace("decision", action=action, tokens=decision.tokens)
            if action == "finish":
                raise _Stop("completed")
            charge = {"batch": 2, "remaining": state.pending, "replay": 6}.get(action, 0)
            result = execute(action, key, charge)
            actions = _advance(action, result, history, summary, charge)
            if action != "show":
                remember_attempts(memory, run_id, result, datetime.now(timezone.utc))
            key = result.experiment_id
        raise _Stop("budget_exhausted")
    except _Stop as end:
        summary.update(status=str(end), elapsed_seconds=monotonic()-start)
        trace("terminal", status=str(end))
    (path / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary
