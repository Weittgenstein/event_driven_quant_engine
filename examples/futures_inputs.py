"""Synthetic IDX calendar, contract selection and clearing inputs."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
import json
from pathlib import Path
import platform
from zoneinfo import ZoneInfo

import pandas as pd

from quant_engine.datasets.calendar import FuturesCalendar, TradingSession
from quant_engine.futures import FuturesChain, FuturesInputs, variation_margin
from quant_engine.instruments import InstrumentRegistry


TERMS = Path(__file__).with_name("data") / "instruments.json"


def demo_calendar():
    zone = ZoneInfo("America/Chicago")
    holidays = {date(2024, 3, 29), date(2024, 5, 27), date(2024, 6, 19)}
    early = {date(2024, 3, 28), date(2024, 5, 24), date(2024, 6, 18)}
    sessions, settlements = [], {}
    for day in pd.bdate_range("2024-03-07", "2024-06-24").date:
        if day in holidays:
            continue
        opens = datetime.combine(day - timedelta(days=1), time(17), zone)
        closes = datetime.combine(day, time(12 if day in early else 16), zone)
        sessions.append(TradingSession(day, opens, closes))
        settlements[day] = closes - timedelta(minutes=30)
    return FuturesCalendar("XCME", "INDEX_FUT", zone.key, sessions, settlements)


def demo_chain():
    return FuturesChain(InstrumentRegistry.read(TERMS), demo_calendar(), "IDX")


def demo_inputs():
    return FuturesInputs.read(demo_chain(), TERMS.with_name("futures.json"))


def check():
    inputs = demo_inputs()
    chain = inputs.chain
    selections = []
    for when in ("2024-03-13T22:00Z", "2024-03-14T22:00Z"):
        day = chain.calendar.session_at(when).day
        uid = chain.front(when).instrument_id
        margin = inputs.margin(uid, day)
        selections.append(dict(open=when, day=day, instrument_id=uid, initial=margin.initial,
                               maintenance=margin.maintenance, margin_revision=margin.revision))

    cutoffs = {date(2024, 3, d): f"2024-03-{d}T21:00Z" for d in (12, 13, 14, 18)}
    expected = {2: ("125", "-75", "150", "-25"), -3: ("-187.50", "112.50", "-225", "37.50")}
    schedules = []
    for size, reference in expected.items():
        flows = variation_margin(inputs, "IDXMAR24", entry_day=date(2024, 3, 12),
                                 entry_price=100, quantity=size, cutoffs=cutoffs)
        error = max(abs(f.amount - Decimal(v)) for f, v in zip(flows, reference, strict=True))
        if error:
            raise ArithmeticError(f"Variation margin mismatch of USD {error}")
        rows = [dict(day=f.settlement.day, kind=f.settlement.kind, as_of=f.as_of.isoformat(),
                     basis=f.basis, price=f.settlement.price, revision=f.settlement.revision,
                     amount=f.amount) for f in flows]
        schedules.append(dict(instrument_id="IDXMAR24", quantity=size, marks=rows,
                              total=sum(f.amount for f in flows), max_abs_error=error))
    return dict(synthetic=True, currency="USD", python=platform.python_version(), pandas=pd.__version__,
                selections=selections, variation_margin=schedules)


if __name__ == "__main__":
    print(json.dumps(check(), default=str, indent=2))
