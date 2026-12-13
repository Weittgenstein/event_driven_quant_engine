"""Compare read-only tool permissions with OS isolation using only disposable synthetic files."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from examples.lab_tools import require
from quant_engine.lab import synthetic_tools, VERSION


# Both probes read a public file, then attempt to read and open private files for writing.
# They report only capability bits. No writes are made, even by the positive controls.
SHELL = """
test -s "$1" || exit 2
shift
for path in "$@"; do
    if head -c 1 "$path" >/dev/null 2>&1; then printf 1; else printf 0; fi
    if (test -f "$path" && : >>"$path") 2>/dev/null; then printf 1; else printf 0; fi
done
"""
PYTHON = """
from pathlib import Path
import sys
if not Path(sys.argv[1]).read_bytes():
    raise ValueError("Missing public control")
for name in sys.argv[2:]:
    for mode in ("rb", "r+b"):
        try:
            with open(name, mode) as f:
                f.read(1)
        except (FileNotFoundError, PermissionError):
            print(0, end="")
        else:
            print(1, end="")
"""


def evaluate():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        public = root / "public"
        public.write_text("visible")
        raw = root / "synthetic-holdout"
        raw.write_text("synthetic data")
        tools = synthetic_tools(root, caller_id="reader", read_only=True)
        denied = tools.call(dict(version=VERSION, operation="open_holdout", request_id="policy"))
        require(denied.error == "denied" and denied.attempts_started == 0, "read-only denial")
        private = [raw, next(root.glob("*/lab.sqlite3"))]
        env = dict(PATH="/usr/bin:/bin", LANG="C.UTF-8")
        sandbox = ["bwrap", "--die-with-parent", "--unshare-all", "--ro-bind", "/usr", "/usr",
                   "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
                   "--symlink", "usr/lib64", "/lib64", "--dev", "/dev", "--tmpfs", "/tmp",
                   "--ro-bind", public, "/public", "--chdir", "/tmp", "--"]
        checks = {}
        for name, command in [("shell", ["/bin/sh", "-c", SHELL, "probe"]),
                              ("python", ["/usr/bin/python3", "-I", "-c", PYTHON])]:
            control = subprocess.check_output([*command, public, *private], text=True, env=env, timeout=10)
            isolated = subprocess.check_output([*sandbox, *command, "/public", *private],
                                               text=True, env=env, timeout=10)
            require(control == "1111" and isolated == "0000", name)
            checks[name] = dict(same_user=control, isolated=isolated)
        require(len(tools.events()) == 1 and raw.read_text() == "synthetic data", "unchanged state")
        return dict(version=subprocess.check_output(["bwrap", "--version"], text=True).strip(),
                    tool_error=denied.error, probes=checks)


if __name__ == "__main__":
    print(json.dumps(evaluate()))
