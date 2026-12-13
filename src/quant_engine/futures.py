"""Individual USD futures inputs. No order routing or account state."""

from bisect import bisect_left

from .datasets.calendar import FuturesCalendar
from .datasets.models import identifier
from .instruments import Contract, InstrumentRegistry


class FuturesChain:
    """One product, in expiry order, using terms fixed at each venue open."""

    def __init__(self, registry: InstrumentRegistry, calendar: FuturesCalendar, product: str):
        self.calendar = calendar
        self.product = identifier(product)
        self._contracts = {}
        for day, session in calendar.sessions.items():
            rows = registry.futures_at_open(product, day, session.opens_at)
            for row in rows:
                if (row.venue, row.calendar, row.settlement_currency) != (
                        calendar.venue, calendar.calendar, "USD"):
                    raise ValueError(f"{row.instrument_id}: expected matching USD venue and calendar")
                if row.last_trade not in calendar.sessions or row.final_settlement not in calendar.settlements:
                    raise ValueError(f"{row.instrument_id}: lifecycle outside supplied calendar")
            self._contracts[day] = rows

    def contracts_on(self, day) -> tuple[Contract, ...]:
        return self._contracts[self.calendar.session(day).day]

    def front(self, when, *, roll_sessions=0) -> Contract:
        """Skip the last N tradable sessions of each expiry, counting its last trade day."""
        if type(roll_sessions) is not int or roll_sessions < 0:
            raise ValueError("Expected nonnegative integer roll_sessions")
        day = self.calendar.session_at(when).day
        days = self.calendar.days
        threshold = bisect_left(days, day) + roll_sessions
        for row in self.contracts_on(day):
            if bisect_left(days, row.last_trade) >= threshold:
                return row
        raise ValueError(f"{self.product}: no eligible contract on {day}")
