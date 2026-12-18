"""Check the release verifier's triggers, permissions and runner configuration."""
from pathlib import Path
import re
import subprocess

import yaml


WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/verify.yml"


def test_verification_is_read_only_and_uses_pinned_actions():
    workflow = yaml.safe_load(WORKFLOW.read_bytes())
    assert workflow["on"] == {
        "pull_request": None, "push": {"branches": ["main"]}, "workflow_dispatch": None,
    }
    assert workflow["permissions"] == {"contents": "read"}
    assert set(workflow["jobs"]) == {"release", "dco"}
    assert "secrets" not in str(workflow).lower()
    for job in workflow["jobs"].values():
        assert job["runs-on"] == "ubuntu-latest"
        assert "permissions" not in job and "environment" not in job
        for step in job["steps"]:
            if "uses" in step:
                assert re.fullmatch(r"actions/(checkout|setup-python)@[0-9a-f]{40}", step["uses"])
            else:
                # Keep event values out of shell source and catch invalid Bash without running it.
                assert "${{" not in step["run"]
                subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)


def action_inputs(job, name):
    step, = [step for step in job["steps"] if step.get("uses", "").startswith(name + "@")]
    return step["with"]


def test_release_matrix_and_pr_only_dco():
    jobs = yaml.safe_load(WORKFLOW.read_bytes())["jobs"]
    release = jobs["release"]
    assert set(release["strategy"]["matrix"]["python"]) >= {"3.11", "3.12", "3.13"}
    assert action_inputs(release, "actions/setup-python")["python-version"] == "${{ matrix.python }}"
    for job in jobs.values():
        assert action_inputs(job, "actions/checkout")["persist-credentials"] is False

    dco = jobs["dco"]
    assert dco["if"] == "github.event_name == 'pull_request'"
    assert action_inputs(dco, "actions/checkout")["fetch-depth"] == 0
    check, = [step for step in dco["steps"] if "run" in step]
    assert check["env"] == {
        "BASE_SHA": "${{ github.event.pull_request.base.sha }}",
        "HEAD_SHA": "${{ github.event.pull_request.head.sha }}",
    }
