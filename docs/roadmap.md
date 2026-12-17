# QFE Infra · Roadmap

[Next milestone](#next-milestone) · [Project consolidation](#project-consolidation) · [Execution sequence](#execution-sequence) · [Architecture](architecture.md) · [Validation](#validation)

[QFE Infra](../README.md) connects computational economics, asset pricing,
empirical research and simulated execution for researchers and LLM agents.
The second research cycle ended at LLM18. Completed milestones include
Phase 15, [Phase 16](derivatives.md), [Phase 17](control.md), [Phase 18](joint.md),
[Phase 19](ticks.md), [Phase 20](#phase-20--market-microstructure),
[Phase 21](#phase-21-research-sequence), [Phase 22](paper.md),
[Phase 23](account_integrity.md), [Phase 24](empirical_pricing.md), [Phase 25](reliability.md), [Phase 26](capacity.md),
[Phase 27](strategy_operation.md), [Phase 28](paper_supervision.md),
[CE1–CE7](economics.md#ce1), [CE8](crowding.md), [CE9](investment.md),
[CE10](asset_demand.md), [CE11](liquidity.md), [CE12](macro_finance.md), [CE13](structural_inference.md),
[CE14](empirical_validation.md),
LLM1 and [LLM3–LLM18](llm_agents.md#llm3).
LLM2 adapters are implemented with [partial client coverage](llm_agents.md#外部客户端).

| Track | Owns |
| --- | --- |
| [Phase 1–28](#research-and-engineering-sequence) | Research data, financial models, accounts, execution, market simulation and paper operations |
| [CE1–CE14](#computational-economics-with-julia) | Computational economics, structural estimation, equilibrium pricing and mean field games |
| [LLM1–LLM18](#llm-agent-engineering) | External tool access, an independent mission runtime, evaluation and autonomous research and paper trading |

Check the [implementation record](#implementation-record), Git and tests before
starting. Use the number and name together. The [architecture](architecture.md#agents-and-llm-agents)
distinguishes economic agents from the LLM agents that use QFE Infra.

## Next milestone

### S3 — Documentation and developer experience

Make the [quickstart](../README.md#quickstart) reproducible from a clean checkout.
Show which resources each workflow requires, how to configure them and how to
run a user-defined strategy outside the checkout. Verify the offline example
without credentials or a database and distinguish source and wheel instructions.

## Project consolidation

| Step | Scope | Status |
| --- | --- | --- |
| S1 | Audit the code, local evidence, documentation and known limitations at `c8e74b4` | Reviewed |
| S2 | Adopt QFE Infra and define [self-hosting, model ownership and independent checks](architecture.md#infrastructure-and-user-projects) | Complete |
| S2.5 | [Migrate the distribution and entry points](publishing.md#project-identity) to `qfe-infra`, `qfe_infra` and `qfe` while preserving historical imports and replay | Complete |
| S3 | Document installation, resources, configuration and extension points | Next |
| S4 | Index models, calibrations, research results, reproduction steps and limits | Planned |
| S5 | Fix position limits across fills at the same open and check mission permissions. Verify configuration, public interfaces, external projects and replay. | Planned |
| S6 | Check source provenance, licensing, clean installs, regression results and release artifacts | Planned |

### LLM2 — Outstanding native client verification

This research requirement remains open through consolidation. When a missing
native client is available, repeat the [isolated client checks](llm_agents.md#外部客户端)
for discovery, execution, recovery, replay and denial. SDK profiles alone
cannot close this item. No further research cycle or live deployment is scheduled.

## Execution sequence

Follow each row left to right, then move to the next row. This is the default
work order. Only the prerequisites in the track descriptions are technical
dependencies. A user-directed task can take priority. After a verified increment,
record the evidence, update the status and put the first remaining acceptance
item under **Next milestone**. Keep one such item across all three tracks.

| Order | Milestones | Reason for the order |
| --- | --- | --- |
| 1 | 15B → LLM1 → LLM2 → 15C–15F | Finish settlement inputs, expose an existing offline experiment early, then extend accounting. |
| 2 | 16A → CE1 → LLM3 → 16B–16D | Start Julia alongside stochastic numerics. Prove the independent agent loop with a synthetic task. |
| 3 | CE2 → CE4 → LLM4 → LLM5 | Start discrete households and representative-agent macro before adding continuous time. Make long missions resumable. |
| 4 | 17A–17D → CE3 → CE5 → LLM6 → LLM7 | Share HJB methods, study heterogeneous households, then benchmark autonomous research. |
| 5 | 17E–17H → CE6 → CE7 → 18A–18C | Evaluate individual policies and structural estimates before comparing equilibrium scenarios with empirical forecasts. |
| 6 | LLM8 → 19 → CE8 → 20A–20C | Test event handling, benchmark native code and build the game benchmark before interactive markets. |
| 7 | LLM9 → 21A–21D → LLM10 → 22 → LLM11 | Evaluate LLM collaboration separately from market agents. Validate portfolio proposals and paper infrastructure before autonomous paper orders. |
| 8 | 23A–23E | Match historical prices, security events, permissions and all three account views before enlarging the sample. |
| 9 | LLM12 and outstanding LLM2 client checks | Measure the model separately from the harness. Test Claude Code and Antigravity in isolated workspaces when installed. |
| 10 | 24 → CE9 → CE10 | Build empirical baselines for firm and demand models. |
| 11 | 25 → LLM13 → LLM14 | Define search controls before allowing literature-driven proposals. |
| 12 | CE11 → 26 → CE12 | Connect adverse selection to execution and aggregate financial conditions. |
| 13 | LLM15 → LLM16 → CE13 | Isolate generated research code and measure discovery failures before expanding estimation. |
| 14 | 27 → CE14 → LLM17 | Compare estimated structural predictions and coordinated research with fixed policies. |
| 15 | 28 → LLM18 | Exercise operations before running longer autonomous paper mandates. |

Ranges include all intermediate steps. For Phase 19, document the benchmark
decision even if no native kernel is justified. For external integrations, record
unavailable clients explicitly and keep independent local work runnable.

## Phase 15 — Instruments, accounts and execution (implemented)

| Step | Implemented | Verification |
| --- | --- | --- |
| 15A | [Stable IDs and dated terms](backtesting.md#dated-instruments) for equities and individual futures, optional equity replay validation | Test publication and receipt delays, ticker changes and expiry. Compare orders, fills, positions, fees, cash and NAV exactly, then reconcile independently. |
| 15B | [Overnight trading and clearing calendars](backtesting.md#futures-sessions), separate last trade, expiry and final marks, dated USD settlement prices and margin requirements | Check holiday boundaries, shortened sessions, daylight saving, pre-open terms, roll selection, missing marks, delayed revisions and long and short variation margin. |
| 15C | [USD futures account](backtesting.md#futures-account) with dated fills, corrections and collateral | Reconcile a two-expiry roll against integer cents, including fees, cash, margin and NAV. |
| 15D | [Equity margin account](backtesting.md#equity-margin-account) with cash and stock loans | Reconstruct weekend accrual, deficits, loan recalls and forced exits through missing opens. |
| 15E | [Revisions and partial fills](backtesting.md#order-changes-and-partial-fills) with cancellation | Verify cumulative shares, fees and reservations through fragmented fills, rejected changes and gaps. |
| 15F | [Paired and linked orders](backtesting.md#paired-and-linked-orders) with failure propagation | Audit residual exposure without rolling back fills and compare daily stock ledgers. |

## Phase 14 — Macro and microeconomics (implemented)

See the [economics guide](economics.md) for the offline study, dated inputs,
estimator assumptions and limits on causal interpretation. The [structural models](#computational-economics-with-julia) build on this work.
[CE8](crowding.md) studies a deterministic trade crowding game.

| Step | Implemented | Verification |
| --- | --- | --- |
| 14A | Monthly dynamic factor, filtered regimes and a quarterly bridge | Gaussian conditioning, missing months, release batches and prefix invariance |
| 14B | [GDP study](../examples/nowcast.py) and training records | Forecast and expanding mean on matched first vintages, quarterly block intervals and independent refits |
| 14C | State-dependent policy surprise projections | Prior-close states, pre-release consensus and synthetic response slopes |
| 14D | Gross margin proxies for firm pricing power | Reconcile quarterly flows with annual SEC totals, delay amendments and mask stale filings |
| 14E | Investor demand and adverse selection | Compare IV with a within estimator, check conditional zero profit in a binary information model |

## Phase 13 — Experiments and factor discovery (implemented)

See the [experiment guide](experiments.md) for commands, statistical assumptions
and the separate holdout step. [Adaptive proposals](learning_factors.md) use a separate Phase 21B declaration.

| Step | Implemented | Verification |
| --- | --- | --- |
| 13A | Offline experiment registry | Predeclared families, interruption recovery and archived replay of successes and failures |
| 13B | Typed factor expressions | Reject future references, infer lookbacks and match built-ins on historical prefixes and gaps |
| 13C | Bounded price and volume search | Seeded proposals, complexity limits and complete declarations before scoring |
| 13D | Training-only screening | Partial rank IC against independent regressions, overlap and redundancy decisions |
| 13E | Multiple testing | Joint block sign tests and Holm correction on the full family, calibrated on correlated noise |
| 13F | Rolling feature selection | Paired validation losses, label maturity and future perturbation tests |
| 13G | [Discovery study](../examples/discover_factors.py) | Verify a frozen selection, refit on mature labels and reconcile both holdout ledgers |

## Phase 12 — Empirical asset pricing (implemented)

See [empirical asset pricing](asset_pricing.md) for assumptions and reproducible commands.

| Step | Implemented | Verification |
| --- | --- | --- |
| 12A | Trailing exposures and Fama–MacBeth cross-sections | Known risk prices distinct from factor means, independent regressions and dated HAC |
| 12B | Frozen unconditional and state-dependent premia | Lagged states, future perturbations, separate asset and date holdouts |
| 12C | Traded factor spanning and two-step linear GMM | Joint HAC intercept covariance, direct kernel weights, sandwich and Hansen J |
| 12D | Centered linear SDF and offline study CLI | Known kernel, estimated-mean adjustment, frozen Euler errors and a local snapshot |

## Phase 11 — Econometrics (implemented)

See [econometrics](econometrics.md) for assumptions, samples and reproducible commands.

| Step | Implemented | Verification |
| --- | --- | --- |
| 11A | OLS, diagnostics, HC0–HC3, Bartlett HAC, one/two-way clusters, Wald | Known coefficients, independent sandwich matrices, rank and leverage guards |
| 11B | Pooled, fixed and random effects, Driscoll–Kraay, training adapter | Unbalanced dummy-variable reference, session-level scores, mature labels |
| 11C | AR/VAR, stationarity, cointegration, EWMA/GARCH, DM and block intervals | VAR reference, variance recursions, prefix invariance and paired losses |
| 11D | IV/2SLS, common-date DiD and event studies, local projections | Structural residuals, group contrasts and known shock responses |
| 11E | Cutoff-bounded datasets, factor study CLI, CSV and JSON reports | Untouched test period by default, independent prediction grid, offline snapshot run |

## Phase 10.5 — Real market and economic data (implemented)

See the [reproduction guide](real_data.md) for archives, timing conventions and
measured results. Tiingo, SEC and FRED were checked online on bounded samples.
The [historical data pilot](history_pilot.md) also checks a single NYSE
suspension and exit notice. Broad historical membership, exit proceeds,
dated industry classifications and pre-announcement consensus still require
external inputs.

| Step | Deliverable | Acceptance check |
| --- | --- | --- |
| 10.5A | Tiingo verification CLI | Distinguish synthetic, archived and live checks. Reconcile a replay end to end. |
| 10.5B | Dated constituents, security identities, ticker changes and delistings | Reconstruct a past universe including exits. Distinguish unknown proceeds from a zero payout. |
| 10.5C | SEC EDGAR filings and XBRL normalization | Retain accession, units, fiscal periods and amendments. Reconcile single quarters with reported totals using only then-known versions. |
| 10.5D | Shares outstanding, market cap, valuation and dated industry membership | Reconcile split bases. Future classifications and revised shares must leave earlier exposures unchanged. |
| 10.5E | FRED and ALFRED series adapters | Replay an original estimate and a revision from archived vintages. |
| 10.5F | Macro release and availability model | Separate reference period, release instant, provider availability and ingestion. Treat dates without release times conservatively. |
| 10.5G | Treasury yields and curve inputs | Store tenor, units, compounding, day count, quote type and provenance. Verify reconstruction against a dated fixture. |
| 10.5H | Economic event calendar and consensus snapshots | Align time zones, holidays and release surprises. Reject consensus recorded after the announcement. |
| 10.5I | Reproducible real-data study and scale tests | Publish local coverage, missingness, runtime, memory and reconciliation diagnostics. State unresolved selection bias. |

## Research and engineering sequence

The table defines scope. Use the [execution sequence](#execution-sequence)
for the order across tracks. Phase 13 owns factor discovery, Phase 15 owns
account mechanics and Phase 22 owns paper brokerage.

| Phase | Scope | First verifiable result |
| --- | --- | --- |
| 15 · Instruments, accounts and execution | Stable instrument IDs, venue calendars, currencies, multipliers, margin, borrowing, liquidation, pairs, linked orders and partial fills | Keep stock replay unchanged. Reconcile a futures roll, variation margin and an order with multiple fills and a cancellation. |
| 16 · Q pricing and derivatives | Shared stochastic analysis, curves, futures, options, calibration, implied volatility surfaces, Greeks, exercise, assignment and settlement | Verify parity, bounds, analytic benchmarks, repricing errors and a complete option lifecycle. |
| 17 · Stochastic control and dynamic portfolio choice | Individual consumption, investment and hedging under P with CRRA and Epstein–Zin preferences | Recover the Merton solution, verify numerical convergence and reconcile a discretized policy against the account ledger. |
| 18 · Joint P/Q research | Variance and term premia, scenario revaluation and nonlinear portfolio risk | Compare matched-horizon P and Q variance estimates, then reconcile scenario P&L including hedges, cash flows and costs. |
| 19 · Native infrastructure | Optional C++20 library, Python bindings, typed tick data, venue sequence handling and replay benchmarks | [Implemented](ticks.md). Match a Python reference event by event. Record throughput, memory and latency distributions on fixed inputs. |
| 20 · Market microstructure | Trades and L1, then L2/MBP and L3/MBO, order flow, independent event scheduler, latency, queues and partial fills | [Implemented](interactive.md). Rebuild a book across a gap and recovery. Verify that local observations never anticipate exchange events. |
| 21 · Advanced ML and multi-strategy research | Boosted trees, tuning, PyTorch sequence models, neural SDFs, order-book models, [reinforcement learning](#reinforcement-learning-in-phase-21), strategy accounting and capital allocation | [Verified](#phase-21-research-sequence). Compare against frozen baselines on identical splits and costs. Reconcile individual strategy books with the net account. |
| 22 · Paper trading and operations | Streaming inputs, broker adapters, order reconciliation, monitoring, recovery and deployment | [Verified locally](paper.md). Demonstrate restart, duplicate notification handling, stale-feed detection and reconciliation in a paper account. Live deployment requires a separate explicit decision. |
| 23 · Historical data and account integrity | Precision, issuer events, durable accounts, historical membership and replay | [Verified locally](#phase-23-acceptance). Reconciled every date on the three-stock snapshot. |
| 24 · Empirical asset pricing | Broader dated cross-sections, factor replication, out-of-sample risk prices | [Verified](empirical_pricing.md). Replicated the annual reference and monthly SMB/HML. Compared risk prices on 605 common months and 49 held-out industries. |
| 25 · Statistical reliability | Extend Phase 13 with probability of backtest overfitting and deflated Sharpe ratio diagnostics | [Verified](reliability.md). Replayed 12 candidates, tested both nulls on 500 paths each and sealed the final fifth. |
| 26 · Costs and capacity | Liquidity, impact, borrow availability and financing | [Verified offline](capacity.md). Reconciled 540 accounts per input at nine sizes. Dated capacity remains unknown without stock loan terms. |
| 27 · Multi-strategy operation | Dynamic allocation, risk budgets, stress and failure detection | [Verified offline](strategy_operation.md). Reconciled 64 synthetic and eight historical accounts under matched shocks and compared fixed and dynamic alarms. |
| 28 · Extended paper operation | Scheduled supervisors, authorization renewal, external paper adapters, monitoring and disaster recovery | [Verified offline](paper_supervision.md). Fenced working orders through a three-session outage and restored a pinned backup. [Read-only paper confirmations](external_paper.md) exercised with fixtures only. |

### Phase 23 acceptance

Use [account and evidence boundaries](architecture.md#persistent-accounts-and-research-evidence).
The three selected survivors provide an accounting fixture. Broader empirical
claims need separately sourced histories, including exits and their coverage.

| Step | Acceptance |
| --- | --- |
| 23A · Quote and monetary precision | [Verified](paper_market.md). All 4,518 historical quotes round-tripped, including 228 with sub-cent precision. Commission units and overflow checks preserve the Phase 22 interface. |
| 23B · Corporate actions and exits | [Verified](paper_settlement.md). Settle prior-share dividends, exact splits, partial fills, suspension and terminal proceeds. Unknown recovery keeps the claim unpriced until confirmation. |
| 23C · Persistent paper accounts | [Verified](paper_accounts.md). Keep positions across short tasks. Confirmed independent expiry, replay, concurrent stops, rollback detection with an anchor and price-gap controls. |
| 23D · Historical universes | [Verified](historical_universe.md). Mapped 2,259 historical quotes by ID and checked 1,721 member-days. [Paper delivery](paper_securities.md) uses the same dated facts. The three survivors cover only part of the index. |
| 23E · Three-way replay | [Verified](account_integrity.md). Matched exact daily cash, fees, shares and NAV on 753 sessions and 25 actions for two historical paths. Both survived reattachment. Maximum daily engine NAV error was below USD 8.74e−11. |

The [language decisions](architecture.md#languages-and-dependencies) keep Python
as the entry point, select Julia for computational economics and reserve C++20
for measured bottlenecks. Test the existing Python workflows without Julia
or compiled project extensions.

### Computational economics with Julia

**CE1–CE14 implemented.** The numbers group related work.
CE4 preceded CE3 because its discrete-time DSGE methods did not depend on 17D.

**CE1 · Julia integration.** [Automated the Phase 14E check](economics.md#ce1) across the
[Python and Julia process boundary](architecture.md#python-and-julia-process-boundary).
A clean depot reproduced the synthetic IV slope within `6.27e-14` (limit `1e-10`).
The bridge checks units, cutoff, keyed residuals and solver failures offline.

| Step | Inputs | Deliverable and acceptance check |
| --- | --- | --- |
| CE2 · Discrete-time households | CE1 | [Implemented](economics.md#ce2). Replicated QuantEcon and compared VFI and EGM on two grids against Python policy, distribution and clearing checks. |
| CE3 · Continuous-time Huggett and Aiyagari | CE1, 17D numerical methods | [Implemented](economics.md#ce3). Checked borrowing constraints, Euler errors, stationary and transient KFE, market clearing and independent space/time refinement. |
| CE4 · RBC and representative-agent New Keynesian DSGE | CE1 | [Implemented](economics.md#ce4). Checked steady state, determinacy and the quadratic scaling of linearization errors under matched shocks. |
| CE5 · HANK | CE2, CE4 | [Implemented](economics.md#ce5). Checked one- and two-asset sequence-space responses, constrained portfolio choices, budgets, markets and six consumption channels against independent derivatives and nonlinear perturbations. |
| CE6 · Structural estimation | 11, 14, CE4, then CE5 for heterogeneous households | [Implemented](economics.md#ce6). Checked measurement, identification and Gaussian likelihood, recovered shock dynamics in RBC and finite HANK responses, compared priors and replayed GDP first releases against a frozen AR(1). |
| CE7 · General equilibrium asset pricing | 12, 17B, CE2, CE6 for estimated scenarios | [Implemented](equilibrium.md). See the [pricing benchmarks](#ce7-general-equilibrium-asset-pricing). Check optimality, clearing and pricing errors separately from investor welfare. |
| CE8 · Mean field games | CE1, 17D | [Implemented](crowding.md). Solve a crowding game with aggregate price impact. Recover independent controls at zero interaction. Check the population fixed point and gains from unilateral deviations before comparing finite populations in Phases 20–21. |
| CE9 · Corporate investment | CE2, 24 | [Verified](investment.md). Checked capital, owner cash flows, the unconstrained policy and shadow values across 12 synthetic firm designs. |
| CE10 · Asset demand | 14E, CE7–9 | [Verified](asset_demand.md). Recovered two CES elasticities, blocked weak and invalid designs and reconciled eleven synthetic market scenarios. |
| CE11 · Information and liquidity | 14, 20, CE10 | [Verified](liquidity.md). Recovered symmetric information, conditional prices and dealer transfers at 126 nodes. Checked four auctions and [historical spreads](taq_spreads.md) separately. |
| CE12 · Macro-finance | CE5–7, CE10 | [Verified](macro_finance.md). Reconciled portfolios and policy responses on 15 matched paths and checked [SCF exposure](survey_exposure.md) separately. |
| CE13 · Structural inference | CE6, CE9–12 | [Verified](structural_inference.md). Compared simulated moments, indirect inference and two priors across five designs with 500 repetitions each. |
| CE14 · Empirical structural validation | CE13, 24, 27 | [Verified offline](empirical_validation.md). Paired frozen GDP forecasts over 25 quarters. Both the error and synthetic welfare difference intervals included zero. |

For the economic benchmarks, predeclare residual norms and tolerances. Report
accuracy alongside cold start, repeated solve time, transfer cost and peak
memory on fixed inputs. A discrete-time and a continuous-time economy need
consistent rate conventions and shock processes before comparing their limits.
Measure discretization error separately from differences between languages.
See [model and library choices](economics.md#计算经济学工具选型) and the
[equilibrium conditions](architecture.md#structural-macroeconomics-and-mean-field-games).

### LLM agent engineering

**LLM1–LLM18 implemented with partial LLM2 client coverage.** The [engineering guide](llm_agents.md) defines the mission,
evaluation tasks and permissions. The first tools use Phase 13's synthetic experiment.
Every step includes evaluation, traceability, permissions, cost and failure
handling. LLM7 expands the benchmark suite. External client installations
are independent of the self-developed Quant Agent Harness (QAH).

| Step | Inputs | Deliverable and acceptance check |
| --- | --- | --- |
| LLM1 · Lab tools | 13 | [Implemented](llm_agents.md#本地研究工具). Typed operations, permissions, budgets, recovery and audit. Match six synthetic trials, including two expected failures. Reject holdout access. |
| LLM2 · External harnesses | LLM1 | [CLI, MCP and skills implemented](llm_agents.md#外部客户端). Discovery, execution, recovery, replay and denial verified via three SDK profiles and Codex App Server. Actual Claude Code and Antigravity clients unavailable. |
| LLM3 · Independent runtime | LLM1 | [Implemented](llm_agents.md#llm3). Scripted and local GGUF loops matched the CLI baseline. Tested permissions, budgets, retries and evidence checks. |
| LLM4 · Context and memory | LLM3 | [Implemented](llm_agents.md#llm4). Compared four bounded evidence views and tested revisions, isolation and retention of counterevidence and task limits. |
| LLM5 · Durable missions | LLM3–4 | [Implemented](llm_agents.md#llm5). Recovered committed effects across worker loss and checked cancellation, expiry, concurrent resume and CLI/MCP reconnection. |
| LLM6 · Autonomous research | LLM5, 13 | [Implemented](llm_agents.md#llm6). Preregistered a primary, replayed all six trials, verified budgets and the sealed holdout, and rejected unsupported claims. |
| LLM7 · Evaluation and optimization | LLM6, LLM2 for external comparisons | [Implemented](llm_agents.md#llm7). Compared deterministic, minimal and QAH runs, two ablations and three SDK profiles. Native inference remains untested. |
| LLM8 · Event-driven missions | LLM5–7 | [Implemented](llm_agents.md#llm8). Replay a dated release, duplicate notification, correction and stale event. Wake the right mission once per eligible event and honor limits. |
| LLM9 · Multi-LLM-agent coordination | LLM7–8 | [Verified](llm_agents.md#llm9). Compare isolated research and review roles with one LLM agent at equal budget. Audit handoffs, conflicting evidence and reviewer independence. |
| LLM10 · Portfolio management | LLM7–8, 21D | [Verified](llm_agents.md#llm10). Submit bounded portfolio intents in simulation. Verify independent optimization, risk rejection, cost attribution and ledger parity against fixed rules. |
| LLM11 · Autonomous paper operations | LLM10, 22 | [Verified locally](llm_agents.md#llm11). Run an authorized paper mission through a disconnect, unknown order outcome, restart and stop. Reconcile broker and local records without duplicate orders. Exclude live routing. |
| LLM12 · Model and harness benchmark | LLM7, LLM11 | [Verified locally](llm_agents.md#llm12). Matched 36 direct and QAH pairs over two repetitions. Neither local model completed a whole path in compliance. Native LLM2 coverage remains partial. |
| LLM13 · Long-term memory | LLM4, 25 | [Verified locally](evidence_memory.md). Retrieved 6/6 citations and 2/2 adverse results. Rejected all seven prohibited references. |
| LLM14 · Literature and hypotheses | LLM13 | [Verified locally](literature.md). Bound two abstracts to a fixed, unscored declaration. Both models failed the complete proposal check. |
| LLM15 · Isolated code execution | LLM14 | [Verified locally](research_code.md). Enforced numerical isolation and cleanup. Both models failed generation and repair. |
| LLM16 · Factor discovery | 13, 25, LLM15 | [Verified locally](agent_discovery.md). Replayed all 72 trials, including six failures. Checked daily evidence and fresh samples separately. |
| LLM17 · Research teams | LLM9, LLM16 | [Verified locally](research_teams.md). Compared arbitration, failures and recovery with one worker at equal calls and tokens. No gain on either local model. |
| LLM18 · Autonomous paper management | 28, LLM17 | [Verified offline](paper_management.md). Reconciled twelve 252-session accounts through drift, outages, revocation and handover. Both models missed all defensive actions. Live deployment requires a separate decision. |

### Shared stochastic analysis for Phases 16 and 17

**16A–16D implemented.** The [offline European study](derivatives.md#reproduce-the-benchmark)
uses the [shared numerical tools](architecture.md#shared-stochastic-analysis).
It reproduces correlated Brownian increments, checks analytic P moments and
tests the discounted stock martingale under Q. For a non-dividend-paying
stock with constant coefficients it compares European Monte Carlo and
finite-difference prices to Black–Scholes, varying path count, space and
time resolution separately. Phase 17 reuses the numerical tools with
controlled wealth dynamics and its own objective.

| Step | First acceptance check |
| --- | --- |
| 16B · Curves and forwards | [Implemented](derivatives.md#curves-and-forwards). Bootstrapped dated par quotes and reconciled carry and daily versus terminal cash flows with 15C. |
| 16C · Options and calibration | [Implemented](derivatives.md#dated-european-surface). Checked static bounds, parity, sensitivities and strike holdout on a dated synthetic chain. |
| 16D · Lifecycle | [Implemented](derivatives.md#european-lifecycle). Audited premiums, stock hedges, exercise, assignment, expiry and delivery against a hand-priced covered call. |

### Phase 17 — Stochastic control and dynamic portfolio choice

Start with a price-taking [individual investor](architecture.md#individual-portfolio-choice).
The Merton reference assumes frictionless continuous trading, a constant short
rate r, constant expected returns μ under P and a positive definite return
covariance matrix Σ. Use the same time units for all three. Apply account
constraints and execution timing explicitly when translating a policy to replay.
Define observations, admissible actions, objectives and policy evaluation
independently of the solver so [learned policies](architecture.md#stochastic-control-and-reinforcement-learning)
can use these benchmarks later.

| Step | Scope | Acceptance check |
| --- | --- | --- |
| 17A | Market states, wealth dynamics and admissible controls | [Implemented](control.md#17a). Reconciled zero consumption and withdrawals, including rejection after a price gap. |
| 17B | Consumption, bequests, discounting and recursive preferences | [Implemented](control.md#17b). Verified the additive restriction, independent γ and ψ, and continuous flow limit. Reject logarithmic and unit-elasticity limits. |
| 17C | Single- and multi-asset Merton benchmarks | [Implemented](control.md#17c). Verified finite-horizon consumption, one-asset reduction, portfolio and consumption first-order conditions and HJB identity. |
| 17D | Dynamic programming, HJB equations and finite differences | [Implemented](control.md#17d). Verified homogeneous boundaries, residuals, grid convergence to 17C and recursive/additive agreement. |
| 17E | Stochastic investment opportunities and intertemporal hedging | [Implemented](control.md#17e). Solved the correlated predictor HJB and verified zero hedging and constant-opportunity limits. |
| 17F | Trading costs, borrowing and portfolio constraints | [Implemented](control.md#17f). Verified no-trade bands, gross and credit limits, cash identities and the constrained zero-cost limit. |
| 17G | Incomplete markets, labor income and liabilities | [Implemented](control.md#17g). Varied joint shocks on a nonanticipating income tree, measured funding gaps and verified recovery of 17F without flows. |
| 17H | Event-driven policy replay | [Implemented](control.md#17h). Reconciled marked holdings, later opens, withdrawals, financing, fees, cash and NAV. Attributed frequency, execution and cost gaps. |

### CE7 general equilibrium asset pricing

[CE7](equilibrium.md) is implemented. Keep the Phase 17 price-taking investor
benchmark runnable independently. Advance through these pricing checks in order.

| Step | Acceptance check |
| --- | --- |
| CE7A · Lucas tree | [Verified](equilibrium.md). Recover the consumption-based benchmark price under a specified endowment process. |
| CE7B · Stochastic discount factor | [Verified](equilibrium.md). Reconcile Euler equations and aggregate asset supply with individual optimality. |
| CE7C · Epstein–Zin | [Verified](equilibrium.md). Recover the additive limit and vary risk aversion and substitution separately. |
| CE7D · Long-run risks | [Verified](equilibrium.md). Attribute conditional premia to specified shocks and check the zero-persistence benchmark. |
| CE7E · Heterogeneous agents | [Verified](equilibrium.md). Reconcile household portfolios and prices under incomplete markets and binding constraints. |
| CE7F · Empirical comparison | [Verified](equilibrium.md). Use Phase 12 diagnostics on held-out dates and compare a structural SDF with a frozen empirical one. |

### Phase 18 — Joint P/Q research

[Phase 18](joint.md) is implemented. Phase 14 can supply dated states and empirical benchmarks. The
[Julia research track](#computational-economics-with-julia) can supply structural
scenarios for [equilibrium pricing](architecture.md#general-equilibrium-asset-pricing).
Phase 17 can run independently with estimated P dynamics. In Phase 18, compare
an equilibrium model's conditional premia or scenarios with a simple P baseline.
Check market clearing and agent optimality, then use Phase 12 pricing diagnostics
where applicable. Freeze both forecasting rules before comparing the same
investor's policies on held-out dates. Report forecast accuracy and net welfare
separately from pricing fit.

| Step | First acceptance check |
| --- | --- |
| 18A · Variance and term premia | [Verified](joint.md). Align P forecasts and Q prices by horizon, units, calendar and information cutoff. |
| 18B · Scenario revaluation | [Verified](joint.md). Mark under Q along P paths and reconcile nonlinear portfolio P&L including all cash flows exactly once. |
| 18C · Structural scenarios | [Verified](joint.md). Use CE6–7 scenarios for the matched comparison above. Record pricing, forecasting and welfare results separately. |

### Phase 20 — Market microstructure

| Step | First acceptance check |
| --- | --- |
| 20A · Historical replay | [Verified](book_replay.md). Reconstruct trades and L1, then L2 and L3 books. Match snapshots and detect sequence gaps. |
| 20B · Order handling | [Verified](venue.md). Test deterministic event ties, latency, queues, partial fills and the trader's delayed information set. |
| 20C · Interactive markets | [Verified](interactive.md). Compare fixed and adaptive traders under common shocks. Check the CE8 benchmark and separate endogenous market impact from historical replay. |

### Phase 21 research sequence

| Step | First acceptance check |
| --- | --- |
| 21A · Predictive models | [Verified](advanced_models.md). Compare tuned boosted trees, sequence models and order-book features on matched splits and costs. Assess neural SDF pricing errors separately. |
| 21B · Reinforcement learning | Verified. Follow the [control and learning benchmarks](#reinforcement-learning-in-phase-21) from a known optimum to hedging, execution and offline evaluation. |
| 21C · Multi-agent markets | [Verified](learning_competition.md). Compare policies in 20C against fixed opponents and CE8. Test unilateral gains before claiming equilibrium. |
| 21D · Multi-strategy accounts | [Verified](strategy_books.md). Reconcile individual books, net exposure and shared costs. Compare capital allocation with frozen weights. |

### Reinforcement learning in Phase 21

Start with a small control problem where the optimal policy is known. Add
complexity only after measuring the policy and welfare gaps on unseen paths.
Use Phase 13 for factor proposals, Phase 15 for accounts and orders, Phases
16–18 for pricing and control, and Phase 20 for order-book interaction.
Benchmark batched simulation against the Python reference before using Phase 19
native kernels. Verify identical event ordering, observations and ledger entries.

| Research task | First acceptance check |
| --- | --- |
| Dynamic programming and learning | [Verified](learning_basics.md). Solve a finite-horizon Markov decision process (MDP) by backward induction. Check temporal-difference evaluation and Q-learning against exact values. Hide a state variable and verify it stays out of observations and action masks. |
| Policy gradients and actor–critic methods | [Verified](learning_basics.md). Check a policy gradient against finite differences. Compare PPO and SAC on a bounded continuous action problem with matched interaction budgets and explicit regularization. |
| [Continuous-time RL](https://arxiv.org/abs/2111.11232) | [Verified](learning_control.md). Test martingale conditions for a known value function. Recover Phase 17C weights and consumption under matching assumptions, then compare with 17D as the time grid is refined. |
| [Deep hedging](https://arxiv.org/abs/1802.03042) | [Verified](learning_control.md). Compare a differentiable policy optimizer and an RL hedge with discrete delta hedging on identical P paths and Q marks. Reconcile terminal losses, trading costs and tail risk through settlement. |
| Execution and routing | [Verified](learning_execution.md). Fix parent quantity, side and deadline. Compare shortfall and completion with TWAP and a VWAP schedule based on then-available volume forecasts. Account for unfilled quantity and stress latency and impact. |
| Market making | [Verified](learning_execution.md). Compare quotes with an Avellaneda–Stoikov benchmark under matched assumptions. Attribute net P&L to spread capture, inventory moves and fees. Stress queue position and adverse selection. |
| Risk-sensitive portfolio choice | [Verified](learning_control.md). Check feasibility and consumption-equivalent welfare against Phase 17 under costs, stochastic income and liabilities. Vary risk aversion and substitution separately. Test recursive utility at the additive limit. |
| Offline RL and off-policy evaluation | [Verified](learning_basics.md). Train [implicit Q-learning (IQL)](https://arxiv.org/abs/2110.06169) and [conservative Q-learning (CQL)](https://arxiv.org/abs/2006.04779) policies on fixed simulation logs. Compare off-policy estimates with independent rollouts. Withhold estimates when action coverage is insufficient. |
| [Formulaic factor discovery](https://arxiv.org/abs/2306.12964) | [Verified](learning_factors.md). Compare the learned generator with Phase 13C at equal search budgets. Reproduce the entire adaptive search on noise to measure false discoveries. Changing test data must leave the proposals unchanged. |
| Multi-agent markets | [Verified](learning_competition.md). Compare fixed and adaptive opponents under common exogenous shocks. Measure price discovery, liquidity and inventory. Test profitable unilateral deviations before making equilibrium claims. |

Predeclare the objective, constraints, baselines, training budget, seeds and
selection rule. Freeze the policy or walk-forward update rule before opening
the holdout. Use matched information, dates, costs and feasible actions. Report
variation across seeds separately from uncertainty across market paths. Include
failed runs and constraint violations. For allocation across strategies, compare
with fixed capital weights and reconcile the individual books to the net account
after shared costs.

## Validation

On December 17–18, 2026 the S2.5 migration passed **2,139 tests** with
no skips in 506.78 s, including 17 on an isolated disposable PostgreSQL
16.16 instance. The 33 targeted checks also passed. The local build kept
version 0.1.0 and the same dependency declarations.

- All 266 files under `quant_engine/` matched the wheel built from `1d7fe8e`.
  The 243 implementation submodules shared objects and canonical module names
  through both import paths in the editable install and the installed wheel.
- With Python 3.12.3, NumPy 2.5.3 and pandas 3.0.6, a base-only wheel installation
  outside the checkout reproduced all six DEMO CSV outputs byte for byte and
  matched the pre-migration metrics.
- With the development dependencies, including PyArrow 26.0.1, Joblib 1.6.0 and
  scikit-learn 1.10.0, the wheel replayed all six pre-migration synthetic trials
  (four successes and two expected failures). The earlier forecast archive
  loaded and all 30 predictions across three folds matched.
- The original and regenerated read-only Codex, Claude Code and Antigravity
  launchers returned identical `lab.v1` descriptions. These local launcher
  checks leave native client validation open.

On 2026-12-17 the S2 name change passed **34 targeted tests** with no skips
covering daily replay, the experiment CLI, client profiles, Lab tools and MCP
stdio. Compared with `c8e74b4`, the wheel changed only its package metadata,
skill description and wheel record. The Python source digest was unchanged.
Installed outside the checkout with the existing dependencies, the wheel
reproduced the DEMO metrics and six CSV files using the repository's fixture.
All six synthetic trials registered before the rename matched on replay,
including two expected failures. These checks cover local integrations only.

On 2026-12-15 revision `deb7244` passed **2,127 tests** with no skips in
429.36 s, including 103 additions and 17 tests on an isolated disposable
PostgreSQL 16.16 instance. An offline wheel installed outside the checkout
reproduced all five JSON reports byte for byte.

- [Phase 28](paper_supervision.md) exercised three missed sessions and
  a separate loss of the local account database with active orders. Fourteen
  installed CLI processes also checked renewal, rejection of stale authority
  and a wrong archive tip, restoration, duplicate delivery and final stop.
  The external adapter received only test responses.
- [LLM18](paper_management.md) reconciled 564 decisions, 321 local orders,
  309 fills and 12 cancellations on 12 accounts. Each recovered one delayed
  receipt and rejected four attempts to reuse old workers. Independent Decimal
  calculations on the raw AAPL and CAT files matched all 376 historical
  observations, targets and terminal amounts exactly. Neither GGUF chose the
  defensive target on any of 51 historical triggers. The risk control vetoed
  normal targets during drawdowns without automatically reducing existing positions.

On 2026-12-15 revision `11d5ffc` passed **2,024 tests** with no skips in
379.13 s, including 58 additions and 17 tests on an isolated disposable
PostgreSQL 16.16 instance. An offline wheel installed outside the checkout
reproduced all 30 CSV files byte for byte.

- [Phase 27](strategy_operation.md) matched 6,616 net and 19,848 strategy
  statements to the cent. Across 612 adaptive allocations the maximum
  difference from an independent continuous solution was below .665 bp.
  Fewer alerts did not guarantee higher net P&L on the 2018 two-stock replay.
- [CE14](empirical_validation.md) froze two structural mixtures and AR(1)
  on 16 first releases. On 25 subsequent paired GDP targets the primary
  structural forecast reduced MAE by .679 percentage points. The paired
  95% interval included zero. Omitting 2020Q3–2021Q2 reversed both the error
  and synthetic utility differences in a retrospective sensitivity check.
- [LLM17](research_teams.md) matched 216 scheduled decisions across a
  restart and an uninterrupted wheel run. Both local models used 6,012
  tokens per arm. The single worker and three-role team achieved identical
  arbitration accuracy within each model, 5/12 and 2/12 respectively.
  This harness study does not extend native LLM2 client coverage.

On 2026-12-15 revision `0e809d7` passed **1,966 tests** with no skips in
369.91 s, including 88 additions and 17 tests on a disposable PostgreSQL
16.16 instance. An offline wheel installed outside the checkout reproduced
the decisions, token counts and numerical results of the two local models
and the rule controls. The four CE13 CSV files matched byte for byte.

- [LLM15](research_code.md) checked 22 isolated executions. Neither local
  model solved the generation or repair tasks. A separate rule check on
  19 archived stocks matched 37,753 training windows after corporate actions.
- [LLM16](agent_discovery.md) verified 149,400 synthetic signal values and
  replayed all 66 successes and six failures. The local models interpreted
  3/12 and 1/12 first-sample outcomes correctly. Exhaustive sign enumeration
  moved six of 54 adjusted results above .05 in a post hoc sensitivity check.
- [CE13](structural_inference.md) matched Julia with independent formulas
  within 4.45e−16. Direct convolution and finer posterior integration
  confirmed all 10,000 coverage flags. At 40% misclassification the two
  priors covered the true informed share in 500/500 and 0/500 samples.

On 2026-12-15 the fixed revision `cac7a34` passed **1,878 tests** with no
skips in 338.79 s, including 17 on an isolated disposable PostgreSQL 16
database. An earlier run spanned a commit and the MCP profile comparison
rejected the changed experiment identity. All four MCP tests passed in
isolation and again on the fixed revision. These are SDK transport checks.

The wheel installed outside the checkout reproduced all 26 CSVs from seven
offline runs byte for byte. See the [structural quotes](liquidity.md),
[TAQ sample](taq_spreads.md), [capacity scenarios](capacity.md),
[policy paths](macro_finance.md) and [SCF exposures](survey_exposure.md).
Independent calculations from the exported trades matched all 1,620
account results and shortfall decompositions, including 1,080 on historical
prices. Neither historical pair supplied dated stock loan terms.

The 2026-12-15 [historical data pilot](history_pilot.md) passed 306 targeted
tests with no skips, including 17 on isolated PostgreSQL. The two selected
stock groups reproduced 12/12 candidates each and reconciled 47,804 daily
rows. Both holdouts stayed sealed. The sample has selection and survival bias.

On 2026-12-15 the code in `c6128b2` passed **1,787 tests** with no skips in
373.00 s, including 78 additions and 17 tests on an isolated disposable
PostgreSQL 16.16 instance.

An installed wheel outside the checkout reproduced all 14 [Phase 25](reliability.md)
CSVs byte for byte, including the two synthetic nulls for each study.
Both the synthetic panel and the local three-stock survivor snapshot replayed
12/12 candidates. The validation winners had DSRs of 0.228 and 0.626.
The final fifth stayed sealed. In a separate 10,000-path check per scenario
the DSR flag fired 9 times under independence and 631 times with cross-sectional
correlation 0.5 and AR coefficient 0.3. The 95% Wilson interval in the latter
design was 5.85%–6.80%.

- [LLM13](evidence_memory.md) compared four recipients of one earlier QAH
  study. Sharing recovered 6/6 citations, including 2/2 adverse findings.
  The conflict probe leaked 0/7 forbidden references. All four research
  conclusions remained inconclusive.
- [LLM14](literature.md) registered a fixed synthetic sample from two abstracts.
  Both rule layouts passed. Each SmolLM2 model answered 3/10 choices correctly
  and completed 0/2 valid proposals. The wheel matched the decisions in all
  six proposals, including token counts, and reproduced the memory
  benchmark scores. The single two-factor declaration had zero attempts.

On 2026-12-15 the code in `a338da3` passed **1,709 tests** with no skips in
423.27 s, including 70 additions and 17 tests on isolated disposable
PostgreSQL 16.16. Earlier full runs exposed clock corrections during mission
wake-up and restart. The final run includes the timer fixes, same-boot and
changed-boot tests, stale-quote checks and expiry after a rejected wake.

The installed wheel ran outside the checkout. With single-threaded BLAS,
all 24 CSVs from Phase 24 and CE9–10 matched the source runs byte for byte.
The wheel also reproduced all six deterministic LLM12 pairs with an empty PATH.

- [LLM12](llm_agents.md#llm12) matched all 36 direct and QAH pairs over two
  repetitions, including all 12 triggered broker recoveries. Per repetition,
  the 135M model followed 3/39 portfolio and 1/9 paper instructions. Risk
  blocked all 48 over-limit requests from the 360M model. No order meant
  no broker interruption to score. An earlier two-repeat run lost
  one pair to a host clock rollback. [Durable timers](architecture.md#mission-duration-and-market-clocks)
  now account for sleep and reattachment without refunding elapsed time. All three LLM2 SDK profiles
  matched six replay outcomes each. No new native client was exercised.
- [Phase 24](empirical_pricing.md) used one revised French archive vintage.
  The 25 training portfolios and 49 held-out industries yielded 29,645
  scored industry-months. The three-factor minus market pricing error was
  +4.18 bp/month, with a paired 95% interval of [−4.19, +8.69].
  The additional daily audit found 60 discrepancies beyond rounding bounds.
- [CE9](investment.md) verified 12 synthetic firms on five grids. The largest
  fine-grid derivative discrepancy was below 5.32e−6. [CE10](asset_demand.md)
  used three of those firm values. Weak or exclusion-violating instruments
  could not enter the flow cases. The maximum relative market-clearing
  error across 11 synthetic cases was below 8.59e−13.

On 2026-12-15 the code in `0ebd15a` passed **1,639 tests** with no skips in
387.18 s, including 95 additions and 17 tests on isolated disposable
PostgreSQL 16.16. [Phase 23](account_integrity.md) used the existing local
2022–24 snapshot. The three-stock survivor subset has 753 sessions and
25 corporate actions. Reconstructed membership covered 1,721 member-days.

Both the fixed set and the dated subset matched their independent decimal
reference every day. The maximum daily engine NAV difference was
8.7312e−11 USD or less. A wheel outside the checkout reproduced both daily
CSV files byte for byte and both economic histories. Two additional worker
exits on opposite sides of the SQLite commit each recovered to one order
and one fill. Historical delivery and execution were simulated.

On 2026-12-15 the code in `23205e1` passed **1,544 tests** with no skips in
318.91 s, including 111 additions and 17 tests on isolated disposable
PostgreSQL 16.16. Python 3.12.3, SQLite 3.45.1, Pydantic 2.14.4,
exchange-calendars 4.13.4 and llama-cpp-python 0.3.38 were used.
The installed wheel ran outside the checkout with an empty PATH.
No external brokerage, data provider or remote inference service was used.

- [Phase 22](paper.md) recovered the same six fills and USD 20.42 in fees
  after losing a broker acknowledgment. A separate CLI stop fenced a blocked
  worker and cancelled two orders before a late open. On the 64-frame local
  historical sample the wheel reproduced both rules' fees and NAV to the cent.
- [LLM11](llm_agents.md#llm11) matched three pairs of deterministic runs and
  three pairs of local model runs across disconnect, restart and stop.
  Only one of nine model choices matched the volatility instruction.
  With the first 62 historical frames, clean and recovered CLI runs each used
  933 tokens, filled nine orders and cancelled three. Their complete broker
  snapshots agreed after normalizing mission-specific order identifiers.
  Market delivery and execution were simulated in every historical check.

On 2026-12-15 the code in `f5402f2` passed **1,433 tests** with no skips in
288.95 s. This includes 114 additions and 17 tests on isolated disposable
PostgreSQL 16.16. The studies ran with Python 3.12.3, NumPy 2.5.3,
pandas 3.0.6, SciPy 1.18.1, scikit-learn 1.10.0, PyTorch 2.15.0+cpu and
llama-cpp-python 0.3.38.

The new checks use synthetic paths, local CPU inference and offline replays.
No provider calls, broker connections or Phase 13 holdout access were needed.

- [LLM9](llm_agents.md#llm9) verified self-review and isolated review on the
  same two tasks. Both deterministic controls finished. Both local model
  configurations agreed on unsupported claims on both tasks and were blocked.
  A process killed after the handoff resumed to eight steps and twelve attempts.
- [21A](advanced_models.md) compared five frozen forecasting rules on the same
  35 dates. All four loss-difference intervals against ridge included zero.
  Neural SDF estimation used an independent synthetic pricing sample.
- [21B](#reinforcement-learning-in-phase-21) and [21C](learning_competition.md)
  include the ten learning checks, with outcomes reported separately by study.
  The [adaptive search](learning_factors.md) reproduced 31,205 events. Joint
  calibration reduced null paths with a rejection from 26 to 8 out of 200.
- [21D](strategy_books.md) reconciled all three books in paid and zero-fee
  replays. Enumerating the binding caps in the minimum-variance KKT system
  independently checked 208 allocations. Maximum differences after rounding
  were 0.667 bp in weights and 1.02e−10 in annual variance.
- [LLM10](llm_agents.md#llm10) matched every deterministic control ledger,
  rejected 39 out of 39 excessive requests and reproduced all three model
  journals during concurrent review. The local model matched its volatility
  instruction only 3 out of 39 times. Process termination after the fourth
  committed intent recovered a matching ledger. Termination during the fourth
  inference kept three intents and stopped without retrying.

An installed wheel outside the checkout ran all nine new examples. Six studies
matched 48 CSVs byte for byte. The two agent examples ran with deterministic
policies and the four strategy journals and summary matched with an empty PATH.
Blocking optional dependencies also preserved the Quickstart's USD 100,798.70
final equity and the MDP, execution and competition examples.

On 2026-12-15 the code in `526c165` passed **1,319 tests** with no skips in
222.45 s. This includes 139 additions and 17 tests on isolated disposable
PostgreSQL 16.16. Python 3.12.3, NumPy 2.5.3, pandas 3.0.6, SciPy 1.18.1,
Pydantic 2.14.4, Julia 1.13.0 and JSON.jl 1.12.2 ran the studies. A wheel
installed outside the checkout reproduced 29 CSVs byte for byte across CE8
(second Julia depot) and Phase 20. With an empty PATH, the wheel also ran
the scripted notification example and all three Python market studies.

- [LLM8](llm_agents.md#llm8) admitted the original and correction once each.
  A worker exited immediately after the wake commit. Redelivery and
  recovery yielded seven decisions, six calls and twelve attempts. The idle
  subscription had zero activations in the routing benchmark. With effective
  step counts visible, local SmolLM2 completed three of three repetitions.
  The earlier display overstated available steps and all three runs stopped
  at the wake limit. These are development tasks on synthetic notifications.
- [Phase 19](ticks.md) passed Release and ASan/UBSan CTest. On a 65,536-row
  packed synthetic session, median batch times were 24.228 ms in Python and
  .266 ms in C++20. These timings cover header validation only. In a separate check on 4,096
  channels, Python and four concurrent native scans matched all 1,048,576
  expected sequence decisions.
- [CE8](crowding.md) checked eight game designs. Maximum fixed-point error
  was below 6.15e−13 and best unilateral gain below 4.14e−28 USD. In one
  run Julia took 2.28 s including startup and transfer (491 bytes in, 66,847
  out), 913 and .663 ms for first and repeat solves, peak RSS 338 MiB.
- [Phase 20A](book_replay.md) verified all three depths across a gap, late
  message and snapshot. [Phase 20B](venue.md) matched an independent per-price
  FIFO implementation on 832 instructions, 261 matches and 768 local views.
- [Phase 20C](interactive.md) measured both the buyer's and other traders'
  costs on 32 paired synthetic order streams. In a separate [finite population
  study](population.md), zero shocks reproduced CE8 within 2.67e−15. Direct
  optimization of marked losses with SciPy BFGS and complex-step gradients
  matched all 12 analytic deviation gains within 3.33e−14 USD.

On 2026-12-15 the code in `57a4df0` passed **1,180 tests** with no skips in
228.66 s, including 17 on isolated disposable PostgreSQL 16.16. [CE7](equilibrium.md)
and [Phase 18](joint.md) added 70 tests. Python 3.12.3, NumPy 2.5.3, pandas 3.0.6,
SciPy 1.18.1, statsmodels 0.14.6, linearmodels 7.1, arch 8.0.0, Julia 1.13.0
and JSON.jl 1.12.2 ran the studies. A wheel installed outside the checkout with
a second Julia depot reproduced all 10 equilibrium and 16 joint CSVs byte for
byte, including the runs with offline equity and GDP inputs. With Julia off
PATH, 18A and 18B reproduced their summaries and all eight CSVs.

- The Lucas price-dividend ratio matched its closed form within 3.03e−11.
  A separate SciPy root solve for recursive utility recovered all six ratio
  pairs within 7.66e−11. The two household calibrations had clearing, budget
  and optimality errors below 1.78e−13. An independent calculation on four
  quarters of AMZN matched both held-out Euler errors within 2.78e−17.
  The three-stock example uses first-release GDP as a consumption proxy.
- Synthetic option-strip variance differed from .22² by 6.24e−6 or less.
  The 12 fitted discount factors agreed within 1e−11. For all 16,384 paired
  scenario account rows, a separate calculation using forward option prices,
  signed deliveries and compounded cash matched net asset values within
  1.75e−10 USD. Quotes, surveys and market paths were synthetic.
- The 29-release GDP calibration matched the archived CE6 prefix hash and
  all 20 numeric posterior statistics. In both calibrations, the paired
  interval for the absolute forecast error difference included zero.
  The ranking by net consumption equivalent reversed between calibrations.

In one local run the six-tree and exchange Julia processes took 1.44 and
2.27 s including startup, compilation, both solves and transfer. First and
repeat solves took 652 and 6.29 ms for the trees, 1,354 and .44 ms for exchange.
Request/response sizes were 651/4,652 and 379/1,538 bytes. Peak process RSS
was 314 and 356 MiB, respectively.

On 2026-12-14 the code in `ac6849b` passed **1,110 tests** with no skips in
200.82 s, including 17 on an isolated disposable PostgreSQL 16.16 instance.
[CE6](economics.md#ce6) added 52 tests. Python 3.12.3, NumPy 2.5.3, pandas 3.0.6,
SciPy 1.18.1, statsmodels 0.14.6, Julia 1.13.0 and JSON.jl 1.12.2 ran the
benchmarks. An installed wheel outside the checkout with a second Julia depot
reproduced all seven CE6 CSVs byte for byte.

- The 49 RBC persistence values matched the CE4 policy within 8.80e−14.
  Five synthetic designs checked dense Gaussian conditioning and recovery.
  The largest 320-period posterior mean errors across both priors were
  .101 or less for persistence and 6.18% or less for innovation scale.
- For each of 30 GDP forecasts, a separate calculation built the joint
  covariance from 2,048 terms of the CE4 impulse response. Dense conditioning
  and integration matched both prior specifications within 2.33e−13 percentage
  points. The frozen AR(1) matched a separate regression within 4.56e−15.
  The [paired MAE interval](economics.md#ce6) included zero.
- Truncating the archive replay at 2021-07-02 00:00 UTC reproduced the first
  27 release rows, 16 forecasts, 32 posterior summaries and 15 scores byte for byte.
  Phase 14 without Julia on PATH reproduced all six files of its 264-update
  offline study and agreed on the 30 target vintages.

In one local GDP run the Julia process took 1.95 s including startup,
compilation, two solves and transfer (638 bytes in, 18,926 out). First and
repeat solves took 788 and 4.2 ms, with 311 MiB peak process RSS. Python
checked the solutions in 6.2 ms and spent 1.67 s on inference and scoring.
These timings were taken alongside the test suite.

On 2026-12-14 at `3c9f6a6`, **1,058 tests passed** with no skips in 149.89 s,
including 17 on an isolated disposable PostgreSQL 16.16 instance. This adds
67 tests since `ed601cb`. An installed wheel outside the checkout ran the
LLM6 rule policy, all five LLM7 development arms and reproduced all 11 files
of the offline Phase 17 policy report byte for byte.

- [LLM6](llm_agents.md#llm6) preserved both failed trials, reproduced all six
  outcomes and kept the time holdout sealed. The registered five-session
  reversal hypothesis was inconclusive after Holm correction.
- [LLM7](llm_agents.md#llm7) ran two held-out synthetic tasks twice across eight
  configurations. All 32 reproduced their trial families. The deterministic
  control passed 4/4. All 28 local-model runs proposed unsupported conclusions.
  The three MCP profiles used SDK sessions. Native client inference was not run.
- [17E–17G](control.md#17e) recovered constant opportunities and checked a
  two-period cost problem by enumeration. With costs and external cash flows
  removed, a separate 40-case check (seed 1707) matched discrete Euler weights
  within 1.2e−7 for both portfolio solvers.
- [17H](control.md#17h) replayed a synthetic path and a 21-session archived
  Tiingo AAPL snapshot. The latter included four fills and two corporate
  actions. Maximum absolute NAV discrepancy was below USD 1.46e−11.

On 2026-12-14 at `5422da2`, **991 tests passed** with no skips, including
17 on a disposable PostgreSQL 16.16 instance. This adds 67 tests since
`3501770`. Python 3.12.3, NumPy 2.5.3, SciPy 1.18.1, Julia 1.13.0 and
JSON.jl 1.12.2 ran the synthetic benchmarks. A wheel installed outside
the checkout with a second Julia depot reproduced the source and input hashes
and numerical diagnostics for all six CE3 grids and both CE5 economies.

- [17A–17D](control.md) reconciled withdrawals and financing, matched the
  additive restriction and checked Merton policies. With 161 nodes and 256
  steps the recursive example had maximum relative value and consumption
  errors of at most 0.00528 and 0.00134, and weight error below 6.24e−6.
- [CE3](economics.md#ce3) cleared assets within 9e−9. Mean interior Euler
  errors declined with grid refinement in both economies. The Huggett maximum increased
  next to the borrowing constraint. Transient mass errors stayed below 1e−12.
- [CE5](economics.md#ce5) verified 12-period response matrices against
  household derivatives within 3.26e−8. Normalized errors against nonlinear
  perturbations stayed below 2.06e−9. Both output errors fell fourfold
  when halving the monetary shock.

| Local run | Julia process incl. transfer | First / repeat solve | Peak RSS | Response | Python verification |
| --- | --- | --- | --- | --- | --- |
| CE3 | 8.49 s | 5.89 / 0.65 s | 464 MiB | 2,165,973 bytes | 102 ms |
| CE5 | 7.21 s | 5.06 / 0.37 s | 449 MiB | 246,900 bytes | 10 ms |

First solves include compilation. These are single-run measurements.
The subprocess total includes both solves, startup and serialization.

On 2026-12-14 at `729738f`, **924 tests passed** with no skips, including
17 on disposable PostgreSQL 16.16. This adds 56 tests since `7d7a5ff`.
Python 3.12.3, NumPy 2.5.3, SciPy 1.18.1, Julia 1.13.0 and JSON.jl 1.12.2 ran
the structural benchmarks. An isolated wheel check with a second Julia depot
matched both input digests and passed the same numerical checks without the
IV or agent dependencies.

- [CE2](economics.md#ce2) reproduced the QuantEcon example at K=7.41787.
  With unit mean labor, the 401-node VFI and EGM rates differed by 0.919 bp.
  EGM cleared capital to 6.64e−8 and had a Bellman sup error of 1.14e−5.
- [CE4](economics.md#ce4) recovered the RBC steady state and checked root counts.
  Halving each shock reduced the maximum linearization error by factors of
  4.002 and 3.989 for RBC and New Keynesian paths respectively.
- [LLM4](llm_agents.md#llm4) retained all 24 synthetic references in 482 bytes
  with grouped evidence. The fixed window recalled one of eight targeted records.
- [LLM5](llm_agents.md#llm5) recovered at four hard-exit boundaries without
  duplicate attempts. A partial batch stopped for reconciliation. A cross-process
  local model run matched the script and CLI on all 12 attempt records.
  The MCP SDK checked read-only denial and single-mission reconnect.

On 2026-12-14 at `1f11fbf`, **868 tests passed** with no skips, including
17 on an isolated disposable PostgreSQL 16.16 instance. This adds 82 tests
since Phase 16A. The Python-only quickstart still closed at USD 100,798.70
with Julia off PATH. The wheel included the solver and both Julia TOML files.

- [CE1](economics.md#ce1) matched the IV slope within 6.27e−14 on 2,016
  synthetic rows. Reversing the input in a second depot preserved the dated
  snapshot digest. A different visible vintage changed the digest.
- [LLM3](llm_agents.md#llm3) reproduced all 12 CLI attempt records in separate
  scripted and local SmolLM2 runs. Four trials succeeded and two failed for
  the expected history limitation. Changing the final receipt's event, usage
  or experiment split triggered rejection against the Lab journal.
- [Phase 16B–16D](derivatives.md#curves-and-forwards) reconciled USD 175 gross
  variation and the terminal payoff, recovered two synthetic volatilities
  with USD 1.28e−14 holdout RMSE, and closed the assigned covered call at
  USD 15,296 with zero shares. These are offline synthetic checks.

On 2026-12-14 at `14b6570`, **786 tests passed** with no skips, including
17 on disposable PostgreSQL 16.16. Phase 16A added 86 tests. The
[synthetic pricing study](derivatives.md#reproduce-the-benchmark) used seed
160401, Python 3.12.3, NumPy 2.5.3, pandas 3.0.6 and SciPy 1.18.1.
Two runs produced byte-identical JSON and CSV files. All 13 checks passed.
The largest standardized covariance and P/Q moment errors were 2.384 and
2.108 standard errors or less.

| Claim | Black–Scholes | Monte Carlo, 262,144 paths | Sampling SE | PDE, 640 × 256 |
| --- | ---: | ---: | ---: | ---: |
| Call | 10.450584 | 10.432414 | 0.028735 | 10.449649 |
| Put | 5.573526 | 5.584985 | 0.016919 | 5.572591 |

For both claims, the RMS sampling standard error across 16 streams scaled
with path count to the power −0.500 (rounded). The empirical RMSE slopes
were −0.515 and −0.417 respectively. Spatial and temporal orders were
2.000 and 2.005. The worst PDE parity error was below USD 1e-12.
These are constant-coefficient model checks. Later phases add synthetic calibration and exercise.

On 2026-12-14 at `0b80c4c`, **700 tests passed** with no skips, including
17 on disposable PostgreSQL 16.16. Phase 15C–15F added 88 tests. The runs
used Python 3.12.3, pandas 3.0.6 and NumPy 2.5.3.

- The [synthetic futures roll](../examples/futures_account.py) ended at
  USD 15,209 after USD 16 in fees. Integer-cent reconciliation was exact.
- [Equity financing](../examples/margin_account.py) produced a USD 874.70
  maintenance deficit. After delayed liquidation, NAV was USD 3,150.95.
  The [order change](../examples/order_replay.py) filled 3, 4 and 2 shares
  before cancellation, charging USD 1.80 in total. The [failed second
  leg](../examples/paired_orders.py) left USD 60 of unmatched exposure in
  concurrent mode and USD 100 in linked mode. These are synthetic rules.
- [Cash parity](../examples/account_parity.py) was exact on the synthetic
  round trip. On the local three-stock snapshot, 2022-01-03 through
  2022-01-07, six fills and daily positions matched. The maximum absolute
  monetary difference was USD 7.28e-12. This offline check used cent
  prices and no corporate actions. It does not validate broker rules or
  real futures execution.

On 2026-12-14 at `8c62f1e`, **612 tests passed** with no skips, including 17 on
disposable PostgreSQL 16.16. The [LLM2 benchmark](../examples/lab_clients.py)
matched the original CLI experiment ID and all 12 attempts on four paths.
Each resumed after two trials, preserved four successes and two expected failures,
matched six replays and denied one holdout request. The three MCP SDK 2.3.0
profiles took 3.22 s (Codex), 3.09 s (Claude Code) and 3.54 s (Antigravity).
The installed Codex 0.177.3 App Server discovered the skill and four tools
and completed the same task in 6.37 s. These are single local timings with
different startup costs. No model calls were made. Neither `claude` nor `agy`
was installed on PATH. [Separate isolation checks](llm_agents.md#外部客户端)
confirmed that same-user file access remained possible after tool denial
and blocked both probes under the tested bubblewrap mounts.

On 2026-12-14 at `01a5cc0`, **605 tests passed** with no skips, including 17 on
disposable PostgreSQL 16.16. The [LLM1 benchmark](../examples/lab_tools.py) matched
the CLI declaration, four successes, two insufficient-history failures and
all six replays. The input digest and all 12 outcome hashes also matched a
pre-change run at `8cd53de`. One unauthorized request produced a denial event
with no result or attempt. On Python 3.12.3, NumPy 2.5.3, pandas 3.0.6,
PyArrow 26.0.1 and Pydantic 2.14.4 the five CLI processes took 3.29 s and
the eight tool requests took 5.31 s in one local run. Model cost was zero.
These were synthetic subprocess checks. No external client or autonomous
model participated.

On 2026-12-13 the Phase 15B suite passed **576 tests**, including 17 on
disposable PostgreSQL 16.16, with no skips. The [synthetic IDX check](../examples/futures_inputs.py)
at `6a8a33c` used Python 3.12.3 and pandas 3.0.6. The front contract changed
from March to June while the [separate four-mark schedule](backtesting.md#variation-margin-check)
kept the March position through final settlement. Long two and short three
matched the hand totals of USD +175.00 and −262.50 exactly. An independent
integer-cent calculation matched all 1,000 seeded cases (seed 151502).
This verifies synthetic inputs and arithmetic only. Real venue schedules,
futures fills, collateral and ledger reconciliation were outside that input check.

On 2026-12-13 at `12b1d76`, the existing CLI reproduced the
[synthetic baseline for LLM1](llm_agents.md#首个验收任务). Two calls ran
two and four trials respectively. Replay matched all four successes and
both insufficient-history failures. This checks the offline benchmark only.
At that revision external clients, the tool contract and QAH were still planned.

On 2026-12-13 the Phase 15A suite passed **556 tests** with disposable PostgreSQL
16. We paired the original and contract-aware replays on the local three-stock
Tiingo snapshot (753 sessions in 2022–2024,
25 corporate actions). The terms were synthetic. With 5 bp slippage, both
buy-and-hold and targets rotating 15%, 30% and 45% weights every 21 sessions
matched exactly across orders, fills, positions, fees, cash and NAV.
Independent ledger reconstruction differed by at most USD `2.91e-11`.

On 2026-12-13 a manual check at `6a43650` compared the Python 3.12.3 Phase 14E
IV slope with a separate Julia 1.13.0 calculation using only its standard
library. On the balanced synthetic panel (2,016 rows, seed 1415) the absolute
difference was `6.31e-14`. This checked a point estimate only. [CE1](economics.md#ce1) automated this estimate. Cross-language covariance checks remain open.

On 2026-12-13 the Phase 14 suite passed **525 tests** with disposable PostgreSQL
16. At `40fdc9f` the offline FRED study reproduced 264 paired forecasts across
30 target quarters. Early and late updates gave different comparisons with
the baseline. See the [economics guide](economics.md) for the error intervals,
outliers, prefix checks, SEC reconciliation and limits of the synthetic policy
and demand studies.

On 2026-12-13 the Phase 13 suite passed **509 tests** with disposable PostgreSQL
16. At `24d5754` both the synthetic study and the offline three-stock Tiingo
study reproduced all 13 trials. Validation retained the baseline in both.
Two accounts per study reconciled over 58 and 149 holdout sessions respectively.
See [settings, diagnostics and sample limitations](experiments.md#phase-13g--冻结留出与账本核对).

On 2026-12-13 the Phase 13A suite passed **457 tests** with disposable PostgreSQL
16. In separate offline checks the registry reproduced four synthetic successes,
two expected failures and four successful trials on a local Tiingo snapshot.
See the [experiment guide](experiments.md) for the split and the limits of this check.

On 2026-12-13 the Phase 12 suite passed **442 tests** with disposable PostgreSQL
16. The full pricing study used synthetic returns. A local three-stock Tiingo
snapshot supported only the spanning and SDF study after reserving a benchmark
and a held-out stock. See [study settings and limits](asset_pricing.md).

On 2026-12-13 the Phase 11 suite passed **428 tests** with disposable PostgreSQL
16. The default econometric study also ran on synthetic bars and a local
three-stock Tiingo snapshot. The latter was a validation-only exercise on
selected survivors. Neither exercise establishes predictive or causal effects.

On 2026-12-13 the Phase 10.5 suite passed **386 tests** on WSL with disposable
PostgreSQL 16. Provider requests were separate from automated tests. See the
[real-data guide](real_data.md) for online samples and remaining coverage limits.

At the Phase 10 baseline (`b064002`, 2026-12-12), the WSL suite passed **370 tests**
with disposable PostgreSQL 16. The offline configuration with all Python extras
passed **354** and skipped **16** database tests. These are dated local observations,
not a CI badge or a claim about later commits. A [historical AAPL check](tiingo.md#august-2020-aapl-reconciliation)
used offline data. Live Tiingo verification passed on 2026-12-13.

```bash
.venv/bin/python -m pip install -e ".[test,ml,database,econometrics]"
.venv/bin/python -m pytest -q
```

For PostgreSQL follow the [isolated test setup](datasets.md#tests-and-current-limitations).
The synthetic CLI smoke test and six-account example are in the [README](../README.md).
Dependency locking and automated cross-platform validation remain open.

## Implementation record

### Implemented in v0.1.0

- Original component roles and four event types, packaged with a CLI.
- Named-column standard/HFT CSV adapters, UTC timestamps, date filtering,
  intersection/strict alignment, and warm-up bars.
- One strategy trading multiple equities in a long-only, single-currency cash account.
- Buy-and-hold and moving-average strategies with full-window checks and fill-driven state.
- Full market-order fills at the next open, fixed basis-point slippage,
  and per-share commissions with a minimum fee.
- Cash reservations, gap-time revalidation, per-symbol weight limits, and order history.
- Fill-price accounting, consistent equity, idempotent fills, and end-of-data cleanup.
- Full-precision metrics, relative drawdowns, an initial equity baseline,
  and explicit handling of undefined Sharpe ratios.
- Non-overwriting exports and sequential parameter sweeps with isolated state.
- Synthetic, hand-checkable data and automated acceptance tests.

### Implemented additions (Unreleased)

The package version remains 0.1.0; these additions are not a separately tagged release.

- Optional PostgreSQL 16 storage with versioned schema migrations.
- Validated raw daily OHLCV, exact-decimal ingestion, transactional writes,
  identical-repeat detection, and rejection of conflicting historical prices.
- Scoped queries and new CSV snapshots with provenance manifests and file hashes.
- Single-symbol Tiingo downloads and sequential stock list updates, original-response
  archives, bounded retries, and transactional storage of reported dividends and splits.
- Gap planning, per-run HTTP budgets, request pacing and resumable updates
  with per-range status reports.
- Format 2 daily snapshots, prior-share cash dividends, whole-share splits,
  split order cancellations and point-in-time moving-average adjustments.
- Optional XNYS-based daily session checks and snapshot quality reports for
  XNYS, XNAS, ARCX and XASE.
- Offline data preparation with database-free replay.
- Phase 5A [daily research panels](universe.md) with dated membership and
  suspension changes, observed history and close-time eligibility filters.
- Phase 5B [factor engine](factors.md) with versioned definitions, an in-memory
  registry, five starter factors and a historical prefix comparison.
- Phase 5C [factor operators](factors.md#factor-operators) with rolling statistics,
  masked cross-sectional transforms, decay functions and numerical tests.
- Phases 5D–5G [research workflow](factors.md#full-research-workflow) with
  30 factors, cross-sectional preprocessing, immutable Parquet caches and
  multi-cutoff leakage checks on both raw and processed data.
- Phase 6 [factor evaluation](research.md) with forward returns, purged splits,
  daily IC and Rank IC, quantile spreads, horizon comparisons, stability,
  turnover, training-only redundancy screening and offline reports.
- Phases 7A–7B [multi-factor scoring and Top-K targets](allocation.md) with signed weights,
  daily scaling, minimum factor coverage, cash reserves and position caps.
- Phase 7C [target order sizing](allocation.md#from-targets-to-trades) with
  pending-order checks, lot rounding and estimated transaction costs.
- Phase 7D [target execution](allocation.md#executing-a-batch) with additions,
  reductions, sell-first matching and opening cash checks.
- Phase 7E [daily union replay](universe.md#daily-union-replay) with explicit calendars,
  dated membership, suspension and delisting controls, and a session audit.
- Phase 7F [periodic targets](allocation.md#periodic-rebalancing) on daily,
  weekly and monthly schedules with per-batch turnover limits, actual fill
  attribution and execution cost comparisons.
- Phase 7G [portfolio comparisons](comparison.md) with a matched equal-weight
  benchmark, independently checked daily ledgers and an offline report.
- Phase 8A [ML datasets](ml.md) with separate prediction inputs, purged
  time splits, sample audits and as-of label maturity checks.
- Phase 8B–8G [prediction studies](ml.md) with linear and tree models,
  training-only scaling, validation selection, rolling refits, versioned
  artifacts and matched out-of-sample account comparisons.
- Phase 9 [point-in-time fundamentals](fundamentals.md) with versioned USD
  statements, PostgreSQL and CSV round trips, historical filing lineage,
  and eleven financial factors for research, prediction and portfolio replay.
- Phase 10 [portfolio risk and optimization](risk.md) with trailing covariance,
  exposure analysis, minimum variance, risk parity, mean-variance optimization,
  joint constraints, matched replays and realized risk attribution.
- Phase 10.5 [market and economic data](real_data.md) with archived provider responses,
  dated security and macro facts, Treasury inputs, event surprises and a measured replay.
- Phase 11 [econometrics](econometrics.md) with aligned regression, panel,
  forecasting and causal-design tools and a separate validation study.
- Phase 12 [empirical asset pricing](asset_pricing.md) with two-pass premia,
  spanning, two-step GMM, linear SDFs and held-out pricing tests.
- Phase 13 [experiments and discovery](experiments.md) with predeclared trials,
  versioned inputs, resumable execution, typed expressions, bounded search,
  multiple testing, rolling validation and frozen holdout replay.
- Phase 14 [economic research](economics.md) with vintage nowcasts, state-dependent
  policy responses, firm margins, investor demand and information asymmetry.
- Phase 15A [dated instruments](backtesting.md#dated-instruments) with point-in-time
  contract lookup and a checked daily equity replay.
- Phase 15B [synthetic USD futures](backtesting.md#settlement-and-margin-inputs)
  with two expiries and a fixed-position variation margin check.
- Phase 15C–15F [account replays](backtesting.md#futures-account) with dated futures clearing,
  equity financing and liquidation, order revisions, partial fills and linked orders.
- Phase 16A [shared diffusions and European pricing](derivatives.md) with reproducible
  increments, P/Q checks and separate Monte Carlo and finite-difference convergence studies.
- Phase 16B–16D [discount curves, strike holdout and European settlement](derivatives.md#curves-and-forwards).
- Phase 17A–17D [individual control](control.md) with recursive utility, Merton and implicit HJB policies.
- Phase 17E–17H [predictors, costs, labor income and event-driven execution](control.md#17e).
- Phase 18A–18C [P/Q research](joint.md) with matched premia, hedged revaluation and paired investor policies.
- Phase 19 [typed tick batches](ticks.md) with a Python reference and an optional C++20 sequence scanner.
- Phase 20A [normalized historical replay](book_replay.md) with snapshot recovery and receive-time order flow.
- Phase 20B [synthetic venue](venue.md) with FIFO queues, partial fills and independently delayed market and private information.
- Phase 20C [interactive books and finite populations](interactive.md) with paired shocks and a CE8 comparison.
- Phase 21A [boosting, GRU and neural SDF](advanced_models.md) on two independent synthetic samples.
- Phase 21B [control and learning benchmarks](#reinforcement-learning-in-phase-21), including a
  [logged adaptive search](learning_factors.md) with full-search noise calibration.
- Phase 21C [policy deviations](learning_competition.md) against fixed and adaptive opponents in 20C and CE8.
- Phase 21D [strategy books](strategy_books.md) with shared execution, transfers and cost attribution.
- Phase 22 [paper feeds](paper_feed.md), [local broker](paper_broker.md) and [process transport](paper_transport.md).
- Phase 22 [operations](paper.md) with client recovery, independent account checks and a durable stop.
- Phase 23 [historical account integrity](account_integrity.md), with exact settlement, persistent accounts, dated membership and three-way replay.
- Phase 24 [portfolio replication and out-of-sample pricing](empirical_pricing.md) on a common monthly calendar.
- Phase 25 [search reliability](reliability.md) with preregistered PBO, deflated Sharpe, blocked selection and null controls.
- Phase 26 [costs and capacity](capacity.md) with frozen orders, size stresses, financing and implementation shortfall.
- Phase 27 [multi-strategy operation](strategy_operation.md) with risk budgets, shared shocks and capital-flow-adjusted alarms.
- Phase 28 [scheduled paper supervision](paper_supervision.md), grant rotation, exact-tip recovery and a separate read-only confirmation adapter.
- CE1 [isolated Julia solver](economics.md#ce1) with an independent synthetic IV check.
- CE2 [discrete households](economics.md#ce2) and CE4 [RBC and New Keynesian responses](economics.md#ce4).
- CE3 [continuous households](economics.md#ce3) with stationary and transient distribution checks.
- CE5 [life-cycle HANK](economics.md#ce5) with nonlinear path checks and channel attribution.
- CE6 [structural estimation](economics.md#ce6) with Bayesian shock recovery and dated GDP forecast comparisons.
- CE7 [equilibrium pricing](equilibrium.md) with recursive consumption claims, constrained households and held-out Euler errors.
- CE8 [trade crowding](crowding.md) with population consistency, unilateral deviation costs and a continuous limit.
- CE9 [firm investment and financing](investment.md) with a dynamic policy, independent constrained solve and shadow-value checks.
- CE10 [asset demand](asset_demand.md) with IV diagnostics, flow shocks, outside cash and fixed-supply clearing.
- CE11 [information and liquidity](liquidity.md) with sequential trades, a single auction and separate historical diagnostics.
- CE12 [macro-finance](macro_finance.md) with fixed and floating household exposures under matched policy innovations.
- CE13 [structural inference](structural_inference.md) with noisy order signs, identification diagnostics and repeated coverage.
- CE14 [empirical structural validation](empirical_validation.md) with common GDP vintages and separate fit, identification and welfare checks.
- LLM1 [offline research operations](llm_agents.md#本地研究工具) with versioned schemas,
  scoped authorization, persistent budgets, idempotent batches and a CLI comparison.
- LLM2 [client workspaces](llm_agents.md#外部客户端), shared MCP stdio and CLI tools,
  one skill, restart and denial checks and separate filesystem controls.
- LLM3 [bounded independent missions](llm_agents.md#llm3) with scripted and local model adapters.
- LLM4 [bounded evidence](llm_agents.md#llm4) and LLM5 [reconnectable missions](llm_agents.md#llm5).
- LLM6 [autonomous research](llm_agents.md#llm6) and LLM7 [evaluation and ablations](llm_agents.md#llm7).
- LLM8 [event-driven missions](llm_agents.md#llm8) with durable, bounded notification handling.
- LLM9 [independent review](llm_agents.md#llm9) with a common budget and verified handoff.
- LLM10 [simulated portfolio intents](llm_agents.md#llm10) with independent checks and full account replay.
- LLM11 [authorized paper missions](llm_agents.md#llm11) with lost replies, restart, replay and stop.
- LLM12 [model and harness benchmark](llm_agents.md#llm12) with fixed probes, two local GGUFs and independent settlement checks.
- LLM13 [dated memory](evidence_memory.md) with source verification, grants, revisions and conflicting evidence.
- LLM14 [literature and hypotheses](literature.md) with two abstracts, competing explanations and a single unscored registration.
- LLM15 [isolated numerical programs](research_code.md) with a separate execution grant, bounded inputs and one repair.
- LLM16 [factor discovery](agent_discovery.md) with equal budgets, paired samples, failures and independent refutation checks.
- LLM17 [research teams](research_teams.md) with bounded scheduling, blinded replication, adjudication and a matched single worker.
- LLM18 [autonomous paper management](paper_management.md) with grant-bound decisions, effect attribution and independent settlement checks.

The initial data target is **US equities, USD, daily bars**. See the
[database guide](datasets.md) and [Tiingo guide](tiingo.md).
