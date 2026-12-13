from dataclasses import replace
from datetime import date
from decimal import Decimal
import json

import pytest

from examples.futures_inputs import TERMS, demo_chain, demo_inputs
from quant_engine.datasets.calendar import FuturesCalendar
from quant_engine.datasets.models import DailyBar
from quant_engine.futures import FuturesChain, FuturesInputs, MarginRequirement, Settlement
from quant_engine.instruments import InstrumentRegistry


MARCH, JUNE = "IDXMAR24", "IDXJUN24"
DAY = date(2024, 3, 12)
CLOSE = "2024-03-12T21:00Z"


@pytest.fixture
def mark():
    return Settlement(instrument_id=MARCH, kind="daily", day=DAY, price="101.25",
                      published_at="2024-03-12T20:32Z", available_at="2024-03-12T20:35Z",
                      source="fixture", revision="original")


@pytest.fixture
def margin():
    return MarginRequirement(instrument_id=MARCH, effective=DAY, initial="5000", maintenance="4000",
                             published_at="2024-03-10T00:00Z", available_at="2024-03-10T01:00Z",
                             source="fixture", revision="original")


def test_fixture_has_two_disjoint_clearing_histories_and_delayed_correction():
    inputs = demo_inputs()
    before = inputs.settlement(MARCH, DAY, as_of=CLOSE)
    assert before.price == Decimal("101.25")
    assert inputs.settlement(MARCH, DAY, as_of="2024-03-13T13:09:59Z") == before
    assert inputs.settlement(MARCH, DAY, as_of="2024-03-13T13:10Z").price == Decimal("101.50")
    last = date(2024, 3, 14)
    cutoff = "2024-03-18T21:00Z"
    assert inputs.settlement(MARCH, last, as_of=cutoff).price == 102
    assert inputs.settlement(JUNE, last, as_of=cutoff).price == 112
    assert inputs.settlement(MARCH, date(2024, 3, 18), as_of=cutoff).kind == "final"
    assert inputs.settlement(JUNE, date(2024, 6, 24), as_of="2024-06-24T21:00Z").price == 115
    assert inputs.margin(MARCH, date(2024, 3, 13)).initial == 5000
    assert inputs.margin(MARCH, last).initial == 5500
    assert inputs.margin(JUNE, last).maintenance == 4800
    with pytest.raises(ValueError, match="not tradable"):
        inputs.margin(MARCH, date(2024, 3, 15))


def test_late_receipt_cannot_revert_newer_publication_or_change_prefix(mark):
    chain = demo_chain()
    delayed = replace(mark, price=109, published_at="2024-03-12T21:06Z", available_at="2024-03-14T01:00Z")
    newer = replace(mark, price=102, published_at="2024-03-13T13:00Z", revision="newer")
    inputs = FuturesInputs(chain, settlements=[newer, delayed, mark], margins=[])
    original = FuturesInputs(chain, settlements=[mark], margins=[])
    with pytest.raises(ValueError, match="missing settlement"):
        inputs.settlement(MARCH, DAY, as_of="2024-03-12T20:34:59Z")
    for cutoff in (mark.known_at, CLOSE, "2024-03-13T12:59:59Z"):
        assert inputs.settlement(MARCH, DAY, as_of=cutoff) == original.settlement(MARCH, DAY, as_of=cutoff)
    for cutoff in ("2024-03-13T08:00-05:00", "2024-03-14T18:00Z"):
        assert inputs.settlement(MARCH, DAY, as_of=cutoff) == newer


def test_missing_mark_cannot_use_close_previous_mark_or_next_contract(mark):
    chain = demo_chain()
    bar = DailyBar(DAY, 99, 105, 98, 103, 1000)
    with pytest.raises(ValueError, match="Settlement records"):
        FuturesInputs(chain, settlements=[bar], margins=[])
    inputs = FuturesInputs(chain, settlements=[mark], margins=[])
    assert inputs.settlement(MARCH, DAY, as_of=CLOSE).price != bar.close
    for uid, day in ((MARCH, date(2024, 3, 13)), (JUNE, DAY), (MARCH, date(2024, 3, 18))):
        with pytest.raises(ValueError, match="missing settlement"):
            inputs.settlement(uid, day, as_of="2024-03-19T12:00Z")
    for day in (date(2024, 3, 15), date(2024, 3, 19), date(2024, 3, 29)):
        with pytest.raises(ValueError, match="no scheduled settlement"):
            inputs.settlement(MARCH, day, as_of="2024-04-01T12:00Z")


def test_separate_trading_and_clearing_dates_including_final_only_day(mark):
    cal = demo_chain().calendar
    final = date(2024, 3, 18)
    trading = [s for day, s in cal.sessions.items() if day not in (DAY, final)]
    clearing = dict(cal.settlements)
    del clearing[date(2024, 3, 13)]
    cal = FuturesCalendar(cal.venue, cal.calendar, cal.timezone.key, trading, clearing)
    chain = FuturesChain(InstrumentRegistry.read(TERMS), cal, "IDX")
    assert DAY not in cal.sessions and DAY in chain.settlement_days(MARCH)
    assert date(2024, 3, 13) not in chain.settlement_days(MARCH)
    assert chain.settlement_terms(MARCH, final).last_trade == date(2024, 3, 14)
    assert FuturesInputs(chain, settlements=[mark], margins=[]).settlement(MARCH, DAY, as_of=CLOSE) == mark


def test_margin_uses_open_and_effective_date_then_publication(margin):
    chain = demo_chain()
    rows = [
        margin,
        replace(margin, initial=5300, published_at="2024-03-11T22:00Z"),
        replace(margin, initial=5800, published_at="2024-03-11T20:00Z", available_at="2024-03-12T23:00Z"),
        replace(margin, initial=6100, effective=date(2024, 3, 14)),
        replace(margin, initial=8000, published_at="2024-03-13T21:55Z"),
    ]
    inputs = FuturesInputs(chain, settlements=[], margins=reversed(rows))
    with pytest.raises(ValueError, match="missing margin"):
        inputs.margin(MARCH, date(2024, 3, 11))
    with pytest.raises(ValueError, match="missing margin"):
        inputs.margin(JUNE, DAY)
    assert inputs.margin(MARCH, DAY) == margin
    assert inputs.margin(MARCH, date(2024, 3, 13)) == rows[1]
    assert inputs.margin(MARCH, date(2024, 3, 14)) == rows[3]


def test_reject_unknown_keys_wrong_fixing_and_ambiguous_revisions(mark, margin):
    chain = demo_chain()
    for invalid in (replace(mark, kind="final"), replace(mark, published_at="2024-03-12T20:29Z"),
                    replace(mark, instrument_id="IDX"), replace(mark, instrument_id="DEMO"),
                    replace(mark, day=date(2024, 3, 15)), replace(mark, price=120)):
        with pytest.raises(ValueError):
            FuturesInputs(chain, settlements=[mark, invalid], margins=[])
    for invalid in (replace(margin, effective=date(2024, 3, 15)), replace(margin, instrument_id="IDX"),
                    replace(margin, initial=12000)):
        with pytest.raises(ValueError):
            FuturesInputs(chain, settlements=[], margins=[margin, invalid])


def test_reject_invalid_decimal_clock_and_provenance(mark, margin):
    for values in (dict(initial="0"), dict(maintenance=-1), dict(initial=1.0), dict(initial="5000.001"),
                   dict(maintenance=5001), dict(published_at="2024-03-08"), dict(revision=" ")):
        with pytest.raises(ValueError):
            replace(margin, **values)
    for values in (dict(price="NaN"), dict(price=True), dict(price=0), dict(kind="close"),
                   dict(price=100.3), dict(available_at="NaT"), dict(source="")):
        with pytest.raises(ValueError):
            replace(mark, **values)


def test_bad_archive_points_to_row(tmp_path):
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps({"settlements": [], "margins": [{"effective": "yesterday"}]}))
    with pytest.raises(ValueError, match="margins row 1"):
        FuturesInputs.read(demo_chain(), path)
