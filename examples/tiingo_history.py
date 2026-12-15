"""Reconcile raw Tiingo responses to a complete USD snapshot and write reviewed rows offline."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import pyarrow as pa
import pyarrow.parquet as pq

from quant_engine.datasets.providers.tiingo import normalize
from quant_engine.experiments.archive import checksum
from quant_engine.paper.reference import read_complete_snapshot

# Manually checked share changes for this pilot, keyed by first adjusted trading date.
# A vendor adjustment for a distribution of a different security is not a share split.
SPLITS = {("SBUX", date(2015, 4, 9)): 2, ("AAPL", date(2020, 8, 31)): 4,
          ("AMZN", date(2022, 6, 6)): 20}
USD = pa.decimal128(32, 12)
SCHEMA = pa.schema([("symbol", pa.string()), ("session", pa.date32()), ("open", USD),
                    ("high", USD), ("low", USD), ("close", USD), ("volume", pa.int64()),
                    ("div_cash", USD), ("split_factor", USD)])


def reconcile(prices, days, exchange, roots):
    """Require identical values on overlaps, including all actions, and full source coverage."""
    observed = {s: set() for s in prices}
    sources = []
    for path in sorted(p for root in roots for p in root.glob("*/manifest.json")):
        raw = path.read_bytes()
        meta = json.loads(raw)
        symbol = meta["ticker"]
        if symbol not in prices or meta["status"] != "imported" or meta["exchange"] != exchange:
            continue
        start, end = date.fromisoformat(meta["start"]), date.fromisoformat(meta["end"])
        if end < days[0] or start > days[-1]:
            continue
        files = {name: (path.parent/name).read_bytes() for name in ("metadata.json", "prices.json")}
        if (meta["format_version"] != 1 or meta["provider"] != "TIINGO" or meta["price_basis"] != "raw"
                or {k: sha256(v).hexdigest() for k, v in files.items()} != meta["files"]):
            raise ValueError(f"{symbol}: invalid response archive")
        venue, bars, actions = normalize(files["metadata.json"], files["prices.json"],
                                         ticker=symbol, start=start, end=end)
        if venue != exchange or len(bars) != meta["rows"] or actions != meta["corporate_actions"]:
            raise ValueError(f"{symbol}: response manifest mismatch")
        for bar in bars:
            day = bar.price_date
            if days[0] <= day <= days[-1]:
                if prices[symbol].get(day) != bar:
                    raise ValueError(f"{symbol}: snapshot differs from response on {day}")
                observed[symbol].add(day)
        sources.append(dict(symbol=symbol, directory=path.parent.name, sha256=sha256(raw).hexdigest(),
                            created_at=meta["created_at"], files=meta["files"]))
    for symbol, seen in observed.items():
        if seen != prices[symbol].keys():
            raise ValueError(f"{symbol}: missing response coverage")
    return sources


def audit(snapshot, roots, output):
    manifest = snapshot / "manifest.json"
    digest = checksum(manifest)
    meta = json.loads(manifest.read_text())
    days, prices = read_complete_snapshot(snapshot)
    if meta["vendor"] != "TIINGO" or digest != checksum(manifest):
        raise ValueError("Expected a stable Tiingo snapshot")
    sources = reconcile(prices, days, meta["exchange"], roots)
    pending, splits, rows = {}, [], []
    for symbol, quotes in sorted(prices.items()):
        expected = {d: ratio for (s, d), ratio in SPLITS.items() if symbol == s and d in quotes}
        actual = {d: b.split_factor for d, b in quotes.items() if b.split_factor != 1}
        if actual != expected:
            pending[symbol] = dict(expected={str(d): str(v) for d, v in expected.items()},
                                   reported={str(d): str(v) for d, v in actual.items()})
            continue
        splits.extend(dict(symbol=symbol, day=str(d), ratio=str(r)) for d, r in actual.items())
        for day in days:
            b = quotes[day]
            rows.append(dict(zip(SCHEMA.names, (symbol, *b.values(), b.div_cash, b.split_factor), strict=True)))
    table = pa.Table.from_pylist(rows, schema=SCHEMA)
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as tmp:
        folder = Path(tmp) / "audit"
        folder.mkdir()
        path = folder / "reviewed.parquet"
        pq.write_table(table, path)
        if not pq.read_table(path).equals(table):
            raise ValueError("Parquet round trip failed")
        report = dict(exchange=meta["exchange"], start=str(days[0]), end=str(days[-1]),
                      sessions=len(days), snapshot_sha256=digest, sources=sources,
                      input_rows=len(days)*len(prices), reviewed_rows=len(table),
                      symbols=sorted(prices.keys() - pending.keys()), held_for_review=pending,
                      splits=splits, dividends=sum(r["div_cash"] > 0 for r in rows),
                      parquet_sha256=checksum(path))
        (folder / "summary.json").write_text(json.dumps(report, indent=2))
        return folder.rename(output / uuid4().hex) / "summary.json"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--roots", type=Path, nargs="+",
                        default=[Path("market_data/raw/tiingo"), Path("market_data/expansion/tiingo")])
    parser.add_argument("--output", type=Path, default=Path("outputs/expansion/tiingo"))
    print(audit(**vars(parser.parse_args())))
