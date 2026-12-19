# Issuer statements and financial analysis

Run the offline example from a source checkout. The base installation is sufficient.

```bash
.venv/bin/python -m examples.issuer_accounts
```

## Three statements from one journal

The [hand calculation](corporate_finance.md#phase-29a-acceptance) supplies
independent targets for the [journal tests](../tests/test_issuer_accounts.py).
The synthetic issuer starts with USD 60 of contributed capital, zero retained
earnings and USD 40 of long-term debt. Its only current asset is cash.
Depreciation applies to opening equipment. A dividend is declared and paid in
the quarter. The amendment moves USD 2 from operating costs to equipment,
increasing net income and operating cash flow by USD 2. Closing cash stays
at USD 28 and retained earnings move from USD 13 to USD 15.

```python
from qfe_infra.corporate.accounting import benchmark, snapshot, require_balanced

versions = benchmark()
opening, quarter = snapshot(versions, "2024-05-10T12:00Z")
require_balanced(quarter, opening)
print(quarter.filing_id, quarter.net_income, quarter.capex)  # Q1 15.0 10.0
```

[Account](../src/quant_engine/corporate/accounting.py) extends the
[USD quarterly statement](fundamentals.md) with optional closing balances
and quarterly flows. Capital expenditure is a positive use of funds. Changes
in cash, net investing and financing flows and adjustments are signed.
`reconcile` returns each identity's residual in dollars. Missing terms give
`None`. Only a computed zero is evidence for an identity. `require_balanced`
rejects any nonzero residual. A matching balance sheet alone would miss
the change to net income. The retained earnings check also needs dividends
declared and any other signed changes to retained earnings.

`snapshot` works on both statement types. The cutoff includes its timestamp.
It selects the latest publication available for each issuer and fiscal
quarter, replacing the whole earlier version. The amendment was published
on May 10 and became usable on May 13 at 16:00 UTC. The report contains
both cutoffs, filing IDs, statement digests, amounts and residuals. For trading,
still apply the [next-session rule](fundamentals.md#按交易日还原).
