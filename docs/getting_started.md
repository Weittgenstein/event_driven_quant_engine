# Installation and first run

[Home](../README.md) · [Configuration](configuration.md) · [Write a strategy](extensions.md) · [Research workflows](workflows.md)

Use Python 3.11 or later and Bash. Choose a checkout for development and the
research examples, or a wheel for an independent project. These instructions
use a local build of `qfe-infra`. Installation may contact a package index for
build tools and dependencies. The first replay needs only a CPU and runs offline.

If this environment already has `personal-quant-engine`, follow the
[migration instructions](publishing.md#project-identity) first. The two
distributions share files.

## Install from a checkout

From the directory containing [pyproject.toml](../pyproject.toml), create a
new virtual environment and install in editable mode.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m pip check
qfe demo --output-dir outputs
```

In a new shell, activate the same environment again. Edits to Python source
take effect on the next invocation. Reinstall after changing dependencies,
package metadata or command entry points.

## Install a wheel in a separate project

Start in the checkout with its environment active. Build the wheel in a new
directory, then switch to a separate directory and a fresh environment. This
example uses a temporary project. Use a permanent location for your own work.

```bash
work=$(mktemp -d)
python -m pip wheel --no-deps --wheel-dir "$work/dist" .
cd "$work"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install dist/qfe_infra-*.whl
python -m pip check
qfe demo --output-dir runs
```

The wheel includes the Python implementation, demo bars, SQL migrations, Julia
sources and project manifest, and the Lab skill. The `examples/` scripts and
the optional C++ build need the checkout. Keep the wheel or its source revision
alongside your project's dependency records.

## Verify a replay

Both installations provide `qfe demo` and `python -m qfe_infra demo`. Without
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
With a built wheel, use its actual filename, for example
`python -m pip install "dist/qfe_infra-0.1.0-py3-none-any.whl[research,ml,risk]"`.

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
