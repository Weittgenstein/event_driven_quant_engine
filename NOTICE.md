# QFE Infra source and redistribution status

This is a local evaluation build of Quantitative Finance & Economics
Infrastructure. No project-wide license has been selected. This notice
records provenance and open questions. It grants no additional rights.

## Daily backtester

The initial project record (`f500387`, also tagged `v0.1.0`) identifies
Michael Halls-Moore's [Successful Algorithmic Trading](https://www.quantstart.com/successful-algorithmic-trading-ebook/)
as the reference for the first event-driven implementation. The companion
material is excluded. The supplied book and code did not identify an
edition number or an express redistribution grant for the code.

N1–N7 replaced the bar cursor, event scheduling, account and matching
internals and added an optional C++20 engine for fixed signed orders.
The project retains compatible component names, events and callback
interfaces. The source distribution records the comparison and scope
in `docs/publishing.md`. This applies to the current tree. Earlier Git
revisions and the historical tag are unchanged.

## Embedded material

The evidence cards in `quant_engine/literature.py` contain brief quotations
from sentence three of each abstract, with separate summaries and source
locators. The two papers are

- Bruce N. Lehmann, [Fads, Martingales, and Market Efficiency](https://doi.org/10.2307/2937816),
  *Quarterly Journal of Economics* 105(1), 1990, pp. 1–28.
- Andrew W. Lo and A. Craig MacKinlay,
  [When Are Contrarian Profits Due to Stock Market Overreaction?](https://doi.org/10.1093/rfs/3.2.175),
  *Review of Financial Studies* 3(2), 1990, pp. 175–205.

Review the basis for redistributing the quotations and any required
credit lines. See the publisher's [permissions process](https://academic.oup.com/pages/purchasing/rights-and-permissions/rightslink).
The project does not distribute the papers.

`quant_engine/universe/historical.py` contains dated ticker and membership
facts for three stocks from SEC filings and a February 2024 S&P Dow Jones
Indices announcement. The source distribution also includes selected AAPL
reconciliation values and study summaries. Review the terms applicable to
those extracts and reported data before public distribution.

## Distribution boundary

Python packages and Julia dependencies are installed separately under their
respective terms. The Julia manifest records package versions and hashes.
The bundled DEMO bars are synthetic. The source distribution includes a
more detailed inventory and review procedure in `docs/publishing.md`.
Resolve the outstanding items and record the applicable notices before
publishing either distribution.
