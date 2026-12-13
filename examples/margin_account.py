"""Weekend loan accrual, short squeeze and a delayed forced cover on synthetic marks."""
from dataclasses import asdict
from datetime import date
import json

from quant_engine.accounts.audit import reconcile_equities
from quant_engine.accounts.equity import Policy, Session, replay_equities
from quant_engine.event import OrderEvent


def stress():
    def session(day, long, short, end_long, end_short):
        opens = {"A": long}
        if short:
            opens["B"] = short
        return Session(date(2024, 3, day), opens, {"A": end_long, "B": end_short}, {"B": 50})

    sessions = [session(7, 100, 100, 100, 100), session(8, 100, 100, 100, 100),
                session(11, 100, 100, 70, 150), session(12, 68, None, 65, 140),
                session(13, 65, 160, 65, 160)]
    orders = [OrderEvent("long", "stress", "A", "2024-03-07", "MKT", 120, "BUY"),
              OrderEvent("short", "stress", "B", "2024-03-07", "MKT", 50, "SELL")]
    policy = Policy(initial="0.50", maintenance="0.30", debit_rate="0.073", borrow_rate="0.0365", minimum=1)
    return dict(sessions=sessions, orders=orders, capital=10000, policy=policy)


def check():
    scenario = stress()
    rows = replay_equities(**scenario)
    reconcile_equities(rows, **scenario)
    return rows


if __name__ == "__main__":
    print(json.dumps([asdict(row) for row in check()], indent=2, default=str))
