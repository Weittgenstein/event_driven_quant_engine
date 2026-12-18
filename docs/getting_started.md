# Installation and first run

[Home](../README.md) · [Configuration](configuration.md) · [Write a strategy](extensions.md) · [Research workflows](workflows.md)

Use Python 3.11 or later and Bash. Pick one installation path per environment.
Installation may download build tools and dependencies. The first replay
runs offline on a CPU.

| Intended use | Installation |
| --- | --- |
| Use the CLI or Python API in a separate project | [Install from GitHub](../README.md#quickstart), [pin a revision](#install-a-specific-revision) or [install a wheel](#install-a-wheel-in-a-separate-project). |
| Run a research example | [Clone the repository and install the study's extras](../README.md#six-account-study). A matching source archive also contains the scripts. |
| Change the implementation | [Use an editable checkout](#install-from-a-checkout) and follow the [contribution guide](../CONTRIBUTING.md#develop-and-verify). |

If this environment already has `personal-quant-engine`, follow the
[migration instructions](publishing.md#project-identity) first. The two
distributions share files.

## Install a specific revision

The [quickstart](../README.md#quickstart) installs the current development
branch from a GitHub source archive. To fix the code for a study, replace
the example commit below with the full commit ID you intend to use. Start
in your own project directory. This method needs no local Git checkout.

```bash
revision=481dc402894f15b500c40e88491bb158f750a71f
python3 -m venv .venv
source .venv/bin/activate
python -m pip install "https://github.com/Weittgenstein/qfe-infra/archive/${revision}.zip"
python -m pip check
qfe demo --output-dir runs
```

Record the commit, Python and dependency versions, input digests, calibration
and data vintage alongside the results. Multiple commits can share the same
package version. See [replaying earlier results](publishing.md#replaying-earlier-results).

## Install from a checkout

Use a checkout when you need the examples, tests, C++ sources or Git history.
If you already have the repository, start in the directory containing
[pyproject.toml](../pyproject.toml) and skip the first two lines.

```bash
git clone https://github.com/Weittgenstein/qfe-infra.git
cd qfe-infra
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m pip check
qfe demo --output-dir outputs
```

This installs the base package in editable mode. Edits to Python source take
effect on the next invocation. Reinstall after changing dependencies, package
metadata or command entry points. In a new shell, return to the checkout and
activate the same environment. Choose [extras](#add-dependencies-as-needed)
for the study or tests you plan to run.

## Install a wheel in a separate project

If you already have a checked wheel, start in a clean directory containing
that single wheel and run the second block. To build one yourself, start in
an activated checkout. This example creates a temporary project.

```bash
work=$(mktemp -d)
python -m pip wheel --no-deps --wheel-dir "$work" .
cd "$work"
```

Install the wheel in its own environment.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ./qfe_infra-*.whl
python -m pip check
qfe demo --output-dir runs
```

The wheel includes the Python implementation, demo bars, SQL migrations, Julia
sources and project manifest, the Lab skill, the license and the notice. The
`examples/` scripts, citation file and optional C++ build are available in the
checkout and source archive. Keep the wheel or its source revision alongside
your project's dependency records.

## Evaluate a candidate

Check the [release notes](../CHANGELOG.md) and identify the revision under
review. For a supplied wheel, compare its `sha256sum` with the digest received
through a trusted channel before installation. Use the [wheel instructions](#install-a-wheel-in-a-separate-project)
or [install the exact revision](#install-a-specific-revision). Start with the
[ledger check](#verify-a-replay) and choose one follow-up.

| Use | Next check |
| --- | --- |
| Coursework | Change the order size in a [standalone strategy](extensions.md) and reconcile the cash balance by hand. |
| Research | Use the matching source archive to run the [six-account study](../README.md#six-account-study). Identify which decision changed when the forecast stayed fixed. |
| Engineering evaluation | Run the [Python API](../README.md#python-api) outside the checkout. Compare the fill timestamp and price with the CLI ledger. |

When [reporting feedback](../CONTRIBUTING.md#report-a-problem), include the
version, environment, the first step that differed from your expectations and
a synthetic reproduction. Keep confidential details out of public reports.

## Verify a replay

All installation paths provide `qfe demo` and `python -m qfe_infra demo`. Without
`--output-dir`, the demo prints metrics only. With it, inspect the printed
directory. Check these values independently against the [input](../examples/data/DEMO.csv).

| File | Expected result |
| --- | --- |
| `fills.csv` | One purchase of 100 DEMO shares at 103 |
| `summary.json` | `metrics.total_commission` is 1.30 and `metrics.final_equity` is 100798.70 |

The CLI also accepts a [directory of daily CSVs](backtesting.md#csv-data-and-date-ranges).
From the checkout, this uses the same ten bars as the bundled demo.

```bash
python -m qfe_infra --csv-dir examples/data --symbols DEMO \
    --strategy buyhold --output-dir outputs
```

To exercise the Python API outside the checkout, [implement a strategy](extensions.md)
and verify its two fills. For private inputs, choose [data paths and permissions](configuration.md).

## Add dependencies as needed

Use the [resource table](configuration.md#choose-resources-by-task) and the
individual study guide to select extras. For example, from the checkout run
`python -m pip install -e ".[research,ml,risk]"` for the [six-account study](../README.md#six-account-study).
To install the same extras for your own scripts from a directory with
one wheel, run the following in the active environment.

```bash
wheel=(./qfe_infra-*.whl)
python -m pip install "${wheel[0]}[research,ml,risk]"
```

- If Bash cannot find `qfe`, check `command -v python` and
  `python -m pip show qfe-infra` in the active environment. Try
  `python -m qfe_infra demo` with that interpreter.
- If a study reports a missing dependency, install its extra in the same
  environment and run `python -m pip check`. Julia, a database server and Linux
  isolation tools need [separate setup](configuration.md).
- If a script cannot find local inputs, check the working directory. Run the
  examples from the checkout root or pass absolute paths for private data.
- Before contributing, follow the [validation checklist](publishing.md#validation).
  The base installation covers the demo. The full suite has additional requirements.
