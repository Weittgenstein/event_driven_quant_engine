"""Synthetic IDX calendar, contract selection and clearing inputs."""

from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from quant_engine.datasets.calendar import FuturesCalendar, TradingSession
from quant_engine.futures import FuturesChain, FuturesInputs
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


if __name__ == "__main__":
    inputs = demo_inputs()
    chain = inputs.chain
    for when in ("2024-03-13T22:00Z", "2024-03-14T22:00Z"):
        day = chain.calendar.session_at(when).day
        uid = chain.front(when).instrument_id
        margin = inputs.margin(uid, day)
        print(when, day, uid, margin.initial, margin.maintenance)
