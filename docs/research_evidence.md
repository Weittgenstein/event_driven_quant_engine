# Research evidence

[Model index](models.md) · [Commands by question](workflows.md) · [Validation by revision](validation.md)

A model can price one claim well and still lead to a worse portfolio choice.
The studies below measure pricing, prediction, decisions and execution
separately. Each comparison uses its own units, data and information cutoff.

## Types of evidence

| Evidence | What is observed | What can be checked |
| --- | --- | --- |
| Synthetic benchmark | Known parameters, generated observations or scripted decisions | Formula agreement, numerical error, parameter recovery and behavior under controlled shocks |
| Historical replay | A specified local archive, release clock and sample | Estimates, errors or simulated balances conditional on that history and its coverage |
| Historical calibration with simulated outcomes | A dated estimate inserted into a specified model | The effect of the mapping on a scenario. Outcomes remain simulated. |
| Online provider check | A recorded request and response at a specific date | Access, parsing and reconciliation on that sample. Future availability and coverage remain open. |

For historical comparisons, use your own permitted copy of the archive.
Check its version and digest against the linked study. A later download may
contain revisions. The commands below read local files or generate inputs.
They need no provider credentials. Run them from an [activated checkout](getting_started.md)
and retain the printed report paths. Keep data, fits and reports private by default.

## Issuer cash flows and claim prices

How much of a change in reported earnings should enter a valuation?
Follow the [issuer studies](corporate_finance.md) in three steps.

1. **Reconcile the disclosure.** In the [journal](issuer_accounts.md)
   capitalizing two dollars of costs increases earnings and CFO by two.
   Net cash after capex is unchanged at ten. In the separate SEC replay,
   190 of 300 annual flow checks had sufficient coverage and matched.
   Retained earnings adjustments remained unavailable.
2. **Test a forecast.** The [quarterly study](issuer_forecast.md#reference-runs)
   scored four direct methods on 25 one-quarter and seven four-quarter
   first releases across three issuers. A separate 48-quarter simulation
   compares a [product market](product_market.md) forecast with the same
   direct methods. At horizon one, linked and seasonal MAE were USD 140.68
   and USD 248.24. The linked model knows the shock process and observes
   cost and demand inputs. The historical archive lacks that information.
3. **State the financing and pricing assumptions.** In the [valuation study](corporate_valuation.md),
   3% growth requires 25% reinvestment at a 12% return on new capital.
   At an 8% WACC, operations are worth 1,500 for 100 of next-year after-tax
   operating profit. Reinvestment at 8% instead gives 1,250, the value at
   zero growth. The [issuer mission](issuer_mission.md) poses a different
   quarterly question. Its USD 100 change in common equity requires a
   permanent USD 2 saving at a 2% quarterly discount rate.

Two structural controls narrow the interpretation. The [borrowing model](dynamic_firm.md)
prices creditor recovery given a default policy. In the separate
[production economy](production_pricing.md), stock and bond replication
prices a held-out claim at 0.050963 real consumption goods. The constant
WACC comparison uses flat consumption and zero leverage. Neither experiment
estimates a public company's borrowing cost or expected equity return.

## Policy news and trading costs

**Synthetic benchmark.** [From policy news to a portfolio](../examples/policy_to_portfolio/README.md)
starts with [household rate exposures](macro_finance.md). It uses only
the initial responses to three shocks. Each response starts at steady
state. The synthetic index rolls a claim on these responses across
announcements. The dealer's discount factor and survey signal are explicit
assumptions made by the example. The underlying economy does not imply them.

In the reset design with seed 123, the price of a unit payment on tightening
is 0.33540. The out-of-sample mean discounted excess payoff is −0.03350.
The survey reduces mean squared gross return error by 1.208 × 10⁻⁶ relative
to pooled frequencies. The paired 95% block interval for survey minus
pooled loss is [−2.054, −0.409] × 10⁻⁶. It covers only sampling variation in
the 120 test losses on this path. Both rules use the same 240 training events.

| Cost per side | Survey fills | Survey slippage (USD) | Survey final NAV (USD) | Pooled final NAV (USD) |
| --- | ---: | ---: | ---: | ---: |
| 0 bp | 73 | 0.00 | 105,607.68 | 100,508.76 |
| 2 bp | 52 | 614.00 | 103,356.90 | 100,000.00 |
| 10 bp | 38 | 79.19 | 100,301.29 | 100,000.00 |

Higher cost per dollar can reduce total slippage when the investor trades
much less. The number of fills alone omits changes in order size. At 2 bp,
across seeds 0 through 9, survey MSE was lower on seven paths and final
NAV higher on nine. Seed 6 ended at USD 97,449.43 versus USD 100,000.00.
These are sensitivity checks under a simulated information advantage.
They do not estimate the value of a real survey or shock.

To repeat the sensitivity check, use the [standalone environment](getting_started.md#build-a-separate-research-project)
and keep each run's directory. The [tests](../tests/test_policy_to_portfolio.py)
change a future announcement and corrupt the cash, price and order records.

```bash
for seed in {0..9}; do
    report=$(python -I run.py --seed "$seed" --cost-bps 2)
    echo "$seed $report"
    python -I -S verify.py "$report"
done
```

## Pricing and investor welfare

**Phase 18C · Synthetic markets under two calibrations.** The [worked comparison](joint.md#18c--结构情景与同一投资者)
pairs two rules on identical realized payoffs. Only the initial 29 observations
can come from GDP releases. The process generating returns includes the
structural model being evaluated.

1. [Estimate shocks](models/economics.md#structural-shock-recovery--ce6) from
   simulated growth or first visible US GDP releases for 2014Q3–2021Q3, cut
   off on December 31, 2021 UTC. Insert posterior mean persistence and scale
   into a [consumption tree](equilibrium.md). This mapping is assumed. It
   leaves out parameter uncertainty.
2. Generate 400 model quarters. Use the first 240 to fit the empirical discount
   factor and [normalize both kernels](../src/quant_engine/asset_pricing/kernels.py)
   to a training mean of one. On the remaining 160 measure the absolute mean
   of each kernel times the held-out interaction claim's excess return. This
   Euler error scores pricing after realizations are known.
3. Forecast a **different** claim's gross return under P. The [investment rules](models/pricing.md#equilibrium-prices-and-consumption-equivalent)
   use either conditional probabilities from the tree or the training distribution
   of excess returns plus the current safe return. Neither uses the realized
   kernels as trading signals. Freeze both rules after 240 quarters and compare
   the same 160 outcomes. Reset wealth to 100 each quarter, set relative risk
   aversion to 3 and charge one basis point on purchases. Simulation dates
   denote sequence only.

| Calibration | Rule | Absolute Euler error | Gross return MAE | Consumption equivalent |
| --- | --- | ---: | ---: | ---: |
| Synthetic | Structural | 0.02274 | 0.04249 | 101.8121 |
| Synthetic | Empirical | 0.02284 | 0.04213 | 101.8286 |
| GDP releases | Structural | 0.01659 | 0.08223 | 101.6671 |
| GDP releases | Empirical | 0.01767 | 0.08227 | 101.6564 |

The structural kernel has the lower pricing error in both scenarios.
The empirical rule holds cash in the first scenario and has higher welfare
there. The ordering reverses in the second. Both paired 95% intervals for
the MAE difference include zero. These comparisons establish no historical
investment advantage.

### Recompute the three scores

Prepare [Julia and the project depot](economics.md#ce1) and the
`econometrics` extra. The first command runs on generated inputs. For the
second calibration supply `GDP_GROWTH` as the local
[A191RL1Q225SBEA archive directory](empirical_validation.md#离线复现)
containing `manifest.json` and `response.json`.

Save the following as `check_scores.py` in your own project directory.
It reads the exported observations, discount factors and decisions. It
reconstructs terminal consumption from the purchase and the realized payoff,
then checks the published scores. The [policy tests](../tests/test_joint_policy.py)
separately verify optimality and the training cutoff.

```python
import json
from pathlib import Path
import sys

import pandas as pd

report = Path(sys.argv[1])
summary = json.loads(report.read_text())["policies"]

def read(name):
    return pd.read_csv(report.parent / f"policies_{name}.csv", index_col="date")

sample, kernels, accounts = map(read, ("sample", "kernels", "accounts"))
assert kernels.index.equals(sample.index) and sample.index.is_unique
assert kernels.training.tolist() == [True] * 240 + [False] * 160
test = sample.iloc[240:]
assert test[["safe", "news", "interaction"]].notna().all().all()
gross = test.safe + test.news

for rule in ("structural", "empirical"):
    book = accounts[accounts.rule == rule]
    assert book.index.equals(test.index)
    assert book[["forecast", "purchase", "terminal"]].notna().all().all()
    assert kernels.loc[test.index, rule].notna().all()
    moment = (kernels.loc[test.index, rule] * test.interaction).mean()
    mae = (book.forecast - gross).abs().mean()
    cash = 100 - 1.0001 * book.purchase
    terminal = cash * test.safe + book.purchase * gross
    assert (terminal - book.terminal).abs().max() < 1e-10
    equivalent = (terminal ** -2).mean() ** -0.5
    stats = summary["performance"][rule]
    assert abs(abs(moment) - summary["pricing"]["held_out_euler_rms"][rule]) < 1e-10
    assert abs(mae - stats["mae"]) < 1e-10
    assert abs(equivalent - stats["consumption_equivalent"]) < 1e-10
    print(rule, round(abs(moment), 5), round(mae, 5), round(equivalent, 4))
```

From the checkout, set `CHECK` to the path of your saved script. Start with
the synthetic calibration. The command prints one line per rule in the order
of the three numeric columns above.

```bash
CHECK="$HOME/qfe-study/check_scores.py"
report=$(python examples/joint_research.py --study policies)
python "$CHECK" "$report"
```

To repeat with historical calibration, change only the input and keep both
reports. The `--fred` argument selects an existing archive.

```bash
report=$(python examples/joint_research.py --study policies --fred "$GDP_GROWTH")
python "$CHECK" "$report"
```

## Historical comparisons

### Size and value on held-out industries

**Phase 24 · Historical, single vintage.** Does adding SMB and HML to the
market factor reduce monthly pricing errors? [Two-pass estimation](models/empirical.md#monthly-industry-portfolios)
uses 25 size and value portfolios for risk prices. The 49 test industries
contribute their own past returns for estimating exposures. A forecast for
month *t* uses inputs through *t−2*. The study assumes a publication lag and
uses the **202610** archive throughout. It cannot recover the vintages
actually available in each historical month.

With `.[econometrics,research]`, set `FRENCH` to the directory of
[matching ZIPs](empirical_pricing.md#离线复现). Omit `--daily-audit` if you
have only the four monthly files.

```bash
python examples/empirical_pricing.py --french "$FRENCH" --daily-audit
```

In `forecasts.csv`, retain the 605 common scored months from August 1974
through December 2024. Average actual minus predicted excess returns **within
each industry first**. Take the root mean square across 49 means and multiply
by 10,000 for basis points. The [monthly errors](empirical_pricing.md#风险价格与评分日历)
are 20.522 bp for the market and 24.699 bp for three factors. The paired change
is **+4.177 bp** with a 95% interval of **[−4.189, +8.694] bp**. This leaves
the sign uncertain. Pooling monthly errors before taking the RMS also
includes within-industry variation in forecast errors. The optional
[daily check](empirical_pricing.md#预设组合与核验) also found 60 portfolio-month
discrepancies beyond rounding bounds.

### GDP first releases and a hypothetical decision

**CE14 · Historical forecasts, simulated utility.** Compare a real business
cycle model and AR(1) at identical information dates. Fit through 2018Q2.
[Freeze](empirical_validation.md#冻结和共同评分日历) the posterior weights
and AR coefficients. Each subsequent release updates the filtered state and
lags. A later revision is a separate sensitivity target. The original score
uses the first visible growth rate.

Use the same Julia setup and GDP archive as above. This study has its own
training cutoff. The default without `--fred` generates synthetic revisions.

```bash
python -m examples.empirical_validation --fred "$GDP_GROWTH"
```

In `scores.csv` pair the 25 targets from 2018Q4 through 2024Q4. The primary
RBC minus AR difference in mean absolute error was **−0.679 annualized percentage
points** with a 95% interval of **[−2.057, +0.236]**. For an action *x* and
actual growth *g*, the study assumes net utility *x(g−2) − x² − 0.1|x|*.
Mean utility rose **1.151** units with interval **[−1.465, +5.013]**.
Removing 2020Q3–2021Q2 [reversed both signs](empirical_validation.md#事后敏感性--连续四季的影响).
The small sample and hypothetical objective limit interpretation.

Both historical studies use paired circular block resampling conditional on
the fitted predictions. Phase 24 draws 12-month blocks from the original
617 candidate months, then reapplies the common scoring mask. Sampling only
the 605 scored months changes the interval. CE14 resamples four-quarter
blocks of mature targets. Neither interval includes refitting uncertainty.

## Other checks and their limits

| Question | Evidence and reproduction | Boundary |
| --- | --- | --- |
| Does a numerical price converge? | [European options](derivatives.md#reproduce-the-benchmark) compare a synthetic USD 10.45058 analytic call with Monte Carlo and finite differences. | The parameters and generating law are known. A dated [surface fit](derivatives.md#dated-european-surface) is a different check. |
| Can search inflate apparent performance? | [Fixed-family diagnostics](reliability.md#离线运行) retain the full validation family, failures and the winning rule. | The final sample stays sealed. [Dependence assumptions](search_diagnostics.md#夏普门槛和依赖敏感性) affect the selection diagnostics. |
| Do allocations survive costs and constraints? | The [six synthetic accounts](../README.md#six-account-study) use matched dates. [Capacity](capacity.md#离线复现) varies capital, loans and costs on historical prices. | Borrowing terms and fills remain assumptions. A scenario threshold cannot establish historical capacity. |
| Do independent ledgers agree? | [Three historical stocks](account_integrity.md#重放) over 753 sessions gave exact paper versus Decimal agreement and daily NAV differences below USD 9e−11. | Selected survivors, simulated executions and a restricted account design. Separate [synthetic cases](../tests/test_target_execution.py) check position limits across fills at one open. |
| Does a model follow the mandate? | A [rule and two local models](models/agents.md#annual-mandates) faced 28 defensive triggers on AAPL and 23 on CAT. | The rule responded to all 51 triggers. Neither model chose defense. The second window was exploratory. Recovery and decision quality are scored separately. |

## Provider and client coverage

- **Recorded online checks.** On December 13, 2026, [Tiingo](real_data.md#a--tiingo)
  covered 21 sessions and two corporate actions. [SEC](real_data.md#bd--证券历史sec-与估值)
  quarterly flows reconciled to one annual filing. [FRED and ALFRED](real_data.md#eh--宏观数据利率与公告)
  supplied four versions of one GDP quarter. These dates describe past
  requests. Replay from saved responses before requesting new data.
- **Historical archives.** The [expanded pilot](history_pilot.md) covers
  20 selected stocks for 2015–2024 and a separate exit example. One
  [TAQ sample](taq_sample.md) covers part of a single day. It cannot calibrate
  execution across the daily history. Survey and [13F](public_surveys.md)
  archives have separate availability and identification limits.
- **Unverified connections.** The [Alpaca paper adapter](external_paper.md)
  was checked with offline responses. The [client matrix](llm_agents.md#外部客户端)
  separates native discovery and execution from SDK transport. Native Claude
  Code and Antigravity coverage remains open. No live orders are involved.
