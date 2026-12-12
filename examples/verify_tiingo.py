"""Verify August 2020 EOD ingestion in a disposable PostgreSQL database."""
import argparse
import csv
from dataclasses import replace
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import mkdtemp

from quant_engine import Backtest, BacktestConfig
from quant_engine.comparison.audit import reconcile
from quant_engine.datasets import DatabaseConfig, MarketStore, DailyBar
from quant_engine.datasets.calendar import expected_sessions
from quant_engine.datasets.export import export_snapshot
from quant_engine.datasets.migrate import migrate
from quant_engine.datasets.providers.tiingo import TiingoClient, TiingoError, normalize
from quant_engine.datasets.tiingo_pipeline import ingest_tiingo
from quant_engine.universe import MarketPanel
from examples.verify_aapl import check, reconcile as check_aapl

START, END = date(2020, 8, 3), date(2020, 8, 31)


class Replay:
    def __init__(self, metadata, prices):
        self.metadata, self.prices = metadata, prices

    def fetch(self, ticker, *, start=None, end=None):
        return self.metadata if start is None else self.prices


def fixture():
    rows = []
    for day in sorted(expected_sessions("XNAS", START, END)):
        if day.day == 12:
            continue
        price = 50 if day == END else 100
        rows.append(dict(date=str(day), open=price, high=price, low=price, close=price,
                         divCash=int(day.day == 7), splitFactor=2 if day == END else 1,
                         volume=10000))
    return Replay(b'{"ticker":"SYN105","exchangeCode":"NASDAQ"}', json.dumps(rows).encode())


def archive_client(path, ticker):
    manifest = json.loads((path / "manifest.json").read_text())
    check(all(manifest[k] == v for k, v in dict(provider="TIINGO", ticker=ticker,
          start=str(START), end=str(END), status="imported").items()), "Archive scope mismatch")
    files = []
    for name in ("metadata.json", "prices.json"):
        raw = (path / name).read_bytes()
        check(sha256(raw).hexdigest() == manifest["files"][name], "Archive hash mismatch")
        files.append(raw)
    return Replay(*files)


def verify(root, mode, archive=None, *, progress=None):
    progress = progress if progress is not None else {}
    progress.update(stage="database", mode=mode, start=str(START), end=str(END),
                    source="fixture" if mode == "synthetic" else "TIINGO")
    name = os.getenv("QUANT_TEST_DB_NAME", "")
    check(name.startswith("quant_test_"), "Requires isolated test database")
    config = replace(DatabaseConfig.from_env(), dbname=name)
    migrate(config)
    store = MarketStore(config)
    ticker = "SYN105" if mode == "synthetic" else "AAPL"
    progress.update(stage="input", symbol=ticker)
    if mode == "live":
        client = TiingoClient(os.environ["TIINGO_API_TOKEN"], attempts=1, max_requests=2)
    elif mode == "archive":
        client = archive_client(archive, ticker)
    else:
        check(mode == "synthetic", "Unknown mode")
        client = fixture()
    scope = dict(ticker=ticker, start=START, end=END)
    progress["stage"] = "ingestion"
    result = ingest_tiingo(client, store, **scope, expected_exchange="XNAS", archive_root=root)
    path = Path(result["archive"])
    progress["stage"] = "archive_integrity"
    copy = archive_client(path, ticker)
    exchange, bars, events = normalize(copy.metadata, copy.prices, **scope)
    progress.update(exchange=exchange, event_count=len(events), events=events, archive=path.name)
    progress["stage"] = "duplicate_import"
    replay = ingest_tiingo(copy, store, **scope, expected_exchange=exchange, archive_root=root)
    check(replay["inserted"] == 0 and replay["unchanged"] == len(bars), "Duplicate import")
    query = dict(vendor="TIINGO", exchange=exchange, tickers=[ticker], start=START, end=END)
    if mode == "synthetic":
        progress["stage"] = "conflict_rollback"
        before = store.query(**query, include_actions=True)
        try:
            store.ingest(vendor="TIINGO", exchange=exchange, ticker=ticker, source_label="conflict",
                         bars=[replace(bars[0], price_date=date(2020, 8, 12)),
                               replace(bars[-1], volume=1)])
        except ValueError as exc:
            check("price conflict" in str(exc), "Unexpected rejection")
        else:
            raise ValueError("Conflict accepted")
        check(before == store.query(**query, include_actions=True), "Partial batch")
    progress["stage"] = "snapshot"
    snap = export_snapshot(store, root, **query, validate=True, include_actions=True)
    manifest = json.loads((snap / "manifest.json").read_text())
    coverage = manifest["calendar_validation"]["symbols"][ticker]
    progress.update(stage="calendar", coverage=coverage, snapshot=snap.name)
    gaps = ["2020-08-12"] if mode == "synthetic" else []
    check(coverage["missing"] == gaps and not coverage["unexpected"], "Session mismatch")
    progress["stage"] = "raw_prices"
    with (snap / f"{ticker}.csv").open() as stream:
        rows = [DailyBar(date.fromisoformat(r["datetime"][:10]), r["open"], r["high"], r["low"],
                         r["close"], int(r["volume"]), r["div_cash"], r["split_factor"])
                for r in csv.DictReader(stream)]
    check(rows == bars, "Raw price or action mismatch")
    progress["stage"] = "replay"
    panel = MarketPanel.from_snapshot(snap)
    book = Backtest(BacktestConfig(snap, (ticker,), alignment="union",
                                   sessions=tuple(panel.sessions))).simulate_trading()
    progress["stage"] = "ledger"
    ledger = reconcile(book, panel)
    check(len(ledger) == coverage["expected"] and len(book.fills) == 1, "Replay incomplete")
    if mode == "synthetic":
        check([e["date"] for e in events] == ["2020-08-07", "2020-08-31"]
              and book.positions.iloc[-1][ticker] == 200
              and abs(book.equity.cash.iloc[-1] - 90098.70) < 1e-7, "Fixture ledger mismatch")
    else:
        progress["stage"] = "reference_ledger"
        check_aapl(snap, root)
    ledger.to_csv(root / "ledger.csv")
    return dict(status="PASS", mode=mode, source="fixture" if gaps else "TIINGO",
                symbol=ticker, start=str(START), end=str(END), exchange=exchange,
                coverage=coverage, events=events, event_count=len(events),
                archive=path.name, snapshot=snap.name, idempotent=True,
                conflict_rejected=True if gaps else None,
                archive_hashes=json.loads((path / "manifest.json").read_text())["files"],
                snapshot_hash=manifest["files"][f"{ticker}.csv"]["sha256"],
                max_equity_error=float(ledger.equity_error.abs().max()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--live", action="store_true", help="Authorize two Tiingo requests")
    group.add_argument("--archive", type=Path)
    parser.add_argument("--output", type=Path, default=Path("outputs/tiingo"))
    args = parser.parse_args()
    mode = "live" if args.live else "archive" if args.archive else "synthetic"
    args.output.mkdir(exist_ok=True, parents=True)
    root = Path(mkdtemp(dir=args.output))
    report = root / "verification.json"
    print(report)
    progress = {}
    try:
        data = verify(root, mode, args.archive, progress=progress)
    except Exception as exc:
        # Database exceptions may contain credentials. Only expose controlled diagnostics.
        error = str(exc) if isinstance(exc, TiingoError) else type(exc).__name__
        data = dict(status="FAIL", error=error, **progress)
    report.write_text(json.dumps(data, indent=2))
    if data["status"] != "PASS":
        raise SystemExit(data["error"])


if __name__ == "__main__":
    main()
