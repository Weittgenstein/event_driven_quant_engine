"""Opt-in daily USD equity replay with cash loans, stock loans and forced exits."""

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP, localcontext
from types import MappingProxyType
from typing import Mapping

import pandas as pd

from ..datasets.models import identifier, price, session_date
from ..event import OrderEvent
from .common import CENT, ZERO, Execution, dollars, validate_order


def _label(day):
    return pd.Timestamp(day, tz="UTC")


@dataclass(frozen=True)
class Session:
    """One complete daily mark vector. Missing opens block execution for that symbol."""

    day: date
    opens: Mapping[str, Decimal]
    closes: Mapping[str, Decimal]
    short_limits: Mapping[str, int] = field(default_factory=dict)

    def __post_init__(self):
        session_date(self.day)
        for key in ("opens", "closes"):
            quotes = {identifier(s): price(dollars(p)) for s, p in getattr(self, key).items()}
            object.__setattr__(self, key, MappingProxyType(quotes))
        if not self.closes or not self.opens.keys() <= self.closes.keys():
            raise ValueError("Require closing marks for all symbols")
        limits = dict(self.short_limits)
        if not limits.keys() <= self.closes.keys() or any(type(n) is not int or n < 0 for n in limits.values()):
            raise ValueError("Invalid short limits")
        object.__setattr__(self, "short_limits", MappingProxyType(limits))


@dataclass(frozen=True)
class Policy:
    """Synthetic house terms, constant over the supplied history."""

    initial: Decimal = Decimal(1)
    maintenance: Decimal = ZERO
    debit_rate: Decimal = ZERO
    borrow_rate: Decimal = ZERO
    per_share: Decimal = ZERO
    minimum: Decimal = ZERO

    def __post_init__(self):
        for key in ("initial", "maintenance", "debit_rate", "borrow_rate"):
            object.__setattr__(self, key, price(getattr(self, key), allow_zero=True))
        for key in ("per_share", "minimum"):
            object.__setattr__(self, key, dollars(getattr(self, key)))
        if not 0 < self.initial <= 1 or self.maintenance > self.initial:
            raise ValueError("Require 0 <= maintenance <= initial <= 1 and positive initial")

    def commission(self, quantity):
        return max(self.minimum, quantity * self.per_share)


@dataclass(frozen=True)
class Balance:
    cash: Decimal
    long_value: Decimal
    short_value: Decimal
    debit: Decimal
    nav: Decimal
    initial: Decimal
    maintenance: Decimal
    deficit: Decimal


@dataclass(frozen=True)
class OrderState:
    order: OrderEvent
    status: str
    filled: int = 0
    paid: Decimal = ZERO
    reserved: Decimal = ZERO
    reason: str = ""


@dataclass(frozen=True)
class EquityStatement:
    day: date
    updates: tuple[OrderState, ...]
    fills: tuple[Execution, ...]
    interest: Decimal
    borrow_fee: Decimal
    commissions: Decimal
    positions: tuple[tuple[str, int], ...]
    balance: Balance
    reserved: Decimal
    available: Decimal
    liquidating: bool


def _balance(cash, positions, marks, policy):
    long = sum((q * marks[s] for s, q in positions.items() if q > 0), ZERO)
    short = sum((-q * marks[s] for s, q in positions.items() if q < 0), ZERO)
    gross = long + short
    nav = cash + long - short
    initial = (gross * policy.initial).quantize(CENT, ROUND_CEILING)
    maintenance = (gross * policy.maintenance).quantize(CENT, ROUND_CEILING)
    return Balance(cash, long, short, max(ZERO, short - cash), nav, initial, maintenance,
                   max(ZERO, maintenance - nav))


def _charge(amount, annual, days):
    return (amount * annual * days / 365).quantize(CENT, ROUND_HALF_UP)


def _forced(symbol, quantity, previous):
    return OrderEvent(f"forced-{previous.day}-{symbol}", "liquidation", symbol, _label(previous.day),
                      "MKT", abs(quantity), "SELL" if quantity > 0 else "BUY")


class _Account:
    def __init__(self, capital, policy):
        self.policy = policy
        self.cash = capital
        self.positions = {}
        self.pending = {}
        self.previous = None

    def _update(self, state):
        key = state.order.order_id
        if state.status == "SUBMITTED":
            self.pending[key] = state
        else:
            self.pending.pop(key, None)
        self.updates.append(state)

    def _reserved(self, exclude=None):
        return sum((v.reserved for k, v in self.pending.items() if k != exclude), ZERO)

    def _risk(self, order, marks, limits):
        symbol = order.symbol
        if symbol not in marks:
            return ZERO, "unknown symbol"
        old = self.positions.get(symbol, 0)
        new = old + (order.quantity if order.direction == "BUY" else -order.quantity)
        if new < min(old, 0) and -new > limits.get(symbol, 0):
            return ZERO, "stock loan unavailable"
        before = _balance(self.cash, self.positions, marks, self.policy)
        after = _balance(self.cash, {**self.positions, symbol: new}, marks, self.policy)
        fee = self.policy.commission(order.quantity)
        reserve = max(ZERO, after.initial - before.initial + fee)
        if before.nav - self._reserved(order.order_id) < after.initial + fee:
            # Permit strictly risk-reducing exits through a gap.
            if self.policy.initial == 1 or abs(new) >= abs(old) or old * new < 0:
                return ZERO, "initial margin"
        return reserve, ""

    def _submit(self, order, session, liquidating):
        if liquidating:
            reason = "liquidation"
        elif any(s.order.symbol == order.symbol for s in self.pending.values()):
            reason = "symbol pending"
        else:
            reserve, reason = self._risk(order, session.closes, session.short_limits)
        if reason:
            self._update(OrderState(order, "REJECTED", reason=reason))
        else:
            self._update(OrderState(order, "SUBMITTED", reserved=reserve))

    def _fill(self, state, session):
        order = state.order
        value = session.opens[order.symbol]
        fee = self.policy.commission(order.quantity)
        fill = Execution(session.day, order, 1, order.quantity, value, fee)
        self.cash -= fill.signed * value + fee
        self.positions[order.symbol] = self.positions.get(order.symbol, 0) + fill.signed
        self.fills.append(fill)
        self._update(replace(state, status="FILLED", filled=order.quantity, paid=fee, reserved=ZERO))

    def _open(self, session, previous_session):
        if self.previous.liquidating:
            for symbol, qty in sorted(self.positions.items()):
                if qty and symbol in session.opens:
                    order = _forced(symbol, qty, self.previous)
                    self._fill(OrderState(order, "SUBMITTED"), session)
            return
        marks = {**previous_session.closes, **session.opens}
        for state in list(self.pending.values()):
            order = state.order
            if order.symbol not in session.opens:
                self._update(replace(state, status="CANCELLED", reserved=ZERO, reason="no open"))
                continue
            _, reason = self._risk(order, marks, session.short_limits)
            if reason:
                self._update(replace(state, status="REJECTED", reserved=ZERO, reason=reason))
            else:
                self._fill(state, session)

    def step(self, session, previous_session, commands):
        self.updates, self.fills = [], []
        interest = borrow = ZERO
        if self.previous:
            last = self.previous.balance
            days = (session.day - previous_session.day).days
            interest = _charge(last.debit, self.policy.debit_rate, days)
            borrow = _charge(last.short_value, self.policy.borrow_rate, days)
            self.cash -= interest + borrow
            self._open(session, previous_session)
        balance = _balance(self.cash, self.positions, session.closes, self.policy)
        recalled = any(-q > session.short_limits.get(s, 0) for s, q in self.positions.items())
        liquidating = bool(balance.deficit or recalled or
                           (self.previous and self.previous.liquidating and any(self.positions.values())))
        for order in commands:
            self._submit(order, session, liquidating)
        reserved = self._reserved()
        self.previous = EquityStatement(
            session.day, tuple(self.updates), tuple(self.fills), interest, borrow,
            sum((f.fee for f in self.fills), ZERO),
            tuple(sorted((s, q) for s, q in self.positions.items() if q)), balance, reserved,
            balance.nav - balance.initial - reserved, liquidating)
        return self.previous


def _schedule(sessions, orders):
    previous = None
    timeline = {}
    for session in sessions:
        if previous and (session.day <= previous.day or session.closes.keys() != previous.closes.keys()):
            raise ValueError("Expected increasing sessions with the same closing symbols")
        timeline[_label(session.day)] = session, []
        previous = session
    if not timeline:
        raise ValueError("Expected at least one session")
    seen = set()
    for order in orders:
        validate_order(order)
        if order.datetime not in timeline:
            raise ValueError("Use a supplied close label")
        if order.order_id in seen or order.order_id.startswith("forced-"):
            raise ValueError("Duplicate or reserved order ID")
        seen.add(order.order_id)
        timeline[order.datetime][1].append(order)
    return timeline.values()


def replay_equities(sessions, orders, *, capital, policy=Policy()) -> tuple[EquityStatement, ...]:
    """Submit at UTC date labels, recheck funding and locates at subsequent raw opens."""
    with localcontext() as ctx:
        ctx.prec = 96
        account = _Account(price(dollars(capital)), policy)
        results = []
        previous = None
        for session, commands in _schedule(sessions, orders):
            results.append(account.step(session, previous, commands))
            previous = session
        return tuple(results)
