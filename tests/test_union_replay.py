from dataclasses import replace

import pandas as pd
import pytest

from quant_engine import Backtest
from quant_engine.strategy import Strategy


class Daily(Strategy):
    def calculate_signals(self, event):
        if self.bars.trading_enabled:
            self.emit_targets({"A": .5, "B": .5})


def config_for(make_config, **kwargs):
    return make_config(symbols=("A", "B"), opens=(10, 10, 10, 10, 10),
                       alignment="union", initial_capital=1000,
                       minimum_commission=0, commission_per_share=0, **kwargs)


def test_late_start_missing_open_and_stale_valuation(make_config):
    config = config_for(make_config)
    path = config.csv_dir / "A.csv"
    bars = pd.read_csv(path)
    bars["div_cash"], bars["split_factor"] = 0, 1
    bars.loc[4, "div_cash"] = 1
    bars.drop([1, 3]).to_csv(path, index=False)
    path = config.csv_dir / "B.csv"
    pd.read_csv(path).iloc[1:].to_csv(path, index=False)
    engine = Backtest(config, strategy=Daily)
    result = engine.simulate_trading()
    assert result.positions.B.tolist() == [0, 0, 0, 50, 50, 50]
    assert result.orders.status.iloc[0] == "CANCELLED"
    assert "missing opening" in result.orders.reason.iloc[0]
    assert result.equity.reserved_cash.iloc[2] == 500
    assert result.metadata["data"]["sources"]["A"]["rows_in_replay"] == 3
    assert result.corporate_actions.cash_credit.tolist() == [0]
    assert pd.isna(engine.data_handler.get_latest_bar_value("A", "returns"))
    assert pd.isna(engine.data_handler.get_adjusted_closes("A", 3)[1])


def test_shared_gap_keeps_marks_and_no_synthetic_bar(make_config, tmp_path):
    days = pd.date_range("2024-01-01", periods=6, tz="UTC")
    config = config_for(make_config, sessions=days)
    for symbol in config.symbol_list:
        path = config.csv_dir / f"{symbol}.csv"
        bars = pd.read_csv(path)
        bars["div_cash"], bars["split_factor"] = 0, 1
        bars.loc[3, "div_cash"] = 1
        bars.drop(2).to_csv(path, index=False)
    engine = Backtest(config, strategy=Daily)
    result = engine.simulate_trading()
    assert result.equity.index[1:].equals(days)
    assert result.equity.A.iloc[3] == 500
    assert result.equity.total.tolist() == [1000] * 4 + [1100] * 3
    assert result.positions.A.iloc[-1] == 55
    assert pd.isna(engine.data_handler.get_latest_bar_value("A", "open"))
    assert (result.save(tmp_path) / "summary.json").is_file()


def test_explicit_calendar_validation_and_date_filter(make_config):
    config = config_for(make_config)
    days = pd.date_range("2024-01-01", periods=5, tz="UTC")
    with pytest.raises(ValueError, match="outside"):
        Backtest(replace(config, sessions=days[1:]))
    with pytest.raises(ValueError, match="increasing"):
        replace(config, sessions=days[::-1])
    result = Backtest(replace(config, sessions=days, start_date=days[2], end_date=days[3],
                              warmup_bars=1), strategy=Daily).simulate_trading()
    assert result.equity.index[1:].equals(days[2:4])


def test_full_day_volume_cannot_prevent_same_open_fill(make_config):
    config = config_for(make_config)
    path = config.csv_dir / "B.csv"
    frame = pd.read_csv(path)
    frame.loc[1, "volume"] = 0
    frame.to_csv(path, index=False)
    result = Backtest(config, strategy=Daily).simulate_trading()
    assert result.positions.B.iloc[2] == 50
