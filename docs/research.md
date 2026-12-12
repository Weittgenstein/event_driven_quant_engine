# Factor evaluation

Install the research dependencies and run a reproducible offline example.

```bash
.venv/bin/python -m pip install -e ".[research]"
.venv/bin/python examples/evaluate_factors.py
```

The default example generates 600 weekdays and 30 synthetic stocks using seed
42. Its purpose is to exercise calculation, splitting and reporting. It provides
no evidence of market predictability. To evaluate a US daily snapshot, use
the returned snapshot path and choose boundaries appropriate to that sample.

```bash
.venv/bin/python examples/evaluate_factors.py --snapshot "$snapshot_path" \
    --train-end 2021-12-31 --validation-end 2023-12-31 \
    --horizons 1 5 20 --primary 5 --groups 5 --minimum 5 --embargo 2
```

Use at least five stocks for the default IC and grouping settings, with enough
history before the first split for factor warm-up. A long lookback can leave
a factor without usable training data. The CLI assumes membership from first
observation. For historical constituents, load the [dated universe](universe.md)
in Python and use the same research API.

```python
from quant_engine.factors import FactorEngine, FactorStore, preprocess
from quant_engine.research import run_study, save_study

engine = FactorEngine(panel)
raw = FactorStore().compute(engine, ["MOM_20", "VOL_20", "REV_5"])
study = run_study(panel, preprocess(raw), train_end="2021-12-31",
                  validation_end="2023-12-31", horizons=(1, 5, 20), primary=5)
folder = save_study(study, "outputs/research", source="My historical universe")
```

## Label timing and boundaries

For a factor known at close t, the h-session label buys one share at open
t+1 and values the position at open t+1+h. Every intervening event credits
cash per previously held share, then adjusts shares by the split factor.
The entry date is excluded from entitlement and the exit date is included.
Dividends remain cash. These are hypothetical gross returns with continuous
share quantities. They omit fees, slippage, pending-order cancellations,
borrow availability and other execution constraints.

A signal requires current eligibility. Entry and exit require a tradable
bar, including positive full-day volume. That volume is an ex-post label
quality check and must never be used in a same-day opening decision.
Missing intervening observations invalidate the label. No delisting payout
is inferred. Missing labels can still bias comparisons. Inspect coverage
and obtain historical constituents and delisting data before drawing conclusions.

Default blocks contain approximately 60%, 20% and 20% of sessions before
purging. Explicit training and validation end dates are inclusive. All
horizons share the same signal dates. The last max(horizons)+1 signals of
each block are excluded so the longest label matures inside its block.
An optional embargo omits additional sessions at the start of validation
and test. Earlier price history remains available to causal rolling factors.
The split does not repair inputs fitted using future observations.

## Diagnostics

- Daily IC is Pearson correlation across valid factor and label pairs. Rank
  IC uses average ranks on the same pairs. Both require the minimum sample
  and nonconstant values. Coverage counts paired observations relative to
  available scores. ICIR is the daily mean divided by sample standard deviation,
  without annualization. A near-zero denominator yields a missing result.
- The horizon comparison shows mean Rank IC on each holding period. Rank
  persistence is Spearman correlation on consecutive signal dates. Turnover
  is half the absolute change in equal target weights summed over symbols,
  including arrivals and departures. It ignores market drift and is undefined
  across an empty bucket.
- For G groups, ascending average rank r among N valid scores maps to
  floor(G × (r − 0.5) / N) + 1. Ties stay together. Some groups may be empty.
  Groups form before labels are inspected. A missing constituent label makes
  its group's return unavailable. The spread subtracts Q1 from QG only on
  dates where both group returns exist. Overlapping horizons are descriptive
  observations and cannot be compounded as independent portfolio returns.
- Screening uses only training dates. Sort by absolute mean Rank IC on the
  primary horizon. Compare each candidate with retained factors using average
  daily pairwise Spearman correlations. The default cutoff is 0.8 in absolute
  value. At least 20 valid days are required for both IC and pairwise overlap.
  Retention indicates low redundancy under these rules. It is not a significance
  test. The report displays every factor in the same training order. Freeze
  decisions before examining test outcomes and avoid repeated test-set tuning.

## Outputs

Each run creates a new folder under `outputs/research/`. Open `report.html`
offline. Expand holding periods to inspect group returns and diagnostics.
`summary.csv` and `daily.parquet` contain block and daily statistics.
`correlations.csv`, `overlap.csv` and `selection.csv` document training decisions.
`settings.json` stores parameters and the raw factor cache key when available.
`labels.parquet` contains the full research-only label grid, including boundary
rows. Always use `split.csv` to exclude purged dates before training. Never
load forward labels into a factor formula or trading feed.
