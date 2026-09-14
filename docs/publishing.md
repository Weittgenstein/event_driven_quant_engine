# Pre-publication checklist

## Scope and provenance

- Review redistribution permissions for the book reference material and adapted
  code before making the repository public. No project-wide license is selected yet.
- Keep local `code_reference/` material out of the initial upload until that review
  is complete. The engine and tests do not require it.
- Retain required third-party copyright notices. Do not apply a blanket license
  without establishing the rights to the included material.

## Files to review

- Include `src/quant_engine/`, `tests/`, `examples/`, `docs/`, `README.md`,
  `pyproject.toml`, and `.gitignore`.
  Include the nonsecret `.env.example` template and packaged SQL migrations too.
- Exclude virtual environments (including `.venv.before-rename/`), generated package
  metadata, caches, credentials, and ordinary run outputs.
  Exclude all local `market_data/` content, including original provider responses
  and snapshots. Keep database dumps/backups out of Git too; custom backup/export
  locations are not automatically covered by default ignore rules. PostgreSQL
  server data is stored separately from the repository.
- Review local `draftpaper.ipynb` before sharing. It is a separate research notebook,
  uses Matplotlib beyond the engine's dependencies, and contains saved output.
  It is not required by the engine.
- Decide separately whether to include the legacy `requirements.txt` environment
  snapshot. Do not present it as the engine's dependency lock.
- Do not ignore all CSV files: synthetic examples and test fixtures belong with
  the code. Real market datasets need separate size and permission reviews.
- Inspect notebooks, configuration, and metadata for secrets and personal or
  absolute local paths. A text scan is not a complete security audit.

## Validation

Use a newly created environment and the [README](../README.md) installation steps.
Run the test suite, CLI demo, and example scripts. The buy-and-hold DEMO run should
finish at 100,798.70 with a 1.30 commission.

For data-module validation, install `.[database,test]`. Ordinary tests use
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
- Keep the import name `quant_engine` even when the outer directory changes.
- Cross-platform validation and a dependency lock remain pending.
- Back up private data and important experimental results separately; ignored
  files are not synchronized by Git.
