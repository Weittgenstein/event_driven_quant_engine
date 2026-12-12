"""Synthetic intermediate sessions with fixed reconciliation checkpoints."""

import json
from datetime import date
from hashlib import sha256

import pytest

from examples.verify_aapl import reconcile
from quant_engine.datasets.calendar import expected_sessions


def sample(tmp_path, dividend_day=7):
    rows = ["datetime,open,high,low,close,volume,div_cash,split_factor"]
    for day in sorted(expected_sessions("XNAS", date(2020, 8, 3), date(2020, 8, 31))):
        price = {4: "436.53", 31: "129.04"}.get(day.day, "440")
        cash = "0.82" if day.day == dividend_day else "0"
        factor = 4 if day.day == 31 else 1
        rows.append(f"{day}T00:00:00Z,{price},{price},{price},{price},10,{cash},{factor}")
    path = tmp_path / "AAPL.csv"
    path.write_text("\n".join(rows))
    manifest = dict(format_version=2, exchange="XNAS", price_basis="raw", currency="USD",
                    vendor="TEST", files={"AAPL.csv": {"sha256": sha256(path.read_bytes()).hexdigest()}})
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    return path


def test_reconcile_and_reject_modified_file(tmp_path):
    path = sample(tmp_path)
    output = reconcile(tmp_path, tmp_path / "results")
    report = json.loads((output / "reconciliation.json").read_text())
    assert report["status"] == "PASS" and report["sessions"] == 21
    path.write_text(path.read_text() + "\n")
    with pytest.raises(ValueError, match="checksum mismatch"):
        reconcile(tmp_path, tmp_path / "results")


def test_wrong_dividend_date_even_if_final_equity_matches(tmp_path):
    sample(tmp_path, dividend_day=10)
    with pytest.raises(ValueError, match="unexpected event"):
        reconcile(tmp_path, tmp_path / "results")
    assert not (tmp_path / "results").exists()


def test_verification_failure_is_redacted_and_has_stage(monkeypatch, tmp_path):
    from examples import verify_tiingo

    monkeypatch.setenv("QUANT_TEST_DB_NAME", "private_db")
    monkeypatch.setattr("sys.argv", ["verify", "--output", str(tmp_path)])
    with pytest.raises(SystemExit):
        verify_tiingo.main()
    raw = next(tmp_path.glob("*/verification.json")).read_text()
    assert "private_db" not in raw
    assert json.loads(raw)["stage"] == "database"
