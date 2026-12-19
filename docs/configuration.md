# Configuration and self-hosting

[Installation and first run](getting_started.md) · [Custom strategies](extensions.md) · [Project boundaries](architecture.md#infrastructure-and-user-projects)

Activate your Python environment before running these Bash commands. Each CLI
reads its own flags. The database and provider clients also read specific
environment variables. QFE Infra does not load a project-wide configuration
file or automatically source `.env`. The [environment template](../.env.example)
lists the local database defaults. Configure the environment of each process
that needs access, including scheduled jobs.

## Choose resources by task

| Task | Python extras | What you supply |
| --- | --- | --- |
| [Daily replay](backtesting.md) | Base install | CPU and local CSV files |
| [Experiment registry](experiments.md) | `research` | A writable directory for SQLite and Parquet |
| [Daily data store](datasets.md) | `database` | PostgreSQL and a login role |
| [Econometrics](econometrics.md) and [asset pricing](asset_pricing.md) | `econometrics` | A dated panel or synthetic inputs |
| [European option pricing](derivatives.md) and [portfolio risk](risk.md) | `pricing` or `risk` respectively | CPU and the study inputs |
| [Statistical learning](ml.md) and [neural models](advanced_models.md) | `ml` or `advanced` respectively | Training data or a synthetic example. The neural studies can run on CPU. |
| [Structural models](economics.md#ce1) | Study-specific, e.g. `econometrics` for CE1 | Julia and an initialized package depot |
| [Native tick scanner](ticks.md) and [batched cash accounts](native_replay.md#n5) | Base install | Optional C++20 compiler and CMake to build the library from `native/` |
| [Local research tools](llm_agents.md#本地研究工具) and [scripted QAH missions](llm_agents.md#在自己的项目中试用) | `tools` | A private directory for the offline task |
| [External harnesses](llm_agents.md#外部客户端) | Task dependencies for CLI or Python, `mcp` for the local MCP servers | Your client, model access and host permissions |
| [Local QAH inference](llm_agents.md#llm3) | `qah` | A compatible GGUF file and a working llama-cpp-python installation |
| [Persistent paper accounts](paper_accounts.md) | `tools`, plus `research` for snapshots and `risk` for supervised drills | A private account directory and a host for [scheduled supervision](paper_supervision.md) |

The base replay and synthetic daily examples need no GPU or hosted service.
The project supplies code and reference inputs. You arrange compute,
storage, data rights, database maintenance and access to any models you choose
to run. Check the [workflow index](workflows.md) for studies that combine extras.

## Use your own data

Choose a directory outside your checkout. Here `work` is a shell variable.
Place a raw [daily CSV](backtesting.md#csv-data-and-date-ranges) named
`ACME.csv` in `$work/bars`, or replace both the path and symbol below.

```bash
work="$HOME/qfe-study"
python -m qfe_infra --csv-dir "$work/bars" --symbols ACME \
    --strategy buyhold --output-dir "$work/runs"
```

In Python, pass a sequence such as `symbol_list=("ACME",)` to
`BacktestConfig`. A bare string raises `ValueError` to prevent a replay
from treating each character as a separate instrument. Capital, annualization,
costs, weight and turnover limits and heartbeat use finite Python floats.
The configuration converts real scalars and `Decimal` values to the same
precision used in the saved report and rejects booleans. The daily CLI exits
with code 2 on invalid settings or missing input files.

Each run writes a new directory with `summary.json` and ledger files.
Include both `div_cash` and `split_factor` for [corporate actions](backtesting.md#daily-dividends-and-splits).
Omitting both means no events. Keep [snapshot manifests](datasets.md#csv-snapshot-contract)
with their CSVs and verify them separately. The replay reader hashes each CSV.

Use absolute paths for scheduled jobs. The experiment, Lab and paper CLIs each
take a `--root` directory. Give them separate roots and reuse the same one
when resuming a task. Keep private inputs, fitted models and account backups
outside version control. Load only [trusted model archives](ml.md#8e-本地归档和复核).

## Connect an optional PostgreSQL store

Provision the database and role first. Adjust these [connection settings](datasets.md#connection-settings)
to match your server. The CLI prompts privately when `QUANT_DB_PASSWORD` is unset.

```bash
export QUANT_DB_HOST=127.0.0.1 QUANT_DB_PORT=5432
export QUANT_DB_NAME=quant_data QUANT_DB_USER=quant_user
python -m qfe_infra.datasets check
```

Confirm the reported database and role before running
`python -m qfe_infra.datasets migrate`. This applies versioned migrations to
the `market_data` schema. The role needs permission to create the schema.
Use the [synthetic round trip](datasets.md#initialize-and-run-a-synthetic-round-trip)
to check ingestion and export. Integration tests require a separate disposable
`quant_test_*` database selected with [`QUANT_TEST_DB_NAME`](datasets.md#tests-and-current-limitations).

## Control external access

- Reuse local archives before downloading data. [Tiingo](tiingo.md#incremental-updates)
  supports `update-tiingo --dry-run` to check stored coverage without provider
  requests. For downloads use the token prompt or `TIINGO_API_TOKEN`.
  [Macro and filing downloads](expand_public.md) use `FRED_API_KEY` and
  `SEC_USER_AGENT` respectively. Supply credentials only to the processes that
  need them. Keep them out of command arguments, prompts to models and logs.
- Follow [CE1](economics.md#ce1) to populate `outputs/ce-depot` from the
  Julia manifest. Initial setup can access the network. The solver runs offline
  and resolves the default depot relative to the working directory.
- Start with `python -m qfe_infra.lab --root "$HOME/qfe-study/lab" --read-only --describe`
  to inspect the local tool permissions. Expect only the `show` operation.
  The host creates a local journal. The [Lab MCP tools](llm_agents.md#本地-mcp-服务)
  cover a bounded synthetic study. A separate [mission server](llm_agents.md#断开和重连)
  can expose the status of one existing QAH task. Protect files, shell and
  network access separately. [Generated code execution](isolated.md)
  needs a compatible Linux host with Bubblewrap and separate authorization.
- An external harness controls its own model calls. Review which data may leave
  the machine before granting access. QAH runs scripts or local models and
  records zero API fees for those tasks. It has no built-in remote provider
  configuration or billing support.
- Research, holdout access and paper orders require separate permissions.
  Orders stay in the local simulator. The [external paper adapter](external_paper.md)
  reads an existing Alpaca paper account and order. Its validation used offline
  fixtures. No exchange credentials are needed for simulation. There is no live
  order route.
