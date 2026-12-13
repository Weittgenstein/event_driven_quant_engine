"""Book-style orchestration: synchronous queue, four events, injectable components."""

from dataclasses import asdict
import logging
from queue import Empty, Queue
import time
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from .config import BacktestConfig
from .data import HistoricCSVDataHandler, HistoricCSVDataHandlerHFT
from .event import FillEvent, MarketEvent, OrderUpdate, TargetWeightsEvent
from .execution import SimulatedExecutionHandler
from .portfolio import Portfolio
from .result import BacktestResult
from .strategies import BuyAndHoldStrategy

if TYPE_CHECKING:
    from .instruments import InstrumentRegistry

logger = logging.getLogger(__name__)


class Backtest:
    def __init__(self, config: BacktestConfig, data_handler=None,
                 execution_handler=SimulatedExecutionHandler, portfolio=Portfolio,
                 strategy=BuyAndHoldStrategy, strat_params_dict=None, *,
                 instruments: "InstrumentRegistry | None" = None):
        self.config = config
        self.events = Queue()
        self.data_handler_cls = data_handler or (
            HistoricCSVDataHandlerHFT if config.data_format == "hft" else HistoricCSVDataHandler
        )
        self.execution_handler_cls = execution_handler
        self.portfolio_cls = portfolio
        self.strategy_cls = strategy
        self.strat_params_dict = dict(strat_params_dict or {})
        self.signals = self.orders = self.fills = 0
        self._action_records = []
        self._signal_records = []
        self._update_records = []
        self._has_run = False
        self._phase = "idle"
        self._contracts = None
        if instruments is not None:
            from .instruments import EquityContracts

            self._contracts = EquityContracts(instruments, config)
        self._generate_trading_instances()

    def _generate_trading_instances(self):
        self.data_handler = self.data_handler_cls(self.events, self.config)
        if self._contracts is not None:
            self.data_handler.current_contracts = self._contracts.current
        self.strategy = self.strategy_cls(self.data_handler, self.events, **self.strat_params_dict)
        self.portfolio = self.portfolio_cls(self.data_handler, self.events, self.config)
        self.execution_handler = self.execution_handler_cls(
            self.events, self.data_handler, self.portfolio, self.config
        )
        self.portfolio.execution_handler = self.execution_handler

    def _notify_order_updates(self):
        for update in self.portfolio.pop_order_updates():
            self._update_records.append({
                "order_id": update.order.order_id, "symbol": update.order.symbol,
                "datetime": update.datetime, "status": update.status, "reason": update.reason,
            })
            self._notification_callback(self.strategy.on_order_update, update)
            logger.debug("%s %s %s", update.order.order_id, update.status, update.reason)

    def _notification_callback(self, callback, event):
        queued = self.events.qsize()
        callback(event)
        if self.events.qsize() != queued:
            raise ValueError("strategy notification callbacks must not enqueue events")

    def _handle_market(self, event):
        if self._contracts is not None:
            observed = getattr(self.data_handler, "observed", self.config.symbol_list)
            self.data_handler.current_contracts = self._contracts.advance(event.datetime, observed)
        if not self.data_handler.trading_enabled:
            self._phase = "warmup"
            self.strategy.calculate_signals(event)
            self._drain_events()  # Enforce the no-trading-during-warmup contract.
            self._phase = "idle"
            return
        # Open phase: prior orders only. All symbols are marked to this open before
        # checking projected cash/weight. Each fill is booked before the next match.
        self._phase = "open"
        actions = getattr(self.data_handler, "current_actions", {})
        if actions:
            updates = self.portfolio.apply_corporate_actions(event.datetime, actions)
            splits = {s for s, (_, factor) in actions.items() if factor != 1}
            if splits:
                for cancellation in self.execution_handler.cancel_for_splits(event.datetime, splits):
                    self.portfolio.apply_order_update(cancellation)
        self.portfolio.mark_to_market("open")
        if actions:
            for update in updates:
                self._action_records.append(asdict(update))
                self._notification_callback(self.strategy.on_corporate_action, update)
            self._notify_order_updates()
        for outcome in self.execution_handler.on_market(event):
            if isinstance(outcome, FillEvent):
                self.events.put(outcome)
                self._drain_events()
            elif isinstance(outcome, OrderUpdate):
                self.portfolio.apply_order_update(outcome)
                self._notify_order_updates()
            else:
                raise TypeError("execution outcome must be FillEvent or OrderUpdate")
        # Close phase: strategy may see the complete current bar and submit new
        # orders. They remain pending until a strictly later bar.
        self._phase = "close"
        self.portfolio.mark_to_market("close")
        self.strategy.calculate_signals(event)
        self._drain_events()
        self.portfolio.update_timeindex(event)
        self._phase = "idle"

    def _drain_events(self):
        while True:
            try:
                event = self.events.get_nowait()
            except Empty:
                break
            if event is None:
                raise ValueError("None is not an event")
            if event.type == "MARKET":
                self._handle_market(event)
            elif event.type == "SIGNAL":
                if self._phase != "close":
                    raise ValueError(f"signals only allowed at trading close, not {self._phase}")
                if event.strategy_id != self.strategy.strategy_id:
                    raise ValueError("v1 supports one strategy_id per backtest")
                if isinstance(event, TargetWeightsEvent):
                    for symbol, weight in event.targets:
                        self._signal_records.append(dict(
                            strategy_id=event.strategy_id, datetime=event.datetime,
                            symbol=symbol, signal_type="TARGET", target_weight=weight,
                        ))
                else:
                    self._signal_records.append(asdict(event))
                self.signals = len(self._signal_records)
                self.portfolio.update_signal(event)
                self._notify_order_updates()
            elif event.type == "ORDER":
                self.orders += 1
                self.execution_handler.execute_order(event)
            elif event.type == "FILL":
                if self.portfolio.update_fill(event):
                    self.fills += 1
                    self._notification_callback(self.strategy.on_fill, event)
                    self._notify_order_updates()
            else:
                raise ValueError(f"unknown event type: {event.type}")

    def _run_backtest(self):
        while self.data_handler.update_bars():
            self._drain_events()
            if self.config.heartbeat:
                time.sleep(self.config.heartbeat)
        for update in self.execution_handler.cancel_pending(self.data_handler.current_datetime):
            self.portfolio.apply_order_update(update)
            self._notify_order_updates()
        if not self.events.empty():
            raise ValueError("strategy callbacks must not enqueue events")
        # End-of-data cancellation releases reservations without adding a fake bar.
        final_snapshot = self.portfolio.all_holdings[-1]
        final_snapshot["reserved_cash"] = self.portfolio.reserved_cash
        final_snapshot["available_cash"] = self.portfolio.current_holdings["cash"] - self.portfolio.reserved_cash

    def _output_performance(self):
        equity = self.portfolio.create_equity_curve_dataframe()
        metrics = self.portfolio.output_summary_stats()
        metadata = {
            "engine_version": "0.1.0",
            "python_components": {"data": self.data_handler_cls.__name__,
                                  "strategy": self.strategy_cls.__name__,
                                  "portfolio": self.portfolio_cls.__name__,
                                  "execution": self.execution_handler_cls.__name__},
            "library_versions": {"pandas": pd.__version__, "numpy": np.__version__},
            "config": self.config.to_dict(), "strategy_params": self.strat_params_dict,
            "data": self.data_handler.metadata,
            "counts": {"signals": self.signals, "orders": self.orders, "fills": self.fills},
            "semantics": {
                "fill": ("next session open or cancellation, plus adverse slippage"
                         if self.config.alignment == "union" else "next common bar open plus adverse slippage"),
                "snapshot": "bar close after prior fills and new order submission",
                "initial_row": "first trading bar timestamp minus one nanosecond; not a market observation",
                "end": "cancel pending orders; value open positions at final close; no forced liquidation",
                "corporate_actions": "credit prior shares on event day before open, then split; "
                                     "cancel pending split orders; reject fractional shares",
                "account": "single-currency long-only cash; no borrow model",
            },
        }
        if self._contracts is not None:
            from importlib.metadata import version

            metadata["instruments"] = self._contracts.records
            metadata["library_versions"]["exchange_calendars"] = version("exchange-calendars")
        signal_columns = ["strategy_id", "symbol", "datetime", "signal_type", "strength"]
        if any("target_weight" in row for row in self._signal_records):
            signal_columns.append("target_weight")
        return BacktestResult(
            equity.copy(), pd.DataFrame(self.portfolio.all_positions).set_index("datetime"),
            self.portfolio.orders_dataframe(),
            pd.DataFrame(self.portfolio.fills, columns=["fill_id", "order_id", "strategy_id", "timeindex",
                         "symbol", "exchange", "quantity", "direction", "fill_price", "commission"]),
            pd.DataFrame(self._signal_records, columns=signal_columns),
            pd.DataFrame(self._update_records, columns=["order_id", "symbol", "datetime", "status", "reason"]),
            metrics, metadata,
            pd.DataFrame(self._action_records, columns=["datetime", "symbol", "shares_before",
                         "shares_after", "div_cash", "split_factor", "cash_credit"]),
            rebalances=pd.DataFrame([asdict(row) for row in getattr(self.portfolio, "rebalances", [])]),
            session_status=pd.DataFrame(getattr(self.data_handler, "session_records", [])),
        )

    def simulate_trading(self):
        if self._has_run:
            raise RuntimeError("Backtest instances are single-use; create a new one for each run")
        self._has_run = True
        self._run_backtest()
        return self._output_performance()
