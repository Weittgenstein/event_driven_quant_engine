"""Revise a partially filled order and cancel its remaining shares."""
from dataclasses import asdict
from datetime import date
import json

from quant_engine.accounts.audit import reconcile_equities
from quant_engine.accounts.equity import Amend, Cancel, Policy, Session, replay_equities
from quant_engine.event import OrderEvent


def partial():
    sessions = [Session(date(2024, 3, d), {"A": op}, {"A": close}, capacity={"A": limit})
                for d, op, close, limit in [(4, 10, 10, 0), (5, 10, 11, 3), (6, 12, 12, 4),
                                            (7, 11, 11, 2), (8, 10, 10, 10)]]
    orders = [OrderEvent("buy", "test", "A", "2024-03-04", "MKT", 10, "BUY"),
              Amend(date(2024, 3, 5), "buy", 1, 12), Cancel(date(2024, 3, 7), "buy", 2)]
    return dict(sessions=sessions, orders=orders, capital=200, policy=Policy(per_share=".20", minimum=1))


def check():
    scenario = partial()
    rows = replay_equities(**scenario)
    reconcile_equities(rows, **scenario)
    return rows


if __name__ == "__main__":
    print(json.dumps([asdict(row) for row in check()], indent=2, default=str))
