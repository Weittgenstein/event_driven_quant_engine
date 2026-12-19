"""Bind a production distribution to reviewed main, its release and a trusted manifest."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tomllib


REPOSITORY = "Weittgenstein/qfe-infra"


def github(path):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPOSITORY}/{path}"]))


def require_approval():
    environment = github("environments/pypi")
    policy = environment.get("deployment_branch_policy")
    rules = [rule for rule in environment["protection_rules"] if rule["type"] == "required_reviewers"]
    if (environment.get("can_admins_bypass") is not False
            or policy != {"protected_branches": False, "custom_branch_policies": True}
            or len(rules) != 1 or len(rules[0]["reviewers"]) != 1
            or rules[0].get("prevent_self_review") is not False
            or rules[0]["reviewers"][0]["type"] != "User"
            or rules[0]["reviewers"][0]["reviewer"]["login"] != "Weittgenstein"):
        raise ValueError("Require maintainer approval without bypass on the pypi environment")
    policies = github("environments/pypi/deployment-branch-policies")
    if (policies["total_count"] != 1
            or [(p["type"], p["name"]) for p in policies["branch_policies"]] != [("branch", "main")]):
        raise ValueError("Restrict the pypi environment to the main branch")


def require_main(commit):
    branch = github("branches/main")
    if not branch["protected"] or branch["commit"]["sha"] != commit:
        raise ValueError("Expected the current protected main commit")
    for workflow in ("core.yml", "verify.yml"):
        path = f"actions/workflows/{workflow}/runs?branch=main&event=push&head_sha={commit}&per_page=1"
        runs = github(path)["workflow_runs"]
        if (not runs or runs[0]["head_sha"] != commit or runs[0]["conclusion"] != "success"):
            raise ValueError(f"Expected a successful main push run of {workflow}")


def download_release(folder, commit, version, names):
    tag = f"v{version}"
    # Ask for a commit, so both annotated and lightweight tags resolve to a commit ID.
    if github(f"commits/refs/tags/{tag}")["sha"] != commit:
        raise ValueError("The release tag points to another commit")
    release = github(f"releases/tags/{tag}")
    if (release["tag_name"] != tag or release["draft"] is not False or release["prerelease"] is not False
            or sorted(asset["name"] for asset in release["assets"]) != sorted(names)):
        raise ValueError("Expected a final GitHub Release with exactly the five reviewed assets")
    folder.mkdir(parents=True, exist_ok=False)
    command = ["gh", "release", "download", tag, "--repo", REPOSITORY, "--dir", str(folder)]
    for name in sorted(names):
        command.extend(["--pattern", name])
    subprocess.run(command, check=True)


def check_bundle(folder, commit, version, names, expected_digest):
    if ({p.name for p in folder.iterdir()} != names
            or any(p.is_symlink() or not p.is_file() for p in folder.iterdir())):
        raise ValueError("Unexpected distribution files")
    manifest = (folder / "SHA256SUMS").read_bytes()
    digest = sha256(manifest).hexdigest()
    if expected_digest and digest != expected_digest:
        raise ValueError("SHA256SUMS differs from the reviewed preparation")
    hashes = {name: sha256((folder / name).read_bytes()).hexdigest() for name in names - {"SHA256SUMS"}}
    if manifest != "".join(f"{hashes[n]}  {n}\n" for n in sorted(hashes)).encode():
        raise ValueError("Distribution bytes do not match SHA256SUMS")
    report = json.loads((folder / "build.json").read_bytes())
    del hashes["build.json"]
    if (report["commit"] != commit or report["version"] != version or report["license"] != "Apache-2.0"
            or report["sha256"] != hashes):
        raise ValueError("Build report does not match the reviewed release")
    return digest


def check(folder, operation, commit, version, receipt):
    if (not re.fullmatch(r"[0-9a-f]{40}", commit)
            or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version)
            or tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"] != version):
        raise ValueError("Require an exact commit and matching final X.Y.Z version")
    if operation == "prepare":
        if receipt:
            raise ValueError("Leave manifest_sha256 empty for preparation")
    elif operation not in ("publish", "verify") or not re.fullmatch(r"[0-9a-f]{64}", receipt):
        raise ValueError("Expected publish or verify with the reviewed manifest_sha256")
    require_main(commit)
    if operation != "verify":
        require_approval()
    stem = f"qfe_infra-{version}"
    names = {stem + ".tar.gz", stem + "-py3-none-any.whl", "build.json", "release-notes.md", "SHA256SUMS"}
    if operation != "prepare":
        download_release(folder, commit, version, names)
    return check_bundle(folder, commit, version, names, receipt)


if __name__ == "__main__":
    env = os.environ
    digest = check(Path("dist/checked"), env["OPERATION"], env["COMMIT"], env["VERSION"], env["MANIFEST_SHA256"])
    with Path(env["GITHUB_STEP_SUMMARY"]).open("a") as summary:
        print(f"QFE Infra `{env['VERSION']}` at `{env['COMMIT']}`\n\n"
              f"SHA-256 of SHA256SUMS (`manifest_sha256`)\n\n`{digest}`", file=summary)
