"""Offline quality checks on pinned NYSE Daily TAQ byte ranges for July 1, 2026."""
import argparse
from csv import QUOTE_NONE
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import mkdtemp
import zlib

import pandas as pd


DAY = "20260701"
SOURCE = "https://ftp.nyse.com/Historical%20Data%20Samples/DAILY%20TAQ/"
# Pin the exact downloaded bytes, including the partial gzip streams.
FILES = {
    "REF_MASTER": (435781, "568872c1e155602a485ed19378402edf3e2c5a6a3e1b347ebd7a3b08752eeba2"),
    "TRADE": (8 << 20, "13262c9f52b961520e6d433e1c73fddd78f5025d1f0b1dc7b28f03a41e5503d1"),
    "NBBO": (12 << 20, "fb5e7f69ec11d95682d278780baf544bb4fcffa306367150edcc5719e0b3514b"),
}


def _read(root, kind):
    prefix = kind != "REF_MASTER"
    name = f"EQY_US_ALL_{kind}_{DAY}.gz"
    path = root / (name + ".partial" if prefix else name)
    size, digest = FILES[kind]
    with path.open("rb") as stream:
        blob = stream.read(size + 1)
    if len(blob) != size or sha256(blob).hexdigest() != digest:
        raise ValueError(f"Unexpected {kind} size or digest")
    info = dict(url=SOURCE + name, bytes=len(blob), sha256=digest, partial=prefix)
    if not prefix:
        rows = gzip.decompress(blob).splitlines()
        trailer = rows[-1].split(b"|")
        if trailer[:3] != [b"END", DAY.encode(), str(len(rows)-2).encode()]:
            raise ValueError("Invalid master date or row count")
        symbols = {row.split(b"|", 1)[0].decode("ascii") for row in rows[1:-1]}
        if "" in symbols or len(symbols) != len(rows)-2:
            raise ValueError("Duplicate or missing master symbol")
        return symbols, dict(info, symbols=len(symbols), non_ascii_rows=sum(not r.isascii() for r in rows))

    decoder = zlib.decompressobj(31)
    body, _, tail = decoder.decompress(blob).rpartition(b"\n")
    if decoder.eof or not body:
        raise ValueError("Expected a partial Daily TAQ stream")
    frame = pd.read_csv(BytesIO(body), sep="|", quoting=QUOTE_NONE, dtype=str,
                        keep_default_na=False, encoding="ascii")
    frame.columns = frame.columns.str.replace(" ", "_")
    # Keep vendor row numbers (excluding header). Sequence numbers belong to different feeds.
    seq = frame.Sequence_Number.astype("int64")
    time = _clock(frame.Time)
    if not pd.MultiIndex.from_arrays([frame.Symbol, time, seq]).is_monotonic_increasing:
        raise ValueError("Out of order symbol, time or sequence")
    excluded = frame.Symbol.iloc[-1]
    closed = frame.Symbol.ne(excluded)
    # Preserve every vendor field as text, including fractional quantities and condition padding.
    view = frame.loc[closed].copy()
    view["row"] = view.index + 1
    view["sip"] = time
    view["participant"] = _clock(view.Participant_Timestamp)
    if kind == "NBBO":
        # The initiating exchange's quote can differ from the national best.
        bid = pd.to_numeric(frame.Best_Bid_Price)
        ask = pd.to_numeric(frame.Best_Offer_Price)
        state = pd.Series("two_sided", index=frame.index)
        state.loc[bid.eq(ask)] = "locked"
        state.loc[bid.gt(ask)] = "crossed"
        state.loc[~(bid.gt(0) & ask.gt(0) & pd.to_numeric(frame.Best_Bid_Size).gt(0)
                    & pd.to_numeric(frame.Best_Offer_Size).gt(0))] = "unavailable"
        view["quote_state"] = state
    info.update(terminated_rows=len(frame), trailing_bytes=len(tail), excluded_group=excluded,
                excluded_rows=int((~closed).sum()), closed_groups=view.Symbol.nunique(),
                closed_rows=len(view), participant_after_sip=int(view.participant.gt(view.sip).sum()))
    return view, info


def _clock(values):
    if not values.str.fullmatch(r"(?:[01][0-9]|2[0-3])[0-5][0-9][0-5][0-9][0-9]{9}").all():
        raise ValueError("Invalid Eastern HHMMSS nanosecond clock")
    return pd.to_datetime(DAY + values, format="%Y%m%d%H%M%S%f").dt.tz_localize(
        "America/New_York").dt.tz_convert("UTC")


def _pairs(trades, quotes):
    # Never use a quote with the trade's exact SIP time. Within a quote tie
    # the file's sequence order resolves the last message strictly before it.
    left = trades[["Symbol", "sip", "row", "Trade_Correction_Indicator"]].rename(
        columns={"sip": "trade_utc", "row": "trade_row", "Trade_Correction_Indicator": "correction"})
    right = quotes[["Symbol", "sip", "row", "quote_state"]].rename(
        columns={"sip": "quote_utc", "row": "quote_row"})
    right["quote_row"] = right.quote_row.astype("Int64")
    return pd.merge_asof(
        left.sort_values("trade_utc", kind="stable"), right.sort_values("quote_utc", kind="stable"),
        by="Symbol", left_on="trade_utc", right_on="quote_utc",
        direction="backward", allow_exact_matches=False,
    ).sort_values("trade_row")


def audit(root, output):
    symbols, master = _read(root, "REF_MASTER")
    trades, trade = _read(root, "TRADE")
    quotes, nbbo = _read(root, "NBBO")
    ts, qs = set(trades.Symbol), set(quotes.Symbol)
    if not ts & qs or not (ts | qs) <= symbols:
        raise ValueError("Missing matching master, trade or quote symbols")
    t = trades[trades.Symbol.isin(qs)]
    q = quotes[quotes.Symbol.isin(ts)]
    pairs = _pairs(t, q)
    if len(pairs) != len(t) or pairs.quote_utc.ge(pairs.trade_utc).any():
        raise ValueError("Incorrect trade pairing")
    report = dict(date=DAY, zone="America/New_York", master=master, trade=trade, nbbo=nbbo,
                  paired_groups=sorted(ts & qs), trade_only=sorted(ts - qs), quote_only=sorted(qs - ts),
                  trade_rows=len(t), quote_rows=len(q),
                  correction_codes=t.Trade_Correction_Indicator.value_counts().to_dict(),
                  quote_states=q.quote_state.value_counts().to_dict(),
                  prior_quote_states=pairs.quote_state.fillna("no_prior").value_counts().to_dict())
    output.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(dir=output))
    for name, frame in (("trades", t), ("nbbo", q), ("pairs", pairs)):
        path = folder / f"{name}.parquet"
        frame.to_parquet(path, index=False)
        report[f"{name}_sha256"] = sha256(path.read_bytes()).hexdigest()
    summary = folder / "summary.json"
    summary.write_text(json.dumps(report, indent=2, allow_nan=False))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path, default=Path("outputs/taq"))
    print(audit(**vars(parser.parse_args())))
