# QFE Infra release notes

The first entry describes the version under development. The historical
`v0.1.0` tag belongs to the original backtester. Use a full Git commit ID
to distinguish builds made before a release.

## 0.2.0rc1

This candidate brings quantitative finance and computational economics
into the same research workflow. You can trace a forecast from the data
available at decision time through a portfolio choice to simulated fills
and cash balances.

### Getting started

- Run `qfe demo` with Python 3.11 or later. The base installation includes
  ten synthetic bars. One purchase and USD 1.30 in fees leave USD 100,798.70.
- Use the source tree for the six-account comparison and the optional C++20
  build. The Python package includes the API, CLI, Julia sources and SQL
  migrations. Install dependencies for individual studies as needed.
- The development tree adds a standalone policy experiment with independent
  pricing and ledger checks, a guide to external agents and local missions,
  and a pull request workflow for domain tests and scientific review.
  These additions follow the original TestPyPI candidate.

### Research and execution

- Compare equilibrium and empirical pricing, forecast accuracy and investor
  welfare separately. Examples include heterogeneous households, macro
  data vintages, factor discovery and walk-forward model selection.
- Replay event-driven strategies in Python. An optional C++20 backend
  evaluates batches of fixed orders on shared bars with independent accounts.
  Opening prices, slippage and risk limits can change which orders fill.
- Grant research tools, holdout access and paper orders separately. Orders
  stay in simulation. Native LLM client verification is still incomplete.

### Compatibility and provenance

- The distribution is now `qfe-infra`. Use `qfe_infra` for new Python code.
  The `quant_engine` imports and module commands remain available. Use a
  fresh environment when migrating from `personal-quant-engine`.
- Keep the original revision, dependency versions and inputs for archived
  experiments. The v2 literature cards contain project summaries and new
  evidence digests. Earlier proposals require their original environment.
- Apache-2.0 covers the project's original work. Data subscriptions and
  weights remain under their respective terms. Contributions require DCO
  sign-off. Software citation metadata is available in `CITATION.cff`.
