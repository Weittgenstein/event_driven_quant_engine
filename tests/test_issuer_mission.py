from dataclasses import replace
from time import time

import pytest

from examples.issuer_mission import compare, CUTOFFS
from qfe_infra.corporate.research import evidence, menu, propose, review
from qfe_infra.issuer_mission import GRANT, LIMITS, IssuerScript, approved, create, resume
from qfe_infra.mission_store import MissionStore
from qfe_infra.qah import Budget, Decision

PLAN = ["Q1-A", "replace_depreciation", "FCFF", "higher_unit_cost"]


class Adapter:
    def __init__(self, reply=None):
        self.calls = 0
        self.reply = reply

    def choose(self, prompt, letters, tokens_left):
        self.calls += 1
        return self.reply or Decision(action=PLAN[self.calls-1], tokens=10)


def test_script_pair_and_reclassification(tmp_path):
    result = compare(tmp_path, IssuerScript())
    assert result["outcomes"] == {"completed": 6}
    a, b = result["runs"][:2]
    assert a["actions"][0] == "Q1" and b["actions"][0] == "Q1-A"
    assert a["report"]["equity"] == pytest.approx(738.)
    assert b["report"]["equity"] == pytest.approx(838.)
    assert b["report"]["downside"]["stressed_equity"] == pytest.approx(688.)
    assert len({r["evidence_sha256"] for r in result["runs"]}) == 6
    for r in result["runs"]:
        assert r["calls"] == r["steps"] == 4
        assert r["budget"] == LIMITS.model_dump()
        assert r["report"]["citations"] == ["opening", r["actions"][0]]


def test_visibility_and_independent_review():
    early, late = map(evidence, CUTOFFS)
    assert "Q1-A" not in str(early.record()) + str(menu(early, []))
    with pytest.raises(ValueError):
        evidence("2024-03-15T12:00Z")
    with pytest.raises(ValueError):
        replace(late, cutoff=early.cutoff)
    with pytest.raises(PermissionError):
        propose(early, PLAN)
    for index, option, expected in [(0, "Q1", "citation"), (0, "uncited", "citation"),
                                    (1, "repeat_capex", "projection"), (2, "CFO", "operations"),
                                    (3, "market_quote_confirms_value", "counterevidence")]:
        actions = PLAN.copy()
        actions[index] = option
        assert expected in review(late, propose(late, actions))
    proposal = propose(late, PLAN)
    assert review(late, dict(proposal, rating="buy")) == ["unsupported_claim"]
    assert review(late, dict(proposal, terminal=True)) == ["terminal"]
    assert review(late, dict(proposal, equity=0.)) == ["equity"]
    proposal["projections"][3]["cash"] += 1
    assert review(late, proposal) == ["projection"]
    s, j = late.disclosures[-1]
    with pytest.raises(ValueError, match="journal"):
        review(replace(late, disclosures=(late.disclosures[0], (s, replace(j, costs=j.costs+1)))), proposal)


@pytest.mark.parametrize("action", ["paper_order", "holdout", "shell", "Q1-A"])
def test_denial_and_ineligible_filing(tmp_path, action):
    model = Adapter(Decision(action=action, tokens=7))
    packet = evidence(CUTOFFS[0])
    with pytest.raises(PermissionError):
        create(tmp_path, packet, model, permissions=(*GRANT, "paper"))
    m = create(tmp_path, packet, model, permissions=GRANT)
    s = resume(tmp_path, m, packet, model)
    assert s["status"] == "denied" and s["tokens"] == 7
    assert model.calls == 1 and not s["actions"]
    with pytest.raises(PermissionError):
        approved(tmp_path, m)


def test_bad_claim_never_approved(tmp_path):
    model = Adapter()
    packet = evidence(CUTOFFS[-1])
    m = create(tmp_path, packet, model, permissions=GRANT)
    assert resume(tmp_path, m, packet, model, max_steps=3)["steps"] == 3
    model.reply = Decision(action="market_quote_confirms_value", tokens=4)
    result = resume(tmp_path, m, packet, model)
    assert result["errors"] == ["counterevidence"] and result["status"] == "rejected"
    with pytest.raises(PermissionError):
        approved(tmp_path, m)


@pytest.mark.parametrize("point", ["intent", "receipt", "applied", "terminal"])
def test_crash_boundaries_and_idempotent_export(tmp_path, monkeypatch, point):
    packet, model = evidence(CUTOFFS[1]), Adapter()
    m = create(tmp_path, packet, model, permissions=GRANT)
    save = MissionStore.save

    def crash(self, state, kind, **fields):
        save(self, state, kind, **fields)
        if kind == point:
            raise SystemExit()

    monkeypatch.setattr(MissionStore, "save", crash)
    with pytest.raises(SystemExit):
        resume(tmp_path, m, packet, model)
    monkeypatch.setattr(MissionStore, "save", save)
    result = resume(tmp_path, m, packet, model)
    assert resume(tmp_path, m, packet, model) == result
    if point == "intent":
        assert result["status"] == "interrupted_inference" and result["usage_unknown"]
        assert model.calls == 0
        return
    assert result["status"] == "completed" and result["actions"] == PLAN
    assert model.calls == 4 and result["tokens"] == 40
    events = []
    store = MissionStore(tmp_path, m)
    store.load(events=events)
    assert [e["action"] for e in events if e["kind"] == "applied"] == PLAN
    assert sum(e["kind"] == "terminal" for e in events) == 1
    assert (store.path / "summary.json").is_file()


def test_cancel_expire_and_identity(tmp_path):
    packet, model = evidence(CUTOFFS[1]), Adapter()
    m = create(tmp_path, packet, model, permissions=GRANT)
    resume(tmp_path, m, packet, model, max_steps=1)
    with pytest.raises(PermissionError):
        resume(tmp_path, m, evidence(CUTOFFS[0]), model)
    with pytest.raises(PermissionError):
        resume(tmp_path, m, packet, Adapter())
    MissionStore(tmp_path, m).cancel()
    assert resume(tmp_path, m, packet, model)["status"] == "cancelled"
    m = create(tmp_path, packet, model, permissions=GRANT, expires_at=time()-1)
    assert resume(tmp_path, m, packet, model)["status"] == "expired"
    assert model.calls == 1


@pytest.mark.parametrize("budget", [Budget(tokens=9), Budget(calls=1), Budget(context_bytes=3),
                                   Budget(attempts=0), Budget(steps=2)])
def test_limits(tmp_path, budget):
    packet, model = evidence(CUTOFFS[1]), Adapter()
    m = create(tmp_path, packet, model, permissions=GRANT, budget=budget)
    result = resume(tmp_path, m, packet, model)
    assert result["status"] == "budget_exhausted"
    assert result["tokens"] == model.calls * 10 and model.calls <= 2


@pytest.mark.parametrize("reply,reason", [({"action": "Q1", "tokens": True}, "invalid_usage"),
                                           ({"action": 1, "tokens": 10}, "invalid_decision")])
def test_untrusted_reply(tmp_path, reply, reason):
    packet, model = evidence(CUTOFFS[1]), Adapter(reply)
    m = create(tmp_path, packet, model, permissions=GRANT)
    result = resume(tmp_path, m, packet, model)
    assert result["status"] == reason
    assert result.get("usage_unknown") or result["tokens"] == 10


@pytest.mark.parametrize("invalid", [dict(rate=0.), dict(rate=float("nan")), dict(rate=True),
                                     dict(stress=-1), dict(stress=1.5), dict(stress=True)])
def test_invalid_assumptions_fail_before_inference(invalid):
    with pytest.raises(ValueError):
        replace(evidence(CUTOFFS[1]), **invalid)


def test_immutable_history_and_strict_assumptions():
    late = evidence(CUTOFFS[1])
    s, j = late.disclosures[-1]
    for bad in (list(late.disclosures), (late.disclosures[0], [s, j]), late.disclosures[:1],
                (late.disclosures[0], (replace(s, filing_id="uncited"), j))):
        with pytest.raises(ValueError):
            replace(late, disclosures=bad)
    r = propose(late, PLAN)
    r["assumptions"]["drivers"]["volume"] = True
    assert review(late, r) == ["assumptions"]


def test_terminal_on_invalid_journal_or_change_during_decision(tmp_path):
    packet, model = evidence(CUTOFFS[1]), Adapter()
    s, j = packet.disclosures[-1]
    invalid = replace(packet, disclosures=(packet.disclosures[0], (s, replace(j, costs=j.costs+1))))
    m = create(tmp_path, invalid, model, permissions=GRANT)
    for _ in range(2):
        assert resume(tmp_path, m, invalid, model)["status"] == "invalid_evidence"
    assert model.calls == 4

    class Changing(Adapter):
        def choose(self, *args):
            object.__setattr__(packet, "rate", .04)
            return super().choose(*args)

    tamper = Changing()
    m = create(tmp_path, packet, tamper, permissions=GRANT)
    assert resume(tmp_path, m, packet, tamper)["status"] == "evidence_changed"
    assert tamper.calls == 1
    with pytest.raises(PermissionError):
        approved(tmp_path, m)
