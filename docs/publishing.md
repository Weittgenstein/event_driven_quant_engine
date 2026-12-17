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

Run validation in Bash from the repository root.
For a clean-install check, use a newly created Linux virtual environment and the
[README](../README.md) installation steps. Do not reuse a Windows virtual environment.
Run the test suite, CLI demo, and example scripts. The buy-and-hold DEMO run should
finish at 100,798.70 with a 1.30 commission.

For the complete Python suite, install `.[database,econometrics,ml,test]`. Ordinary tests use
synthetic provider responses and need no live credentials. PostgreSQL integration
tests are opt-in: use only a separate disposable database named with the
`quant_test_` prefix, following [the data guide](datasets.md). Never use the
research database for integration tests.

A live download is an explicit account check that consumes provider requests,
not a default test requirement. Do not publish downloaded data as test fixtures.
Review shared results for licensed data and personal paths. Keep release claims
consistent across documents; documentation updates alone do not change the
package version or create a new tagged release.

Review staged files with `git diff --cached --stat` and `git diff --cached` before
committing. Ignore rules do not remove files already in Git history.
Do not publish credentials; if a secret has been exposed, revoke it rather than
relying only on deleting the current file.

## Portability and reproducibility

- Recreate virtual environments on each machine and after project-path changes.
- Use relative repository links in documentation and configurable data paths.
- Check both import names even when the outer directory changes.
- Check the [validation record](roadmap.md#validation) against the current checkout.
  Record skipped integrations separately from successful tests. Automated cross-platform
  verification and a dependency lock remain pending.
- When the [Julia integration](roadmap.md#computational-economics-with-julia)
  lands, test the Python entry points without Julia and reproduce the Julia
  benchmarks in a clean project environment. Check the manifest for local
  paths and keep downloaded packages and compiled caches out of the release.
- When the [LLM integrations](roadmap.md#llm-agent-engineering) land, repeat
  the offline checks without provider credentials or external clients. Report
  scripted tests, model-backed evaluations and client compatibility separately.
  Include versions, budgets, failure counts and skipped paths with benchmark results.
- Back up private data and important experimental results separately; ignored
  files are not synchronized by Git.
