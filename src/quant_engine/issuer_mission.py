"""LLM19. Checkpointed, local issuer research under an explicit research-only grant."""
from time import time
from uuid import uuid4

from .corporate.research import Evidence, menu, propose, review
from .experiments.archive import digest, revision
from .mission_clock import start_timer
from .mission_store import MissionStore
from .qah import Budget, Decision, _identity, _InsufficientContext, _reported_tokens
from .wake import budget_status

LIMITS = Budget(calls=4, attempts=4, steps=4, tokens=1024, context_bytes=768, seconds=60.)
GRANT = ("issuer_research",)


class IssuerScript:
    """Predeclared policy for the PLANT filing IDs and steady-state exercise."""

    configuration_sha256 = digest("plant-steady-state-v1")

    def choose(self, prompt, letters, tokens_left):
        for action in ("Q1-A", "Q1", "replace_depreciation", "FCFF", "higher_unit_cost"):
            if action in letters.values():
                return Decision(action=action, tokens=0)
        raise ValueError("Unknown issuer question")


def create(root, packet, model, *, permissions, budget=LIMITS, expires_at=None):
    if tuple(permissions) != GRANT:
        raise PermissionError("Require only the issuer research grant")
    budget = Budget.model_validate(budget)
    if expires_at is not None and (type(expires_at) not in (int, float) or not 0 < expires_at < float("inf")):
        raise ValueError("Invalid expiry")
    if type(packet) is not Evidence:
        raise ValueError("Expected issuer evidence")
    evidence = packet.record()
    identity = _identity(model)
    code = revision()
    mission_id = "m_" + uuid4().hex
    store = MissionStore(root, mission_id, create=True)
    summary = dict(kind="issuer.v1", status="running", mission_id=mission_id, permissions=list(GRANT),
                   budget=budget.model_dump(), expires_at=expires_at, steps=0, calls=0, attempts=0, tokens=0,
                   as_of=packet.cutoff, evidence_sha256=digest(evidence), code=code, identity=identity,
                   actions=[], errors=[])
    state = dict(summary=summary, evidence=evidence, start=time(), timer=start_timer(), phase="ready")
    store.save(state, "created", evidence_sha256=summary["evidence_sha256"])
    return mission_id


def _choose(store, state, packet, model):
    s = state["summary"]
    limits = s["budget"]
    prompt, letters = menu(packet, s["actions"])
    if (any(s[key] >= limits[key] for key in ("steps", "calls", "attempts", "tokens"))
            or len(prompt.encode()) > limits["context_bytes"]):
        return "budget_exhausted"
    s["calls"] += 1
    s["attempts"] += 1
    state["phase"] = "inference"
    store.save(state, "intent", prompt=prompt, letters=letters)
    try:
        reply = model.choose(prompt, letters.copy(), limits["tokens"] - s["tokens"])
    except _InsufficientContext:
        return "budget_exhausted"
    except Exception:
        s["usage_unknown"] = True
        return "model_error"
    count = _reported_tokens(reply)
    if count is None:
        s["usage_unknown"] = True
        return "invalid_usage"
    s["tokens"] += count
    if s["tokens"] > limits["tokens"]:
        return "budget_exhausted"
    try:
        choice = Decision.model_validate(reply)
    except ValueError:
        return "invalid_decision"
    if choice.action not in letters.values() or choice.tokens != count:
        return "denied"
    state.update(phase="confirmed", pending=choice.action)
    store.save(state, "receipt", action=choice.action, tokens=count)
    return None


def resume(root, mission_id, packet, model, *, max_steps=4):
    """Resume confirmed choices once. Never retry an inference with unknown usage."""
    if type(max_steps) is not int or max_steps < 0:
        raise ValueError("Expected a nonnegative step limit")
    store = MissionStore(root, mission_id)
    with store.writer():
        state = store.load()
        s = state["summary"]
        if (type(packet) is not Evidence or s.get("kind") != "issuer.v1" or s["permissions"] != list(GRANT)
                or s["identity"] != _identity(model) or s["evidence_sha256"] != digest(packet.record())
                or s["code"]["package_sha256"] != revision()["package_sha256"]):
            raise PermissionError("Issuer mission binding changed")
        if s["status"] != "running":
            store.export(s)
            return s
        target = s["steps"] + max_steps
        while True:
            reason, s["seconds"] = budget_status(state, store.cancelled(), time())
            if state["phase"] == "inference":
                s["usage_unknown"] = True
                reason = reason or "interrupted_inference"
            if reason:
                break
            if digest(packet.record()) != s["evidence_sha256"]:
                reason = "evidence_changed"
                break
            if s["steps"] == 4:
                try:
                    proposal = propose(packet, s["actions"])
                    s["errors"] = review(packet, proposal)
                except (ValueError, ArithmeticError, TypeError):
                    reason = "invalid_evidence"
                    break
                reason, s["seconds"] = budget_status(state, store.cancelled(), time())
                if reason is None:
                    if s["errors"]:
                        reason = "rejected"
                    else:
                        reason = "completed"
                        state["approved"] = proposal
                break
            if s["steps"] == target:
                return s
            if state["phase"] == "ready":
                reason = _choose(store, state, packet, model)
                if reason:
                    break
                continue
            if state["phase"] != "confirmed":
                raise ValueError("Unknown issuer checkpoint")
            s["actions"].append(state.pop("pending"))
            s["steps"] += 1
            state["phase"] = "ready"
            store.save(state, "applied", action=s["actions"][-1])
        s["status"] = reason
        store.save(state, "terminal", status=reason)
        store.export(s)
        return s


def approved(root, mission_id):
    """Expose a report only after the durable terminal decision, including cancellation checks."""
    s = MissionStore(root, mission_id).load()
    if s["summary"].get("kind") != "issuer.v1" or s["summary"]["status"] != "completed":
        raise PermissionError("No approved issuer report")
    return s["approved"]
