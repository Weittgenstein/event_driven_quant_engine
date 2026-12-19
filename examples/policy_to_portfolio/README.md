# From policy news to a portfolio

**Who pays when rates rise, and what can an investor know before the announcement?**

Three economies share the same monetary shocks. Households differ in
their exposure to rate changes. Two investors see the same quoted price.
One also has a noisy survey. Compare household consumption, the price of
insurance against tightening, forecast errors and the accounts after costs.

This is a synthetic experiment. Its survey has predictive information by
construction. Every input is generated locally. The project uses public
QFE Infra interfaces and can be copied out of the repository.

## Run in a separate directory

Copy this directory, including `requirements.txt`, into your own workspace.
Use Python 3.11 or newer. Start in that directory with a checked QFE Infra
wheel. To use the published version from PyPI instead, omit the wheel path
from the install command and keep `-r requirements.txt`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ./qfe_infra-*.whl -r requirements.txt
python -m pip check
report=$(python -I run.py)
python -I -S verify.py "$report"
```

Alternatively, from a source tree install `python -m pip install ".[econometrics,ml]"`
in a clean environment at the root. Enter `examples/policy_to_portfolio`
and run the last two commands. The Python path needs no Julia installation,
data subscription, credentials, model weights or database. Each run creates
a new directory. Keep `events.csv`, `summary.json` and all three subdirectories
together. A missing summary means the run did not finish.

The verification command prints a Markdown report after all six ledgers
pass. Save it with `python -I -S verify.py "$report" > "$report/review.md"`.
The verifier runs without third-party packages. It recomputes
state prices, the held-out pricing moment, forecasts from the exported
probabilities, optimal holdings by marginal utility, cash, fills and net
asset value (NAV). It takes the response table and fitted probabilities
as inputs. It does not refit the classifier or reproduce the bootstrap.

## Read the evidence

1. **Economic mechanism.** The two-asset heterogeneous-household model
   has eight equally weighted young types ordered by income. The `fixed`
   economy has no transfers. When rates rise, low-income types pay
   higher-income types under `reset`. The same contracts change sign
   under `reverse`. Transfers sum to zero, but marginal propensities to
   consume differ. Look at `responses` for impact consumption in goods and
   the fractional equity price response. The rows represent easing, no
   shock and tightening (−0.0025, 0 and +0.0025 log policy innovations).
   Each is a separate shock to the steady state. Under tightening, consumption
   is about 0.89810 with reset contracts and 0.89815 without transfers.
2. **Information.** The private survey z takes −1, 0 or 1 uniformly at
   the close. The next open precedes the announcement. By the next close,
   the policy state is known. Easing has probability 0.30 − 0.12z and
   tightening 0.30 + 0.12z. Fit a multinomial logistic regression and
   unconditional frequencies on 240 matured pairs. Freeze both models
   before scoring 120 new announcements. Dates order fictional events.
3. **Pricing assumption.** We map each isolated impact to a new one-event
   payoff X equal to one plus the equity response. This is an added contract.
   Its repeated returns do not describe a continuous HANK equilibrium.
   An outside dealer uses the pooled training frequencies p, zero interest
   and a kernel m proportional to aggregate consumption to the power −3,
   normalized so that Eₚ[m] = 1. This choice does not identify any household's
   discount factor. The quoted price is Eₚ[mX]. The simulated index rolls
   the gross returns X / Eₚ[mX]. Both investors trade at the same quotes.
   Tightening insurance pays one in that state. Its premium is p₂m₂ with
   zero-based state indices. `euler` is the test mean of m times the
   insurance payoff net of the financed premium. Only the index is traded.
4. **Forecast.** Predict the conditional mean gross return under each
   investor's physical probabilities. Compare MSE and MAE. `paired_mse_gap`
   reports survey minus pooled squared loss with a 95% circular block
   bootstrap interval (block 5, 2,000 draws). This interval conditions
   on the fitted models and the scenario assumptions.
5. **Decision and execution.** Start with USD 100,000 in each account.
   At each close, solve the one-period CRRA problem with risk aversion 3,
   current holdings, a 75% exposure cap and proportional costs. Round the
   planned position down to whole shares. The next open equals the previous
   close. Fills pay adverse slippage on either side with zero commission.
   New information then moves the mark. Hold remaining shares at the last
   close. There is no forced liquidation, price impact or queue simulation.
   `certainty_equivalent_gross` is the inverse square root of the mean
   inverse squared account growth factor. It measures the investor's
   one-period return distribution separately from household consumption.

The response table is in `run.py`. In each design, `INDEX.csv` contains the
simulated sessions. Each row of `pooled.csv` and `survey.csv` pairs a
decision at `close` with the fill, news and ending balance at `next_session`.
A zero `fill` denotes no trade. The terminal balance combines the cash account
and the latest marked value of the position.

## Change one assumption

```bash
for cost in 0 2 10; do
    report=$(python -I run.py --cost-bps "$cost")
    python -I -S verify.py "$report"
done
```

With the default seed 123, the reset survey account ends near USD 105,608,
103,357 and 100,301 respectively. Changing costs changes the decisions as
well as the execution price. The forecasts stay fixed. Repeat with
`--seed 6` at 2 bp for a loss on the same experiment design. This exercise
tests a mechanism and its accounting. It cannot establish market performance.

## Recompute the economic inputs

The default path uses nine first-period responses from QFE Infra's CE12
benchmark. With Julia installed, specify a prepared depot to re-solve
the economies and check every entry to absolute tolerance 1e-10.
The solver uses the Julia project included in the wheel. Initial dependency
installation may require network access. Skip it if the depot is ready.

```bash
project=$(python -I -c 'from importlib.resources import files; print(files("qfe_infra.economics") / "julia")')
depot="$PWD/outputs/ce-depot"
JULIA_DEPOT_PATH="$depot:" julia --startup-file=no --project="$project" -e 'using Pkg; Pkg.instantiate()'
report=$(python -I run.py --julia-depot "$depot")
python -I -S verify.py "$report"
```

## Assign an independent review

An external coding agent with permission to run local commands can use
the same procedure. Give it only this project, a prepared environment and
a writable output directory. A suitable review request is

> Run the offline study at 2 and 10 bp with seed 123. Run the independent
> verifier on both directories. Stop on a failure. Cite the two report paths,
> the forecast loss difference, fills, slippage and ending balances for reset.
> Explain whether pricing, forecasting and portfolio outcomes answer the
> same question. Identify two assumptions behind the simulated index.
> Do not access the network, private files or trading services.

Use host permissions to enforce these limits. This task uses the shell.
The built-in Lab MCP tools and scripted QAH example have their own fixed
tasks and cannot run arbitrary research scripts.
