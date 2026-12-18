"""Single-currency cash portfolio; preserves the book's signal/fill/snapshot methods."""

from dataclasses import asdict, fields
from fractions import Fraction
from math import floor

import pandas as pd

from .allocation import plan_target_orders
from .allocation.turnover import RebalanceRecord
from .event import CorporateActionUpdate, OrderEvent, OrderUpdate, TargetWeightsEvent
from .performance import summary_stats


class Portfolio:
    def __init__(self, bars, events, config):
        self.bars = bars
        self.events = events
        self.config = config
        self.symbol_list = bars.symbol_list
        self.start_date = bars.first_trading_datetime - pd.Timedelta(nanoseconds=1)
        self.initial_capital = config.initial_capital
        self.current_positions = dict.fromkeys(self.symbol_list, 0)
        self._marks = dict.fromkeys(self.symbol_list, 0.0)
        self.current_holdings = self.construct_current_holdings()
        self.all_positions = self.construct_all_positions()
        self.all_holdings = self.construct_all_holdings()
        self._orders = {}
        self._reservations = {}
        self._fills_by_id = {}
        self.rebalances = []
        self._rebalance_by_order = {}
        self.fills = []
        self.order_updates = []
        self._next_order_id = 1
        self.execution_handler = None

    def construct_current_holdings(self):
        return {**dict.fromkeys(self.symbol_list, 0.0), "cash": self.initial_capital,
                "commission": 0.0, "total": self.initial_capital}

    def construct_all_positions(self):
        return [{"datetime": self.start_date, **self.current_positions}]

    def construct_all_holdings(self):
        return [{"datetime": self.start_date, **self.current_holdings,
                 "reserved_cash": 0.0, "available_cash": self.initial_capital}]

    @property
    def reserved_cash(self):
        return sum(self._reservations.values())

    def _revalue(self):
        for symbol in self.symbol_list:
            self.current_holdings[symbol] = self.current_positions[symbol] * self._marks[symbol]
        self.current_holdings["total"] = self.current_holdings["cash"] + sum(
            self.current_holdings[s] for s in self.symbol_list
        )

    def apply_corporate_actions(self, timestamp, actions):
        # Check every holding before mutating the account. Never round split shares.
        updates = []
        for symbol, (cash, factor) in actions.items():
            before = self.current_positions[symbol]
            after = before * Fraction(factor)
            if after.denominator != 1:
                raise ValueError(f"{symbol}: fractional shares after split on {timestamp}")
            updates.append(CorporateActionUpdate(
                timestamp, symbol, before, int(after), cash, factor, float(before * cash)
            ))
        for update in updates:
            self.current_holdings["cash"] += update.cash_credit
            self.current_positions[update.symbol] = update.shares_after
        return updates

    def mark_to_market(self, field="close"):
        for symbol in self.symbol_list:
            if self.config.alignment == "union" and symbol not in self.bars.observed:
                # Retain the last valuation only. Execution reads the raw open.
                continue
            self._marks[symbol] = self.bars.get_latest_bar_value(symbol, field)
        self._revalue()

    def update_timeindex(self, event):
        if event.datetime <= self.all_holdings[-1]["datetime"]:
            raise ValueError("snapshot timestamps must be strictly increasing")
        self.mark_to_market("close")
        self.all_positions.append({"datetime": event.datetime, **self.current_positions})
        self.all_holdings.append({
            "datetime": event.datetime, **self.current_holdings,
            "reserved_cash": self.reserved_cash,
            "available_cash": self.current_holdings["cash"] - self.reserved_cash,
        })

    def order_status(self, order_id):
        return self._orders[order_id]["status"]

    def _record_update(self, update):
        row = self._orders.setdefault(update.order.order_id, asdict(update.order))
        row.update(status=update.status, updated_at=update.datetime, reason=update.reason)
        if update.status != "SUBMITTED":
            self._reservations.pop(update.order.order_id, None)
        self.order_updates.append(update)

    def apply_order_update(self, update):
        if update.status not in {"REJECTED", "CANCELLED"}:
            raise ValueError("external updates may only reject or cancel pending orders")
        if self.order_status(update.order.order_id) != "SUBMITTED":
            raise ValueError("cannot terminate an order that is not pending")
        self._record_update(update)

    def pop_order_updates(self):
        updates, self.order_updates = self.order_updates, []
        return updates

    def check_order(self, order, price, commission):
        """Run at submission and again at next-open fill (gaps may cause rejection)."""
        if order.symbol not in self.current_positions:
            return "unknown symbol"
        quantity = self.current_positions[order.symbol]
        # A split can leave an odd lot. EXIT may still liquidate it in full.
        if order.quantity % self.config.lot_size and not (
            order.direction == "SELL" and order.quantity == quantity
        ):
            return "quantity violates lot_size"
        other_reserved = self.reserved_cash - self._reservations.get(order.order_id, 0.0)
        if order.direction == "SELL":
            if order.quantity > quantity:
                return "short selling is not supported in cash-only v1"
            if self.current_holdings["cash"] + price * order.quantity - commission < other_reserved - 1e-8:
                return "insufficient cash to cover sell commission and reservations"
            return ""
        if price * order.quantity + commission > self.current_holdings["cash"] - other_reserved + 1e-8:
            return "insufficient available cash at proposed execution price"
        # Account equity after trading at proposed price, with existing positions
        # valued at current marks. The new shares are valued at that same mark.
        equity_after = self.current_holdings["total"] - commission - order.quantity * (price - self._marks[order.symbol])
        projected_value = (quantity + order.quantity) * self._marks[order.symbol]
        if equity_after <= 0 or projected_value > self.config.max_position_weight * equity_after + 1e-8:
            return "max_position_weight exceeded"
        return ""

    def generate_naive_order(self, signal):
        """Original method name retained; quantity now respects strength and lot size."""
        if signal.symbol not in self.current_positions:
            raise ValueError(f"unknown signal symbol: {signal.symbol}")
        if signal.datetime != self.bars.current_datetime:
            raise ValueError("signal timestamp must equal current simulated bar")
        if any(r["symbol"] == signal.symbol and r["status"] == "SUBMITTED" for r in self._orders.values()):
            return None
        current = self.current_positions[signal.symbol]
        if signal.signal_type == "EXIT":
            if current == 0:
                return None
            quantity, direction = current, "SELL"
        else:
            if signal.signal_type == "LONG" and current > 0:
                return None
            quantity = floor(self.config.base_quantity * signal.strength / self.config.lot_size) * self.config.lot_size
            if quantity == 0:
                raise ValueError("signal strength produces zero quantity after lot rounding")
            direction = "BUY" if signal.signal_type == "LONG" else "SELL"
        return self._new_order(signal, signal.symbol, quantity, direction)

    def _new_order(self, signal, symbol, quantity, direction):
        order = OrderEvent(
            f"order-{self._next_order_id:06d}", signal.strategy_id, symbol,
            signal.datetime, "MKT", quantity, direction
        )
        self._next_order_id += 1
        return order

    def update_signal(self, event):
        if not self.bars.trading_enabled:
            raise ValueError("trading signals during warmup are not allowed")
        if isinstance(event, TargetWeightsEvent):
            self._submit_targets(event)
            return
        order = self.generate_naive_order(event)
        if order is None:
            return
        if hasattr(self.bars, "close_blocker"):
            reason = self.bars.close_blocker(order.symbol, order.direction)
            if reason:
                self._record_update(OrderUpdate(order, "REJECTED", event.datetime, reason))
                return
        price = self.execution_handler.estimate_price(self._marks[order.symbol], order.direction)
        fee = self.execution_handler.calculate_commission(order.quantity)
        reason = "short signals are not supported in cash-only v1" if event.signal_type == "SHORT" else self.check_order(order, price, fee)
        if reason:
            self._record_update(OrderUpdate(order, "REJECTED", event.datetime, reason))
            return
        self._submit(order, price * order.quantity + fee if order.direction == "BUY" else 0)

    def _submit_targets(self, event):
        if event.datetime != self.bars.current_datetime:
            raise ValueError("target timestamp must equal current simulated bar")
        pending = {r["symbol"] for r in self._orders.values() if r["status"] == "SUBMITTED"}
        if self.config.alignment == "union":
            for symbol, weight in event.targets:
                if symbol in self.current_positions:
                    target = weight * self.current_holdings["total"]
                    direction = "BUY" if target > self.current_holdings[symbol] else "SELL"
                    if self.bars.close_blocker(symbol, direction):
                        pending.add(symbol)
        available = self.current_holdings["cash"] - self.reserved_cash
        trades = plan_target_orders(
            dict(event.targets), positions=self.current_positions, marks=self._marks,
            equity=self.current_holdings["total"], available_cash=available, pending=pending,
            config=self.config, execution=self.execution_handler,
        )
        batch = RebalanceRecord.from_plan(event, self.current_holdings, self._marks, trades)
        self.rebalances.append(batch)
        for trade in trades:
            order = self._new_order(event, trade.symbol, trade.quantity, trade.direction)
            self._rebalance_by_order[order.order_id] = batch
            # Reserve only cash already on hand. A purchase relying on sale
            # proceeds must pass the ordinary cash check at the actual open.
            reserve = min(max(0.0, available), max(0.0, -trade.cash_change))
            available -= reserve
            self._submit(order, reserve)

    def _submit(self, order, reserve):
        if reserve:
            self._reservations[order.order_id] = reserve
        self._record_update(OrderUpdate(order, "SUBMITTED", order.datetime))
        self.events.put(order)

    def update_positions_from_fill(self, fill):
        sign = 1 if fill.direction == "BUY" else -1
        self.current_positions[fill.symbol] += sign * fill.quantity

    def update_holdings_from_fill(self, fill):
        sign = 1 if fill.direction == "BUY" else -1
        self.current_holdings["cash"] -= sign * fill.fill_price * fill.quantity + fill.commission
        self.current_holdings["commission"] += fill.commission
        # Slippage affects cash. Keep the opening marks for every order at this open.
        self._revalue()

    def update_fill(self, event):
        if event.fill_id in self._fills_by_id:
            if self._fills_by_id[event.fill_id] != event:
                raise ValueError("conflicting duplicate fill_id")
            return False
        if event.order_id not in self._orders:
            raise ValueError("fill refers to unknown order")
        record = self._orders[event.order_id]
        if record["status"] != "SUBMITTED":
            raise ValueError("fill refers to a terminal order")
        for field in ("symbol", "quantity", "direction", "strategy_id"):
            if getattr(event, field) != record[field]:
                raise ValueError("fill must exactly match order; partial fills are not supported")
        if event.timeindex <= record["datetime"] or event.timeindex != self.bars.current_datetime:
            raise ValueError("fill must be at a later, currently published bar")
        order = OrderEvent(**{field.name: record[field.name] for field in fields(OrderEvent)})
        reason = self.check_order(order, event.fill_price, event.commission)
        if reason:
            raise ValueError(f"invalid fill: {reason}")
        batch = self._rebalance_by_order.get(event.order_id)
        if batch is not None:
            batch.record_fill(event, self.bars.get_latest_bar_value(event.symbol, "open"))
        self.update_positions_from_fill(event)
        self.update_holdings_from_fill(event)
        self._fills_by_id[event.fill_id] = event
        self.fills.append(asdict(event))
        self._record_update(OrderUpdate(order, "FILLED", event.timeindex))
        return True

    def create_equity_curve_dataframe(self):
        curve = pd.DataFrame(self.all_holdings).set_index("datetime")
        curve["returns"] = curve.total.pct_change(fill_method=None).fillna(0.0)
        curve["equity_curve"] = curve.total / self.initial_capital
        curve["drawdown"] = 1.0 - curve.equity_curve / curve.equity_curve.cummax()
        self.equity_curve = curve
        return curve

    def output_summary_stats(self):
        return summary_stats(self.equity_curve, self.config.periods_per_year)

    def orders_dataframe(self):
        columns = ["order_id", "strategy_id", "symbol", "datetime", "order_type", "quantity",
                   "direction", "status", "updated_at", "reason"]
        return pd.DataFrame(list(self._orders.values()), columns=columns)
