"""Opt-in integration tests. Never point these at a research or course database."""

from dataclasses import replace
from datetime import date
import os
from uuid import uuid4

import pytest

from quant_engine import Backtest, BacktestConfig
from quant_engine.datasets import DatabaseConfig, MarketStore, DailyBar
from quant_engine.datasets.__main__ import demo_bars
from quant_engine.datasets.export import export_snapshot
from quant_engine.datasets.migrate import migrate

pytestmark = pytest.mark.postgres


@pytest.fixture(scope="module")
def database():
    name = os.getenv("QUANT_TEST_DB_NAME")
    if not name:
        pytest.skip("Set QUANT_TEST_DB_NAME to an isolated quant_test_* database")
    if not name.startswith("quant_test_"):
        pytest.fail("Refusing a non-test database name")
    pytest.importorskip("psycopg")
    config = replace(DatabaseConfig.from_env(), dbname=name)
    migrate(config)
    return config


def ingest(store, ticker, bars=None, vendor="TEST"):
    return store.ingest(vendor=vendor, exchange="SYNTH", ticker=ticker,
                        bars=demo_bars() if bars is None else bars,
                        source_label="automated synthetic test")


def test_migrations_repeatable(database):
    assert migrate(database) == []


def test_migrations_ignore_checkout_line_endings(database, monkeypatch):
    import importlib
    from types import SimpleNamespace
    module = importlib.import_module("quant_engine.datasets.migrate")
    originals = list(module.files("quant_engine.datasets").joinpath("migrations").iterdir())
    resources = [
        SimpleNamespace(
            name=p.name,
            read_text=lambda encoding, p=p: p.read_text(encoding=encoding).replace("\n", "\r\n"),
        ) for p in originals if p.name.endswith(".sql")
    ]
    root = SimpleNamespace(joinpath=lambda name: SimpleNamespace(iterdir=lambda: iter(resources)))
    monkeypatch.setattr(module, "files", lambda name: root)
    assert migrate(database) == []


def test_database_roundtrip_duplicate_and_export(database, tmp_path):
    store = MarketStore(database)
    ticker = "T" + uuid4().hex[:12].upper()
    first = ingest(store, ticker)
    second = ingest(store, ticker)
    assert first["inserted"] == 10
    assert second["inserted"] == 0 and second["unchanged"] == 10
    assert first["batch_id"] != second["batch_id"]
    snapshot = export_snapshot(store, tmp_path, vendor="TEST", exchange="SYNTH",
                               tickers=[ticker], start=date(2024, 1, 2), end=date(2024, 1, 15))
    result = Backtest(BacktestConfig(snapshot, (ticker,))).simulate_trading()
    assert len(result.fills) == 1
    assert result.metrics["final_equity"] == pytest.approx(100798.7)


def test_conflict_rolls_back_batch(database):
    store = MarketStore(database)
    ticker = "T" + uuid4().hex[:12].upper()
    ingest(store, ticker)
    before = database_count(database)
    correction = DailyBar(date(2024, 1, 2), 101, 102, 99, 101, 10000)
    new_bar = DailyBar(date(2024, 1, 16), 100, 102, 99, 101, 10000)
    with pytest.raises(ValueError, match="conflict"):
        ingest(store, ticker, [new_bar, correction])
    assert database_count(database) == before
    with pytest.raises(ValueError, match="no rows"):
        store.query(vendor="TEST", exchange="SYNTH", tickers=[ticker],
                    start=date(2024, 1, 16), end=date(2024, 1, 16))


def database_count(config):
    with config.connect() as conn:
        return tuple(conn.execute("SELECT (SELECT count(*) FROM market_data.ingestion_batch), "
                                  "(SELECT count(*) FROM market_data.daily_price)").fetchone())


def test_vendor_isolation_date_filter_and_precision(database):
    store = MarketStore(database)
    ticker = "T" + uuid4().hex[:12].upper()
    ingest(store, ticker)
    precise = DailyBar(date(2024, 1, 2), "100.123456789012", 105, 99, 101, 12345)
    ingest(store, ticker, [precise], vendor="OTHER")
    found = store.query(vendor="OTHER", exchange="SYNTH", tickers=[ticker],
                        start=date(2024, 1, 2), end=date(2024, 1, 2))[ticker]
    assert len(found) == 1 and found[0][1] == precise.open
    assert found[0][5] == 12345
    with pytest.raises(ValueError):
        store.query(vendor="TEST", exchange="SYNTH", tickers=[ticker],
                    start=date(2024, 2, 1), end=date(2024, 1, 1))


def test_constraints_and_failed_metadata_rollback(database):
    import psycopg
    store = MarketStore(database)
    ticker = "T" + uuid4().hex[:12].upper()
    ingest(store, ticker)
    with database.connect() as conn:
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            with conn.transaction():
                conn.execute("INSERT INTO market_data.symbol(exchange_id,ticker,currency) "
                             "VALUES (-1,'NOEXCHANGE','USD')")
        with pytest.raises(psycopg.errors.UniqueViolation):
            with conn.transaction():
                conn.execute("INSERT INTO market_data.daily_price "
                             "(data_vendor_id,symbol_id,price_date,open_price,high_price,"
                             "low_price,close_price,volume,batch_id) "
                             "SELECT data_vendor_id,symbol_id,price_date,open_price,high_price,"
                             "low_price,close_price,volume,batch_id FROM market_data.daily_price LIMIT 1")
    with pytest.raises(ValueError, match="timezone"):
        store.ingest(vendor="TEST", exchange="SYNTH", ticker="UNUSED",
                     timezone_name="UTC", bars=demo_bars(), source_label="test")


def test_missing_symbol_does_not_create_snapshot(database, tmp_path):
    store = MarketStore(database)
    with pytest.raises(ValueError, match="no rows"):
        export_snapshot(store, tmp_path / "absent", vendor="TEST", exchange="SYNTH",
                        tickers=["MISSING"], start=date(2024, 1, 2), end=date(2024, 1, 15))
    assert not (tmp_path / "absent").exists()


def test_migration_checksum_guard(database):
    with database.connect() as conn:
        version, checksum = conn.execute(
            "SELECT version,checksum FROM market_data.schema_migrations ORDER BY version LIMIT 1"
        ).fetchone()
        try:
            conn.execute("UPDATE market_data.schema_migrations SET checksum='invalid' WHERE version=%s",
                         (version,))
            with pytest.raises(ValueError, match="checksum"):
                migrate(database)
        finally:
            conn.execute("UPDATE market_data.schema_migrations SET checksum=%s WHERE version=%s",
                         (checksum, version))


def test_server_side_failure_rolls_back_all_rows_and_metadata(database):
    import psycopg
    ticker = "T" + uuid4().hex[:12].upper()
    with database.connect() as conn:
        # A temporary test constraint forces the second row to fail after the first insert.
        conn.execute("ALTER TABLE market_data.daily_price ADD CONSTRAINT test_reject_volume "
                     "CHECK (volume <> 987654321) NOT VALID")
        before = database_count(database)
        try:
            bars = [
                DailyBar(date(2024, 2, 1), 100, 102, 99, 101, 100),
                DailyBar(date(2024, 2, 2), 100, 102, 99, 101, 987654321),
            ]
            with pytest.raises(psycopg.errors.CheckViolation):
                ingest(MarketStore(database), ticker, bars)
            assert database_count(database) == before
            assert conn.execute("SELECT count(*) FROM market_data.symbol WHERE ticker=%s",
                                (ticker,)).fetchone()[0] == 0
        finally:
            conn.execute("ALTER TABLE market_data.daily_price DROP CONSTRAINT test_reject_volume")


def test_tiingo_pipeline_to_database_and_backtest(database, tmp_path):
    import json
    from quant_engine.datasets.tiingo_pipeline import ingest_tiingo
    ticker = "T" + uuid4().hex[:12].upper()
    records = [
        dict(date=b.price_date.isoformat() + "T00:00:00.000Z",
             open=int(b.open), high=int(b.high), low=int(b.low), close=int(b.close),
             volume=b.volume, divCash=0, splitFactor=1)
        for b in demo_bars()
    ]
    class SyntheticClient:
        def fetch(self, requested, **kwargs):
            assert requested == ticker
            return json.dumps(records if kwargs else
                              {"ticker": ticker, "exchangeCode": "NASDAQ"}).encode()
    store = MarketStore(database)
    options = dict(ticker=ticker, start=date(2024, 1, 2), end=date(2024, 1, 15),
                   archive_root=tmp_path / "raw")
    first = ingest_tiingo(SyntheticClient(), store, **options)
    second = ingest_tiingo(SyntheticClient(), store, **options)
    assert first["inserted"] == 10 and second["inserted"] == 0
    assert first["archive"] != second["archive"]
    with database.connect() as conn:
        label = conn.execute(
            "SELECT source_label FROM market_data.ingestion_batch WHERE id=%s",
            (first["batch_id"],),
        ).fetchone()[0]
        assert label.startswith("tiingo:") and ":sha256:" in label
    snapshot = export_snapshot(
        store, tmp_path / "snapshots", vendor="TIINGO", exchange="XNAS", tickers=[ticker],
        start=options["start"], end=options["end"],
    )
    result = Backtest(BacktestConfig(snapshot, (ticker,))).simulate_trading()
    assert result.metrics["final_equity"] == pytest.approx(100798.7)
