"""Roll two synthetic IDX contracts and verify the daily USD statements."""
from dataclasses import asdict
from datetime import date
import json

from examples.futures_inputs import demo_inputs
from quant_engine.accounts.clearing import clear_futures, reconcile_futures
from quant_engine.event import OrderEvent


def roll():
    inputs = demo_inputs()
    calendar = inputs.chain.calendar

    def order(key, day, symbol, direction):
        close = calendar.session(date(2024, 3, day)).closes_at
        return OrderEvent(key, "roll", symbol, close, "MKT", 2, direction)

    near, far = "IDXMAR24", "IDXJUN24"
    orders = (order("entry", 11, near, "BUY"), order("exit", 13, near, "SELL"),
              order("roll", 13, far, "BUY"), order("close", 14, far, "SELL"))
    opens = {date(2024, 3, 12): {near: 100}, date(2024, 3, 14): {near: 102, far: 112},
             date(2024, 3, 15): {far: "112.25"}}
    cutoffs = {date(2024, 3, d): f"2024-03-{d}T21:00Z" for d in range(12, 16)}
    return dict(inputs=inputs, orders=orders, opens=opens, cutoffs=cutoffs, capital=15000, fee=2)


def check():
    scenario = roll()
    rows = clear_futures(**scenario)
    reconcile_futures(rows, **scenario)
    if [r.cash for r in rows] != [15121, 15046, 15188, 15209]:
        raise ArithmeticError("Synthetic roll cash mismatch")
    return rows


if __name__ == "__main__":
    print(json.dumps([asdict(r) for r in check()], default=str, indent=2))
