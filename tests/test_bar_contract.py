"""Observable S6 cash replay contracts for injected strategies and execution."""

import pandas as pd

from qfe_infra import Backtest
from qfe_infra.execution import SimulatedExecutionHandler
from qfe_infra.strategy import Strategy


def test_warmup_through_final_cancellation(make_config):
    trace = []

    class Rotation(Strategy):
        def calculate_signals(self, event):
            day = event.datetime.day
            closes = self.bars.get_latest_bars_values("A", "close", 10)
            trace.append(("close", day, self.bars.trading_enabled, closes.tolist(),
                          self.positions["A"], self.positions["B"]))
            if day in (2, 3):
                for symbol in ("B", "A"):  # Deliberately reverse the input order.
                    self.emit_signal(symbol, "LONG" if day == 2 else "EXIT")
            if day == 4:
                self.emit_signal("B", "LONG")

        def on_order_update(self, update):
            super().on_order_update(update)
            trace.append((update.status, update.order.symbol, update.datetime.day))

        def on_fill(self, fill):
            super().on_fill(fill)
            trace.append(("fill", fill.symbol, fill.timeindex.day, fill.fill_price))

        def on_corporate_action(self, update):
            super().on_corporate_action(update)
            trace.append(("action", update.symbol, update.datetime.day,
                          update.cash_credit, update.shares_after))

    config = make_config(symbols=("A", "B"), opens=(9, 10, 12, 8), closes=(9, 10, 14, 9),
                         warmup_bars=1, base_quantity=10, initial_capital=1000,
                         minimum_commission=1, commission_per_share=0)
    path = config.csv_dir / "A.csv"
    pd.read_csv(path).assign(div_cash=[0, 0, 0, 1], split_factor=[1, 1, 1, 2]).to_csv(
        path, index=False)
    engine = Backtest(config, strategy=Rotation)
    result = engine.simulate_trading()
    assert trace == [
        ("close", 1, False, [9], 0, 0),
        ("close", 2, True, [9, 10], 0, 0),
        ("SUBMITTED", "B", 2), ("SUBMITTED", "A", 2),
        ("fill", "B", 3, 12), ("FILLED", "B", 3),
        ("fill", "A", 3, 12), ("FILLED", "A", 3),
        ("close", 3, True, [9, 10, 14], 10, 10),
        ("SUBMITTED", "B", 3), ("SUBMITTED", "A", 3),
        ("action", "A", 4, 10, 20), ("CANCELLED", "A", 4),
        ("fill", "B", 4, 8), ("FILLED", "B", 4),
        ("close", 4, True, [9, 10, 14, 9], 20, 0),
        ("SUBMITTED", "B", 4), ("CANCELLED", "B", 4),
    ]
    assert not engine.strategy.pending_symbols
    assert result.orders.reason.tolist() == [
        "", "", "", "split: prior share basis", "end_of_data: no future bar"]
    # Two purchases cost 121 each. The dividend adds 10 and the sale nets 79.
    assert result.equity.cash.tolist() == [1000, 1000, 758, 847]
    assert result.equity.total.tolist() == [1000, 1000, 1038, 1027]
    assert result.equity.reserved_cash.tolist() == [0, 202, 0, 0]
    assert result.equity.available_cash.tolist() == [1000, 798, 758, 847]
    assert result.equity.index[0] == pd.Timestamp("2024-01-02", tz="UTC") - pd.Timedelta(1, "ns")


def test_injected_execution_observes_each_fill_before_resuming(make_config):
    states = []

    class InspectExecution(SimulatedExecutionHandler):
        def on_market(self, event):
            for outcome in super().on_market(event):
                yield outcome
                book = self.portfolio
                states.append((book.order_status(outcome.order_id), book.current_holdings["cash"],
                               book.current_holdings["total"], book.reserved_cash))

    config = make_config(symbols=("A", "B"), opens=(10, 12), closes=(10, 15),
                         initial_capital=1000, base_quantity=10,
                         minimum_commission=1, commission_per_share=0)
    result = Backtest(config, execution_handler=InspectExecution).simulate_trading()
    assert states == [("FILLED", 879, 999, 101), ("FILLED", 758, 998, 0)]
    assert result.metrics["final_equity"] == 1058


def test_strategy_cannot_interleave_a_second_session(make_config):
    import pytest
    from qfe_infra.event import MarketEvent

    class Reenter(Strategy):
        def calculate_signals(self, event):
            self.events.put(MarketEvent(event.datetime))

    with pytest.raises(ValueError, match="Expected SIGNAL"):
        Backtest(make_config(), strategy=Reenter).simulate_trading()


def test_notification_cannot_replace_a_queued_signal(make_config):
    import pytest

    class Swap(Strategy):
        def calculate_signals(self, event):
            self.emit_signal("A", "LONG")
            self.emit_signal("B", "LONG")

        def on_order_update(self, update):
            self.events.get_nowait()
            self.emit_signal("A", "EXIT")

    with pytest.raises(ValueError, match="must not consume"):
        Backtest(make_config(symbols=("A", "B")), strategy=Swap).simulate_trading()
