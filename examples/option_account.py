"""One synthetic covered call, assigned Friday and delivered Monday."""
from datetime import date
import json

from quant_engine.accounts.equity import Policy, Session
from quant_engine.accounts.options import EuropeanSeries, OptionBook, reconcile_option, replay_option
from quant_engine.event import OrderEvent


def covered():
    days = [date(2024, 3, d) for d in (11, 12, 13, 14, 15, 18)]
    sessions = [Session(d, {"ABC": p}, {"ABC": c}) for d, p, c in
                zip(days, (99, 99, 100, 101, 102, 109), (99, 100, 101, 103, 110, 108), strict=True)]
    series = EuropeanSeries(symbol="ABC100C", underlying="ABC", kind="call", strike=100, multiplier=100,
                            expiry=days[4], settlement=days[5], delivery="physical")
    return OptionBook(series=series, sessions=sessions, capital=15000, premium=3,
                      opening=OrderEvent("option", "covered", series.symbol, days[0], "MKT", 1, "SELL"),
                      hedges=(OrderEvent("hedge", "covered", "ABC", days[1], "MKT", 100, "BUY"),),
                      entry_fee=1, settlement_fee=2, policy=Policy(per_share="0.01"),
                      marks={days[1]: 3, days[2]: 4, days[3]: 5})


def check():
    scenario = covered()
    rows = replay_option(scenario)
    reconcile_option(rows, scenario)
    if [r.nav for r in rows] != [14999, 14998, 15098, 15298, 15296]:
        raise ArithmeticError("Covered call NAV mismatch")
    return rows


if __name__ == "__main__":
    print(json.dumps([dict(day=r.day, cash=r.cash, shares=r.shares, contracts=r.contracts,
                           decision=r.decision, pending_shares=r.pending.shares, nav=r.nav)
                      for r in check()], default=str, indent=2))
