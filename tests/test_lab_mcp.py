import asyncio
import json
import socket
import sys

from jsonschema import Draft202012Validator
from mcp import Client, StdioServerParameters
import pytest

from quant_engine.lab import Receipt, synthetic_tools


@pytest.fixture(scope="module", autouse=True)
def asyncio_wakeup():
    # asyncio silently drops wakeups if a restricted runner blocks socketpair writes.
    try:
        left, right = socket.socketpair()
        with left, right:
            left.sendall(b".")
    except PermissionError:
        pytest.skip("MCP stdio needs local socketpair writes for asyncio wakeups")


def client(root, *flags, mode="auto"):
    return Client(StdioServerParameters(command=sys.executable, args=[
        "-m", "quant_engine.lab.mcp_server", "--root", str(root), *flags,
    ]), mode=mode, read_timeout_seconds=15)


async def invoke(session, name, args, error=None):
    response = await session.call_tool(name, args)
    assert response.is_error == (error is not None)
    assert response.structured_content == json.loads(response.content[0].text)
    receipt = Receipt.model_validate(response.structured_content)
    assert receipt.error == error
    return receipt


@pytest.mark.parametrize("mode,version", [("auto", "2026-07-28"), ("legacy", "2025-11-25")])
def test_discovery_strict_calls_and_denial(tmp_path, mode, version):
    async def scenario():
        async with client(tmp_path, mode=mode) as session:
            assert session.protocol_version == version
            tools = (await session.list_tools()).tools
            assert [t.name for t in tools] == ["lab_declare", "lab_show", "lab_run", "lab_replay"]
            for tool in tools:
                assert tool.annotations.read_only_hint == (tool.name == "lab_show")
                assert not tool.annotations.open_world_hint and not tool.annotations.destructive_hint
                assert not {"version", "operation"} & set(tool.input_schema["properties"])
                Draft202012Validator.check_schema(tool.input_schema)
                Draft202012Validator.check_schema(tool.output_schema)
            denied = await invoke(session, "lab_open_holdout", {"request_id": "x", "secret": "private"}, "denied")
            assert "private" not in denied.model_dump_json()
            await invoke(session, "lab_show", dict(request_id="spoof", operation="run",
                                                   experiment_id="a"*64), "invalid_request")
            await invoke(session, "lab_run", dict(request_id="y", limit=True, idempotency_key="b",
                                                  experiment_id="a"*64), "invalid_request")
            await invoke(session, "show", {}, "invalid_request")
            assert not list(tmp_path.rglob("registry.sqlite3"))

    asyncio.run(scenario())


def test_stdio_reconnect_and_read_only_authorization(tmp_path):
    async def scenario():
        async with client(tmp_path) as session:
            plan = await invoke(session, "lab_declare", dict(
                request_id="p", idempotency_key="family", dataset="synthetic_42",
                factors=["REV_5", "MOM_252_21"], horizons=[1], embargo=2, round_trip_bps=10,
                hypothesis="Reversal and long momentum"))
            key = plan.result.experiment_id
            args = dict(experiment_id=key, request_id="first", idempotency_key="first", limit=1)
            partial = await invoke(session, "lab_run", args)
            assert partial.result.pending == [2]
        async with client(tmp_path, "--read-only") as session:
            assert [t.name for t in (await session.list_tools()).tools] == ["lab_show"]
            await invoke(session, "lab_run", args, "denied")
            progress = await invoke(session, "lab_show", dict(request_id="progress", experiment_id=key))
            assert progress.result.attempts == partial.result.attempts
        async with client(tmp_path, mode="legacy") as session:
            cached = await invoke(session, "lab_run", args)
            assert cached.cached and cached.result == partial.result
            remaining = await invoke(session, "lab_run", dict(request_id="b", idempotency_key="rest", experiment_id=key))
            assert remaining.result.failed == 1 and remaining.result.complete
            verified = await invoke(session, "lab_replay", dict(request_id="c", idempotency_key="r", experiment_id=key))
            assert verified.result.replay_matched and verified.attempts_used == 4

    asyncio.run(scenario())
    audit = synthetic_tools(tmp_path, caller_id="grader", read_only=True).events()
    assert [e["status"] for e in audit] == ["ok", "ok", "denied", "ok", "cached", "ok", "ok"]


def test_all_client_profiles_match_the_original_six_trials(tmp_path):
    from examples.lab_clients import evaluate

    report = json.loads(evaluate(tmp_path).read_text())
    assert report["model_calls"] == 0
    runs = report["runs"]
    assert [r["profile"] for r in runs] == ["codex", "claude", "agy"]
    assert all(r["history"] == runs[0]["history"] for r in runs)
    for run in runs:
        assert run["transport"] == "sdk" and len(run["sessions"]) == 2
        assert run["succeeded"] == 4 and run["failed"] == 2 and run["matched"] == 6
        events = run["events"]
        assert [e["caller"] for e in events] == [run["profile"], "cli"] + 6 * [run["profile"]]
        assert [e["operation"] for e in events if e["status"] == "denied"] == ["open_holdout"]
