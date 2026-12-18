"""Validate user-supplied settings at the Python and CLI boundaries."""
from decimal import Decimal
import json
import subprocess
import sys

import numpy as np
import pytest

from qfe_infra import Backtest, BacktestConfig


def test_bare_symbol_cannot_silently_select_other_instruments(make_config, tmp_path):
    make_config(symbols=("A", "B", "AB"))
    with pytest.raises(ValueError, match="symbol_list"):
        BacktestConfig(tmp_path, "AB")
    config = BacktestConfig(tmp_path, ["AB"])
    assert config.symbol_list == ("AB",)
    assert Backtest(config).simulate_trading().fills.symbol.tolist() == ["AB"]


@pytest.mark.parametrize("field", [
    "initial_capital", "periods_per_year", "max_position_weight", "max_turnover",
    "commission_per_share", "minimum_commission", "slippage_bps", "heartbeat",
])
def test_boolean_is_not_a_numeric_setting(tmp_path, field):
    with pytest.raises(ValueError, match=field):
        BacktestConfig(tmp_path, ("AB",), **{field: True})


@pytest.mark.parametrize("field,value", [
    ("slippage_bps", np.bool_(False)), ("minimum_commission", "1.30"),
    pytest.param("initial_capital", 10**400, id="capital-overflow"),
    ("periods_per_year", Decimal("NaN")),
    ("max_position_weight", Decimal("1.00000000000000001")),
    ("commission_per_share", Decimal("-1e-400")),
])
def test_invalid_numeric_settings_fail_at_configuration(tmp_path, field, value):
    with pytest.raises(ValueError, match=field):
        BacktestConfig(tmp_path, ("AB",), **{field: value})


def test_numeric_settings_are_saved_as_used_in_replay(make_config, tmp_path):
    settings = dict(
        initial_capital=np.float32(50_000), periods_per_year=np.int64(252),
        max_position_weight=Decimal("0.5"), max_turnover=np.float32(0.75),
        commission_per_share=Decimal("0.01"), minimum_commission=Decimal("1.30"),
        slippage_bps=np.float32(5), heartbeat=Decimal("0"),
    )
    config = make_config(**settings)
    result = Backtest(config).simulate_trading()
    assert result.fills.commission.tolist() == [1.30]
    summary = json.loads((result.save(tmp_path) / "summary.json").read_text())
    for name, value in settings.items():
        assert type(getattr(config, name)) is float
        assert summary["metadata"]["config"][name] == getattr(config, name) == float(value)


@pytest.mark.parametrize("module", ["qfe_infra", "quant_engine"])
@pytest.mark.parametrize("args,reason", [(["--capital", "0"], "initial_capital"), ([], "AB.csv")])
def test_cli_reports_invalid_configuration_or_missing_csv(tmp_path, module, args, reason):
    command = [sys.executable, "-I", "-m", module, "--csv-dir", ".", "--symbols", "AB", *args]
    run = subprocess.run(command, cwd=tmp_path, text=True, capture_output=True)
    assert run.returncode == 2
    assert "error:" in run.stderr and reason in run.stderr and "Traceback" not in run.stderr
    assert not run.stdout
