# QFE Infra

**Quantitative Finance & Economics Infrastructure** connects economic models,
empirical asset pricing and simulated trading. Trace a decision from the data
available at the time through model estimation, portfolio weights, fills and cash.
Use the Python API and CLI directly or grant an LLM agent access to specific tools.

| Goal | Start here | What you need |
| --- | --- | --- |
| Run a backtest or build your own project | [Quickstart](#quickstart) · [Python API](#python-api) | Python 3.11+ |
| Reproduce a study | [Six-account study](#six-account-study) · [Research workflow](#research-workflow) | Source tree with examples and study dependencies |
| Develop QFE Infra | [Contributing](#contributing) | Git checkout, editable install and tests |

## Quickstart

In a new project directory, use Bash to install the public `main` branch
directly from GitHub. This installs the CLI, Python API, NumPy and pandas.
The demo runs offline on a CPU without Git, credentials, a database, Julia
or an LLM.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install https://github.com/Weittgenstein/qfe-infra/archive/refs/heads/main.zip
python -m pip check
qfe demo --output-dir outputs
```

Expect **`final_equity` of 100798.70** and one fill in the new run directory.
The [ten-bar example](examples/data/DEMO.csv) starts with USD 100,000 in cash.
The strategy buys 100 shares at the second open of 103 and pays USD 1.30 in
commission. The last close of 111 gives a gain of USD 798.70 after costs.

`main` changes over time. For a repeatable installation, [pin a commit](docs/getting_started.md#install-a-specific-revision)
or [install a wheel](docs/getting_started.md#install-a-wheel-in-a-separate-project).
See the [release notes](CHANGELOG.md) for version history.

### Python API

Run the same replay in your project using the installed demo bars.

```python
from importlib.resources import as_file, files

from qfe_infra import Backtest, BacktestConfig

with as_file(files("qfe_infra").joinpath("DEMO.csv")) as bars:
    config = BacktestConfig(csv_dir=bars.parent, symbol_list=("DEMO",))
    result = Backtest(config).simulate_trading()

print(result.fills[["timeindex", "symbol", "quantity", "fill_price"]])
print(result.metrics["final_equity"])
```

Next, [write a strategy](docs/extensions.md) or [use your own data](docs/configuration.md#use-your-own-data).
Keep private inputs and fitted models in your own project. QFE Infra was formerly called
Quant Research Lab. See the [migration guide](docs/publishing.md#project-identity)
for the `qfe-infra` distribution and compatible `quant_engine` entry points.

## Six-account study

How much of a result comes from the forecast and how much from the allocation
rule? Run six accounts over the same dates with the same trading costs.
The study uses scripts in `examples/`. Start in a fresh shell and record the
commit printed by Git alongside your results.

```bash
git clone https://github.com/Weittgenstein/qfe-infra.git
cd qfe-infra
git rev-parse HEAD
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ".[research,ml,risk]"
python -m pip check
python examples/compare_models.py --demo-statements --risk \
    --max-sector .35 --max-volatility .20 --output-dir outputs/risk
```

The example generates 30 stocks over 600 weekdays with synthetic sector labels
and quarterly revisions. It selects a model on validation data, refits every
20 sessions and produces forecasts for 118 out-of-sample sessions.

Compare forecast Top-K, fixed-factor Top-K and eligible equal weight with
minimum variance, risk parity and mean–variance. The three optimized accounts
use trailing covariance and the requested sector and volatility limits.
Open the printed HTML report, then inspect `summary.csv`, `realized.csv` and
the [account ledgers](docs/risk.md) to see where results diverge.

## Research workflow

**Does better asset pricing lead to better investment decisions?**
In a [macro-finance experiment](docs/joint.md#18c--结构情景与同一投资者), an
equilibrium model priced a held-out asset more accurately than an empirical
model under two calibrations. After trading costs, the empirical rule delivered
higher investor welfare with synthetic inputs. The structural rule did better
when calibrated using historical GDP releases. Both markets and accounts were
simulated. [Recompute the pricing, forecast and welfare scores](docs/research_evidence.md#recompute-the-three-scores)
from the exported decisions and payoffs.

Use the [model index](docs/models.md#find-a-model) to compare assumptions,
parameter sources and tests. The [evidence guide](docs/research_evidence.md#historical-comparisons)
shows how the data vintage and scoring calendar affect the conclusions.

| Start with a question | Follow the evidence |
| --- | --- |
| What could the researcher know at a given close? | [Filing revisions](docs/fundamentals.md), [macro vintages](docs/economics.md) and [historical membership](docs/historical_universe.md) |
| Which models explain prices and quantities? | [DSGE](docs/economics.md#ce4), [HANK](docs/economics.md#ce5), [equilibrium](docs/equilibrium.md) and [empirical pricing](docs/empirical_pricing.md) |
| Does a forecast survive validation? | [Factor audits](docs/factors.md), [walk-forward learning](docs/ml.md) and [frozen searches](docs/reliability.md) |
| What happens after a decision? | [Daily execution](docs/backtesting.md), [options](docs/derivatives.md), [order books](docs/book_replay.md) and [account reconciliation](docs/account_integrity.md) |
| What can an LLM agent do and how is it checked? | [Local tools and the Quant Agent Harness](docs/llm_agents.md), [independent review](docs/llm_agents.md#llm9) and [paper mandates](docs/paper_management.md) |

Browse [commands by research question](docs/workflows.md). Historical data
coverage and [exclusions](docs/history_pilot.md) vary by study. Synthetic
examples demonstrate behavior and provide no evidence of market performance.

## Research assumptions

Features use information available at the close. Training requires mature
labels. The default daily replay trades whole shares in a long-only USD cash
account at a later open. Gaps can cause rejection. A missing bar can preserve
a valuation but cannot produce a fill. For repeated simulations, compare
[independent cash accounts](docs/native_replay.md#n5) on the same bars
using Python or an optional C++20 backend for fixed orders. See the [timing and execution rules](docs/backtesting.md#event-timing-and-execution)
and [how position limits apply across fills](docs/backtesting.md#account-and-cost-assumptions).

## Documentation

QFE Infra is self-hosted. You control the data, credentials, compute, private
models and account records. Research, holdout access and paper orders require
separate permissions. All orders stay in simulation.

- [Installation and first run](docs/getting_started.md) · [Resource requirements](docs/configuration.md) · [Extension guide](docs/extensions.md)
- [Architecture and project boundaries](docs/architecture.md) · [Roadmap](docs/roadmap.md) · [Validation record](docs/validation.md)
- [Data storage](docs/datasets.md) · [External providers](docs/real_data.md) · [Paper operations](docs/paper.md)

## License and citation

QFE Infra is licensed under [Apache-2.0](LICENSE). You can use it in
teaching, academic research and commercial projects. Supply your own data
and model weights under their respective terms. See the [attributions](NOTICE.md)
and [source inventory](docs/publishing.md#scope-and-provenance) for the
origins of the replay interfaces and the scope of the examples.

If you use QFE Infra in a paper, please cite the software using
[CITATION.cff](CITATION.cff) and identify the version or commit, data
vintage and model calibration. Cite the original research and data sources
separately.

## Contributing

To change the implementation, start from a fresh clone of the repository
or your fork. The interface tests exercise both import names, including the
machine learning module, so install the `ml` and `test` extras together.

```bash
git clone https://github.com/Weittgenstein/qfe-infra.git
cd qfe-infra
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[ml,test]"
python -m pip check
python -m pytest -q tests/test_qfe_infra.py tests/test_release.py tests/test_dco.py
```

Read the [contribution guide](CONTRIBUTING.md) for focused tests, pull requests
and DCO sign-off. You can also [report a reproducible problem](CONTRIBUTING.md#report-a-problem).
Report vulnerabilities [privately](SECURITY.md).
