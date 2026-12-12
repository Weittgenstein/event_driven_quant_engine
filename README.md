# Event-Driven Quant Engine

A small event-driven backtesting engine for learning and research, based on the
reference architecture in *Successful Algorithmic Trading*.

Version **0.1.0** preserves the `Backtest`, `DataHandler`, `Strategy`, `Portfolio`,
and `ExecutionHandler` roles and four events: `MARKET`, `SIGNAL`, `ORDER`, and `FILL`.
It supports historical CSV replay, one strategy across multiple equities, and a
long-only, single-currency cash account. **It is not a live-trading system.**

The current working tree includes an **unreleased optional data module** for US
equities in USD at daily frequency: Tiingo downloads, raw-response archives,
PostgreSQL storage, and CSV snapshot export. The package version remains 0.1.0.

## Development environment and installation

Development, execution, and maintenance now take place entirely in WSL at:

```text
/home/linwei/projects/event_driven_quant_engine
```

Use this checkout and its Linux virtual environment for ongoing work. The former
Windows-drive checkout is no longer the development location. All shell commands
in these guides use Bash inside WSL, from the project root:

```bash
cd /home/linwei/projects/event_driven_quant_engine
```

Python **3.11 or newer** is required. The migrated workspace already has a `.venv`;
use `.venv/bin/python` directly, without activation. For a fresh checkout or when
rebuilding the environment:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[test]"
```

Some Linux distributions require a separate OS package for `venv` support.
Virtual environments are local and excluded from Git. Recreate them after moving
to another OS, machine, or project path; do not copy an existing `.venv`.

Run the demo and tests:

```bash
.venv/bin/python -m quant_engine --csv-dir examples/data --symbols DEMO --strategy buyhold --output-dir outputs
.venv/bin/python -m pytest -q
```

Local WSL verification on **2026-09-18** used Python **3.12.3**, NumPy **2.5.3**,
and pandas **3.0.6**: **96 tests passed and 10 PostgreSQL integration tests were
skipped** because no isolated test database was configured. The CLI DEMO finished
with equity **100,798.70** and commission **1.30**. Package imports were confirmed
to resolve to this WSL checkout. PostgreSQL integration tests and a live Tiingo
request were not rerun during this verification.

Dependencies are declared in [pyproject.toml](pyproject.toml). Versions are not yet
locked; the versions above record this local check, not installation constraints.
Fresh installs may resolve to newer compatible versions.

### Naming

| Name | Purpose |
| --- | --- |
| `event_driven_quant_engine` | Project directory / suggested repository name |
| `personal-quant-engine` | Python distribution name in `pyproject.toml` |
| `quant_engine` | Python import name and `python -m` entry point |

Renaming the outer directory does not require renaming the Python package.

## Examples

```bash
.venv/bin/python examples/run_backtest.py
.venv/bin/python examples/run_grid_search.py
.venv/bin/python -m quant_engine --help
```

`examples/data/DEMO.csv` contains synthetic teaching data, not historical prices.
The buy-and-hold CLI demo starts with 100,000, buys 100 shares at the second bar's
open of 103, and pays 1.30 in commission. With a final price of 111, expected
equity is **100,798.70**, with one fill. The Python scripts use moving-average
strategies, so their results differ.

## Optional real-data workflow

The synthetic examples need neither PostgreSQL nor a Tiingo account. For real
data, first provision a database and login role as described in the
[database guide](docs/datasets.md). Python and the local PostgreSQL service run
inside WSL; use the existing service.

From the project root in **WSL Bash**, not in `psql`:

```bash
.venv/bin/python -m pip install -e ".[database,test]"
.venv/bin/python -m quant_engine.datasets check
.venv/bin/python -m quant_engine.datasets migrate
.venv/bin/python -m quant_engine.datasets fetch-tiingo --symbol AAPL --start 2024-01-02 --end 2024-01-31
```

Supply the database password and Tiingo token at the hidden prompts or through
documented environment variables. `.env` files are not loaded automatically.
Run migrations on first setup and when new migrations are added. `seed-demo`
is optional synthetic testing, not a real-data prerequisite.

After a successful download, use its returned exchange code. For AAPL on `XNAS`:

```bash
.venv/bin/python -m quant_engine.datasets export --vendor TIINGO --exchange XNAS --symbols AAPL --start 2024-01-02 --end 2024-01-31 --output-dir market_data/snapshots
read -r -p "Paste the snapshot directory printed by export (without surrounding quotes): " snapshot_path
.venv/bin/python -m quant_engine --csv-dir "$snapshot_path" --symbols AAPL --strategy buyhold --output-dir outputs
```

Continue only after each command succeeds. Paste the actual exported directory,
not a placeholder such as `SNAPSHOT_DIRECTORY`. See the
[Tiingo guide](docs/tiingo.md) for the full download and replay workflow.

Downloads archive original JSON and import validated raw OHLCV into PostgreSQL.
Exports create new CSV snapshots with provenance manifests. Replay needs no API
or database connection. Reuse snapshots for new strategies; export another stored
range when needed; download only when additional source data is needed.

For a stock list, preview [incremental updates](docs/tiingo.md#incremental-updates)
with the following command. Omit `--dry-run` to download missing sessions.

```bash
.venv/bin/python -m quant_engine.datasets update-tiingo --exchange XNAS --symbols AAPL MSFT --start 2024-01-02 --max-requests 10 --dry-run
```

Downloads store reported dividends and splits. Run `datasets migrate` before
upgrading existing workflows. Inspect events with [`datasets actions`](docs/tiingo.md#dates-prices-and-corporate-actions).
Use `export --include-actions` for ranges containing events. Use
[`datasets validate`](docs/datasets.md#daily-session-validation) to check stored
sessions or `export --validate` to include a report in the manifest. Missing sessions
are not filled; conflicting historical prices are rejected, not overwritten.
Read the [Tiingo safety checks](docs/tiingo.md) before selecting a range. Keep
credentials, raw responses, snapshots, and database backups out of Git.

## Cross-sectional research

Run `.venv/bin/python examples/research_panel.py` for a two-stock example
with delayed membership and a suspension. The [daily panel guide](docs/universe.md)
covers date-by-symbol matrices, time cutoffs, snapshot verification and
eligibility filters. See [daily union replay](docs/universe.md#daily-union-replay) for gaps.

Run `.venv/bin/python examples/run_factors.py` to compute the five starter
factors on synthetic data. For the [full 30-factor workflow](docs/factors.md#full-research-workflow)
including daily preprocessing, Parquet storage and historical leakage checks, run

```bash
.venv/bin/python -m pip install -e ".[research]"
.venv/bin/python examples/research_factors.py
```

The full example uses synthetic data by default and makes no network requests.

Run `.venv/bin/python examples/evaluate_factors.py` for the [factor evaluation
workflow](docs/research.md). It generates an offline HTML report with
training, validation and test results, horizon comparisons and turnover.
The default stock pool is synthetic.

Run `.venv/bin/python examples/build_portfolio.py` for [multi-factor scoring
and Top-K portfolio targets](docs/allocation.md) on synthetic prices.
Run `.venv/bin/python examples/replay_targets.py` to execute daily targets
on aligned synthetic bars with slippage and commission.
Add `--dynamic` to replay a [suspension and constituent exit](docs/universe.md#membership-suspensions-and-delisting).
Compare daily, weekly and monthly [turnover and trading costs](docs/allocation.md#turnover-limits-and-execution-costs)
with `.venv/bin/python examples/replay_targets.py --dynamic --compare --max-turnover 0.25`.

Run `.venv/bin/python examples/compare_portfolios.py` for an [audited portfolio
comparison](docs/comparison.md) with an eligible equal-weight benchmark,
matched costs, offline charts and both account ledgers.

Run `.venv/bin/python examples/build_ml_dataset.py` for [supervised samples and
unlabeled prediction inputs](docs/ml.md) with multi-horizon label maturity checks.

Install `.[ml]` and run `.venv/bin/python examples/compare_models.py` for the
[walk-forward prediction and portfolio study](docs/ml.md). It includes validation
selection, saved models, prediction audits and three reconciled accounts.

Add `--demo-statements` to either evaluation or model comparison to exercise
[point-in-time quarterly financials](docs/fundamentals.md) and eleven additional factors.

Run `.venv/bin/python examples/compare_models.py --risk --max-sector .35 --max-volatility .2`
for [risk estimates, constrained optimization and six-account attribution](docs/risk.md).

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

Run from the project root after installation:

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
See [valuation and cancellation rules](docs/universe.md#daily-union-replay).
There is no forward filling: missing bars do not become artificial tradable data.
Metadata records pre-alignment and replay counts. Different calendars or
frequencies can discard substantial data under intersection alignment.

## Daily dividends and splits

For stored daily prices, use the [format 2 export](docs/datasets.md#csv-snapshot-contract).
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
- [Target batches](docs/allocation.md#executing-a-batch) support additions and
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

## Documentation and source provenance

- [PostgreSQL data storage and CSV snapshots](docs/datasets.md)
- [Tiingo daily-data download and safety checks](docs/tiingo.md)
- [Migration and extension guide](docs/migration.md)
- [Implemented scope and roadmap](docs/roadmap.md)
- [Pre-publication checklist](docs/publishing.md)

The book reference material is not included in this WSL checkout and is not
needed to install or run the engine. If retained separately in `code_reference/`,
keep it outside version control. Its redistribution permission has not been
established. No project-wide open-source license has been
selected. Before public distribution, review permissions for both the reference
material and adapted code. Attribution alone does not resolve that review.
