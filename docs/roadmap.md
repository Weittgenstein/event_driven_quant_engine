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

## Acceptance tests

Run `python -m pytest -q` from the project root after installation. Coverage includes:

- Unchanged equity without trades; hand-checked buys, sells, fees, and slippage.
- No fills on the signal bar; current-bar fills in the current snapshot.
- Gap rejections and retries; cash reservations across symbols.
- Final-bar order cancellation without an extra market event.
- Date filtering, warm-up, and complete moving-average windows.
- Explicit invalid-data and unsupported limit/partial-fill failures.
- Duplicate-fill handling, cash constraints, and position limits.
- Past results unchanged by changes to future market data.
- Isolated experiments, non-overwriting exports, and metric calculations.

Passing these tests does not establish live-trading readiness.

## Planned extensions (not implemented)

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
cross-platform verification. Before expanding the account model, choose a target
market and frequency and define short-selling and corporate-action semantics.
Live trading requires more than replacing one execution class.

See the [migration guide](migration.md) for extension contracts and the
[README](../README.md) for installation and current behavior.
