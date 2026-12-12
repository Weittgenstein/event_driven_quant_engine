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
- Single-symbol Tiingo downloads and sequential stock list updates, original-response
  archives, bounded retries, and transactional storage of reported dividends and splits.
- Gap planning, per-run HTTP budgets, request pacing and resumable updates
  with per-range status reports.
- Format 2 daily snapshots, prior-share cash dividends, whole-share splits,
  split order cancellations and point-in-time moving-average adjustments.
- Optional XNYS-based daily session checks and snapshot quality reports for
  XNYS, XNAS, ARCX and XASE.
- Offline data preparation with database-free replay.
- Phase 5A [daily research panels](universe.md) with dated membership and
  suspension changes, observed history and close-time eligibility filters.
- Phase 5B [factor engine](factors.md) with versioned definitions, an in-memory
  registry, five starter factors and a historical prefix comparison.
- Phase 5C [factor operators](factors.md#factor-operators) with rolling statistics,
  masked cross-sectional transforms, decay functions and numerical tests.
- Phases 5D–5G [research workflow](factors.md#full-research-workflow) with
  30 factors, cross-sectional preprocessing, immutable Parquet caches and
  multi-cutoff leakage checks on both raw and processed data.
- Phase 6 [factor evaluation](research.md) with forward returns, purged splits,
  daily IC and Rank IC, quantile spreads, horizon comparisons, stability,
  turnover, training-only redundancy screening and offline reports.
- Phases 7A–7B [multi-factor scoring and Top-K targets](allocation.md) with signed weights,
  daily scaling, minimum factor coverage, cash reserves and position caps.
- Phase 7C [target order sizing](allocation.md#from-targets-to-trades) with
  pending-order checks, lot rounding and estimated transaction costs.
- Phase 7D [target execution](allocation.md#executing-a-batch) with additions,
  reductions, sell-first matching and opening cash checks.
- Phase 7E [daily union replay](universe.md#daily-union-replay) with explicit calendars,
  dated membership, suspension and delisting controls, and a session audit.
- Phase 7F [periodic targets](allocation.md#periodic-rebalancing) on daily,
  weekly and monthly schedules with per-batch turnover limits, actual fill
  attribution and execution cost comparisons.
- Phase 7G [portfolio comparisons](comparison.md) with a matched equal-weight
  benchmark, independently checked daily ledgers and an offline report.
- Phase 8A [ML datasets](ml.md) with separate prediction inputs, purged
  time splits, sample audits and as-of label maturity checks.
- Phase 8B–8G [prediction studies](ml.md) with linear and tree models,
  training-only scaling, validation selection, rolling refits, versioned
  artifacts and matched out-of-sample account comparisons.
- Phase 9 [point-in-time fundamentals](fundamentals.md) with versioned USD
  statements, PostgreSQL and CSV round trips, historical filing lineage,
  and eleven financial factors for research, prediction and portfolio replay.
- Phase 10 [portfolio risk and optimization](risk.md) with trailing covariance,
  exposure analysis, minimum variance, risk parity, mean-variance optimization,
  joint constraints, matched replays and realized risk attribution.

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

On 2026-12-12 the WSL checkout passed 223 tests including isolated PostgreSQL
integration tests. The [AAPL reconciliation](tiingo.md#august-2020-aapl-reconciliation)
used public offline data. Live Tiingo downloads remain unverified after migration.

## Planned extensions (not implemented)

| Phase | Focus |
| --- | --- |
| 11 | Factor discovery, experiment tracking and multiple-testing controls |
| 12 | Margin, borrowing, liquidation, market neutrality, pairs and linked orders |
| 13 | Paper trading, execution reconciliation, monitoring and live infrastructure |

Further data work includes historical membership sources, ticker changes,
delisting settlements, payment dates, fractional share settlement, controlled revisions,
venue-specific calendars, additional providers and scheduled downloads.
Execution work includes partial fills, limit orders, user cancellation, volume
limits and spread models.

Packaging work still pending includes dependency locking and automated
cross-platform verification. Before expanding beyond the initial US daily scope,
define additional market, short-selling, and corporate-action semantics.
Live trading requires more than replacing one execution class.

See the [migration guide](migration.md) for extension contracts and the
[README](../README.md) for installation and current behavior.
