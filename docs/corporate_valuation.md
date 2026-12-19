# Corporate valuation and financial policy

## Phase 32 · From operating forecasts to shareholder value

An issuer expects to earn USD 100 of after-tax operating profit next
year. It needs USD 25 of net investment to sustain 3% growth. At an 8%
cost of capital the operations are worth USD 1,500 today. How much of
that value belongs to the common shares?

Run the [synthetic study](../examples/corporate_valuation.py) from the
checkout with the base installation. All flows are in nominal USD at
annual intervals. The example uses an assumed forecast and capital costs.
It makes no claim about any listed issuer.

```bash
python examples/corporate_valuation.py
```

The command prints the location of a new `summary.json`. Inspect the
five CSV files beside it for the dated inputs, operating forecast, financing
schedule, growth cases and peer data.

### Cash flows and discounting

The [Python API](../src/quant_engine/corporate/valuation.py) accepts
effective rates as decimals. `dcf` discounts the first payment for one
period. An optional terminal value at the last payment date represents
all subsequent cash flows. Subtract an initial outlay separately.

```python
from qfe_infra.corporate.valuation import fcff, value_operations

first = fcff(nopat=100, capex=35, depreciation=15, delta_working_capital=5)
result, debt_schedule = value_operations(
    [first, first * 1.03, first * 1.03**2],
    cost_of_equity=.10, cost_of_debt=.05, tax_rate=.25,
    debt_weight=.32, terminal_growth=.03,
)
print(result["operations"], result["equity"])
```

For a nonfinancial business with no other adjustments, start with
operating profit after tax (NOPAT), subtract capital expenditure net
of depreciation and subtract the increase in operating working capital.
Enter capital expenditure as a positive use of cash. This gives free
cash flow to the firm (FCFF). For a fully usable interest deduction and
one senior debt claim, subtract after-tax interest and add net borrowing
to obtain free cash flow to equity (FCFE). A negative FCFE can require
owner contributions. The dividend model is unavailable in that case.
See the [CFA Institute guide](https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2026/free-cash-flow-valuation).

The issuer supplies the forecast, capital structure and currency basis.
Annual projections must include all intervening periods. In particular,
two isolated forecasts of individual quarters cannot stand in for a year
of cash flows. Keep assumptions, filing versions and the forecast origin
with the study.

### Dated costs and annual refinancing

`capital_cost` selects each [estimate](../src/quant_engine/corporate/valuation.py)
only after both publication and availability. The latest observation wins,
then its latest publication. A tie fails. At the February 28, 2025 cutoff
the synthetic risk-free rate is 4%, the levered equity beta is 1.2 and
the expected market risk premium is 5%. CAPM gives an equity cost of 10%.
The marginal debt cost is 5%, the usable tax rate is 25% and the target
debt share by market value is 32%. The WACC components are 6.8 and 1.2
percentage points.

For comparison, an [accounting proxy](https://github.com/JerBouma/FinanceToolkit/blob/main/financetoolkit/models/wacc_model.py)
uses book debt of 340, market equity of 1,020, historical interest of
13.6 and taxes of 20 on pretax income of 100. With the same equity cost
these assumptions give 8.3%. This calculation illustrates the effect of
changing the inputs. It does not estimate today's borrowing terms.

In `value_operations`, debt resets once a year to a fraction L of the
value of operations immediately after the payment. Debt is priced at par.
Operating risk, borrowing terms and tax rates stay fixed. Expected cash
flows can vary each year. Omit `terminal_growth` for liquidation after the
last payment. A supplied rate, including zero, extends the last positive
cash flow indefinitely. Growth must be below the relevant discount rates.

With these assumptions, [annual rebalancing](https://ijb.cyut.edu.tw/var/file/10/1010/img/853/V123-9.pdf#page=4)
implies the following Miles–Ezzell relation. Write kD and kU for the debt
and unlevered costs and T for the marginal tax rate.

```text
1 + WACC = (1 + kU) [1 − T kD L / (1 + kD)]
PV(shield in year t) = T kD D[t−1] / [(1 + kD) (1 + kU)^(t−1)]
```

The coming year's tax benefit bears debt risk. Future debt resets expose
later benefits to operating risk until the last year before payment.
The adjusted present value (APV) discounts unlevered cash flows at kU
and adds the tax benefits once. The FCFF approach includes them in WACC.
Do not add them again. These are linked calculations under one policy.
The inferred kU provides a consistency check, not an independent cost estimate.

| Calculation | Synthetic result in USD |
| --- | ---: |
| FCFF at WACC | 1,500.00 |
| Unlevered operations plus tax shields | 1,385.55 + 114.45 |
| Equity after subtracting debt of 480 | 1,020.00 |
| FCFE at 10%, starting at 71.40 | 1,020.00 |
| Dividends with full distribution and fixed shares | 1,020.00 |

### Other claims, dilution and comparisons

In a separate bridge, add 75 in nonoperating assets and subtract 15 in
other senior claims. This leaves 1,080 before allocating the proceeds
between ten common shares and two immediately expiring warrants struck
at 60. On exercise the issuer receives 120 and issues two shares. Each
share is worth 100. The old shares and the two warrant payoffs together
must account for 1,080. Longer-lived options require a separate model.

`comparable_value` applies a median EV/EBITDA multiple to an issuer's
known trailing EBITDA. Supply economically comparable firms, consistent
accounting adjustments and a target figure already available at the cutoff.
The calculation checks report period, observation date and visibility.
It reports exclusions for mismatched dates and nonpositive numerators
or denominators. The three valid multiples of 8, 10 and 12 imply 1,500
on trailing EBITDA of 150. Agreement with DCF is by construction.

`stable_value` reproduces the [reinvestment cases](corporate_finance.md#a-valuation-check-that-links-growth-to-competition).
At 3% growth, reducing the return on new capital from 12% to 6% raises net
investment from 25 to 50 and lowers operating value from 1,500 to 1,000.
When the return equals WACC, growth leaves value unchanged at 1,250.

### Independent checks

[Tests](../tests/test_corporate_valuation.py) compare discounting with
decimal arithmetic, extend the model payments directly over 900 years,
rebuild the borrowing and equity accounts and change future input revisions.
The study rejects absolute discrepancies above 1e−9 in its reference cases.
To compare with [numpy-financial](https://numpy.org/numpy-financial/latest/npv.html)
as well, install it separately and run
`python examples/corporate_valuation.py --check-npv`. The first entry for
that API is zero at the valuation date. The final entry includes both the
year-three flow and the continuing value. The base command records a null
external check when this option is omitted.
