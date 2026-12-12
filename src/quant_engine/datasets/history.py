"""Append-only security facts. Symbols on the research panel are stable IDs."""
from dataclasses import asdict, dataclass
from datetime import date
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

import numpy as np
import pandas as pd

from ..fundamentals.statements import _instant
from ..universe import UniverseChange
from ..universe.membership import session_label
from .models import identifier, session_date


@dataclass(frozen=True)
class Fact:
    security: str
    field: str
    value: str | float | bool | None
    effective: date
    published_at: pd.Timestamp
    available_at: pd.Timestamp
    source: str
    revision: str

    def __post_init__(self):
        identifier(self.security)
        session_date(self.effective)
        for key in ("published_at", "available_at"):
            object.__setattr__(self, key, _instant(getattr(self, key)))
        if not self.source or not self.revision:
            raise ValueError("Missing provenance")
        v = self.value
        if self.field == "ticker":
            identifier(v)
        elif self.field == "industry":
            if v is not None and (not isinstance(v, str) or not v.strip()):
                raise ValueError("Invalid industry")
        elif self.field == "member":
            if type(v) is not bool:
                raise ValueError("Expected membership boolean")
        elif self.field in ("shares", "delisting"):
            if v is not None and (type(v) not in (int, float) or not isfinite(v)
                                  or v < 0 or (self.field == "shares" and not v)):
                raise ValueError("Invalid shares or proceeds")
        else:
            raise ValueError("Unknown security field")

    @property
    def first(self):
        known = max(self.published_at, self.available_at).normalize() + pd.Timedelta(days=1)
        return max(session_label(self.effective), known)


class SecurityHistory:
    def __init__(self, facts):
        self.facts = tuple(sorted(facts, key=lambda x: (
            x.first, x.security, x.field, x.effective, x.published_at)))
        seen, exits = set(), {}
        for f in self.facts:
            key = (f.security, f.field, f.effective, f.published_at)
            if key in seen:
                raise ValueError("Ambiguous security revision")
            seen.add(key)
            if f.field == "delisting" and exits.setdefault(f.security, f.effective) != f.effective:
                raise ValueError("Multiple terminal dates")

    @classmethod
    def read(cls, path):
        rows = json.loads(Path(path).read_text())
        return cls(Fact(**dict(r, effective=date.fromisoformat(r["effective"]))) for r in rows)

    def _states(self, days):
        stream = iter(self.facts)
        event = next(stream, None)
        current = {}
        for day in days:
            while event and event.first <= day:
                state = current.setdefault(event.security, {})
                old = state.get(event.field)
                if old is None or (event.effective, event.published_at) > (old.effective, old.published_at):
                    state[event.field] = event
                event = next(stream, None)
            yield current

    def as_of(self, day):
        rows = {}
        active = set()
        for uid, state in next(self._states([session_label(day)])).items():
            values = {k: f.value for k, f in state.items()}
            values["delisted"] = "delisting" in state
            values["member"] = values.get("member", False) and not values["delisted"]
            ticker = values.get("ticker")
            if ticker and not values["delisted"]:
                if ticker in active:
                    raise ValueError("Ticker maps to multiple active identities")
                active.add(ticker)
            rows[uid] = values
        return rows

    def changes(self):
        """Emit only state transitions, including late announcements and corrections."""
        days = sorted({f.first for f in self.facts})
        previous = {}
        for day, states in zip(days, self._states(days)):
            for uid, info in states.items():
                exit_ = "delisting" in info
                member = not exit_ and "member" in info and info["member"].value
                if previous.get(uid, (False, False)) != (member, exit_):
                    # The effective boundary already excludes the information day.
                    # universe_masks adds one day to known_on at the open.
                    fact = info["delisting" if exit_ else "member"]
                    known_on = max(fact.available_at, fact.published_at).normalize()
                    yield UniverseChange(uid, day, known_on, member=member, delisted=exit_ or None)
                    previous[uid] = member, exit_

    def enrich(self, panel):
        """Apply splits strictly after the share count's raw, end-of-day basis."""
        days = panel.sessions
        close = panel.history("close", as_of=days[-1])
        ratios = panel.history("split_factor", as_of=days[-1])
        shares = close.copy() * np.nan
        industry = pd.DataFrame(None, index=close.index, columns=close.columns, dtype=object)
        factors = ratios.fillna(1).cumprod()
        gaps = ratios.isna().cumsum()
        for i, state in enumerate(self._states(days)):
            for j, uid in enumerate(panel.symbols):
                info = state.get(uid, {})
                if "delisting" in info:
                    continue
                if "industry" in info:
                    industry.iat[i, j] = info["industry"].value
                fact = info.get("shares")
                if fact and fact.value is not None:
                    basis = days.searchsorted(session_label(fact.effective), side="right") - 1
                    if basis >= 0 and gaps.iat[i, j] == gaps.iat[basis, j]:
                        shares.iat[i, j] = fact.value * factors.iat[i, j] / factors.iat[basis, j]
        cap = close * shares
        fields = dict(shares_outstanding=shares, market_cap=cap, industry=industry)
        if "fundamentals" in panel.metadata:
            for field, name in (("net_income_ttm", "pe_ttm"), ("equity", "price_to_book")):
                base = panel.history("fin_" + field, as_of=days[-1])
                fields[name] = cap / base.where(base > 0)
        digest = sha256(json.dumps([asdict(f) for f in self.facts], default=str).encode()).hexdigest()
        return panel._with_fields(fields, security_history=digest)
