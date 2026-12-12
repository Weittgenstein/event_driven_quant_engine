# Multi-factor scores and portfolio construction

## Close-time scoring

```python
from quant_engine.allocation import score_factors
from quant_engine.factors import FactorEngine

weights = {"MOM_20": 2, "VOL_20": -1, "REV_5": 1}
raw = FactorEngine(panel).compute(list(weights))
scores = score_factors(raw, weights=weights, min_factors=2)
```

Use only factor columns known at the close. Never include forward labels.
The example fixes directions in advance. Freeze any learned weights and
factor selection on training data before scoring later dates.

- The default input from FactorEngine contains eligible rows. For a full
  grid pass the matching boolean Series as `eligible`. False and missing
  entries are excluded before scaling and receive no score.
- Each date and column uses a sample z-score without clipping or imputation.
  Constant and singleton columns contribute no observations that day.
  For custom [preprocessing](factors.md#daily-preprocessing), apply the
  eligibility mask before transforming and pass `scale=None` to scoring.
- Omit weights for equal positive weights. Explicit weights must cover
  exactly the input columns. A negative sign reverses the contribution.
  A zero disables that column. For each stock, sum the weighted available
  values and divide by the sum of their absolute weights. Missing inputs
  are skipped. No values carry over between dates.
- The output preserves the input index. `factor_count` counts available
  nonzero-weight observations. `score` stays missing below `min_factors`
  (default 1). Require all active factors for identical coverage across
  stocks. Configuration is recorded in `scores.attrs["scoring"]`.

## Long-only targets

Run `.venv/bin/python examples/build_portfolio.py` for a synthetic example.
To retain empty sessions and explicit zero targets, use the full panel grid.

```python
from quant_engine.allocation import top_k_weights

day = panel.sessions[-1]
raw = FactorEngine(panel).compute(list(weights), as_of=day, eligible_only=False)
eligible = panel.to_long(as_of=day)["eligible"]
scores = score_factors(raw, eligible=eligible, weights=weights, min_factors=2)
targets = top_k_weights(scores.score, 2, cash_reserve=.1, max_weight=.5)
cash = 1 - targets.groupby(level="datetime").sum()
```

On each date, take the highest K available scores, including negative scores
if needed. Ties favor ascending symbol order. With N selected stocks, each
gets `min(max_weight, (1 - cash_reserve) / N)` of equity. Fewer than K
candidates share the budget subject to the same cap. Excess stays in cash.
Both fractions are in [0, 1], defaulting to a zero reserve and a cap of one.

The returned Series preserves input rows. Unselected and missing scores get
explicit zero targets. A date with no usable scores is entirely cash.
Omitted rows give no instruction, so filtering inputs may lose intended exits.
Targets describe desired holdings at the close. Actual trades, including
whether a suspended position can exit, require later execution logic.
