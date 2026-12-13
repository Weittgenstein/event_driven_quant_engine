"""Dated instrument terms and their use by the daily equity cash account."""

from bisect import bisect_right
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import Decimal, localcontext
from functools import lru_cache
import json
from pathlib import Path
import re
from types import MappingProxyType

import pandas as pd

from .datasets.calendar import US_EXCHANGES, expected_sessions
from .datasets.models import identifier, price, session_date
from .fundamentals.statements import _instant
from .universe.membership import session_label


@dataclass(frozen=True, kw_only=True)
class Contract:
    """A complete version of one equity or one expiring futures contract."""

    instrument_id: str
    asset_type: str
    venue: str
    calendar: str
    settlement_currency: str
    multiplier: Decimal
    tick_size: Decimal
    lot_size: int
    effective: date
    published_at: pd.Timestamp
    available_at: pd.Timestamp
    source: str
    revision: str
    expiry: date | None = None

    def __post_init__(self):
        for value in (self.instrument_id, self.venue, self.calendar):
            identifier(value)
        if not isinstance(self.settlement_currency, str) or not re.fullmatch(
                r"[A-Z]{3}", self.settlement_currency):
            raise ValueError("Expected a three-letter settlement currency")
        for key in ("multiplier", "tick_size"):
            object.__setattr__(self, key, price(getattr(self, key)))
        if type(self.lot_size) is not int or self.lot_size <= 0:
            raise ValueError("Expected a positive integer lot_size")
        session_date(self.effective)
        if self.asset_type == "equity":
            if self.expiry is not None or self.multiplier != 1:
                raise ValueError("An equity must have unit multiplier and no expiry")
        elif self.asset_type == "future":
            if self.expiry is None or session_date(self.expiry) < self.effective:
                raise ValueError("Expected individual future with expiry on or after effective")
        else:
            raise ValueError("Expected equity or individual future")
        for key in ("published_at", "available_at"):
            object.__setattr__(self, key, _instant(getattr(self, key)))
        if any(not isinstance(v, str) or not v.strip() for v in (self.source, self.revision)):
            raise ValueError("Expected contract source and revision")

    @property
    def tick_value(self):
        """Settlement currency per tick per contract."""
        with localcontext() as ctx:
            ctx.prec = 64  # Two inputs with up to 20 integer and 12 fractional digits each.
            return self.multiplier * self.tick_size

    @property
    def first(self):
        known = max(self.published_at, self.available_at).date()
        return max(self.effective, known + timedelta(days=1))

    def to_dict(self):
        row = asdict(self)
        for key in ("effective", "published_at", "available_at", "expiry"):
            if row[key] is not None:
                row[key] = row[key].isoformat()
        for key in ("multiplier", "tick_size"):
            row[key] = str(row[key])
        return row


class InstrumentRegistry:
    """Index only changes to the winning (effective, publication) pair per ID."""

    def __init__(self, contracts):
        self._history = {}
        seen = set()
        for row in sorted(contracts, key=lambda c: (c.first, c.effective, c.published_at)):
            uid = row.instrument_id
            key = (uid, row.effective, row.published_at)
            if key in seen:
                raise ValueError(f"{uid}: ambiguous contract revision")
            seen.add(key)
            history = self._history.setdefault(uid, [])
            if history:
                prev = history[-1]
                if (prev.asset_type, prev.expiry) != (row.asset_type, row.expiry):
                    raise ValueError(f"{uid}: instrument ID cannot change asset type or expiry")
                if (row.effective, row.published_at) < (prev.effective, prev.published_at):
                    continue  # A late correction to superseded terms.
            history.append(row)
        if not self._history:
            raise ValueError("Expected at least one contract")

    @classmethod
    def read(cls, path):
        rows = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError("Expected a JSON array of contracts")
        contracts = []
        for i, row in enumerate(rows, 1):
            try:
                row["effective"] = date.fromisoformat(row["effective"])
                if row.get("expiry") is not None:
                    row["expiry"] = date.fromisoformat(row["expiry"])
                contracts.append(Contract(**row))
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"Invalid contract row {i}: {exc}") from exc
        return cls(contracts)

    def as_of(self, instrument_id, day) -> Contract:
        """Resolve before the session opens, including the expiry date."""
        if type(day) is not date:
            day = session_label(day).date()
        history = self._history.get(instrument_id, ())
        index = bisect_right(history, day, key=lambda c: c.first)
        if not index:
            raise ValueError(f"{instrument_id}: no known effective contract on {day}")
        row = history[index - 1]
        if row.expiry is not None and day > row.expiry:
            raise ValueError(f"{instrument_id}: expired on {row.expiry}")
        return row


@lru_cache(maxsize=32)
def _sessions(calendar, year):
    return expected_sessions(calendar, date(year, 1, 1), date(year, 12, 31))


class EquityContracts:
    """Validate active terms before actions, matching or strategy callbacks."""

    def __init__(self, registry, config):
        if config.data_format != "standard":
            raise ValueError("Contract replay requires standard daily bars")
        self.registry = registry
        self.config = config
        self.current = MappingProxyType({})
        self.records = []

    def advance(self, stamp, observed):
        day = session_label(stamp).date()
        current = {}
        for uid in self.config.symbol_list:
            if uid not in observed and uid not in self.current:
                continue  # No bar or carried mark yet on a union timeline.
            row = self.registry.as_of(uid, day)
            if row.asset_type != "equity" or row.settlement_currency != "USD":
                raise ValueError(f"{uid}: cash account supports USD equities only")
            if row.venue not in US_EXCHANGES or row.calendar not in US_EXCHANGES:
                raise ValueError(f"{uid}: unsupported US equity venue or calendar")
            if self.config.lot_size % row.lot_size:
                raise ValueError(f"{uid}: configured lot_size must be a multiple of {row.lot_size}")
            if uid in observed and day not in _sessions(row.calendar, day.year):
                raise ValueError(f"{uid}: bar outside {row.calendar} calendar on {day}")
            if row != self.current.get(uid):
                self.records.append({"first_used": day.isoformat(), **row.to_dict()})
            current[uid] = row
        self.current = MappingProxyType(current)
        return self.current
