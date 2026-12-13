"""Compare concurrent and linked two-leg fills when the second leg cannot trade."""
from dataclasses import asdict
from datetime import date
import json

from quant_engine.accounts.audit import reconcile_equities
from quant_engine.accounts.equity import Policy, Session, replay_equities
from quant_engine.accounts.groups import OrderGroup
from quant_engine.event import OrderEvent


def scenario(mode):
    sessions = [Session(date(2024, 3, d), quotes, {"A": 10, "B": 20}, {"B": 10}, capacity)
                for d, quotes, capacity in [
                    (4, {"A": 10, "B": 20}, {}),
                    (5, {"A": 10, "B": 20}, {"A": 6, "B": 2}),
                    (6, {"A": 11}, {}),
                    (7, {"A": 10}, {}),
                ]]
    first = OrderEvent("long", "spread", "A", "2024-03-04", "MKT", 10, "BUY")
    second = OrderEvent("hedge", "spread", "B", "2024-03-04", "MKT", 5, "SELL")
    group = OrderGroup("spread", first, second, mode)
    return dict(sessions=sessions, orders=[group], capital=500, policy=Policy(minimum=1))


def check(mode):
    case = scenario(mode)
    rows = replay_equities(**case)
    reconcile_equities(rows, **case)
    return rows


if __name__ == "__main__":
    print(json.dumps({m: [asdict(row) for row in check(m)] for m in ("pair", "linked")},
                     default=str, indent=2))
