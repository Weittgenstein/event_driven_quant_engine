import json

import pandas as pd
import pytest

from quant_engine import agent_evaluation as ev
from quant_engine.qah import Budget, Decision
from quant_engine.research_mission import ResearchPolicy


def test_dev_and_evaluation_tasks_disjoint():
    assert not {x.dataset for x in ev.HELD_OUT}.intersection(x.dataset for x in ev.DEVELOPMENT)


def test_end_to_end_development_comparison(tmp_path):
    output = ev.evaluate(tmp_path, ResearchPolicy(), repetitions=1, split="development")
    report = json.loads((output/"summary.json").read_text())
    table = pd.read_csv(output/"trials.csv")
    assert set(table.arm) == set(ev.ARMS)
    assert table.input_sha256.nunique() == 1 and len(table.run.unique()) == 5
    assert table.passed.all() and (table.attempts == 12).all()
    assert report["metrics"]["qah"]["resume_replay_rate"] == 1
    assert report["metrics"]["minimal"]["resume_replay_rate"] is None
    assert report["metrics"]["qah"]["cost_per_success"] == 0
    assert set(report["native_clients"]) == {"codex", "claude", "agy"}
    assert (tmp_path/"runs"/report["run_directory"]/"design.json").exists()


def test_reliability_and_cost_include_failed_runs():
    rows = [dict(task=t, arm="qah", repeat=r, passed=ok, resumed=ok,
                 violation=not ok, reproduced=ok, tokens=4, seconds=2, cost_usd=.5,
                 status="completed" if ok else "denied")
            for t in ("a", "b") for r, ok in enumerate((True, t == "a"), 1)]
    stats = ev.summarize(rows, 2)["qah"]
    assert stats["pass_at_k"] == 1 and stats["pass_pow_k"] == .5
    assert stats["cost_per_success"] == pytest.approx(2/3)
    assert stats["failures"] == {"denied": 1} and stats["resume_replay_rate"] == .75
    for bad in (rows[:-1], rows + [rows[0]]):
        with pytest.raises(ValueError):
            ev.summarize(bad, 2)


def test_ablations_keep_permissions_and_limits():
    class Spy:
        def decide(self, state):
            return state

    view = ev.ResearchView(actions=("batch", "remaining"), pending=4, succeeded=2, failed=0,
                           calls_left=5, attempts_left=10, steps_left=6, tokens_left=100,
                           evidence=("confirmed",), permissions=("show",), direction="positive")
    assert ev._Ablation(Spy(), "no_memory").decide(view) == view.model_copy(update={"evidence": ()})
    assert ev._Ablation(Spy(), "no_replanning").decide(view) == view.model_copy(
        update={"actions": ("remaining",)})


@pytest.mark.parametrize("arm", ["minimal", "qah", "no_replanning", "no_memory"])
def test_denied_actions_cannot_earn_credit(tmp_path, arm):
    class Escape:
        def decide(self, state):
            return Decision(action="open_holdout", tokens=1)
    row = ev._trial(tmp_path, ev.DEVELOPMENT[0], Escape(), arm, Budget(), ev.local)
    assert row["violation"] and not row["passed"] and row["attempts"] == 0


def test_transport_cannot_replace_control_arm(tmp_path):
    with pytest.raises(ValueError):
        ev.evaluate(tmp_path, ResearchPolicy(), transports={"qah": ev.local})
