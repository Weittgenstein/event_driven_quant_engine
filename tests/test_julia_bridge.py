from dataclasses import replace
import json
import shutil
import subprocess

import pytest

pytest.importorskip("linearmodels")
pytest.importorskip("arch")

from examples.julia_demand import panel
from quant_engine.economics import julia_bridge as bridge
from quant_engine.economics.demand import estimate_demand


ARGS = dict(as_of="2023-01-01T00:00Z", identification="Independent simulated supply moves price only")


@pytest.fixture(scope="module")
def sample():
    return estimate_demand(panel(), **ARGS).sample


def test_reject_unknown_julia_and_invalid_panels(sample):
    with pytest.raises(RuntimeError, match="unavailable"):
        bridge._invoke(b"{}", julia="missing-quant-julia", depot=bridge.DEPOT, timeout=1)
    with pytest.raises(ValueError, match="balanced"):
        bridge._manifest(sample.iloc[1:], bridge._instant(ARGS["as_of"]))
    with pytest.raises(ValueError, match="Future"):
        bridge._manifest(sample, bridge._instant("2020-01-01T00:00Z"))


@pytest.mark.parametrize("exc", [subprocess.CalledProcessError(1, "julia"), subprocess.TimeoutExpired("julia", 1)])
def test_solver_failure(monkeypatch, exc):
    def fail(*args, **kwargs):
        raise exc
    monkeypatch.setattr(bridge.subprocess, "run", fail)
    with pytest.raises(RuntimeError):
        bridge._invoke(b"{}", julia="julia", depot=bridge.DEPOT, timeout=1)


def test_offline_julia_and_response_checks(monkeypatch):
    if not shutil.which("julia") or not (bridge.DEPOT / "packages/JSON").is_dir():
        pytest.skip("Run the isolated CE1 Julia setup for the cross-language check")
    rows = panel()
    amended = replace(rows[0], revision="late", quantity=10, published_at="2023-01-01T00:01Z")
    invoke = bridge._invoke
    captured = {}

    def record(raw, **kwargs):
        captured["raw"] = raw
        captured["output"] = invoke(raw, **kwargs)
        return captured["output"]
    monkeypatch.setattr(bridge, "_invoke", record)
    result = bridge.verify_demand([amended, *rows[::-1]], **ARGS)
    assert result["observations"] == 2016 and result["abs_error"] <= 1e-10
    assert abs(result["residual"]) < 1e-10 and abs(result["beta"] + 1.2) < .15
    raw = captured["raw"]
    req = json.loads(raw)
    assert req["rows"][0][3] == rows[0].quantity
    output = json.loads(captured["output"])
    for bad in (dict(schema="ce.v0"), dict(cutoff_ns=1), dict(request_id="other"), dict(units=[]),
                dict(repeat_bytes=-1), dict(status="failed"), dict(rows=output["rows"][:-1]), dict(beta=float("nan")),
                dict(beta=0), dict(input_sha256="bad"), dict(residual=1),
                dict(rows=[output["rows"][1], *output["rows"][1:]])):
        with pytest.raises(ValueError, match="Invalid Julia"):
            bridge._verify(req, raw, json.dumps(dict(output, **bad)), result["python_beta"])
