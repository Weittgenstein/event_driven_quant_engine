# Daily factor computation

Run the three-symbol synthetic example without a database or credentials.

```bash
.venv/bin/python examples/run_factors.py
```

Add `--snapshot PATH` for a project US equity snapshot and optionally
`--as-of YYYY-MM-DD` for a historical close. The example prints nonmissing
counts and the requested cross-section. Synthetic dates are illustrative weekdays.

## Compute a factor table

```python
from quant_engine.factors import FactorEngine
from quant_engine.universe import MarketPanel

panel = MarketPanel.from_snapshot(snapshot_path)
engine = FactorEngine(panel)
names = ["MOM_20", "MOM_60", "REV_5", "VOL_20", "ILLIQ_20"]
values = engine.compute(names, as_of="2020-08-31")
print(values.tail())
print(engine.registry.catalog())
```

The result is a float DataFrame indexed by UTC datetime and symbol. Columns
follow request order. The cutoff is inclusive and defaults to the last panel
session for offline research. Each formula receives all symbols and historical
rows through that cutoff. See the [panel guide](universe.md) for timing and
membership semantics.

By default, the engine selects eligible rows **after** rolling calculations.
Use `eligible_only=False` for the full grid. A factor can still be missing on
an eligible row. Its lookback counts consecutive observed price bars including
the current bar. A gap resets this count. For cross-sectional statistics, declare
`eligible` as an input and mask the population inside the formula before ranking.

## Starter definitions

All five use the panel's daily return including dividends and splits.
Compounded returns multiply daily growth factors over the full window.
The return series assumes reinvestment for compounding. Account replay
credits dividends to cash, so the two can differ even before commissions.

| Name | Price bars | Definition |
| --- | ---: | --- |
| MOM_20 | 21 | Compounded 20-session return |
| MOM_60 | 61 | Compounded 60-session return |
| REV_5 | 6 | Negative compounded five-session return |
| VOL_20 | 21 | Sample standard deviation of 20 daily returns, without annualization |
| ILLIQ_20 | 21 | Mean of absolute daily return times 1,000,000 divided by raw close times volume, over 20 sessions |

For ILLIQ_20, turnover is a USD approximation. Zero turnover makes the
observation undefined and invalidates windows containing it. Large values
indicate greater illiquidity. No sign standardization is applied.

## Register and test a definition

```python
from quant_engine.factors import Factor

engine.registry.register(Factor(
    name="INTRADAY_RETURN",
    inputs=("open", "close"),
    lookback=1,
    formula=lambda x: x["close"] / x["open"] - 1,
    version=1,
    description="Close relative to open",
))
values = engine.compute(["INTRADAY_RETURN", "MOM_20"])
engine.check_prefix(["INTRADAY_RETURN", "MOM_20"], as_of=panel.sessions[-2])
```

Each engine starts with a fresh registry. Pass `FactorRegistry()` as the
second constructor argument for an empty registry. Names must be unique within
one registry. Use separate registries when comparing versions of the same name.
The catalog and `values.attrs["factors"]` expose version, input names, lookback
and description. No persistent cache or version database is created.

A formula receives copies of its declared date-by-symbol matrices. It must
return a real numeric DataFrame on the same axes. NaN is allowed, infinity
is rejected. Formulas should be deterministic and use only information
available by each row's close. The engine limits inputs at the requested
cutoff, but a vectorized formula can still look ahead within the input.
`check_prefix` recomputes with and without later sessions and raises on the
first disagreement. Use multiple cutoffs after warm-up, including event
dates. Passing a single prefix check cannot prove causality or profitability.

## Factor operators

Import `from quant_engine.factors import operators as op`. Each operator returns
a DataFrame with the original axes. Inputs must be real numeric matrices with
unique dates in increasing order and unique symbol columns. Pairwise statistics
and masks require identical date and symbol order. Missing values are allowed.
Infinite inputs and negative lags raise errors.

Run `.venv/bin/python examples/run_factors.py --rank` to add a custom momentum
percentile to the starter factors. The following definition first compounds
daily returns, then ranks only the eligible population at each close.

```python
from quant_engine.factors import Factor, operators as op

def momentum_rank(data):
    momentum = op.compound_returns(data["returns"], 20)
    return op.rank(momentum, eligible=data["eligible"])

engine.registry.register(Factor("MOM_RANK_20", ("returns", "eligible"), 21, momentum_rank))
```

A window of n includes today and the preceding n − 1 rows. Rolling statistics
require all n observations. Use the full panel calendar before filtering.
Lags and changes compare endpoints only. A raw price change across a split
can be misleading. Use panel returns for corporate-action-aware compounding.

| Operator | Semantics |
| --- | --- |
| `delay(x, n)`, `delta(x, n)` | Value n rows ago, or current minus lagged value |
| `returns(x, n)` | Current divided by lagged value minus one. Zero denominator yields NaN |
| `compound_returns(x, n)` | Product of n daily gross returns minus one. Gross returns must be positive |
| `ts_sum`, `ts_mean`, `ts_min`, `ts_max` | Per-symbol trailing statistics |
| `ts_std(x, n)`, `ts_zscore(x, n)` | Sample standard deviation and current standardized value |
| `ts_argmax(x, n)` | Sessions since most recent window maximum, zero if today |
| `ts_rank(x, n)` | Percentile of today's value within the window |
| `rank(x, eligible=mask)`, `zscore(x, eligible=mask)` | Per-date percentile or sample z-score. Optional boolean mask excludes nonmembers before computing |
| `correlation(x, y, n)`, `covariance(x, y, n)` | Trailing Pearson correlation or sample covariance of matching symbols |
| `decay_linear(x, n)` | Weighted mean with weights 1 through n, newest highest |
| `ema(x, n)` | Recursive exponential mean with alpha 2/(n+1), seeded from the first valid value. Restarts after gaps and hides the first n − 1 observations |
| `log(x)`, `sign(x)`, `signed_power(x, p)` | Natural log on positive values, sign, and sign times absolute value raised to p |

Percentiles use ascending average ranks divided by the valid count, so the
largest unique value receives 1. Standard deviations and covariances use
n − 1. Correlation and z-scores are undefined for constant samples. For
time-series sample statistics and correlation, n must be at least two.
