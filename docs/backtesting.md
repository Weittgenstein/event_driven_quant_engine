# Daily backtesting reference

[Quant Research Lab](../README.md) uses an event-driven simulator to replay one
strategy across multiple equities. The four queued event types are `MARKET`,
`SIGNAL`, `ORDER` and `FILL`. Order status changes use direct callbacks.

## Examples

```bash
.venv/bin/python -m quant_engine --help
.venv/bin/python examples/run_backtest.py
.venv/bin/python examples/run_grid_search.py
.venv/bin/python examples/replay_targets.py --dynamic --compare --max-turnover 0.25
```

The first two Python scripts exercise moving averages and parameter sweeps.
The last compares rebalancing frequencies with dynamic membership and costs.
For a minimal buy-and-hold example see the [quickstart](../README.md#quickstart).

## Code map

```text
src/quant_engine/
  event.py          Events and order-status notifications
  config.py         Validated configuration and UTC timestamps
  data.py           DataHandler and standard/HFT CSV adapters
  universe/         Daily research panels and membership changes
  research/         Forward labels, sample splits, diagnostics and offline reports
  ml/               Features, model selection, walk-forward forecasts and audited replays
  factors/          Daily factors, operators, preprocessing, storage and audits
  fundamentals/     Versioned quarterly statements and point-in-time panel enrichment
  allocation/       Close-time multi-factor scoring and long-only targets
  risk/             Covariance, exposures, constrained allocation and realized attribution
  comparison/       Matched benchmark, account reconciliation and HTML reports
  strategy.py       Strategy interface and fill/order callbacks
  strategies/       Buy-and-hold, moving-average and periodic target strategies
  portfolio.py      Sizing, cash reservations, accounting, snapshots
  execution.py      Next-bar-open simulated execution
  backtest.py       Component assembly, queue dispatch, run lifecycle
  performance.py    Returns, Sharpe ratio, drawdowns
  result.py         Structured results and exports
  optimisation.py   Independent sequential parameter experiments
  datasets/         Optional offline data preparation, separate from replay
    __main__.py     Data CLI entry point
    config.py       PostgreSQL connection settings
    models.py       Validated DailyBar contract
    providers/      Tiingo HTTP adapter and normalization
    tiingo_pipeline.py  Download archival and ingestion orchestration
    store.py        Transactional ingestion and scoped queries
    export.py       CSV snapshots and provenance manifests
    migrate.py      Ordered, checksummed SQL migrations
    migrations/     Packaged database schema SQL
  __main__.py       Command-line entry point
tests/              Acceptance tests
examples/           Runnable examples and synthetic data
docs/               Data guides, migration guide, roadmap, publication checklist
```

Suggested reading order: `examples/run_backtest.py` -> `Backtest.__init__()` ->
`_generate_trading_instances()` -> `_run_backtest()` -> `_handle_market()` ->
`Portfolio.update_signal()` -> `SimulatedExecutionHandler.on_market()` ->
`Portfolio.update_fill()` -> `_output_performance()`.

## Python API

Run from the project root after [installation](../README.md#quickstart).

```python
from quant_engine import Backtest, BacktestConfig
from quant_engine.strategies import MovingAverageCrossStrategy

config = BacktestConfig(
    csv_dir="examples/data",
    symbol_list=("DEMO",),
    initial_capital=100_000,
    base_quantity=100,
    commission_per_share=0.013,
    minimum_commission=1.30,
    slippage_bps=5,
    periods_per_year=252,
)
result = Backtest(
    config,
    strategy=MovingAverageCrossStrategy,
    strat_params_dict={"short_window": 2, "long_window": 4},
).simulate_trading()
print(result.metrics)
print(result.fills)
output_path = result.save("outputs")
```

`simulate_trading()` returns a `BacktestResult`. Each `Backtest` runs only once.
Create a fresh instance for another experiment to isolate iterators, queues,
positions, and strategy state.

## Result files

Each save creates a unique directory containing `equity.csv`, `positions.csv`,
`orders.csv`, `fills.csv`, `signals.csv`, `order_updates.csv`, and `summary.json`.
The summary records metrics, configuration, component names, runtime versions,
CSV SHA-256 hashes, source paths, and data time ranges.

Grid searches also save `experiment.json` and `summary.csv`, with individual
results under `runs/`. Existing runs are not overwritten. If an experiment fails,
completed runs remain, but the final grid summary is not written.
Exports may contain absolute local paths: review them before sharing.

## Event timing and execution

A bar's timestamp labels its period. Open and close are logical phases within
that label, not separate exchange timestamps. A fill must satisfy
`fill.timeindex > order.datetime`. Simulation time is independent of wall-clock time.

1. Advance one bar on the shared timeline and emit `MARKET`.
2. Apply reported dividends and splits, mark at opening prices and match surviving orders.
3. Queue and process each `FILL`, updating the account before matching the next order.
4. At the close, mark positions at closing prices, calculate `SIGNAL` events,
   and turn them into pending `ORDER` events.
5. Record the closing snapshot, including fills, fees, and new cash reservations.

An initial account row is recorded one nanosecond before the first trading bar,
with normalized equity of 1. It is an accounting baseline, not an extra bar,
and is excluded from the Sharpe return observation count.

At end of data, pending orders are cancelled and reservations released. There is
no duplicate market event, extra snapshot, or forced liquidation. The final
snapshot reflects released cash; cancellation history remains in the order records.

`on_fill()` and `on_order_update()` synchronize strategy state only; they must not
emit signals. Signals are allowed only during the tradable close phase in
`calculate_signals()`. Overrides should call parent callbacks to preserve
`positions` and `pending_symbols`.

## CSV data and date ranges

Provide one header-bearing `<symbol>.csv` per symbol, with columns:

```text
datetime,open,high,low,close,volume
```

Columns are identified by name, not position. Names are normalized for case,
surrounding whitespace, and spaces. `Date` and `timestamp` are aliases for
`datetime`; `Adj Close` and `adjusted_close` map to optional `adj_close`.
The HFT adapter accepts additional columns such as `vw_av_price` and `num_trans`
while reusing shared replay; it is not a high-frequency market simulator.

The reader sorts timestamps and rejects missing required columns, missing or
duplicate timestamps, nonfinite numeric data, nonpositive prices, negative volume,
and inconsistent OHLC bounds. Naive timestamps are interpreted as UTC; aware
timestamps are converted to UTC.

`start_date` and `end_date` are exact, inclusive timestamps. A date-only value
means midnight, not the entire day. For intraday data, supply an explicit
end-of-day timestamp if that is the intended boundary.

`warmup_bars` exposes a specified number of shared bars before `start_date`,
without orders or trading snapshots. Insufficient history raises an error.
Without a start date, the first `warmup_bars` observations are used for warm-up.
The moving-average strategy also requires a complete `long_window`.

Default `alignment="intersection"` retains timestamps present in every symbol.
`alignment="strict"` requires identical input timelines after end-date filtering.
`alignment="union"` preserves standard daily sessions with missing bars.
See [valuation and cancellation rules](universe.md#daily-union-replay).
There is no forward filling: missing bars do not become artificial tradable data.
Metadata records pre-alignment and replay counts. Different calendars or
frequencies can discard substantial data under intersection alignment.

## Daily dividends and splits

For stored daily prices, use the [format 2 export](datasets.md#csv-snapshot-contract).
Standard CSVs can also supply paired `div_cash` and `split_factor` columns
(aliases `divCash` and `splitFactor`). Use UTC-midnight session labels and
0 and 1 on ordinary days. Omitting both columns assumes no events.
Intersection alignment fails if it would drop a reported event from the
replay period, including warm-up.

The simulator credits `shares_before * div_cash` before matching opening orders,
then multiplies prior holdings by `split_factor`. A same-day buyer receives
no dividend. A same-day seller keeps it. Cash becomes available on the event
date because the input has no payment date. Taxes, delayed settlement and
reinvestment are outside the model. Check the provider's per-share basis
before using simultaneous dividends and splits.

A split cancels that symbol's pending orders and releases their reservations.
The strategy may submit a new order at the close. Full exits can sell an odd
lot, but a fractional post-split share count stops replay. No cash-in-lieu
price is assumed. Warm-up only affects history. Trading-period events appear
in `result.corporate_actions` and, when present, `corporate_actions.csv`.

For example, 100 shares at $100 become 200 shares at $49 after a factor of 2
and a $2 dividend per prior share. The position is worth $9,800 and cash
increases by $200, preserving the original $10,000 before trading costs.

The daily return is `(close * split_factor + div_cash) / prior_close - 1`.
`get_adjusted_closes(symbol, N)` scales earlier closes by
`close / (close * split_factor + div_cash)` for each subsequent published
event in the window. Raw bars and earlier account snapshots remain unchanged.

## Account and cost assumptions

- Matching and valuation always use raw OHLC. The built-in moving average
  uses closes adjusted for events published so far. Provider `adj_close` remains
  available to custom research. Delisting settlement and foreign exchange are unsupported.
- Each run has one strategy ID and may trade multiple equities. The account is
  long-only, unleveraged, and single-currency. `SHORT` signals are rejected.
- For `LONG`, entry size is `floor(base_quantity * strength / lot_size) * lot_size`.
  A zero rounded quantity raises an error. Existing long positions are not added
  to; `EXIT` closes the actual full position.
- [Target batches](allocation.md#executing-a-batch) support additions and
  reductions. Buys may depend on earlier sales in the batch. Reservations
  cover only existing cash.
- Buy estimates use the current close, slippage, and commission. Only one
  pending order per symbol is allowed. Cash and `max_position_weight` are checked
  again at the next open. A gap can reject the entire order; it is not resized.
  Processing order can affect which trades succeed when cash is scarce.
- Sells require existing holdings and sufficient resulting cash after fees and
  other reservations.
- Commission is `max(minimum_commission, quantity * commission_per_share)`.
  This is a configurable model, not a statement of any broker's current pricing.
  Fixed basis-point slippage raises buy prices and lowers sell prices.
- Only market orders and full fills are supported. There is no order book,
  spread model, execution-latency model, volume participation limit, or partial fill.
  Daily volume is unavailable at the open. Union replay blocks new orders at zero-volume closes.
- `FillEvent` separates per-share `fill_price` from `quantity` and requires an
  explicit commission. Identical repeated fill IDs are ignored; conflicting
  duplicates, unknown orders, and partial fills raise errors.

## Metrics and research limitations

`total_return` and `max_drawdown` are fractions: `0.05` means 5%.
Sharpe uses a zero benchmark, sample standard deviation (`ddof=1`), and configured
`periods_per_year`. Insufficient observations or zero volatility produce
`None` (`null` in JSON), not infinity.

Drawdown duration counts snapshot observations, not calendar days, and includes
unrecovered drawdowns. Annualization must match the actual return sampling period.
A parameter sweep on the same sample is not out-of-sample validation.

This software is for learning and research, not investment advice or a guarantee
of trading performance. Review model assumptions before interpreting results.
