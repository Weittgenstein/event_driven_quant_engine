"""Exercise the contributor check with local, disposable Git histories."""
import os
from pathlib import Path
import subprocess
import sys

import pytest

from tools.check_dco import signed


SCRIPT = Path(__file__).resolve().parents[1] / "tools/check_dco.py"
NAME = "Researcher 李"
EMAIL = "123+researcher@users.noreply.github.com"
TRAILER = f"Signed-off-by: {NAME} <{EMAIL}>"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for key in os.environ.copy():
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.chdir(tmp_path)

    def git(*args):
        return subprocess.check_output(["git", *args], text=True, stderr=subprocess.PIPE).strip()

    git("init", "--quiet", "--initial-branch=main")
    git("config", "user.name", NAME)
    git("config", "user.email", EMAIL)
    git("commit", "--allow-empty", "-m", "Unsigned historical work")
    git("tag", "-a", "baseline", "-m", "Pre-policy release")
    return git


def run(*args, expected):
    process = subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)
    output = process.stdout + process.stderr
    assert process.returncode == expected, output
    assert NAME not in output and EMAIL not in output
    return output


def test_prior_history_excluded_and_multiple_signers_allowed(repo):
    repo("commit", "--allow-empty", "-s", "-m", "First contribution")
    repo("commit", "--allow-empty", "-m", "Second contribution", "-m",
         "Reviewed-by: Reviewer <review@example.org>\n" + TRAILER + "\n"
         "Signed-off-by: Integrator <integrator@example.org>")
    assert "Checked 2 commits" in run("baseline", expected=0)


def test_every_new_commit_needs_its_own_original_author_signoff(repo):
    other = "Different Author <other@example.org>"
    repo("commit", "--allow-empty", "--author", other, "-s", "-m", "Private subject")
    wrong = repo("rev-parse", "HEAD")
    Path(".mailmap").write_text(f"{NAME} <{EMAIL}> {other}\n", encoding="utf-8")
    repo("commit", "--allow-empty", "-m", "Unsigned")
    missing = repo("rev-parse", "HEAD")
    repo("commit", "--allow-empty", "-s", "-m", "Signed")
    output = run("baseline", expected=1)
    assert "Checked 3 commits" in output and wrong in output and missing in output
    assert repo("rev-parse", "HEAD") not in output
    assert "Private subject" not in output and "other@example.org" not in output


@pytest.mark.parametrize("message", [
    TRAILER,
    "Subject\n" + TRAILER,
    "Subject\n\n" + TRAILER + "\nMore prose",
    "Subject\n\n" + TRAILER + "\n\nAnother paragraph",
    "Subject\n\n" + TRAILER + "\n---\nExtra",
    "Subject\n\n    " + TRAILER,
    "Subject\n\n" + TRAILER + " extra",
    "Subject\n\n" + TRAILER.replace(NAME, "Other"),
    "Subject\n\n" + TRAILER.replace(EMAIL, "other@example.org"),
])
def test_body_examples_and_wrong_identities_fail(message):
    assert not signed(NAME.encode(), EMAIL.encode(), message.encode())


def test_diverged_target_and_merge_commit(repo):
    repo("checkout", "-b", "topic")
    repo("commit", "--allow-empty", "-s", "-m", "Signed topic commit")
    repo("checkout", "main")
    repo("commit", "--allow-empty", "-m", "Target moved")
    assert "Checked 1 commit," in run("main", "topic", expected=0)
    repo("checkout", "topic")
    repo("merge", "--no-ff", "main", "-m", "Unsigned merge")
    assert repo("rev-parse", "topic") in run("main", "topic", expected=1)


def test_invalid_or_empty_range_fails_closed(repo):
    assert "No new commits" in run("HEAD", expected=2)
    run("no-such-ref", expected=2)
    run("HEAD", "HEAD^{tree}", expected=2)
    run("", expected=2)
    repo("checkout", "--orphan", "unrelated")
    repo("commit", "--allow-empty", "-s", "-m", "Unrelated history")
    assert "common ancestor" in run("main", "unrelated", expected=2)


def test_truncated_history_is_not_certified(repo):
    repo("commit", "--allow-empty", "-m", "Missing parent")
    repo("commit", "--allow-empty", "-s", "-m", "Signed")
    repo("commit", "--allow-empty", "-s", "-m", "New work")
    repo("clone", "--quiet", "--depth=2", Path.cwd().as_uri(), "shallow")
    os.chdir("shallow")
    assert "complete history" in run("HEAD~1", expected=2)
