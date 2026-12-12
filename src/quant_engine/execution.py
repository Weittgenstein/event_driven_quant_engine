"""Orders are submitted at a close and matched at the next common bar's open."""

from abc import ABC, abstractmethod

from .event import FillEvent, OrderUpdate


class ExecutionHandler(ABC):
    @abstractmethod
    def estimate_price(self, price, direction): ...

    @abstractmethod
    def calculate_commission(self, quantity): ...

    @abstractmethod
    def execute_order(self, event): ...

    @abstractmethod
    def on_market(self, event): ...

    @abstractmethod
    def cancel_pending(self, timestamp): ...


class SimulatedExecutionHandler(ExecutionHandler):
    def __init__(self, events, bars, portfolio, config):
        self.events = events
        self.bars = bars
        self.portfolio = portfolio
        self.config = config
        self.pending_orders = {}

    def estimate_price(self, price, direction):
        sign = 1 if direction == "BUY" else -1
        return float(price) * (1 + sign * self.config.slippage_bps / 10_000)

    def calculate_commission(self, quantity):
        return max(self.config.minimum_commission, quantity * self.config.commission_per_share)

    def execute_order(self, event):
        if event.type != "ORDER" or event.order_type != "MKT":
            raise ValueError("simulator supports market OrderEvent only")
        if event.order_id in self.pending_orders:
            raise ValueError("duplicate submitted order_id")
        if self.portfolio.order_status(event.order_id) != "SUBMITTED":
            raise ValueError("order must pass Portfolio checks before execution")
        self.pending_orders[event.order_id] = event

    def cancel_for_splits(self, timestamp, symbols):
        for order_id, order in list(self.pending_orders.items()):
            if order.symbol in symbols:
                del self.pending_orders[order_id]
                yield OrderUpdate(order, "CANCELLED", timestamp, "split: prior share basis")

    def on_market(self, event):
        # This generator intentionally yields one outcome at a time. Backtest books
        # each fill before requesting the next, so later orders see updated cash.
        for order_id, order in list(self.pending_orders.items()):
            if order.datetime >= event.datetime:
                continue
            if hasattr(self.bars, "open_blocker"):
                reason = self.bars.open_blocker(order.symbol, order.direction)
                if reason:
                    del self.pending_orders[order_id]
                    yield OrderUpdate(order, "CANCELLED", event.datetime, reason)
                    continue
            price = self.estimate_price(self.bars.get_latest_bar_value(order.symbol, "open"), order.direction)
            commission = self.calculate_commission(order.quantity)
            reason = self.portfolio.check_order(order, price, commission)
            del self.pending_orders[order_id]
            if reason:
                yield OrderUpdate(order, "REJECTED", event.datetime, reason)
            else:
                yield FillEvent(
                    f"fill-{order_id}", order_id, order.strategy_id, event.datetime,
                    order.symbol, "SIMULATED", order.quantity, order.direction, price, commission
                )

    def cancel_pending(self, timestamp):
        for order in list(self.pending_orders.values()):
            yield OrderUpdate(order, "CANCELLED", timestamp, "end_of_data: no future bar")
        self.pending_orders.clear()
