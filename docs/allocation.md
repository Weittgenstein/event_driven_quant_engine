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

## From targets to trades

`plan_target_orders` takes one close's symbol-to-weight mapping, actual
share positions, close marks, equity, available cash after reservations,
pending symbols, backtest config and execution handler. It returns
`TargetTrade` estimates without changing the account. Pass a single date
from the previous example as `targets.loc[day].to_dict()`.

Omitted symbols retain their holdings. Zero requests liquidation. Pending
symbols are skipped until a later decision. Weights must be nonnegative,
sum to at most one and respect the account position cap. The planner rounds
target shares down to lots using pre-trade equity and close prices.
Differences trade in whole lots, except a zero-share target sells all
remaining odd shares. A reduction is a complete sell order for the difference.

Sells precede buys, each in ascending symbol order. The budget includes
estimated net sale proceeds. Buys shrink to fit cash and the account cap
after estimated slippage and commission. This assumes nondecreasing fees
and adverse or zero slippage. A sale whose fee exceeds proceeds and available
cash is skipped. These estimates do not guarantee fills or exact weights
after costs and opening gaps.

## Executing a batch

Run `.venv/bin/python examples/replay_targets.py` for a complete synthetic
example with a strict common timeline. A strategy can submit one batch
inside its trading close callback.

```python
def calculate_signals(self, event):
    if self.bars.trading_enabled:
        self.emit_targets({"AAA": 0.0, "BBB": 0.45, "CCC": 0.45})
```

The portfolio sizes the batch before submitting any orders. Existing
positions can increase or decrease. The simulator processes the batch in
submission order at the next common open, booking each sale before the buys.
The account reserves only available cash at submission. Anticipated proceeds
never increase the cash balance. A split cancellation, failed sale or opening
gap may leave a purchase unfunded. The simulator rejects that order in full
and releases its reservation. Each order has an independent outcome.

Each requested symbol counts as one signal, including unchanged targets.
Runs with targets include a `target_weight` column in `signals.csv` and use
`TARGET` for the signal type. Compare these rows against orders, updates,
fills and actual positions. Existing fixed-size signal runs retain their schema.
The example uses only the current date's targets. For gaps use
[daily union replay](universe.md#daily-union-replay).

## Periodic rebalancing

Run `.venv/bin/python examples/replay_targets.py --dynamic --frequency weekly`.
The strategy accepts a mapping of ISO session strings to symbol weights.
For a long Series of targets, group only rows present on each date to
preserve the distinction between zero and omitted symbols.

```python
from quant_engine import Backtest
from quant_engine.strategies import PeriodicTargetStrategy

schedule = {day.isoformat(): rows.droplevel("datetime").to_dict()
            for day, rows in targets.groupby(level="datetime")}
params = {"schedule": schedule, "frequency": "weekly"}
result = Backtest(config, strategy=PeriodicTargetStrategy,
                  strat_params_dict=params).simulate_trading()
```

The first trading session after warm-up is a decision date. Then use
every session (`daily`, default), the first session of each ISO week
(`weekly`) or the first session of each calendar month (`monthly`).
The replay calendar determines the dates. Use explicit union sessions for
shared gaps. A missing target or blocked trade skips that opportunity.
No carry-forward, off-cycle retry or synthetic end-of-period trade occurs.
Signals at the close remain subject to next-open checks.
