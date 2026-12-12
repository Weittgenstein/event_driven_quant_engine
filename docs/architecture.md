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
| Market microstructure | What could a participant observe and execute at that time? | Local quotes, liquidity, queue estimates, fills, latency and execution shortfall |

The model choice is independent of simulation frequency. A future or option can be
studied on daily bars or in an order book using the same contract definition.
A P forecast can condition on Q-implied features observable at decision time.
Never treat a risk-neutral probability as a physical forecast without an explicit model.

### Economic research priorities

- **Microeconomics.** Investigate firm pricing power, investor demand elasticities,
  information asymmetry and adverse selection. Distinguish a measured proxy from
  a structural parameter. Document the identifying variation and competing mechanisms.
- **Macroeconomics.** Begin with mixed-frequency dynamic factors and filtered states.
  Record what changed at each release. Historical smoothed states may use future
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
