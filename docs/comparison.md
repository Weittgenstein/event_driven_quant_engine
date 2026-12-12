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
