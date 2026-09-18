# Scope, validation, and roadmap

## Implemented in v0.1.0

- Original component roles and four event types, packaged with a CLI.
- Named-column standard/HFT CSV adapters, UTC timestamps, date filtering,
  intersection/strict alignment, and warm-up bars.
- One strategy trading multiple equities in a long-only, single-currency cash account.
- Buy-and-hold and moving-average strategies with full-window checks and fill-driven state.
- Full market-order fills at the next open, fixed basis-point slippage,
  and per-share commissions with a minimum fee.
- Cash reservations, gap-time revalidation, per-symbol weight limits, and order history.
- Fill-price accounting, consistent equity, idempotent fills, and end-of-data cleanup.
- Full-precision metrics, relative drawdowns, an initial equity baseline,
  and explicit handling of undefined Sharpe ratios.
- Non-overwriting exports and sequential parameter sweeps with isolated state.
- Synthetic, hand-checkable data and automated acceptance tests.

## Implemented additions (Unreleased)

The package version remains 0.1.0; these additions are not a separately tagged release.

- Optional PostgreSQL 16 storage with versioned schema migrations.
- Validated raw daily OHLCV, exact-decimal ingestion, transactional writes,
  identical-repeat detection, and rejection of conflicting historical prices.
- Scoped queries and new CSV snapshots with provenance manifests and file hashes.
- Tiingo downloads for one US-listed ticker per command, original-response
  archives, bounded retries, and rejection of reported dividends or splits.
- Offline data preparation without changing the event-driven replay loop.

The initial data target is **US equities, USD, daily bars**. See the
[database guide](datasets.md) and [Tiingo guide](tiingo.md).

## Acceptance tests

Run `.venv/bin/python -m pytest -q` from the project root after installation. Coverage includes:

- Unchanged equity without trades; hand-checked buys, sells, fees, and slippage.
- No fills on the signal bar; current-bar fills in the current snapshot.
- Gap rejections and retries; cash reservations across symbols.
- Final-bar order cancellation without an extra market event.
- Date filtering, warm-up, and complete moving-average windows.
- Explicit invalid-data and unsupported limit/partial-fill failures.
- Duplicate-fill handling, cash constraints, and position limits.
- Past results unchanged by changes to future market data.
- Isolated experiments, non-overwriting exports, and metric calculations.

Data tests also cover validation and provider handling with synthetic fixtures.
The default suite needs no database or live token. PostgreSQL tests are opt-in
and require a separate disposable database; follow the
[test setup](datasets.md#tests-and-current-limitations).

Development and execution have moved entirely to the WSL checkout at
`/home/linwei/projects/event_driven_quant_engine`.
On 2026-09-18, the project's virtual environment (Python 3.12.3, NumPy 2.5.3,
pandas 3.0.6) passed 96 tests; 10 PostgreSQL integration tests were skipped because
no isolated test database was configured. The CLI buy-and-hold DEMO returned
100,798.70 final equity and 1.30 commission.

Before migration, Windows Python with PostgreSQL 16 in WSL and a small live Tiingo
download/export/replay had been exercised locally. The database integration tests
and live download have not been rerun in the migrated Python environment. These
checks do not establish general data completeness, permissions for other requests,
or live-trading readiness.

## Planned extensions (not implemented)

Pending data work includes corporate-action accounting/storage, trading-calendar
completeness, historical ticker/index membership, controlled data revisions,
other providers, and scheduled/incremental download orchestration.

1. Short-account accounting: margin, borrowing costs and limits, liquidation rules,
   followed by pairs strategies.
2. Orders and matching: linked legs, partial fills, limit orders, user cancellation,
   volume constraints, and spread models.
3. Data: corporate actions, trading calendars, market time zones, mixed frequencies,
   and tradability flags.
4. Research: train/validation/test boundaries, walk-forward evaluation, consistent
   lagged features, model persistence, and reproducibility.
5. Interactive Brokers paper trading: a maintained client integration, incremental
   order/fill updates, account reconciliation, and reconnection handling.
6. Live trading, persistence, monitoring, and parallel experiments only after the
   required execution and account safeguards are in place.

Packaging work still pending includes dependency locking and automated
cross-platform verification. Before expanding beyond the initial US daily scope,
define additional market, short-selling, and corporate-action semantics.
Live trading requires more than replacing one execution class.

See the [migration guide](migration.md) for extension contracts and the
[README](../README.md) for installation and current behavior.
