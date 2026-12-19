"""Check the release verifier's triggers, permissions and runner configuration."""
import json
from pathlib import Path
import re
import subprocess

import yaml


WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/verify.yml"


def test_main_rules_match_checks_emitted_on_pull_requests():
    config = json.loads((WORKFLOW.parents[1] / "main-rules.json").read_bytes())
    assert config["target"] == "branch" and config["enforcement"] == "active"
    assert config["conditions"] == {"ref_name": {"include": ["refs/heads/main"], "exclude": []}}
    assert config["bypass_actors"] == []
    rules = {r["type"]: r.get("parameters", {}) for r in config["rules"]}
    assert {"deletion", "non_fast_forward"} <= rules.keys()
    assert rules["pull_request"]["required_review_thread_resolution"]
    assert rules["pull_request"]["required_approving_review_count"] == 0
    required = rules["required_status_checks"]
    assert required["strict_required_status_checks_policy"]
    jobs = yaml.safe_load(WORKFLOW.read_bytes())["jobs"]
    core = yaml.safe_load(WORKFLOW.with_name("core.yml").read_bytes())["jobs"]["core"]
    matrix = jobs["release"]["strategy"]["matrix"]["python"]
    expected = {core.get("name", "core"), jobs["dco"].get("name", "dco")}
    expected.update(f"release ({v})" for v in matrix)
    assert "name" not in jobs["release"]
    assert {(check["context"], check["integration_id"]) for check in required["required_status_checks"]} == {
        (name, 15368) for name in expected
    }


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


def test_testpypi_requires_manual_dispatch_and_isolates_oidc():
    workflow = yaml.safe_load(WORKFLOW.with_name("testpypi.yml").read_bytes())
    assert set(workflow["on"]) == {"workflow_dispatch"}
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"commit", "version"} and all(v["required"] for v in inputs.values())
    assert workflow["permissions"] == {} and "secrets" not in str(workflow).lower()
    jobs = workflow["jobs"]
    assert set(jobs) == {"build", "publish", "verify"}
    for name, job in jobs.items():
        permissions = {"id-token": "write"} if name == "publish" else {"contents": "read"}
        assert job["permissions"] == permissions
        for step in job["steps"]:
            if "uses" in step:
                assert re.fullmatch(r"(?:actions/(?:checkout|setup-python|upload-artifact|download-artifact)"
                                    r"|pypa/gh-action-pypi-publish)@[0-9a-f]{40}", step["uses"])
            else:
                assert "${{" not in step["run"]
                subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)
    publish = jobs["publish"]
    assert publish["needs"] == "build" and publish["environment"] == "testpypi"
    assert [s["uses"].split("@")[0] for s in publish["steps"] if "uses" in s] == [
        "actions/download-artifact", "pypa/gh-action-pypi-publish"]
    assert action_inputs(publish, "pypa/gh-action-pypi-publish") == {
        "repository-url": "https://test.pypi.org/legacy/", "packages-dir": "packages/"}
    assert set(jobs["verify"]["needs"]) == {"build", "publish"}
    for name in ("publish", "verify"):
        assert action_inputs(jobs[name], "actions/download-artifact") == {
            "artifact-ids": "${{ needs.build.outputs.artifact }}", "path": "checked"}


def test_testpypi_guard_rejects_wrong_branch_commit_or_version():
    jobs = yaml.safe_load(WORKFLOW.with_name("testpypi.yml").read_bytes())["jobs"]
    step = jobs["build"]["steps"][0]
    assert step["env"] == {"COMMIT": "${{ inputs.commit }}", "VERSION": "${{ inputs.version }}"}
    env = dict(GITHUB_REPOSITORY="Weittgenstein/qfe-infra", GITHUB_REF="refs/heads/main",
               GITHUB_SHA="a" * 40, COMMIT="a" * 40, VERSION="0.2.0rc1")
    command = ["bash", "-euc", step["run"]]
    subprocess.run(command, check=True, env=env)
    for change in (dict(GITHUB_REPOSITORY="other/qfe-infra"), dict(GITHUB_REF="refs/heads/topic"),
                   dict(GITHUB_REF="refs/tags/main"), dict(COMMIT="b" * 40), dict(VERSION="0.2.0"),
                   dict(VERSION="0.2.0rc1+test")):
        assert subprocess.run(command, env={**env, **change}).returncode != 0
