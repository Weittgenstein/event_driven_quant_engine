"""Run the public tutorials verbatim in an installed Python environment."""
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def run_tutorial(document, cwd):
    source = (ROOT / document).read_text(encoding="utf-8")
    code, = re.findall(r"^```python\n(.*?)^```$", source, flags=re.MULTILINE | re.DOTALL)
    return subprocess.check_output([sys.executable, "-I", "-c", code], cwd=cwd, text=True)


def test_readme_python_api():
    lines = run_tutorial("README.md", ROOT).splitlines()
    assert "DEMO" in "\n".join(lines)
    assert float(lines[-1]) == 100798.70


def test_standalone_strategy_tutorial(tmp_path):
    assert run_tutorial("docs/extensions.md", tmp_path).strip() == "Final equity USD 10,027.40"
    assert not list(tmp_path.iterdir())
