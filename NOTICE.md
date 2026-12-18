# QFE Infra source and redistribution status

This is a local evaluation build of Quantitative Finance & Economics
Infrastructure. No project-wide license has been selected. This notice
records provenance and open questions. It grants no additional rights.

## Daily backtester

The initial project record (`f500387`, also tagged `v0.1.0`) identifies
Michael Halls-Moore's [Successful Algorithmic Trading](https://www.quantstart.com/successful-algorithmic-trading-ebook/)
as the reference for the event-driven engine. It describes migration from
the book implementation. The publisher lists a book and code package.
The exact edition, original files and terms for distributing adapted code
were unavailable for comparison. The original companion archive is excluded.

Review the initial daily engine, in particular `quant_engine` modules
`backtest`, `data`, `event`, `execution`, `portfolio`, `strategy`,
`performance`, `optimisation` and the buy-and-hold and moving-average
strategies, alongside the initial examples. The queue, component roles,
event names and several methods persist. Changes include timestamped events,
new order and fill contracts, cash and cost checks and revised CSV handling.
The migration guide in the source distribution details these changes.
File history alone cannot identify the extent of text or code reuse.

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
