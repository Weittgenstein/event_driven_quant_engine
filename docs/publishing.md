# Pre-publication checklist

## Project identity

Use **QFE Infra** for the project and **Quantitative Finance & Economics Infrastructure**
for the full name. S2 changed the display name. S2.5 changed the distribution
from `personal-quant-engine` to `qfe-infra` and kept version `0.1.0`. This is a
local build. No publication to a package index is implied.

| Use | Preferred | Compatibility |
| --- | --- | --- |
| Distribution in dependency files | `qfe-infra` from the checkout or a built wheel | Replace `personal-quant-engine` explicitly |
| Python | `from qfe_infra import Backtest` | `from quant_engine import Backtest` |
| Daily CLI | `qfe` or `python -m qfe_infra` | `python -m quant_engine` |
| Other CLIs | `python -m qfe_infra.datasets` and similar modules | `python -m quant_engine.datasets` and the original module commands |

Install in a fresh environment where possible. Both distributions would own
the same implementation files. To migrate an existing environment, record its
extras and versions, stop workers and use that environment's interpreter from
the checkout. Adjust the extras below to match your installation.

```bash
python -m pip uninstall personal-quant-engine
python -m pip install -e ".[research,ml]"
python -m pip check
qfe demo
```

- The [public namespace](../src/qfe_infra/__init__.py) loads submodules on demand
  from [one implementation](../src/quant_engine/). Types and trusted Joblib
  archives retain their `quant_engine.*` names. Keep both trees in source builds.
  Test module identity, packaged resources and CLI behavior outside the checkout.
  Import submodules explicitly, for example `from qfe_infra.strategy import Strategy`.
  Tools that only scan source directories may need the [implementation map](backtesting.md#code-map)
  to locate these dynamically resolved modules.
- Preserve the [Lab identifiers](llm_agents.md) in client configuration and tool calls.
  Generated launchers use the compatible module paths. If the Python environment
  moves, generate a new workspace for its new absolute path.
- Preserve historical names, revisions and IDs in archived results. The
  [experiment registry](../src/quant_engine/experiments/registry.py) records
  the Git revision in new declarations and checks the [Python source digest and
  dependency versions](../src/quant_engine/experiments/archive.py) on replay.
  This digest covers the implementation in `src/quant_engine`. Keep the new
  namespace limited to forwarding, CLI entry points and the offline fixture.
  A later declaration can therefore have a different ID with the same inputs.

## Replaying earlier results

Keep the original wheel or source revision, dependency versions and inputs
with each study. The distribution version alone cannot identify local builds.
Stop writers before copying a full experiment directory, including its
database and input and result tables. Inspect the copy with
`python -m qfe_infra.experiments --root "$copy" show "$id"`.

- For an exact replay use the original trusted environment on the copy.
  `python -m qfe_infra.experiments --root "$copy" replay "$id"` appends new
  attempts and compares them with the original outcomes, including failures.
  The registry rejects a changed source digest or tracked dependency version
  before adding attempts. Keep the original fingerprints intact.
- To evaluate a code change, declare the same inputs and settings in a separate
  registry. Compare input digests, trial definitions, statuses and outcome
  hashes. For portfolio replays also compare orders, fills, cash and positions.
  [Opening-price checks](backtesting.md#account-and-cost-assumptions) can
  change which orders fill in earlier multi-security studies with slippage.
- Resume a [running research mission](llm_agents.md#llm5) with its original
  environment, grants and adapter. Check expiry and outstanding effects before
  continuing. Never start a second worker to retry an unconfirmed effect.

## Scope and provenance

- Review redistribution permissions for the book reference material and adapted
  code before making the repository public. No project-wide license is selected yet.
- Keep local `code_reference/` material out of the initial upload until that review
  is complete. The engine and tests do not require it.
- Retain required third-party copyright notices. Do not apply a blanket license
  without establishing the rights to the included material.
- For [reused libraries](architecture.md#library-reuse), distinguish a dependency
  from source or examples distributed with the project. Record the upstream
  version, license and any local modifications to redistributed material.

## Files to review

- Include `src/qfe_infra/`, `src/quant_engine/`, `native/`, `tests/`, `examples/`, `docs/`, `README.md`,
  `AGENTS.md`, `pyproject.toml`, and `.gitignore`.
  Include the nonsecret `.env.example` template and packaged SQL migrations too.
- Exclude virtual environments (including `.venv.before-rename/`), generated package
  metadata, caches, credentials, and ordinary run outputs.
  Exclude all local `market_data/` content, including original provider responses
  and snapshots. Keep database dumps/backups out of Git too; custom backup/export
  locations are not automatically covered by default ignore rules. PostgreSQL
  server data is stored separately from the repository.
- The legacy `draftpaper.ipynb`, `requirements.txt`, and `code_reference/` are not
  included in the current WSL checkout. Review them separately if reintroduced;
  notebooks may contain saved outputs and extra dependencies, and the legacy
  requirements snapshot must not be presented as the engine's dependency lock.
- Do not ignore all CSV files: synthetic examples and test fixtures belong with
  the code. Real market datasets need separate size and permission reviews.
- Inspect notebooks, configuration, and metadata for secrets and personal or
  absolute local paths. Check earlier commits for sensitive content even if the
  files have since been deleted.
  A text scan is not a complete security audit.
- For [LLM agent work](llm_agents.md), keep private prompts, tool payloads,
  model responses, mission logs, checkpoints, retrieved material and account
  records out of Git. Review synthetic fixtures and redacted traces separately.
  Check client configuration, credentials and data permissions before sharing
  any research input with an external model service.

## Validation

Follow the [checkout and wheel instructions](getting_started.md) with fresh
Linux environments. Run the [standalone strategy](extensions.md) from outside
the checkout and verify the bundled demo against its ledger. Check the
[six-account study](../README.md#six-account-study) with its own extras.

For regression testing in the checkout, install the test dependencies and
the scientific stack. The `advanced` extra includes the estimators, optimization
and research libraries. Use the [CPU installation instructions](workflows.md#learning-and-stochastic-control)
if needed.

```bash
python -m pip install -e ".[advanced,database,test]"
python -m pip check
python -m pytest -q
```

Full integration coverage requires the [Julia depot](economics.md#ce1),
[CMake and a C++20 compiler](ticks.md), [Bubblewrap on Linux](isolated.md)
and a [disposable PostgreSQL database](datasets.md#tests-and-current-limitations)
named `quant_test_*`. Prepare these before running pytest. Never point integration tests at a research database. Record
missing prerequisites and skips. The offline tests use synthetic provider
responses. Keep [model-backed and native client checks](llm_agents.md#外部客户端)
separate from the Python suite.

A live download consumes provider requests. Do not publish downloaded data as
test fixtures. Review shared results for licensed data and personal paths.
Documentation changes do not create a tagged release.

Review staged files with `git diff --cached --stat` and `git diff --cached` before
committing. Ignore rules do not remove files already in Git history.
Do not publish credentials; if a secret has been exposed, revoke it rather than
relying only on deleting the current file.

## Portability and reproducibility

- Recreate virtual environments on each machine and after project-path changes.
- Use relative repository links in documentation and configurable data paths.
- Check both import names even when the outer directory changes.
- Check the [validation record](validation.md) against the current checkout.
  Record skipped integrations separately from successful tests. Automated cross-platform
  verification and a dependency lock remain pending.
- Reproduce the [Julia benchmarks](economics.md#ce1) in a clean environment.
  Check the manifest for local paths and exclude downloaded packages and compiled caches.
- Report scripted runs, model-backed evaluations and client compatibility
  separately. Include versions, budgets, failure counts and skipped paths.
- Back up private data and important experimental results separately; ignored
  files are not synchronized by Git.
