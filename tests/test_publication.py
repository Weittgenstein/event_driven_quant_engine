"""Exercise production release gates offline, including the shell run after approval."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

import pytest
import yaml

from tools import check_publication as publication


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = yaml.safe_load((ROOT / ".github/workflows/publish.yml").read_bytes())
JOBS = WORKFLOW["jobs"]
SHA = "a" * 40
VERSION = "1.2.3"
WHEEL = "qfe_infra-1.2.3-py3-none-any.whl"
SOURCE = "qfe_infra-1.2.3.tar.gz"


def test_only_a_separate_manual_upload_can_use_production_oidc():
    assert set(WORKFLOW["on"]) == {"workflow_dispatch"}
    inputs = WORKFLOW["on"]["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"operation", "commit", "version", "manifest_sha256"}
    assert inputs["operation"]["default"] == "prepare"
    assert inputs["operation"]["options"] == ["prepare", "publish", "verify"]
    assert WORKFLOW["env"] == {key.upper(): "${{ inputs." + key + " }}" for key in inputs}
    assert WORKFLOW["permissions"] == {} and not WORKFLOW["concurrency"]["cancel-in-progress"]
    assert "secrets" not in str(WORKFLOW).lower()
    assert set(JOBS) == {"check", "publish", "verify"}
    for name, job in JOBS.items():
        if name != "publish":
            assert "environment" not in job
            assert job["permissions"]["contents"] == "read" and set(job["permissions"].values()) == {"read"}
        for step in job["steps"]:
            if "uses" in step:
                assert re.fullmatch(r"(?:actions/(?:checkout|setup-python|upload-artifact|download-artifact)"
                                    r"|pypa/gh-action-pypi-publish)@[0-9a-f]{40}", step["uses"])
                if step["uses"].startswith("actions/checkout@"):
                    assert step["with"]["persist-credentials"] is False
                if step["uses"].startswith("actions/download-artifact@"):
                    assert step["with"] == {"artifact-ids": "${{ needs.check.outputs.artifact }}", "path": "checked"}
            else:
                assert "${{" not in step["run"]
                subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)
    publish = JOBS["publish"]
    assert publish["needs"] == "check" and publish["if"] == "inputs.operation == 'publish'"
    assert publish["environment"] == "pypi" and publish["permissions"] == {"id-token": "write"}
    assert [s.get("uses", "").split("@")[0] for s in publish["steps"]] == [
        "actions/download-artifact", "", "pypa/gh-action-pypi-publish"]
    assert publish["steps"][-1]["with"] == {"packages-dir": "packages/"}
    assert set(JOBS["verify"]["needs"]) == {"check", "publish"}
    assert "inputs.operation == 'verify'" in JOBS["verify"]["if"]
    assert "needs.publish.result == 'success'" in JOBS["verify"]["if"]
    check = JOBS["check"]["steps"]
    build, = [s for s in check if "tools/check_release.py" in s.get("run", "")]
    assert build["if"] == "inputs.operation == 'prepare'" and '--expect-version "$VERSION"' in build["run"]
    absent, = [s for s in check if "--check-absent" in s.get("run", "")]
    assert absent["if"] == "inputs.operation != 'verify'"


def test_dispatch_requires_an_exact_branch_sha_final_version_and_mode():
    guard = JOBS["check"]["steps"][0]["run"]
    env = dict(GITHUB_REPOSITORY="Weittgenstein/qfe-infra", GITHUB_REF="refs/heads/main", GITHUB_SHA=SHA,
               COMMIT=SHA, VERSION=VERSION, OPERATION="prepare", MANIFEST_SHA256="")

    def accepted(**changes):
        return subprocess.run(["bash", "-euc", guard], env={**env, **changes}).returncode == 0

    assert accepted()
    for mode in ("publish", "verify"):
        assert accepted(OPERATION=mode, MANIFEST_SHA256="b" * 64)
        assert not accepted(OPERATION=mode)
        assert not accepted(OPERATION=mode, MANIFEST_SHA256="b" * 63)
    for changes in (dict(GITHUB_REPOSITORY="other/qfe-infra"), dict(GITHUB_REF="refs/tags/main"),
                    dict(GITHUB_REF="refs/heads/feature"), dict(COMMIT="c" * 40), dict(COMMIT="abc", GITHUB_SHA="abc"),
                    dict(OPERATION="unknown"), dict(MANIFEST_SHA256="b" * 64)):
        assert not accepted(**changes)
    for version in ("0.2.0rc1", "1.2.03", "1.2", "v1.2.3", "1.2.3+build", "1.2.3\n"):
        assert not accepted(VERSION=version)


def bundle(folder, **override):
    folder.mkdir()
    data = {WHEEL: b"wheel", SOURCE: b"source", "release-notes.md": b"notes"}
    hashes = {name: sha256(content).hexdigest() for name, content in data.items()}
    report = {"version": VERSION, "commit": SHA, "license": "Apache-2.0", "sha256": hashes, **override}
    data["build.json"] = json.dumps(report).encode()
    hashes["build.json"] = sha256(data["build.json"]).hexdigest()
    data["SHA256SUMS"] = "".join(f"{hashes[n]}  {n}\n" for n in sorted(hashes)).encode()
    for name, content in data.items():
        (folder / name).write_bytes(content)
    return sha256(data["SHA256SUMS"]).hexdigest()


@pytest.fixture
def github(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("pyproject.toml").write_text(f'[project]\nversion = "{VERSION}"\n')
    approval = {"type": "required_reviewers", "prevent_self_review": False,
                "reviewers": [{"type": "User", "reviewer": {"login": "Weittgenstein"}}]}
    runs = {"workflow_runs": [{"head_sha": SHA, "conclusion": "success"}]}
    remote = {
        "branches/main": {"protected": True, "commit": {"sha": SHA}},
        "environments/pypi": {"protection_rules": [approval], "can_admins_bypass": False,
                              "deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True}},
        "environments/pypi/deployment-branch-policies": {
            "total_count": 1, "branch_policies": [{"type": "branch", "name": "main"}]},
        "commits/refs/tags/v1.2.3": {"sha": SHA},
        "releases/tags/v1.2.3": {"draft": False, "prerelease": False, "tag_name": "v1.2.3",
                                 "assets": [{"name": n} for n in (WHEEL, SOURCE, "build.json", "release-notes.md", "SHA256SUMS")]},
    }
    for workflow in ("core", "verify"):
        remote[f"actions/workflows/{workflow}.yml/runs?branch=main&event=push&head_sha={SHA}&per_page=1"] = runs
    monkeypatch.setattr(publication, "github", remote.__getitem__)

    def download(cmd, check):
        assert check and cmd[:7] == ["gh", "release", "download", "v1.2.3", "--repo", "Weittgenstein/qfe-infra", "--dir"]
        for name in cmd[9::2]:
            (Path(cmd[7]) / name).write_bytes((Path("original") / name).read_bytes())

    monkeypatch.setattr(publication.subprocess, "run", download)
    return remote


def test_prepare_publish_verify_use_identical_bytes_and_an_external_digest(github):
    receipt = bundle(Path("original"))
    assert publication.check(Path("original"), "prepare", SHA, VERSION, "") == receipt
    for mode in ("publish", "verify"):
        assert publication.check(Path(mode), mode, SHA, VERSION, receipt) == receipt
    with pytest.raises(ValueError, match="reviewed preparation"):
        publication.check(Path("changed"), "publish", SHA, VERSION, "0" * 64)
    Path("original", WHEEL).write_bytes(b"modified")
    with pytest.raises(ValueError, match="bytes"):
        publication.check(Path("tampered"), "publish", SHA, VERSION, receipt)


def test_only_readback_can_run_without_a_usable_approver(github):
    receipt = bundle(Path("original"))
    github["environments/pypi"]["protection_rules"][0]["prevent_self_review"] = True
    with pytest.raises(ValueError, match="approval"):
        publication.check(Path("original"), "prepare", SHA, VERSION, "")
    assert publication.check(Path("verified"), "verify", SHA, VERSION, receipt) == receipt


@pytest.mark.parametrize("bad", [
    {"commit": "b" * 40}, {"version": "1.2.4"}, {"license": "unknown"}, {"sha256": {}},
])
def test_even_consistent_checksums_cannot_override_the_source_identity(github, bad):
    receipt = bundle(Path("original"), **bad)
    with pytest.raises(ValueError, match="Build report"):
        publication.check(Path("checked"), "publish", SHA, VERSION, receipt)


@pytest.mark.parametrize("endpoint,change", [
    ("branches/main", {"protected": False}), ("branches/main", {"commit": {"sha": "b" * 40}}),
    ("environments/pypi", {"protection_rules": []}), ("environments/pypi", {"can_admins_bypass": True}),
    ("environments/pypi/deployment-branch-policies", {"total_count": 2}),
    ("environments/pypi/deployment-branch-policies", {"branch_policies": [{"name": "main", "type": "tag"}]}),
    (f"actions/workflows/core.yml/runs?branch=main&event=push&head_sha={SHA}&per_page=1", {"workflow_runs": []}),
    (f"actions/workflows/verify.yml/runs?branch=main&event=push&head_sha={SHA}&per_page=1",
     {"workflow_runs": [{"head_sha": SHA, "conclusion": "failure"}]}),
    ("commits/refs/tags/v1.2.3", {"sha": "b" * 40}), ("releases/tags/v1.2.3", {"draft": True}),
    ("releases/tags/v1.2.3", {"prerelease": True}), ("releases/tags/v1.2.3", {"tag_name": "v1.2.4"}),
    ("releases/tags/v1.2.3", {"assets": []}),
])
def test_refuse_unreviewed_releases_before_download(github, endpoint, change):
    github[endpoint].update(change)
    with pytest.raises(ValueError):
        publication.check(Path("checked"), "publish", SHA, VERSION, "b" * 64)
    assert not Path("checked").exists()


@pytest.mark.parametrize("changes", [
    {}, {"ANNOTATED": "yes"}, {"MAIN": "b" * 40}, {"TAG": "b" * 40},
    {"ANNOTATED": "yes", "TAG": "b" * 40}, {"GITHUB_RUN_ATTEMPT": "2"},
    {"MANIFEST_SHA256": "c" * 64}, {"CHANGED": WHEEL}, {"STATUS": "200"}, {"STATUS": "503"},
    {"PRERELEASE": "true"}, {"EXTRA_ASSET": "unexpected.txt"},
])
def test_after_approval_only_an_unused_version_and_matching_public_bytes_can_pass(tmp_path, changes):
    receipt = bundle(tmp_path / "checked")
    names = [WHEEL, SOURCE, "SHA256SUMS", "release-notes.md", "build.json"]
    if "EXTRA_ASSET" in changes:
        names.append(changes["EXTRA_ASSET"])
    release = dict(tag_name="v1.2.3", draft=False, prerelease="PRERELEASE" in changes,
                   assets=[{"name": name} for name in names])
    # Replace both network commands, run the actual post-approval shell guard and stop before OIDC.
    stubs = """
    git() {
        test "$1" = ls-remote
        printf '%s\\trefs/heads/main\\n' "$MAIN"
        if test "$ANNOTATED" = yes; then
            printf 'object\\trefs/tags/v1.2.3\\n%s\\trefs/tags/v1.2.3^{}\\n' "$TAG"
        else
            printf '%s\\trefs/tags/v1.2.3\\n' "$TAG"
        fi
    }
    curl() {
        local url="${!#}"
        case "$url" in
          https://api.github.com/repos/Weittgenstein/qfe-infra/releases/tags/v1.2.3)
            printf %s "$RELEASE" ;;
          https://github.com/Weittgenstein/qfe-infra/releases/download/v1.2.3/*)
            local name="${url##*/}"
            if test "$name" = "$CHANGED"; then echo altered; else cat "$name"; fi ;;
          https://pypi.org/pypi/qfe-infra/1.2.3/json) printf %s "$STATUS" ;;
          *) exit 2 ;;
        esac
    }
    """
    env = dict(COMMIT=SHA, VERSION=VERSION, MANIFEST_SHA256=receipt, GITHUB_RUN_ATTEMPT="1",
               MAIN=SHA, TAG=SHA, CHANGED="", STATUS="404", ANNOTATED="no", RELEASE=json.dumps(release))
    result = subprocess.run(["bash", "-c", stubs + JOBS["publish"]["steps"][1]["run"]],
                            cwd=tmp_path, env={**env, **changes})
    packages = tmp_path / "packages"
    if not changes or changes == {"ANNOTATED": "yes"}:
        assert result.returncode == 0
        assert sorted(p.name for p in packages.iterdir()) == sorted([WHEEL, SOURCE])
    else:
        assert result.returncode != 0 and not packages.exists()
