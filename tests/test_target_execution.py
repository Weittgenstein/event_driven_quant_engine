import pandas as pd
import pytest

from quant_engine import Backtest
from quant_engine.strategy import Strategy


class Schedule(Strategy):
    def __init__(self, bars, events, schedule):
        super().__init__(bars, events)
        self.schedule = schedule

    def calculate_signals(self, event):
        for weights in self.schedule.get(self.bars.bar_index, []):
            self.emit_targets(weights)


def engine_for(make_config, schedule, *, days=3, **options):
    config = make_config(symbols=("A", "B"), opens=(10,) * days, initial_capital=1000,
                         commission_per_share=0, minimum_commission=0, **options)
    return Backtest(config, strategy=Schedule, strat_params_dict={"schedule": schedule})


def test_add_reduce_hold_exit_and_audit(make_config, tmp_path):
    engine = engine_for(make_config, {
        1: [{"A": .4}, {"A": .5}], 2: [{"A": .8}], 3: [{"A": .3}],
        4: [{"B": 0}], 5: [{"A": 0}], 6: [{"B": 1}],
    }, days=6)
    result = engine.simulate_trading()
    assert result.positions.A.tolist() == [0, 0, 40, 80, 30, 30, 0]
    assert result.fills.quantity.tolist() == [40, 40, 50, 30]
    assert result.orders.status.tolist() == ["FILLED"] * 4 + ["CANCELLED"]
    assert result.equity.reserved_cash.tolist() == [0, 400, 400, 0, 0, 0, 0]
    assert engine.strategy.positions == {"A": 0, "B": 0}
    assert not engine.strategy.pending_symbols
    signals = pd.read_csv(result.save(tmp_path) / "signals.csv")
    assert signals.target_weight.tolist() == [.4, .5, .8, .3, 0, 0, 1]
    assert signals.signal_type.eq("TARGET").all()


ROTATE = {1: [{"B": 1}], 2: [{"A": 1, "B": 0}]}


def test_rotate_with_no_free_cash(make_config):
    result = engine_for(make_config, ROTATE).simulate_trading()
    assert result.orders.symbol.tolist() == ["B", "B", "A"]
    assert result.fills.direction.tolist() == ["BUY", "SELL", "BUY"]
    assert result.equity.available_cash.min() == 0
    assert result.equity.cash.iloc[-1] == 0
    assert result.positions.A.iloc[-1] == 100
    assert result.metadata["counts"] == {"signals": 3, "orders": 3, "fills": 3}


@pytest.mark.parametrize("split", [False, True])
def test_rotation_cannot_spend_missing_proceeds(make_config, split):
    engine = engine_for(make_config, ROTATE)
    path = engine.config.csv_dir / "B.csv"
    bars = pd.read_csv(path)
    bars.loc[2, ["open", "high", "low", "close"]] = [5, 6, 4, 5]
    if split:
        bars["div_cash"] = 0
        bars["split_factor"] = [1, 1, 2]
    bars.to_csv(path, index=False)
    engine = Backtest(engine.config, strategy=Schedule, strat_params_dict={"schedule": ROTATE})
    result = engine.simulate_trading()
    assert result.orders.status.tolist() == ["FILLED", "CANCELLED" if split else "FILLED", "REJECTED"]
    assert "cash" in result.orders.reason.iloc[-1]
    assert result.equity.cash.iloc[-1] == (0 if split else 500)
    assert result.positions.B.iloc[-1] == (200 if split else 0)
    assert result.positions.A.iloc[-1] == 0
    assert not engine.strategy.pending_symbols
    assert result.order_updates.status.tolist()[-1] == "REJECTED"


def test_invalid_batch_has_no_partial_orders(make_config):
    engine = engine_for(make_config, {1: [{"A": .5, "Z": .5}]})
    with pytest.raises(ValueError, match="Unknown target"):
        engine.simulate_trading()
    assert engine.portfolio.orders_dataframe().empty
    assert engine.portfolio.reserved_cash == 0


def test_target_warmup_guard(make_config):
    engine = engine_for(make_config, ROTATE, warmup_bars=1)
    with pytest.raises(ValueError, match="trading close"):
        engine.simulate_trading()


def test_sale_rejected_when_gap_leaves_fee_unfunded(make_config):
    config = make_config(symbols=("A", "B"), opens=(10., 10., 10.), initial_capital=1010,
                         commission_per_share=0, minimum_commission=10)
    path = config.csv_dir / "B.csv"
    bars = pd.read_csv(path)
    bars.loc[2, ["open", "high", "low", "close"]] = [.05, .06, .04, .05]
    bars.to_csv(path, index=False)
    result = Backtest(config, strategy=Schedule, strat_params_dict={"schedule": ROTATE}).simulate_trading()
    assert result.orders.status.tolist() == ["FILLED", "REJECTED", "REJECTED"]
    assert result.orders.quantity.tolist() == [100, 100, 98]
    assert "sell commission" in result.orders.reason.iloc[1]
    assert result.equity.cash.iloc[-1] == 0
    assert result.equity.commission.iloc[-1] == 10
    assert result.positions.B.iloc[-1] == 100
