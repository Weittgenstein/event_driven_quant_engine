# QFE Infra

**Quantitative Finance & Economics Infrastructure** connects economic theory, asset
pricing, empirical research and simulated trading through executable models and
independent checks. Researchers and developers can use the Python API and CLI
directly or give LLM agents access to specific tools.

[Quickstart](#quickstart) · [Six-account study](#six-account-study) · [Research workflow](#research-workflow) · [Documentation](#documentation) · [Roadmap](docs/roadmap.md)

**Does better asset pricing lead to better investment decisions?**
In a [macro-finance experiment](docs/joint.md#18c--结构情景与同一投资者), an
equilibrium model priced a held-out asset more accurately than an empirical
model under two calibrations. After trading costs, the empirical rule delivered
higher investor welfare with synthetic inputs. The structural rule did better
when calibrated using historical GDP releases. Both markets and accounts were
simulated.

QFE Infra is self-hosted. Start offline with the synthetic data in this repository.
Run [factor studies](docs/factors.md), [DSGE](docs/economics.md#ce4) and
[HANK](docs/economics.md#ce5) models or [equilibrium pricing experiments](docs/equilibrium.md)
on your own hardware. Bring your own data, database and models as needed.
You control your credentials, fitted models, strategies and accounts. See
[what the project provides](docs/architecture.md#infrastructure-and-user-projects)
and the [open-source release status](#provenance).

For daily US equities, you can trace a portfolio decision back to the filing version,
model fit and market observations available at that close. Separate simulations
cover synthetic USD futures, equity margin, [European options](docs/derivatives.md),
[order books](docs/book_replay.md) and [interactive markets](docs/interactive.md).

The [local lab.v1 tools](docs/llm_agents.md#本地研究工具) expose a bounded synthetic
experiment through Python, a JSON CLI and local MCP stdio.
[Client workspaces](docs/llm_agents.md#外部客户端) include a skill and configuration
for Codex, Claude Code or Antigravity. The independent [Quant Agent Harness](docs/llm_agents.md#llm3)
can run this task with a script or a local language model and
[resume by mission ID](docs/llm_agents.md#llm5) through CLI or MCP. [Preregistered research](docs/llm_agents.md#llm6)
checks a planner’s verdict against the archived validation evidence.
[Event-driven missions](docs/llm_agents.md#llm8) handle dated releases and corrections.
[Independent review](docs/llm_agents.md#llm9) verifies research claims against the registry.
In [portfolio simulations](docs/llm_agents.md#llm10) a model can propose an allocation rule.
The host optimizes, checks risk and reconciles [three strategy books](docs/strategy_books.md).
A [local paper account](docs/paper.md) reconciles pending orders across a restart.
A [separately authorized agent](docs/llm_agents.md#llm11) can propose allocations
on that account. The host owns order submission and an independent stop control.
[A year-long replay](docs/paper_management.md) checks agent decisions and account
effects separately through a supervisor outage, revocation and handover.
The core workflows run without an LLM, an agent runtime or a brokerage account.
All orders stay in simulation. [External paper account checks](docs/external_paper.md)
are read-only and have been tested with offline fixtures only.

```mermaid
flowchart LR
    A[Daily bars and actions] --> C[Point-in-time panel]
    B[Quarterly filings] --> C
    C --> D[Factor research]
    D --> E[Walk-forward forecasts]
    D --> F[Portfolio targets]
    E --> F
    F --> G[Order and fill replay]
    G --> H[Risk attribution and reconciliation]
```

The [historical account study](docs/account_integrity.md) compares three independent
calculations of daily cash, positions and net asset value. A
[persistent paper account](docs/paper_accounts.md) carries holdings across
tasks, applies corporate actions and checks authority again before execution.
[Scheduled supervision](docs/paper_supervision.md) fences orders after a missed
interval and rehearses recovery from a verified account backup.

## Quickstart

Use Python 3.11+ and Bash from the repository root. The examples below use synthetic
data and run offline after installation. No API token or database is required.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[research,ml,test]"
.venv/bin/python -m qfe_infra --csv-dir examples/data --symbols DEMO \
    --strategy buyhold --output-dir outputs
```

**Check the result by hand.** The [ten-bar fixture](examples/data/DEMO.csv) starts
with USD 100,000 in cash. The strategy buys 100 shares at the second open of 103,
pays 1.30 in commission and marks the position at the final close of 111.
Expect **100,798.70** in the CLI’s `final_equity` field and one fill in `fills.csv`. Each run writes a fresh directory.

For regression diagnostics and panel inference, install `.[econometrics]` and follow
the [econometrics guide](docs/econometrics.md). The same extra supports
[two-pass pricing and SDF tests](docs/asset_pricing.md) and the
[GDP nowcast study](docs/economics.md).

The [advanced studies](docs/advanced_models.md) use `.[advanced]`. For CPU-only
Linux, install [PyTorch](https://pytorch.org/get-started/locally/) first with
`.venv/bin/python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch>=2.6,<3'`,
then run `.venv/bin/python -m pip install -e ".[advanced]"`.

For the synthetic pricing benchmark, install `.[pricing]` and run
`.venv/bin/python examples/european_pricing.py`. It prints the path to a JSON
summary with separate sampling and discretization checks. The same folder
contains the convergence tables.

Optional [Julia benchmarks](docs/economics.md#ce1) cover
demand estimation, household saving, general equilibrium responses and structural estimation. An optional [C++20 sequence scanner](docs/ticks.md) processes batches of tick headers.
Neither is required for these examples.

The minimal replay only needs `.venv/bin/python -m pip install -e .` in the virtual environment.
QFE Infra was formerly called Quant Research Lab. The distribution is `qfe-infra`.
Use `qfe_infra` for Python imports and `qfe` or `python -m qfe_infra` for the backtest CLI.
Run `qfe demo` anywhere after installation. The [migration guide](docs/publishing.md#project-identity)
covers existing installations and the compatible `quant_engine` entry points.

## Six-account study

How much of a result comes from the forecast, and how much from the allocation rule?
Run the same test period through six accounts with matched trading dates and costs.

```bash
.venv/bin/python examples/compare_models.py --demo-statements --risk \
    --max-sector .35 --max-volatility .20 --output-dir outputs/risk
```

The example generates 30 stocks over 600 weekdays, including quarterly revisions.
It selects a model on validation data, refits every 20 sessions and produces forecasts
for 118 out-of-sample sessions. The sector labels in this demo are synthetic.

| Accounts | How they allocate |
| --- | --- |
| Forecast Top-K and fixed-factor Top-K | Rank the same universe using model predictions or fixed factor weights |
| Eligible equal weight | Include all eligible names, even those without a forecast |
| Minimum variance and risk parity | Use trailing covariance on forecast candidates with enough history |
| Mean–variance | Combine predicted returns and covariance |

The three optimized accounts also apply the requested sector and volatility limits.
The script prints the path to an offline HTML report. Inspect `summary.csv` and
`realized.csv` for account metrics and per-stock attribution. Each optimized account
includes decision logs, target weights, fills and an independent ledger check.
The forecast archive and reference accounts are under `references/`.

## Research workflow

| Question | Run with `.venv/bin/python` | Guide |
| --- | --- | --- |
| Which stocks were eligible at each close? | `examples/research_panel.py` | [Universe](docs/universe.md) |
| Did future data change a historical signal? | `examples/research_factors.py` | [Factors and audits](docs/factors.md) |
| How do 30 market factors and 11 financial factors compare? | `examples/evaluate_factors.py --demo-statements` | [Evaluation](docs/research.md) · [Filings](docs/fundamentals.md) |
| Can I reproduce every factor trial, including failures? | `-m qfe_infra.experiments --help` | [Experiment registry](docs/experiments.md) |
| Can a tool resume the same six trials and deny holdout access? | `examples/lab_tools.py` with `.[tools]` | [Offline benchmark](docs/llm_agents.md#首个验收任务) |
| Can the Quant Agent Harness run a mission independently? | `examples/agent_mission.py` with `.[tools]` | [Script and model verification](docs/llm_agents.md#llm3) |
| Does an independent reviewer catch unsupported research claims? | `examples/review_missions.py` with `.[tools]` | [Paired review](docs/llm_agents.md#llm9) |
| Can a later mission cite an earlier result without seeing future corrections? | `examples/evidence_memory.py` with `.[tools]` | [Dated evidence and counterevidence](docs/evidence_memory.md) |
| Can two papers lead to a falsifiable study before seeing outcomes? | `examples/literature.py` with `.[tools]` | [Evidence and preregistration](docs/literature.md) |
| Can a generated factor be checked and repaired under isolation? | `examples/research_code.py --execute` with `.[tools]` and bubblewrap | [Limited arithmetic and repair](docs/research_code.md) |
| Which proposals survive refutation and a fresh sample? | `examples/agent_discovery.py --run` with `.[tools]` and bubblewrap | [Paired factor discovery](docs/agent_discovery.md) |
| Does independent review improve decisions at equal model cost? | `examples/research_teams.py --run` with `.[tools]` and bubblewrap | [Single worker and team](docs/research_teams.md) |
| Can a release wake a mission exactly once after reconnect? | `examples/event_missions.py` with `.[tools]` | [Event replay](docs/llm_agents.md#llm8) |
| Do the three client configurations match the CLI? | `python -m examples.lab_clients` with `.[mcp]` | [Adapter and client checks](docs/llm_agents.md#外部客户端) |
| Does a bounded search improve on a fixed factor? | `examples/discover_factors.py` | [Rolling selection and frozen holdout](docs/experiments.md#phase-13g--冻结留出与账本核对) |
| How often does picking a Sharpe winner flag pure noise? | `examples/search_reliability.py` | [Search reliability and sealed inputs](docs/reliability.md) |
| Which labels had matured by a training cutoff? | `examples/build_ml_dataset.py` | [Datasets and forecasts](docs/ml.md) |
| Do L1 inputs help boosting or GRU forecasts? | `examples/advanced_models.py` | [Matched forecasts and neural SDF](docs/advanced_models.md) |
| Can RL recover known optima and value a logged policy? | `examples/learning_basics.py` | [Control, gradients and offline RL](docs/learning_basics.md) |
| How close are learned policies to pricing and welfare benchmarks? | `examples/learning_control.py` | [Martingale tests, hedges and welfare](docs/learning_control.md) |
| Is unilateral deviation profitable against a changing opponent? | `examples/learning_competition.py` | [Multi-agent markets](docs/learning_competition.md) |
| How do route choice and quoting respond to latency and queues? | `examples/learning_execution.py` | [Execution and market making](docs/learning_execution.md) |
| Does a learned expression generator survive full-search noise tests? | `examples/learning_factors.py` | [Adaptive search](docs/learning_factors.md) |
| Can a model request a portfolio allocation without bypassing risk? | `examples/portfolio_missions.py` with `.[tools,risk]` | [Simulation intents](docs/llm_agents.md#llm10) |
| When do size or stock loans constrain the same trades? | `examples/capacity.py` with `.[research]` | [Costs and capacity](docs/capacity.md) |
| How do risk budgets and alarms respond to shared shocks? | `examples/strategy_operation.py` with `.[risk]` | [Multi-strategy operation](docs/strategy_operation.md) |
| Do strategy books reconcile after shared trades and costs? | `examples/strategy_books.py` | [Capital allocation](docs/strategy_books.md) |
| How uncertain are the panel estimates and validation loss differences? | `examples/econometric_study.py --series-symbol DEMO00` | [Econometrics](docs/econometrics.md) |
| How well do estimated risk prices explain returns on held-out assets and dates? | `examples/asset_pricing.py` | [Empirical asset pricing](docs/asset_pricing.md) |
| Do size and value reduce pricing errors on unseen industry portfolios? | `examples/empirical_pricing.py` with `.[econometrics]` | [Monthly replication and paired tests](docs/empirical_pricing.md) |
| Can an agent defend a preregistered conclusion? | `examples/autonomous_research.py` and `-m examples.evaluate_agents` | [Research evaluation](docs/llm_agents.md#llm7) |
| How close are HJB policies to the Merton solution? | `examples/portfolio_control.py` with SciPy | [Investor control](docs/control.md) |
| How do costs, income and later opens change an investor policy? | `examples/policy_replay.py` | [Portfolio policy replay](docs/control.md#17h) |
| How do VFI and EGM compare at market clearing? | `examples/households.py` with Julia and SciPy | [Household benchmark](docs/economics.md#ce2) |
| Do continuous household policies conserve probability? | `examples/continuous.py` with Julia and SciPy | [HJB and KFE](docs/economics.md#ce3) |
| How accurate are linear macro responses? | `examples/dsge.py` with Julia | [RBC and New Keynesian paths](docs/economics.md#ce4) |
| How does policy affect heterogeneous households? | `examples/hank.py` with Julia | [Life-cycle HANK](docs/economics.md#ce5) |
| Who bears a policy rate change? | `examples/macro_finance.py` with Julia | [Household exposures and policy transmission](docs/macro_finance.md) · [SCF checks](docs/survey_exposure.md) |
| Can noisy trade signs identify informed arrivals? | `examples/structural_inference.py` with Julia and `.[econometrics]` | [Recovery, interval coverage and prior sensitivity](docs/structural_inference.md) |
| Do frozen structural forecasts improve decisions on the same release calendar? | `examples/empirical_validation.py` with Julia and `.[econometrics]` | [Paired GDP validation](docs/empirical_validation.md) |
| Can a structural model forecast GDP first releases? | `examples/structural_estimation.py` with Julia and `.[econometrics]` | [Synthetic recovery and offline GDP replay](docs/economics.md#ce6) |
| How do equilibrium and empirical pricing kernels compare? | `examples/equilibrium.py` with Julia and `.[econometrics]` | [Lucas trees and held-out Euler errors](docs/equilibrium.md) |
| How much does aggregate trading speed change liquidation policy? | `examples/crowding.py` with Julia | [Mean field game](docs/crowding.md) |
| How does a limit on annual equity financing affect investment and firm value? | `examples/investment.py` with Julia and SciPy | [Corporate investment](docs/investment.md) |
| How do portfolio flows move prices when holdings identify demand? | `examples/asset_demand.py` with Julia and `.[econometrics]` | [Elasticities and market clearing](docs/asset_demand.md) |
| How much spread covers informed trading? | `examples/liquidity.py` with Julia and SciPy | [Quotes and auctions](docs/liquidity.md) · [TAQ diagnostics](docs/taq_spreads.md) |
| How do P forecasts, Q marks and investor outcomes compare? | `examples/joint_research.py` with `.[econometrics]` and Julia for policies | [Premia, hedge accounts and frozen policies](docs/joint.md) |
| What changed at each GDP nowcast update? | `examples/nowcast.py` | [Vintage replay and forecast errors](docs/economics.md) |
| How do European option prices converge to Black–Scholes? | `examples/european_pricing.py` with `.[pricing]` | [P/Q diagnostics and pricing errors](docs/derivatives.md#reproduce-the-benchmark) |
| Can dated option quotes reprice held-out strikes? | `examples/option_surface.py` with `.[pricing]` | [Synthetic surface and Greeks](docs/derivatives.md#dated-european-surface) |
| How do forward and futures cash flows differ? | `python -m examples.forward_carry` | [Forward and futures payments](docs/derivatives.md#curves-and-forwards) |
| How does assignment affect a covered call? | `examples/option_account.py` | [Option ledger](docs/derivatives.md#european-lifecycle) |
| How fast is receive-ordered tick sequence validation? | `examples/tick_benchmark.py` | [Python and optional C++20](docs/ticks.md) |
| How do books and order flow recover after a sequence gap? | `examples/book_replay.py` | [Trades and L1–L3 replay](docs/book_replay.md) |
| What changes when traders react to liquidity? | `examples/interactive_markets.py` | [Interactive books and finite populations](docs/interactive.md) |
| Can I reconstruct historical membership and audit missing rows? | `examples/historical_universe.py --help` | [Dated security histories](docs/historical_universe.md) |
| Can I compare historical balances across all three engines? | `examples/account_integrity.py --help` with `.[research,tools]` | [Three-way replay](docs/account_integrity.md) |
| How do I replace a task without closing its account? | `-m qfe_infra.paper.manage --help` | [Persistent accounts](docs/paper_accounts.md) |
| Will an autonomous worker repeat an order after reconnecting? | `examples/paper_missions.py --paper-account drill` with `.[tools,risk]` | [Paper mission comparison](docs/llm_agents.md#llm11) |
| Does a local model follow the allocation rule before and after recovery? | `examples/allocation_benchmark.py --paper-account drill` with `.[tools,risk]` | [Matched model and harness tests](docs/llm_agents.md#llm12) |
| Can an agent follow a mandate across changing drawdowns and outages? | `examples/paper_management.py --paper-account drill --authorize-paper-agent` | [Annual paper evaluation](docs/paper_management.md) |
| Can a supervisor recover without reviving old permissions? | `examples/paper_supervision.py` | [Paper drills and monitoring](docs/paper_supervision.md) |
| Can a worker recover after losing a broker reply? | `-m qfe_infra.paper --help` with `.[tools,risk]` | [Local paper operations](docs/paper.md) |
| Can a partial fill beat a cancellation? | `examples/venue.py` | [Exchange and trader clocks](docs/venue.md) |
| How do rolls and corrections affect cash? | `python -m examples.futures_account` | [Futures ledger](docs/backtesting.md#futures-account) |
| How do debit interest, stock borrow and forced exits interact? | `python -m examples.margin_account` | [Equity margin](docs/backtesting.md#equity-margin-account) |
| How are partial fills charged and cancelled? | `python -m examples.order_replay` | [Order revisions](docs/backtesting.md#order-changes-and-partial-fills) |
| What exposure remains after a failed leg? | `python -m examples.paired_orders` | [Paired and linked orders](docs/backtesting.md#paired-and-linked-orders) |
| How do settlement revisions affect long and short futures positions? | `examples/futures_inputs.py` | [Synthetic USD variation margin](docs/backtesting.md#variation-margin-check) |
| What did rebalancing cost? | `examples/compare_portfolios.py` | [Allocation](docs/allocation.md) · [Comparison](docs/comparison.md) |
| How did positions contribute to volatility? | `examples/compare_models.py --risk` | [Risk and optimization](docs/risk.md) |

### Python API

```python
from qfe_infra import Backtest, BacktestConfig

config = BacktestConfig(csv_dir="examples/data", symbol_list=("DEMO",))
result = Backtest(config).simulate_trading()
print(result.fills[["timeindex", "symbol", "quantity", "fill_price"]])
print(result.metrics["final_equity"])
```

## Research assumptions

- **Information timing.** Quarterly statements enter the panel on the first UTC
  session strictly after both publication and provider availability. Corrections
  change subsequent decisions only.
- **Prediction timing.** A signal at close *t* uses features available at that close.
  A label for horizon *h* runs from open *t+1* to open *t+1+h*. Training requires
  mature labels. Prediction candidates do not depend on future tradability.
- **Execution.** The default replay supports long-only USD cash accounts, whole shares,
  market orders and full fills at a later open. Gaps can cause rejection. Missing
  bars can preserve a valuation but cannot produce fills.
- **Scope.** A three-stock example includes selected historical membership changes.
  Broader histories, delisting proceeds and consensus estimates require user inputs.
  The project does not supply a survivorship-free universe.
  The `hft` CSV adapter reads bars. [Book simulation](docs/interactive.md) and
  [control and learning](docs/architecture.md#stochastic-control-and-reinforcement-learning)
  are separate studies. The paper broker has no live route.

## Documentation

- [Backtesting reference](docs/backtesting.md) · [CSV format](docs/backtesting.md#csv-data-and-date-ranges) · [Dividends and splits](docs/backtesting.md#daily-dividends-and-splits)
- [Dated instruments](docs/backtesting.md#dated-instruments) · Optional equity checks and [futures sessions, settlement and margin inputs](docs/backtesting.md#futures-sessions). See the [USD futures roll](docs/backtesting.md#futures-account).
- [Stochastic analysis and European option pricing](docs/derivatives.md) · Seeded paths, analytic prices, Monte Carlo and finite differences.
- [Real-data study, SEC Company Facts, FRED vintages and Treasury inputs](docs/real_data.md)
- [Historical data pilot, offline replay and exclusions](docs/history_pilot.md) · [SCF and 13F](docs/public_surveys.md) · [NYSE trades and NBBO](docs/taq_sample.md)
- [PostgreSQL and snapshots](docs/datasets.md) · [Tiingo ingestion](docs/tiingo.md) · [Historical financial statements](docs/fundamentals.md)
- [Roadmap and validation](docs/roadmap.md) · [Architecture decisions](docs/architecture.md) · [Extension guide](docs/migration.md)
- [Economic agents and LLM agents](docs/architecture.md#agents-and-llm-agents) · [External tools and autonomous research](docs/llm_agents.md)

For optional data ingestion, install `.[database]` and follow the database guide.
Use `export --include-actions` for periods with corporate actions. Keep real data,
credentials and generated artifacts outside version control. Only load trusted model archives.

Run `.venv/bin/python -m pytest -q` for the offline suite. PostgreSQL integration
tests require a [separate disposable database](docs/datasets.md#tests-and-current-limitations).
The [package metadata](pyproject.toml) lists all optional dependencies.

## Provenance

The replay architecture grew out of *Successful Algorithmic Trading*. The book's
reference material is excluded from this repository and is unnecessary to run the code.
The project aims for an open-source release. A project-wide license and the
[source and redistribution review](docs/publishing.md) are still pending.
Synthetic runs demonstrate behavior and provide no evidence of market performance.
