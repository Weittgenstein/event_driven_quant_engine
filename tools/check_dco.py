"""Check author sign-offs on the commits introduced by a branch."""
import argparse
import os
import re
import subprocess
import sys


def git(*args):
    # Check the actual local objects. Never fetch missing history or echo Git diagnostics.
    return subprocess.check_output(
        ["git", "--no-replace-objects", *args], stderr=subprocess.DEVNULL,
        env=dict(os.environ, GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1"),
    )


def resolve(ref):
    if not ref.strip():
        raise ValueError("Expected a local commit reference")
    return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip().decode("ascii")


def signed(name, email, message):
    # Git's trailer heuristic can also match examples surrounded by prose.
    # Accept only a distinct final paragraph made up of single-line trailers.
    parts = re.split(rb"\n(?:[ \t]*\n)+", message.replace(b"\r\n", b"\n").rstrip(b" \t\n"))
    if not name or not email or len(parts) < 2 or not any(p.strip() for p in parts[:-1]):
        return False
    author = name + b" <" + email + b">"
    found = False
    for line in parts[-1].split(b"\n"):
        key, colon, value = line.partition(b":")
        if not colon or not re.fullmatch(rb"[a-zA-Z0-9-]+", key):
            return False
        if key.lower() == b"signed-off-by" and value.strip(b" \t") == author:
            found = True
    return found


def check(base, head):
    base, head = resolve(base), resolve(head)
    if git("rev-parse", "--is-shallow-repository").strip() == b"true":
        raise ValueError("Fetch complete history before checking sign-offs")
    # The target branch can have advanced independently of the contribution.
    git("merge-base", base, head)
    log = git("log", "--no-mailmap", "--no-notes", "--no-show-signature", "--no-color",
              "--format=%H%x00%an%x00%ae%x00%B", "-z", f"{base}..{head}", "--")
    if not log:
        raise ValueError("No new commits in the requested range")
    entries = log.split(b"\0")
    if entries.pop() or len(entries) % 4:
        raise ValueError("Invalid Git log format")
    missing = []
    for i in range(0, len(entries), 4):
        commit, name, email, message = entries[i:i+4]
        if not signed(name, email, message):
            missing.append(commit.decode("ascii"))
    return len(entries) // 4, missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", metavar="BASE", help="target branch or baseline commit")
    parser.add_argument("head", metavar="HEAD", nargs="?", default="HEAD", help="contribution tip")
    args = parser.parse_args()
    try:
        count, missing = check(args.base, args.head)
    except (OSError, subprocess.CalledProcessError):
        parser.error("Expected local commits with a common ancestor in a readable Git repository")
    except ValueError as error:
        parser.error(str(error))
    for commit in missing:
        print(f"{commit} lacks a matching author Signed-off-by trailer", file=sys.stderr)
    print(f"Checked {count} {'commit' if count == 1 else 'commits'}, {len(missing)} missing author sign-off")
    return int(bool(missing))


if __name__ == "__main__":
    sys.exit(main())
