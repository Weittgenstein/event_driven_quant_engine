# Quant Research Lab · Architecture decisions

[Roadmap](roadmap.md) · [Current Python modules](backtesting.md#code-map) · [Execution rules](backtesting.md#event-timing-and-execution)

## What runs today

The Python package combines vectorized equity research with a synchronous daily
replay loop. The two paths share market observations, calendars and security
eligibility. They serve different purposes. Research can compare many hypotheses
at once. Replay books one strategy's actual fills, fees, cash and positions in
each account. A comparison creates independent accounts on matched dates.

| Boundary | Current implementation | Invariant to preserve |
| --- | --- | --- |
| Sources → panel | [Daily data](datasets.md), [membership](universe.md), [filings](fundamentals.md) | Raw execution prices stay separate from adjusted histories. Dated records cannot affect earlier signals. |
| Panel → features | [Factor engine](factors.md) | Keep the full session grid through rolling calculations. Apply eligibility before cross-sectional transforms. |
| Features → research | [Labels](../src/quant_engine/research/labels.py), [ML datasets](ml.md) | Align by UTC session and symbol. Purge crossing labels and separate unlabeled prediction inputs. |
| Forecasts → targets | [Walk-forward models](../src/quant_engine/ml/rolling.py), [allocation](allocation.md), [risk](risk.md) | Fit only on mature data. At a rebalance use the actual marked account to constrain turnover. |
| Targets → fills | [Backtest](../src/quant_engine/backtest.py), [execution](../src/quant_engine/execution.py) | An omitted symbol requests no action. Zero requests an exit. A close decision can fill only at a later open. |
| Ledger → evidence | [Account checks](../src/quant_engine/comparison/audit.py), [risk attribution](../src/quant_engine/risk/study.py) | Reconcile positions, cash and P&L against source bars and transactions. Keep target and realized risk distinct. |

[Market and economic data](real_data.md) enter research through dated facts.
Keep stable security IDs separate from provider tickers. Join financial statements
and share counts to raw prices on compatible split bases. Macro observation dates,
release instants, provider availability and local receipt have different meanings.
Provider requests and archive reads stay outside the simulation loop.

[Econometrics](econometrics.md) is a shared research library. Its estimators
consume explicitly aligned, dated samples and return inference and diagnostics.
In the factor study, fixed effects describe the training sample. A separate
pooled fit produces frozen out-of-sample predictions. Evaluation uses a common
loss calendar. Neither research fit automatically becomes an execution signal.
Causal designs require separate identifying assumptions.

[Empirical asset pricing](asset_pricing.md) takes one-period excess returns and
realized factors on the same calendar. A characteristic is an input to constructing
a portfolio. It has no implied factor return. The two-pass estimator keys exposures
by formation close and risk prices by realization date. During evaluation, betas
can update while the premium model stays frozen. The SDF uses the training factor
means even on subsequent dates. Its Euler products require realized returns.
This research path shares HAC and GMM estimators with econometrics and produces
offline tables. It neither submits orders nor supplies a risk-neutral measure.

The [experiment registry](experiments.md) persists a declared family before
evaluating any candidate. It uses SQLite for local transactions and Parquet
for the reusable input prefix and daily statistics. This lets an offline study
run without a PostgreSQL service. PostgreSQL remains the market data store.
The archive contains the split calendar but no panel observations beyond the
validation close. Trials use the existing factor and label engines. Retries
and replays append attempts, with the first outcome as the permanent reference.

[Factor discovery](experiments.md) compiles a restricted expression grammar into
ordinary factors. The seeded generator has no access to market data or scores.
Screening uses mature training labels and measures incremental rank information
relative to a fixed baseline. Joint block tests retain every original proposal,
including those excluded from the predictive model. Validation selects features
again at each refit and compares paired forecasts using the archived prefix.
The separate holdout step verifies the frozen decision against the full panel,
refits coefficients and reconciles two accounts without revising the validation winner.

[Economic research](economics.md) reconstructs the provider information set at
each effective update. Monthly observations feed a one-sided dynamic factor.
An expanding quarterly bridge and mean benchmark use the same mature initial
publications. The release log and training table support independent refits.
Scoring joins later outcomes separately. The model is a P forecast with a
fixed filtering rule. Its states can be sampled at the prior close for
announcement studies. An announcement surprise requires an exact release
time and a pre-release expectation.

Firm margins reuse the filing audit and keep optional SEC cost fields in
the accession trace. Holdings have their own versioned inputs. A supply
instrument and a policy surprise each need an explicit identification
argument. The binary adverse-selection example models beliefs and quotes
without interacting with account execution or a limit order book.

## Target design

Everything below describes planned interfaces and research directions. Keep existing
modules and migrate incrementally. Introduce each abstraction with a working use case
and parity tests. A proposed name here does not imply an importable API.

### Model responsibilities

| Area | Question | Outputs and checks |
| --- | --- | --- |
| Economics | What mechanism links preferences, constraints, news and prices? | Economic states, shocks and counterfactuals with stated identification assumptions |
| Econometrics | What can be estimated, with what uncertainty? | Coefficients, robust errors, diagnostics, forecast comparisons and sensitivity to specification |
| P · physical measure | What future states and returns do we expect given information available now? | Conditional means, covariance, distributions and joint paths with out-of-sample calibration checks |
| Q · risk-neutral measure | What prices are consistent with market quotes and a chosen pricing model? | Calibrated curves, surfaces, values, sensitivities and pricing residuals with no-arbitrage tests |
| Empirical asset pricing | How do exposures, preferences and risk compensation connect P and Q? | Factor premia, stochastic discount factors (SDFs), moment restrictions and held-out pricing errors |
| Individual portfolio choice | Given prices and P dynamics, how should this investor consume and invest? | Value functions, feedback policies, feasibility and welfare after costs |
| General equilibrium asset pricing | Which prices support optimal agent choices and market clearing? | Equilibrium prices, risk premia and pricing kernels, with optimality and clearing residuals |
| Market microstructure | What could a participant observe and execute at that time? | Local quotes, liquidity, queue estimates, fills, latency and execution shortfall |

The model choice is independent of simulation frequency. A future or option can be
studied on daily bars or in an order book using the same contract definition.
A P forecast can condition on Q-implied features observable at decision time.
Never treat a risk-neutral probability as a physical forecast without an explicit model.

### Shared stochastic analysis

Phases 16 and 17 share correlated Brownian increments, Itô calculus, diffusion
generators, time grids, path simulation and finite-difference operators. Each
process declares its measure, state variables, drift, diffusion, units and clock.
When linking P and Q diffusions via Girsanov's theorem, specify the market price
of risk and verify the density process is a martingale. Keep the payoff, objective,
boundary conditions and solver with each application.

- **Phase 16** values contractual cash flows under Q. Use Feynman–Kac to connect
  conditional expectations to pricing PDEs for European claims. The numeraire
  determines the discounting convention.
- **Phase 17** optimizes consumption and holdings under P. The controls enter
  wealth dynamics and the Hamilton–Jacobi–Bellman (HJB) equation. A strategy
  holding derivatives can call Phase 16 for conditional marks along a P path.

The numerical grid, policy evaluation schedule and execution calendar can differ.
Report discretization error separately from sampling uncertainty and trading costs.

### Individual portfolio choice

The [Phase 17 investor](roadmap.md#phase-17--stochastic-control-and-dynamic-portfolio-choice)
takes prices and conditional P dynamics as given. Specify initial wealth, horizon,
income, liabilities, trading constraints and the bequest objective separately from
market estimates. The investor chooses a preference model and parameters. The
solver returns consumption rates and portfolio decisions conditional on the state.
Keep the [single-period optimizer](risk.md) as a benchmark. Its variance penalty
`risk_aversion` has no automatic mapping to a lifetime utility parameter.

Time-additive CRRA utility links relative risk aversion γ to the elasticity of
intertemporal substitution ψ through ψ = 1/γ. Specify the subjective discount rate
ρ separately from the market short rate. [Epstein–Zin preferences](https://people.bu.edu/lepstein/files-research/EZ1989.pdf)
allow γ and ψ to vary independently. For continuous time, use a
[Duffie–Epstein stochastic differential utility](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)
aggregator with consumption and continuation utility. Match its normalization and
terminal utility to the additive benchmark when testing the CRRA restriction.

### Stochastic control and reinforcement learning

Phase 17 defines the investment problem and its reference solutions.
[Phase 21](roadmap.md#reinforcement-learning-in-phase-21) adds optional
reinforcement learning (RL) solvers. First compare analytical, numerical HJB
and learned policies under known dynamics. Then repeat with estimated dynamics
to separate policy approximation from forecast error. Earlier phases must run
without an RL library or a trained policy.

| Responsibility | Design decision |
| --- | --- |
| Problem | Specify the horizon, decision clock, admissible actions, state dynamics or sample source, objective and terminal conditions. |
| Environment | Expose only observations and feasible actions known locally at decision time. A partially observable Markov decision process (POMDP) allows the policy to use its history or a filtered state while the simulator keeps latent variables private. |
| Solver | Model-based methods can query an explicit transition model. Model-free methods learn from sampled transitions. Both return policies that can be evaluated independently of training. |
| Execution | Route proposed targets or orders through the account and execution rules. Record requested actions, rejections and actual fills separately. Enforce hard limits even when training uses penalties. |
| Evaluation | Reconstruct trading outcomes from the ledger. Report utility, hedge loss or execution shortfall in the original units alongside any training reward. |

For example, a daily allocation policy observes the marked account at the close
and emits [target weights](allocation.md#from-targets-to-trades). The existing
replay sizes orders and checks them again at a later open. A gap can prevent a
fill. The next observation must reflect the holdings actually acquired. Charge
fees and financing once. Distinguish a contractual terminal payoff from a data
cutoff that truncates a trajectory.

For time-additive utility, discount consumption over the actual elapsed time.
For Epstein–Zin preferences, carry continuation utility through the recursive
aggregator and verify the additive limit. Declare how any tail-risk objective
aggregates across decisions. Report the effect of exploration or regularization
separately when comparing a learned policy with an unregularized optimum.

#### What the data can support

- **Historical replay** can vary a price taker's allocation along a fixed price
  path under stated fill assumptions. For execution or market making, use an
  interactive simulator to study how other participants might react to an order.
  Report sensitivity to the assumed impact, queue and latency models.
- **Offline RL** needs logged decisions and outcomes for learning from a prior
  policy. Record the observation, action, elapsed time, outcome, next observation,
  termination reason and behavior policy, including action probabilities where
  required. Check action coverage and identification assumptions before estimating
  another policy's value. Daily bars alone cannot identify counterfactual fills.
- **Simulation** permits exploration on synthetic paths. Keep exploration isolated
  from brokerage adapters. Report synthetic, historical and paper results separately.

#### Adaptive factor discovery

A search policy proposes typed expressions to the Phase 13 evaluator. The
evaluator uses mature labels on inner training folds and returns each proposal's
incremental contribution to the current factor set. Keep labels out of expression
inputs. Reserve validation for model selection and seal the test period until
selection is frozen.

The [Phase 13A registry](experiments.md) declares a fixed family up front.
For adaptive search, add a separate declaration for the grammar, feedback rule,
budget, seeds and stopping rule. Append each proposal before scoring it, then
record its outcome, including duplicates, invalid expressions and failed trials.
Replay the proposal sequence and account for the full search in multiplicity
checks. Preserve the original fixed-family replay contract.

### General equilibrium asset pricing

This optional research path specifies representative or heterogeneous agents,
endowments, asset supplies and trading opportunities. Solve for prices and
allocations jointly. Record how agent preferences were identified or calibrated.
Keep these parameters separate from the individual investor's settings even when
both models use Epstein–Zin utility. A fitted [Phase 12 SDF](asset_pricing.md)
alone establishes neither individual optimality nor market clearing.

An equilibrium model may supply dated conditional premia or joint scenarios
under P. For example, a recession scenario with a higher equity premium may
also expose the investor to simultaneous losses in earnings and stocks. The
investor's policy weighs both effects when setting targets. If the conditional
law, objectives and feasible choices are unchanged, so is the optimal policy set.

Evaluate equilibrium conditions and held-out pricing errors separately from
investment performance. Test any incremental information against a simpler
forecast with the same investor, decision dates, data vintages and costs.
Compare out-of-sample consumption equivalents and liability shortfalls after costs.

### Economic research priorities

- **Microeconomics.** Investigate firm pricing power, investor demand elasticities,
  information asymmetry and adverse selection. Distinguish a measured proxy from
  a structural parameter. Document the identifying variation and competing mechanisms.
- **Macroeconomics.** Extend the [single-factor nowcast](economics.md) to richer dynamics.
  Preserve the release history and filtered states. Historical smoothed states may use future
  observations, so keep them out of realtime features. Use structural models such as
  DSGE or HANK for policy scenarios when their assumptions are justified.
- **Econometrics.** Start with panel regressions, HAC and clustered inference,
  Fama–MacBeth and GMM. Test serial dependence, overlapping labels and weak
  identification. Later work can add local projections, IV, event studies,
  volatility models and high-frequency estimators robust to noisy observations.
- **Discovery.** Register the hypothesis, sample, universe, transform, source versions,
  code revision, seeds and costs. Record the full trial family, including failures.
  Select on training and validation data, account for multiplicity and reserve an
  untouched evaluation period. Report prediction, causal and pricing tests separately.

### Shared state and the P/Q boundary

A market snapshot should identify its cutoff, source versions, observation and
availability times, instruments, currencies, calendars, units and stale data.
For macro data, retain both the reference period and the vintage. A vintage date
alone may be insufficient for intraday decisions. Apply the later of publication
and provider availability, with an explicit fallback for unknown timestamps.

Use distinct fields for observed quotes, executable bid/ask, modeled value, accounting
mark and settlement price. A forecast or scenario should carry its measure, horizon,
units and time basis. Q calibration must also record its numeraire, discounting,
curve conventions, input quotes, fit errors and rejected observations.

**First joint experiment — variance risk premium.** Freeze the decision timestamp.
Forecast realized variance under P using a historical benchmark. Estimate comparable
Q variance from a dated, filtered option chain. Define the spread as Q minus P.
Match underlying, interval, variance definition and annualization. Do not substitute
a single at-the-money implied volatility for an entire option strip. Evaluate the
subsequent realized variance only after the window closes. Report uncertainty,
hedging assumptions, costs and tail exposure separately.

**Second experiment — the term premium.** Estimate a physical short-rate path from
vintage macro and survey observations. Fit the pricing dynamics to dated rates.
Document convexity adjustments, uncertainty and how the two dynamics are identified.

**Portfolio scenario test.** Simulate future market states under P, including changes
to volatility surfaces and curves. At each horizon revalue remaining contracts under Q
using only the scenario state. Add exercise, settlement, hedging, financing and fees
once. Reconcile position-level cash flows to portfolio P&L. Test expiry, a flat
scenario and a hand-priced contract before scaling up.

### Assets and simulation

- **Shared contracts.** Introduce stable instrument and venue IDs, versioned terms,
  tick and lot sizes, multipliers, currencies, margin, expiry and settlement.
  Preserve symbol-based equity adapters. Continuous futures series are research
  inputs. Book trades and rolls against actual contracts. For options, distinguish
  exercise style, assignment, adjusted deliverables and cash versus physical settlement.
- **Daily replay.** Preserve the existing open/close contract. Expand accounting
  through instrument-specific rules with regression tests for the current cash book.
  Add order revisions and partial fills with quantity, reservation and fee invariants.
- **Separate microstructure simulator.** Start with recorded trades and best quotes,
  then price-level depth (MBP) and order-level messages (MBO). Record exchange time,
  receive time, sequence, order arrival, execution and response. Keep exchange state
  separate from the strategy's local view. Specify deterministic ordering for ties,
  gap recovery and venue-specific allocation. Historical replay cannot reproduce
  counterfactual market impact. Interactive agent simulation is a later experiment.
- **Order flow.** Share features across frequencies. Declare required depth, direction
  inference, confidence, sampling clock and availability. Compare reconstructed books
  against known snapshots before using imbalance or realized-volatility features.

### Engineering constraints

Python owns orchestration, statistics, training, CLI and reference implementations.
Prefer optional **C++20** for measured bottlenecks such as book reconstruction,
event scheduling and numerical kernels. Evaluate CMake, Python bindings and batch
array interfaces with a small benchmark first. Keep ownership and lifetimes explicit.
Test native code with sanitizers, differential replay and repeatable benchmarks.
Report hardware, build flags, throughput, memory and tail latency. Avoid a Python
callback for every tick on the native fast path. Rust is deferred.

Keep PostgreSQL for structured state and provenance, and Parquet for research tables.
Evaluate Arrow or memory-mapped replay formats against measured workloads. No new
service, third language or GUI is required for the existing workflows. New commands
should support unattended use, clear exit codes and machine-readable output.
Keep paper execution isolated from live accounts.
