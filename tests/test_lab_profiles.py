import json
import subprocess
import sys
import tomllib

import pytest

from quant_engine.lab import synthetic_tools
from quant_engine.lab.profiles import prepare


@pytest.mark.parametrize("client,config,skills", [
    ("codex", ".codex/config.toml", ".agents"),
    ("claude", ".mcp.json", ".claude"),
    ("agy", ".agents/mcp_config.json", ".agents"),
])
def test_fresh_client_workspace_binds_both_transports(tmp_path, client, config, skills):
    root = tmp_path / """a ' " $HOME"""
    workspace = prepare(root, client, read_only=True)
    state = workspace.parent / "state"
    text = (workspace / config).read_text()
    if client == "codex":
        server = tomllib.loads(text)["mcp_servers"]["quant_lab"]
    else:
        server = json.loads(text)["mcpServers"]["quant_lab"]
        if client == "claude":
            assert server.pop("type") == "stdio"
    assert server == {"command": sys.executable, "args": [
        "-I", "-m", "quant_engine.lab.mcp_server", "--root", str(state), "--read-only", "--client", client,
    ]}
    skill = (workspace / skills / "skills" / "quant-lab" / "SKILL.md").read_text()
    assert skill.startswith("---\nname: quant-lab\ndescription: ")
    description = skill.splitlines()[2]
    assert "QFE Infra" in description and "lab.v1" in description
    plan = json.loads(skill.split("```json\n")[1].split("\n```")[0])
    assert plan["factors"] == ["REV_5", "MOM_20", "MOM_252_21"] and plan["horizons"] == [1, 5]

    launcher = workspace / "lab"
    catalog = json.loads(subprocess.check_output([launcher, "--describe"], cwd=tmp_path))
    assert [o["name"] for o in catalog["operations"]] == ["show"]
    denied = subprocess.run([launcher], cwd=tmp_path, capture_output=True,
                            input=json.dumps(dict(plan, operation="declare", version="lab.v1")), text=True)
    assert denied.returncode == 1 and json.loads(denied.stdout)["error"] == "denied"
    assert subprocess.run([launcher, "--root", str(tmp_path)], cwd=tmp_path).returncode == 2
    assert len(synthetic_tools(state, caller_id="grader", read_only=True).events()) == 1
    assert not list(tmp_path.rglob("registry.sqlite3"))

    with pytest.raises(FileExistsError):
        prepare(root, client)
    assert (workspace / config).read_text() == text
