import gzip
from hashlib import sha256
import json

import pandas as pd
import pytest

from examples import taq_sample as taq


def _fixture(root, monkeypatch, *, change=None):
    master = "Symbol|Name\nA|A\nB|B\nC|C\nD|D\nZ|Z\nEND|20260701|5\n"
    trades = (
        "Time|Symbol|Sequence Number|Participant Timestamp|Trade Correction Indicator|"
        "Trade Price|Trade Volume|Exchange|Sale Condition\n"
        "093000000000002|A|05|093000000000000|00|7.000010|1.000005|N|  TI\n"
        "093000000000003|A|7|093000000000000|08|7|23|T|   I\n"
        "093000000000002|B|6|093000000000002|00|8|2|N|    \n"
        "093000000000002|D|8|093000000000001|00|9|3|N|    \n"
        "093000000000005|Z|9|093000000000000|00|6|4|T|    \n093"
    )
    quotes = (
        "Time|Symbol|Sequence_Number|Participant_Timestamp|Best_Bid_Price|Best_Bid_Size|"
        "Best_Offer_Price|Best_Offer_Size\n"
        "093000000000001|A|3|093000000000000|7|2|8|2\n"
        "093000000000001|A|4|093000000000000|7.0000|1|7|1\n"
        "093000000000002|A|5|093000000000003|8|1|7|1\n"
        "093000000000003|A|6|093000000000002|0|0|8|1\n"
        "093000000000003|B|7|093000000000002|7|1|8|1\n"
        "093000000000001|C|8|093000000000001|7|1|8|1\n"
        "093000000000003|Z|9|093000000000002|7|1|8|1\n093"
    )
    for kind, data in (("REF_MASTER", master), ("TRADE", trades), ("NBBO", quotes)):
        if change:
            data = data.replace(*change)
        raw = gzip.compress(data.encode())
        filename = f"EQY_US_ALL_{kind}_20260701.gz"
        if kind != "REF_MASTER":
            raw = raw[:-8]  # Complete DEFLATE data, but no gzip trailer.
            filename += ".partial"
        (root / filename).write_bytes(raw)
        monkeypatch.setitem(taq.FILES, kind, (len(raw), sha256(raw).hexdigest()))


def test_pinned_prefix_excludes_open_group_and_joins_strictly_by_symbol(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch)
    report = taq.audit(tmp_path, tmp_path / "output")
    info = json.loads(report.read_text())
    assert info["paired_groups"] == ["A", "B"]
    assert info["quote_only"] == ["C"]
    assert info["trade_only"] == ["D"]
    assert info["nbbo"]["participant_after_sip"] == 1
    assert info["quote_states"] == dict(two_sided=2, crossed=1, locked=1, unavailable=1)
    for kind in ("trade", "nbbo"):
        assert info[kind]["partial"] and info[kind]["trailing_bytes"] == 3
        assert info[kind]["excluded_group"] == "Z"
        assert info[kind]["excluded_rows"] == 1
    path = report.with_name("pairs.parquet")
    assert sha256(path.read_bytes()).hexdigest() == info["pairs_sha256"]
    pairs = pd.read_parquet(path)
    assert list(pairs.trade_row) == [1, 2, 3]
    assert list(pairs.correction) == ["00", "08", "00"]
    assert pairs.trade_utc.iloc[0] == pd.Timestamp("2026-07-01T13:30:00.000000002Z")
    assert list(pairs.quote_row[:2]) == [2, 3]
    assert list(pairs.quote_state[:2]) == ["locked", "crossed"]
    assert pairs.quote_utc.isna().tolist() == [False, False, True]
    assert dict(info["prior_quote_states"]) == dict(locked=1, crossed=1, no_prior=1)


def test_pair_sources_preserve_vendor_text_and_clocks(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch)
    summary = taq.audit(tmp_path, tmp_path / "output")
    info = json.loads(summary.read_text())
    for name in ("trades", "nbbo"):
        path = summary.with_name(f"{name}.parquet")
        assert sha256(path.read_bytes()).hexdigest() == info[f"{name}_sha256"]
    trades = pd.read_parquet(summary.with_name("trades.parquet")).set_index("row")
    quotes = pd.read_parquet(summary.with_name("nbbo.parquet")).set_index("row")
    pairs = pd.read_parquet(summary.with_name("pairs.parquet"))
    assert len(trades) == info["trade_rows"] == 3
    assert len(quotes) == info["quote_rows"] == 5
    trade = trades.loc[pairs.trade_row.iloc[0]]
    quote = quotes.loc[pairs.quote_row.iloc[0]]
    assert (trade.Trade_Price, trade.Trade_Volume, trade.Exchange) == ("7.000010", "1.000005", "N")
    assert (trade.Sequence_Number, trade.Sale_Condition, trades.loc[2, "Trade_Correction_Indicator"]) == (
        "05", "  TI", "08")
    assert (quote.Best_Bid_Price, quote.Best_Offer_Size) == ("7.0000", "1")
    assert trade.sip == pairs.trade_utc.iloc[0] and quote.sip == pairs.quote_utc.iloc[0]
    assert quotes.loc[3, "participant"] == pd.Timestamp("2026-07-01T13:30:00.000000003Z")


@pytest.mark.parametrize("change,error", [
    (("END|20260701|5", "END|20260701|4"), "row count"),
    (("A|A", "F|F"), "master"),
    (("001|A|4|", "001|A|2|"), "Out of order"),
    (("093000000000001", "096000000000001"), "clock"),
])
def test_reject_bad_source_before_publication(tmp_path, monkeypatch, change, error):
    _fixture(tmp_path, monkeypatch, change=change)
    with pytest.raises(ValueError, match=error):
        taq.audit(tmp_path, tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_unpinned_prefix_is_rejected(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch)
    path = tmp_path / "EQY_US_ALL_NBBO_20260701.gz.partial"
    path.write_bytes(path.read_bytes()[:-1] + b"X")
    with pytest.raises(ValueError, match="digest"):
        taq.audit(tmp_path, tmp_path / "output")
