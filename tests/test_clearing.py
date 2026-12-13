from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from examples.futures_account import check, roll
from quant_engine.accounts.clearing import clear_futures, reconcile_futures
from quant_engine.futures import FuturesInputs


def day(d):
    return date(2024, 3, d)


def test_roll_cash_revisions_and_earmarks():
    rows = check()
    assert [s.variation for s in rows] == [125, -100, 150, 25]
    assert [s.fees for s in rows] == [4, 0, 8, 4]
    assert [s.collateral for s in rows] == [10000, 10000, 12000, 0]
    assert [s.available for s in rows] == [5121, 5046, 3188, 15209]
    correction, = rows[1].corrections
    assert (correction.amount, correction.previous.revision, correction.revised.revision) == (25, "1", "2")
    assert not rows[0].corrections and not rows[2].corrections
    assert rows[0].clearing[0].mark.price == Decimal("101.25")
    assert [c.remaining for c in rows[2].clearing] == [2, 0]
    assert rows[2].clearing[1].requirement.initial == 5500
    assert rows[-1].nav == 15000 + 2 * 50 * (Decimal("2.25")) - 8 * 2


def test_hold_short_until_final_and_late_correction():
    s = roll()
    s["orders"] = (replace(s["orders"][0], direction="SELL"),)
    s["cutoffs"].update({day(d): f"2024-03-{d}T21:00Z" for d in (18, 19)})
    base = clear_futures(**s)
    assert [r.cash for r in base] == [14871, 14946, 14796, 14796, 14821, 14821]
    assert base[3].clearing[0].mark is None
    assert base[4].collateral == 0 and not base[5].clearing
    mark = base[4].clearing[0].mark
    late = replace(mark, published_at="2024-03-18T21:01Z", available_at="2024-03-19T02:00Z",
                   revision="late", price=102)
    src = s["inputs"]
    s["inputs"] = FuturesInputs(src.chain, settlements=[r.clearing[0].mark for r in base[:3]] + [
        base[1].corrections[0].revised, mark, late], margins=[base[0].clearing[0].requirement,
                                                            base[2].clearing[0].requirement])
    changed = clear_futures(**s)
    assert base[:-1] == changed[:-1]
    assert changed[-1].cash == 14796 and changed[-1].corrections[0].amount == -25
    assert reconcile_futures(changed, **s)


def test_partial_close_reversal_and_reentry():
    s = roll()
    entry, exit_order, _, _ = s["orders"]
    s["orders"] = (entry, replace(entry, order_id="flip", direction="SELL", quantity=3),
                   replace(exit_order, direction="BUY", quantity=1))
    rows = clear_futures(**s)
    assert rows[0].clearing[0].remaining == -1
    assert rows[-1].cash == 15000 - 100 - 12
    assert reconcile_futures(rows, **s)


@pytest.mark.parametrize("error", ["time", "continuous", "duplicate", "gap", "cutoff", "tick", "funds", "open"])
def test_bad_inputs(error):
    s = roll()
    first = s["orders"][0]
    if error == "time":
        s["orders"] = (replace(first, datetime="2024-03-11T22:00Z"),)
    elif error == "continuous":
        s["orders"] = (replace(first, symbol="IDX"),)
    elif error == "duplicate":
        s["orders"] += (first,)
    elif error == "gap":
        del s["cutoffs"][day(13)]
    elif error == "cutoff":
        s["cutoffs"][day(12)] = "2024-03-12T22:00Z"
    elif error == "tick":
        s["opens"][day(12)][first.symbol] = "100.01"
    elif error == "funds":
        s["capital"] = 10000
    else:
        del s["opens"][day(12)]
    with pytest.raises(ValueError):
        clear_futures(**s)


@pytest.mark.parametrize("field", ["fills", "fees", "clearing", "corrections", "cash", "nav", "collateral",
                                   "deficit", "available", "maintenance", "variation"])
def test_reject_bad_statements(field):
    s = roll()
    rows = list(clear_futures(**s))
    i = 1 if field == "corrections" else 0
    old = getattr(rows[i], field)
    rows[i] = replace(rows[i], **{field: () if isinstance(old, tuple) else old + 1})
    with pytest.raises(ValueError, match="mismatch"):
        reconcile_futures(rows, **s)
