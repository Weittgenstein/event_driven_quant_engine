# Portfolio comparisons

## Daily reconciliation

`quant_engine.comparison.reconcile(result, panel)` checks the built-in daily
simulator against a MarketPanel from the same raw files. Source hashes must
agree. It checks final order statuses, filled order IDs and quantities, next
session timing, opening prices with adverse slippage and per-order fees.
It checks reported dividends and splits against the input bars and applies
them to prior shares before adding signed fills.

Daily checks cover positions, cumulative cash flows, commissions, available
cash, marked holdings, total equity, normalized equity, returns and drawdowns.
The returned table includes the value of holdings carried at stale marks and
the difference between reported and reconstructed equity. A discrepancy
raises ValueError. Prices are carried for valuation only. The audit cannot
establish the accuracy or completeness of the source data.

## Matched benchmark

```python
from quant_engine import BacktestConfig
from quant_engine.comparison import run_comparison

config = BacktestConfig("daily", ("AAA", "BBB", "CCC"), alignment="union",
                        warmup_bars=20, max_turnover=.25, slippage_bps=5)
study = run_comparison(config, weights={"MOM_20": 2, "VOL_20": -1, "REV_5": 1},
                       k=2, min_factors=2, cash_reserve=.1, max_weight=.5,
                       frequency="weekly")
```

Use daily UTC-midnight session labels, with all input dates covered if
supplying an explicit calendar. Both accounts use the same files, dates,
decision schedule, starting equity, reserve, position and turnover limits,
fees and slippage. Use union alignment for changing membership or gaps.
See [periodic rebalancing](allocation.md#periodic-rebalancing).

The benchmark equally weights all eligible stocks, including those with
missing factor scores. Both portfolios retain leftover cash when the cap
binds and target cash on empty selections. Pre-start history can warm up
factors. Set the evaluation start in advance, since the benchmark can invest
even when no score is ready. The input table includes every session through
the end date. Only scheduled decisions appear in signals.

Daily cumulative excess is the difference between the two cumulative net
returns from the same initial equity. Active daily return is the difference
between daily simple returns. Tracking error is its sample standard deviation
times the square root of periods per year. Information ratio is the annualized
mean-to-standard-deviation ratio of daily active returns. The baseline row
is excluded from return samples. Ratios with insufficient history or zero
denominator are undefined. Both accounts must pass reconciliation.
