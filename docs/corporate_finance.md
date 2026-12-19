# Corporate Finance, Fundamental Analysis & Industrial Organization

[Roadmap and status](roadmap.md#next-milestone) · [Architecture](architecture.md#corporate-finance-and-product-markets) · [Library choices](#library-choices)

**Research plan.** Two firms can grow earnings at the same rate while
creating very different amounts of value. How much must each reinvest?
How long can it earn more on new investment than its cost of capital?
The third research cycle connects these questions to financial statements,
product competition and the prices of investor claims.

## Starting point in 0.2.0

| Available evidence | Limit |
| --- | --- |
| [Quarterly statements](fundamentals.md) and [SEC filing histories](expand_public.md) support dated ratios, including trailing operating cash flow less capital expenditure divided by sales. | This historical measure alone cannot establish future cash flow available to all investors or to common shareholders. The [ML dataset](../src/quant_engine/ml/dataset.py) targets stock returns. |
| [CE9](investment.md) solves an eight-year investment problem under an equity financing limit. [CE10](asset_demand.md) uses its values in an asset demand experiment. | CE9 discounts net owner distributions at a fixed rate under a synthetic calibration. It has no debt or taxes. CE10 studies demand for securities. |
| [Firm margins](models/economics.md#firm-margins--phase-14d) track reported gross profit. [CE7](equilibrium.md) prices claims in model economies. | Accounting margins alone cannot identify marginal cost. Pricing a model dividend stream leaves the issuer's operating forecast open. |

The work below is planned. Version 0.2.0 does not provide an end-to-end
issuer forecast or a discounted cash flow valuation of a listed company.

## Phase 29A acceptance

Start with a synthetic nonfinancial issuer reporting in whole US dollars.
At the opening date it has cash of 20, net property, plant and equipment
of 80, liabilities of 40 and equity of 60. It collects 50 in sales, pays
30 in operating costs, records depreciation of 5, buys equipment for 10
and pays a dividend of 2. Assume no other transactions, taxes or interest.
An amendment reclassifies 2 of the cash costs as equipment purchases.
Depreciation starts next period for the new equipment.

The following hand calculation defines the expected outputs.

| Quantity | Original filing | Amended filing |
| --- | ---: | ---: |
| Net income | 15 | 17 |
| Cash from operations | 20 | 22 |
| Cash from investing | −10 | −12 |
| Cash from financing | −2 | −2 |
| Closing cash | 28 | 28 |
| Closing net equipment | 85 | 87 |
| Closing liabilities | 40 | 40 |
| Closing equity | 73 | 75 |
| Closing assets | 113 | 115 |

Rebuild the statements independently from the transactions. Check the cash
roll-forward, the movement in retained earnings and the balance sheet.
Preserve the [positive capital expenditure convention](fundamentals.md)
when mapping the investing outflow. Both versions end with the same cash.
Mixing the original income statement and amended balance sheet must fail
even if each statement balances on its own.

Give the amendment a later availability time than its publication time.
Before it becomes available, reproduce the original snapshot including
its source identifiers. Apply the amendment only at an eligible cutoff.
Keep an omitted item distinct from a reported zero. Corrupt one amount
by one dollar and identify the failed identity.

## From disclosures to investor claims

**Phase 29B and Phase 30.** Reuse the [local SEC archives](expand_public.md)
first. Preserve issuer, accession, concept, context, units, fiscal calendar
and clocks. Distinguish point-in-time balances from period flows. Derive a
quarter from cumulative amounts only when both are available and comparable.
Use the later availability time. Check against direct disclosures where
possible and retain conflicts.
The existing audit records an AMZN cash flow discrepancy and competing XOM
revenue tags. Report coverage as of each cutoff. Selecting firms by year-end
completeness would leak future information. Separate operating assets and
liabilities from financing before computing returns on invested capital.

**Phase 31.** Forecast single-quarter results one and four fiscal quarters ahead.
Compare direct operating cash flow forecasts with projections built from
prices, volumes, margins, working capital and investment. Start with the
same quarter last year. Fit only on targets already disclosed at each
forecast origin. Score on common first releases and report exclusions,
signed errors, absolute errors and interval coverage by horizon. Evaluate
restatements separately. Future macro inputs supplied by an analyst define
a scenario. See [CFA Institute on financial forecasting](https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2026/company-analysis-forecasting).

**Phases 32 and 33.** For a simplified nonfinancial firm, subtract net
capital expenditure and the increase in operating working capital from
after-tax operating profit to obtain free cash flow to the firm (FCFF).
Match FCFF to the weighted average cost of capital (WACC) under a stated
target leverage policy. Match free cash flow to equity (FCFE) to the cost
of equity. For a CAPM baseline, date the risk-free rate, equity beta and
market risk premium. Document the borrowing rate, tax treatment and target
market value weights. For adjusted present value, price financing effects separately
and count each tax shield once. Align currency, inflation, timing and risk.
Bridge operations to common equity using nonoperating assets, debt and
other claims. Account for dilution explicitly. See the [CFA valuation
guide](https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2026/free-cash-flow-valuation)
and [MIT's financing examples](https://ocw.mit.edu/courses/15-402-finance-theory-ii-spring-2003/51227cf624ebb0b4043c743d84e1335d_lec14awaccapv.pdf).

### A valuation check that links growth to competition

Suppose next year's after-tax operating profit is 100, WACC is 8% and
perpetual growth is 3%. Assume all growth comes from reinvestment at a
constant return on new invested capital (RONIC). Following [Damodaran's
stable growth calculation](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/valquestions/termvalueexreturns.htm),
the reinvestment rate is growth divided by RONIC. Divide next year's
FCFF by WACC less growth, requiring WACC to exceed growth.

| RONIC | Reinvestment | FCFF | Value of operations |
| ---: | ---: | ---: | ---: |
| 12% | 25 | 75 | 1,500 |
| 8% | 37.5 | 62.5 | 1,250 |
| 6% | 50 | 50 | 1,000 |

With zero growth and no net reinvestment the same business is worth 1,250.
The middle case must reproduce that value. These are arithmetic benchmarks.
The economic question is how entry, substitution and rival investment
change the duration of excess returns.

## Structural and agent studies

- **CE15.** Start with a single-product demand curve with a known elasticity.
  Extend to [differentiated products](https://www.nber.org/papers/w4264).
  Declare market boundaries, outside shares, prices, ownership, instruments
  and conduct. Check derivatives and price responses to a cost shock.
  Withhold structural conclusions if the instruments fail. In a separate
  [entry and exit](https://doi.org/10.2307/2297841) exercise, give the firm
  one chance to enter. Check that the break-even entry cost equals the
  present value of a known profit stream.
- **CE16 and CE17.** Solve for investment and financing under productivity
  risk. To recover CE9, fix productivity, rule out borrowing, default,
  taxes and cash retention, and match its technology, equity limits,
  discount factor, payment dates and terminal liquidation. Link
  household consumption to a stochastic discount factor and value the same
  dated payments by state. Verify the risk-free bond, firm budgets, optimality
  and market clearing. Compare with a constant WACC only where risks and
  financing assumptions coincide.
- **LLM19.** Give the analyst a cutoff and a bounded set of filings.
  Require citations, explicit assumptions, a counterargument and conditions
  that would overturn the valuation. An independent evaluator reconstructs
  the statements and arithmetic. Test a late filing, an unsupported claim
  and a restart without duplicate work. Keep [research, holdout access and
  paper orders](llm_agents.md) separately authorized. A market price alone
  cannot validate an intrinsic value estimate.

## Library choices

Use the existing [econometrics and ML extras](../pyproject.toml) first.
The other libraries are candidates for optional use or comparison.
This assessment covers published interfaces only. Integration and numerical
checks remain open.

| Task | Public interface or reference | Independent check and limits |
| --- | --- | --- |
| Filing validation | Keep the [Company Facts adapter](../src/quant_engine/datasets/providers/sec.py). Evaluate [Arelle's Python API](https://arelle.readthedocs.io/en/latest/python_api/python_api.html) for original XBRL filings. | [SEC aggregates](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) cover standard concepts for the whole entity. For extensions or segments, use the filing and pinned local taxonomies. Run one active Arelle session per process. Match reported facts to the filing and check the accounting identities separately. |
| Forecasting | Reuse [statsmodels](https://www.statsmodels.org/stable/generated/statsmodels.tsa.statespace.sarimax.SARIMAX.html), [linearmodels](https://bashtage.github.io/linearmodels/panel/panel/linearmodels.panel.model.PanelOLS.html) and [scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html). | Compare with a seasonal forecast and a small manual refit. QFE Infra selects mature targets and filing vintages. Future time effects and realized future regressors are unavailable at the origin. |
| Valuation | Use [numpy-financial](https://numpy.org/numpy-financial/latest/_api_stubs/numpy_financial.npv.html) for equal-period NPV checks and [FinanceToolkit](https://github.com/JerBouma/FinanceToolkit/blob/main/financetoolkit/models/wacc_model.py) for a comparison with accounting proxies. Consider [QuantLib](https://quantlib-python-docs.readthedocs.io/en/latest/termstructures/yield.html) for dated debt payments. | Check the time-zero convention against a hand sum. Report how book debt, historical interest expense and effective tax rates differ from market weights, marginal funding costs and usable tax shields. A yield curve alone cannot price operating risk. |
| Product markets | Evaluate [PyBLP](https://pyblp.readthedocs.io/en/stable/background.html) for demand estimation, multiproduct Bertrand pricing and counterfactuals. | Recover known elasticities and check first-order conditions independently. Convert [population-normalized profits](https://pyblp.readthedocs.io/en/stable/_api/pyblp.ProblemResults.compute_profits.html) to issuer totals by market size, ownership and period before accounting for fixed costs, taxes and reinvestment. |
| Dynamic firms | Compare a small [QuantEcon.jl](https://quantecon.github.io/QuantEcon.jl/stable/api/QuantEcon.html) discrete dynamic program with a constrained formulation in [JuMP](https://jump.dev/JuMP.jl/stable/) where applicable. | Specify the solver separately. Check a small case by enumeration, then measure policy errors under grid refinement and reproduce CE9's financing shadow values. |

Evaluate [Arelle](https://github.com/Arelle/Arelle/blob/master/LICENSE.md)
(Apache-2.0) when a filing requires document-level validation, and
[PyBLP](https://github.com/jeffgortmaker/pyblp) (MIT) when product data
support demand estimation. For the Julia benchmarks, review
[QuantEcon.jl](https://github.com/QuantEcon/QuantEcon.jl) (BSD-3-Clause)
and [JuMP](https://jump.dev/JuMP.jl/stable/) (MPL-2.0) separately from
the solver. Plugins, taxonomies and data have their own terms.

Before adoption, follow the [library reuse policy](architecture.md#library-reuse).
Record the upstream version, license, solver or plugin versions, offline
inputs, numerical tolerances, failures and cost of installation. Cite the
method and implementation separately. Keep user filings and fitted models
outside the distribution.
