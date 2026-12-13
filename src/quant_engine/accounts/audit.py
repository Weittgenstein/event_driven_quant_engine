"""Rebuild USD balances from executions with rational arithmetic and independent marks."""

from decimal import localcontext
from fractions import Fraction
from math import ceil

from .common import ZERO, check, dollars
from .equity import Policy, _schedule, replay_equities


def _interest(principal, rate, days):
    cents = Fraction(principal) * Fraction(rate) * days * 100 / 365
    return Fraction(int(cents + Fraction(1, 2)), 100)


def reconcile_equities(statements, sessions, orders, *, capital, policy=Policy()):
    """Check deterministic routing, then audit financing, trades and balances independently."""
    with localcontext() as ctx:
        ctx.prec = 96
        sessions, orders, statements = tuple(sessions), tuple(orders), tuple(statements)
        expected = replay_equities(sessions, orders, capital=capital, policy=policy)
        for row, ref in zip(statements, expected, strict=True):
            check(row.updates == ref.updates and row.fills == ref.fills, "order replay")
        _rebuild(statements, sessions, orders, dollars(capital), policy)
    return True


def _rebuild(statements, sessions, orders, capital, policy):
    cash = Fraction(capital)
    holdings = {}
    previous = None
    forced = False
    for row, (session, _) in zip(statements, _schedule(sessions, orders), strict=True):
        check(row.day == session.day, "session")
        interest = borrow = Fraction(0)
        if previous:
            days = (session.day - previous.day).days
            short = sum(-q * previous.closes[s] for s, q in holdings.items() if q < 0)
            interest = _interest(max(0, Fraction(short) - cash), policy.debit_rate, days)
            borrow = _interest(short, policy.borrow_rate, days)
        check((row.interest, row.borrow_fee) == (interest, borrow), "financing")
        cash -= interest + borrow

        if forced:
            required = {s: -q for s, q in holdings.items() if q and s in session.opens}
            check(len(row.fills) == len(required) and
                  {f.order.symbol: f.signed for f in row.fills} == required, "forced quantities")
        fees = ZERO
        for fill in row.fills:
            order = fill.order
            s = order.symbol
            check(order.order_id.startswith("forced-") == forced, "forced order")
            check(fill.day == session.day and order.datetime.date() < fill.day and
                  fill.price == session.opens[s], "open")
            check(fill.fee == max(policy.minimum, policy.per_share * fill.quantity), "commission")
            fees += fill.fee
            holdings[s] = holdings.get(s, 0) + fill.signed
            cash -= Fraction(fill.price) * fill.signed + Fraction(fill.fee)
        positions = tuple(sorted((s, q) for s, q in holdings.items() if q))
        check(row.positions == positions and row.commissions == fees, "inventory or fees")
        values = [Fraction(session.closes[s]) * q for s, q in positions]
        gross, net = sum(map(abs, values)), sum(values)
        short = Fraction(gross - net, 2)
        nav = cash + net
        initial = Fraction(ceil(gross * Fraction(policy.initial) * 100), 100)
        maintenance = Fraction(ceil(gross * Fraction(policy.maintenance) * 100), 100)
        deficit = max(0, maintenance - nav)
        forced = bool(deficit or (forced and positions) or
                      any(q < -session.short_limits.get(s, 0) for s, q in positions))
        b = row.balance
        check((b.cash, b.long_value, b.short_value, b.nav, b.debit, b.initial, b.maintenance, b.deficit)
              == (cash, net + short, short, nav, max(0, short - cash), initial, maintenance, deficit),
              "balance")
        check(row.liquidating == forced and row.available == nav - initial - Fraction(row.reserved),
              "risk state")
        check(row.reserved == sum(u.reserved for u in row.updates if u.status == "SUBMITTED"),
              "reservation")
        previous = session
