# PostgreSQL daily-data module

This optional module manages offline raw daily bars before a backtest. It does
not change the event-driven loop. The [Tiingo adapter](tiingo.md) provides
optional EOD downloads with raw-response archival and corporate-action rejection.
PostgreSQL 16 is the initial tested database version. This module is an unreleased
addition; the package version remains 0.1.0. CSV-only backtests do not require it.

## Install

From the project root in Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[database,test]"
```

On WSL/Linux, substitute `.venv/bin/python`. The commands below use `python`
to mean the project's interpreter, not an unrelated system/Conda interpreter.

## Connection settings

The existing PostgreSQL service may run in WSL while Python runs on Windows.
Default settings are:

| Environment variable | Default |
| --- | --- |
| `QUANT_DB_HOST` | `127.0.0.1` |
| `QUANT_DB_PORT` | `5432` |
| `QUANT_DB_NAME` | `quant_data` |
| `QUANT_DB_USER` | `quant_user` |
| `QUANT_DB_PASSWORD` | Unset; CLI prompts without echoing |

Every connection requests UTC and uses a five-second connection timeout.
See [.env.example](../.env.example) for the nonsecret template. **The module does
not automatically load .env files.** Set environment variables explicitly if
changing defaults; otherwise use the password prompt. For example:

```powershell
$env:QUANT_DB_HOST = "127.0.0.1"
$env:QUANT_DB_NAME = "quant_data"
python -m quant_engine.datasets check
```

Do not put passwords in command arguments, committed files, screenshots, or source
labels. CLI driver errors deliberately omit raw connection details. The Python
API raises the original driver exceptions, so applications must avoid logging
credentials from them. A remote deployment needs its own TLS/network policy;
this initial setup is intended for local development.

## Daily use and database location

The usual workflow is download/import, export, then replay. For real data, follow
the [Tiingo walkthrough](tiingo.md). Reuse an existing snapshot when changing only
the strategy; export again when selecting a different stored range. Downloads
are only needed for additional source data and consume provider requests.

The database `quant_data` contains the `market_data` schema, which groups this
module's tables. This schema is not the local `market_data/` directory: that
directory contains JSON archives and CSV snapshots, not PostgreSQL table files.

For an existing Ubuntu WSL installation, these optional checks run in Windows
PowerShell (replace `Ubuntu` if your distribution has another name):

```powershell
wsl -d Ubuntu -- pg_isready
# Only if the existing PostgreSQL service is stopped:
wsl -d Ubuntu -- sudo service postgresql start
```

Service readiness does not verify application credentials. Use the `check`
command to verify login. Do not install another server just to use the module
from Windows if the existing WSL server is reachable.

## Initialize and run a synthetic round trip

A database and login role must already exist. The configured role needs permission
to create a schema in that database; a local project-database owner is sufficient.
The tools do not create roles, databases, or change server authentication.

First apply migrations:

```powershell
python -m quant_engine.datasets migrate
```

This creates the `market_data` schema inside the configured database, not a new
database. Use this schema exclusively for this module. Existing databases and
tables outside the schema are not modified. Re-running migrations is a no-op.
Applied SQL files are checksummed; append a new numbered migration for future
changes instead of editing an applied file.
Checksums normalize CRLF/LF line endings so a Windows-to-WSL checkout does not
appear to change an applied migration.

Insert the built-in synthetic example, then deliberately repeat it:

```powershell
python -m quant_engine.datasets seed-demo
python -m quant_engine.datasets seed-demo
```

The first run inserts 10 bars. The second inserts zero and reports 10 unchanged
bars. Both successful attempts have separate audit batches.
The vendor is `SYNTHETIC`, exchange is `SYNTH`, and ticker is `DEMO`.
These are not real security-master records. The dates deliberately reproduce
the existing teaching fixture, including a US market holiday; the fixture is
not validated against a real trading calendar.

Export a snapshot:

```powershell
python -m quant_engine.datasets export --vendor SYNTHETIC --exchange SYNTH --symbols DEMO --start 2024-01-02 --end 2024-01-15 --output-dir market_data/snapshots
```

After export succeeds, copy the printed snapshot directory. In PowerShell:

```powershell
$snapshotPath = Read-Host "Paste the exported snapshot directory (without surrounding quotes)"
python -m quant_engine --csv-dir "$snapshotPath" --symbols DEMO --strategy buyhold --output-dir outputs
```

Expected final equity is **100,798.70**, with one fill and commission of **1.30**.
No PostgreSQL connection is needed during replay after the CSV has been exported.
The prompt needs the actual directory, not a placeholder. For Bash, use the
[shell-specific example](tiingo.md#export-and-replay) with `--symbols DEMO` instead.

## Tables and contracts

| Table | Responsibility |
| --- | --- |
| `schema_migrations` | Applied SQL versions, checksums, timestamps |
| `exchange` | Unique exchange code and IANA timezone name |
| `data_vendor` | Unique source identifier |
| `symbol` | Internal ID, exchange-specific ticker, USD currency |
| `ingestion_batch` | Successful import attempts, normalized content hash and counts |
| `daily_price` | Raw OHLCV by vendor, internal symbol ID, and session date |

Prices use PostgreSQL `numeric` without implicit fixed-scale rounding. The API
accepts decimal strings, integers, or `Decimal`, not binary floats. Prices must
be positive, finite, below 1e20, and have at most 12 fractional digits. Volume is
a nonnegative signed 64-bit integer. Invalid OHLC bounds and duplicate input
dates are rejected, not repaired.

The daily-price business key is `(data_vendor_id, symbol_id, price_date)`.
Identical repeats are no-ops for price rows; conflicting existing prices reject
the entire batch. Corrections/revisions are not supported yet. Metadata and prices
are committed atomically; a failed ingestion leaves no successful batch record.
Failed attempts are reported to the caller but not durably logged in a separate
failure table in this version.

A transaction-scoped advisory lock serializes this module's ingestion and migration
operations for simplicity. Other writers must not bypass the module. This is not
a high-throughput ingestion service. Queries explicitly filter vendor, exchange,
symbols, and inclusive session-date range in a repeatable-read transaction.

## CSV snapshot contract

Every export creates a new directory with one `<ticker>.csv` per requested symbol
and a `manifest.json`. It does not overwrite existing snapshots.

- Columns: `datetime,open,high,low,close,volume`.
- Dates are exported as UTC-midnight **session labels**, not actual market opens.
- All prices are raw; adjusted prices are not silently substituted.
- The manifest includes query scope, date semantics, row counts, actual ranges,
  source batch IDs, exchange timezone, and SHA-256 hashes.
- Missing symbols fail the export. Missing sessions are not filled; calendar
  completeness is not checked yet.
- An interrupted write remains under an `.incomplete-*` directory and must not be
  used for backtesting. A completed directory is published only after all files
  and the manifest are written.
- Snapshots are immutable by convention, not filesystem-enforced. Keep the manifest
  with the CSVs. The existing DataHandler hashes CSV inputs but does not automatically
  validate or ingest the companion manifest.

Local `market_data/` and `outputs/` files are ignored by Git. Back them up separately.
The PostgreSQL data directory lives in WSL; do not copy its live files as a substitute
for a database backup.

## Python API

```python
from datetime import date
from quant_engine.datasets import DatabaseConfig, DailyBar, MarketStore

# Supply credentials through the environment or a secure caller.
store = MarketStore(DatabaseConfig.from_env())
batch = store.ingest(
    vendor="SYNTHETIC",
    exchange="SYNTH",
    ticker="EXAMPLE",
    timezone_name="America/New_York",
    source_label="synthetic tutorial v1",
    bars=[DailyBar(date(2024, 1, 2), "100", "102", "99", "101", 10000)],
)
print(batch)
```

`source_label` is a short nonsecret provenance label, not a URL containing API keys.
The stored content hash describes normalized bars, not an original provider response.
The [Tiingo pipeline](tiingo.md) adds raw-response archival and bounded API retries.
Other provider adapters and account-wide quota scheduling remain future work.

## Tests and current limitations

```powershell
python -m pytest -q
```

The default suite runs without a database and skips PostgreSQL integration tests.
To run integration tests, provision a **separate disposable database** whose name
starts with `quant_test_`. Set `QUANT_TEST_DB_NAME` to that name and set the normal
connection variables for its server and role, then run:

```powershell
python -m pytest -q -m postgres
```

Tests create schema and synthetic rows in the test database. They do not prompt for
passwords and do not delete the database afterward. Never point them at coursework
or research data; prefix validation is a guard, not proof that a database is disposable.

The initial implementation does not cover corporate-action storage/accounting,
historical ticker aliases, historical index membership, data revisions, calendar
validation, multi-currency accounts, or adjusted datasets. Tiingo is the first
provider adapter; no other provider is implemented.
The internal symbol ID is stable, but ticker reassignment and exchange changes
still require a future security-master lifecycle design.
