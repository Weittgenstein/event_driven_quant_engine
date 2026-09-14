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

## Installation

Use Python **3.11 or newer** with `pip` and `venv`. Download or clone the repository
and open a terminal in the root directory containing `pyproject.toml`.
Virtual environments are local; they are not included in the repository.

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m quant_engine --csv-dir examples/data --symbols DEMO --strategy buyhold --output-dir outputs
.\.venv\Scripts\python.exe -m pytest -q
```

These commands do not require activation or a PowerShell execution-policy change.

### Linux, WSL, and macOS

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[test]"
.venv/bin/python -m quant_engine --csv-dir examples/data --symbols DEMO --strategy buyhold --output-dir outputs
.venv/bin/python -m pytest -q
```

Some Linux distributions require a separate OS package for `venv` support.
Recreate the environment after moving to another OS, machine, or project path;
do not copy an existing `.venv`.

Below, `python` means this environment's interpreter. Activate it first or use
the explicit path above. Windows has been tested locally; Linux/WSL/macOS
verification is pending for the complete engine. Windows Python connecting to
PostgreSQL 16 in WSL has been exercised locally; this is not full Linux validation.

Dependencies are declared in [pyproject.toml](pyproject.toml). The root
`requirements.txt` is a legacy development-environment snapshot, **not** the
engine's installation specification. Versions are not yet locked; fresh installs
may resolve to newer compatible versions.

### Naming

| Name | Purpose |
| --- | --- |
| `event_driven_quant_engine` | Project directory / suggested repository name |
| `personal-quant-engine` | Python distribution name in `pyproject.toml` |
| `quant_engine` | Python import name and `python -m` entry point |

Renaming the outer directory does not require renaming the Python package.

## Examples

```bash
python examples/run_backtest.py
python examples/run_grid_search.py
python -m quant_engine --help
```

`examples/data/DEMO.csv` contains synthetic teaching data, not historical prices.
The buy-and-hold CLI demo starts with 100,000, buys 100 shares at the second bar's
open of 103, and pays 1.30 in commission. With a final price of 111, expected
equity is **100,798.70**, with one fill. The Python scripts use moving-average
strategies, so their results differ.

## Optional real-data workflow

The synthetic examples need neither PostgreSQL nor a Tiingo account. For real
data, first provision a database and login role as described in the
[database guide](docs/datasets.md). Windows can use an existing WSL PostgreSQL
service; a second server installation is unnecessary when that connection works.

From the project root in **Windows PowerShell**, not in `psql`:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[database,test]"
.\.venv\Scripts\python.exe -m quant_engine.datasets check
.\.venv\Scripts\python.exe -m quant_engine.datasets migrate
.\.venv\Scripts\python.exe -m quant_engine.datasets fetch-tiingo --symbol AAPL --start 2024-01-02 --end 2024-01-31
```

Supply the database password and Tiingo token at the hidden prompts or through
documented environment variables. `.env` files are not loaded automatically.
Run migrations on first setup and when new migrations are added. `seed-demo`
is optional synthetic testing, not a real-data prerequisite.

After a successful download, use its returned exchange code. For AAPL on `XNAS`:

```powershell
.\.venv\Scripts\python.exe -m quant_engine.datasets export --vendor TIINGO --exchange XNAS --symbols AAPL --start 2024-01-02 --end 2024-01-31 --output-dir market_data/snapshots
$snapshotPath = Read-Host "Paste the snapshot directory printed by export (without surrounding quotes)"
.\.venv\Scripts\python.exe -m quant_engine --csv-dir "$snapshotPath" --symbols AAPL --strategy buyhold --output-dir outputs
```

Continue only after each command succeeds. Paste the actual exported directory,
not a placeholder such as `SNAPSHOT_DIRECTORY`. On WSL/Linux, use `.venv/bin/python`
and the shell-specific replay example in the [Tiingo guide](docs/tiingo.md).

Downloads archive original JSON and import validated raw OHLCV into PostgreSQL.
Exports create new CSV snapshots with provenance manifests. Replay needs no API
or database connection. Reuse snapshots for new strategies; export another stored
range when needed; download only when additional source data is needed.

This example has no guaranteed live-data result. Downloads handle one ticker per
command and reject intervals with reported dividends or splits. Corporate-action
accounting and calendar completeness checks are not implemented. Missing sessions
are not filled; conflicting historical prices are rejected, not overwritten.
Read the [Tiingo safety checks](docs/tiingo.md) before selecting a range. Keep
credentials, raw responses, snapshots, and database backups out of Git.

## Code map

```text
src/quant_engine/
  event.py          Events and order-status notifications
  config.py         Validated configuration and UTC timestamps
  data.py           DataHandler and standard/HFT CSV adapters
  strategy.py       Strategy interface and fill/order callbacks
  strategies/       BuyAndHoldStrategy and MovingAverageCrossStrategy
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
2. At the open, mark positions at opening prices and match earlier orders.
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
There is no forward filling: missing bars do not become artificial tradable data.
Metadata records pre-alignment and replay counts. Different calendars or
frequencies can discard substantial data under intersection alignment.

## Account and cost assumptions

- Strategies, valuation, and matching use raw `open`/`close`, not adjusted closes.
  `adj_close` is available for research but is not an execution price.
  Splits, dividends, delistings, and foreign exchange are not accounted for.
  Raw prices spanning corporate actions do not produce corporate-action-aware returns.
- Each run has one strategy ID and may trade multiple equities. The account is
  long-only, unleveraged, and single-currency. `SHORT` signals are rejected.
- Entry size is `floor(base_quantity * strength / lot_size) * lot_size`.
  A zero rounded quantity raises an error. Existing long positions are not added
  to; `EXIT` closes the actual full position.
- A buy reserves cash using the current close, slippage, and commission. Only one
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
  Even zero-volume bars have no special liquidity restriction in matching.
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

The book reference files are preserved locally in `code_reference/`; they are not
needed to install or run the engine. Their redistribution permission has not been
established from the local files. No project-wide open-source license has been
selected. Before public distribution, review permissions for both the reference
material and adapted code. Attribution alone does not resolve that review.
