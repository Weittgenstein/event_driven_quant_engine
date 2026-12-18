# Pre-publication checklist

## Project identity

Use **QFE Infra** for the project and **Quantitative Finance & Economics Infrastructure**
for the full name. S2 changed the display name. S2.5 changed the distribution
from `personal-quant-engine` to `qfe-infra`. The historical tag `v0.1.0`
identifies the initial implementation in `f500387`. Keep that tag intact.
See the [release candidate](#release-candidate) for the current version.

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

[Apache-2.0](../LICENSE) covers the original QFE Infra code, documentation,
examples and synthetic fixtures in this distribution. The license and
[notice](../NOTICE.md) travel with the source archive and wheel. Keep them
together when redistributing the package. Follow section 4 of the license
for modified versions and attribution. The inventory below describes the
current snapshot. External data, weights, publications and dependencies
remain subject to their own terms.

Use the [contribution guide](../CONTRIBUTING.md) to check the origin and
DCO sign-off of new contributions. [CITATION.cff](../CITATION.cff) provides
a suggested academic citation. Citation is voluntary.

| Material | Evidence and scope | Disposition for a public release |
| --- | --- | --- |
| Daily bar engine | [N1–N7](native_replay.md) replaced the early replay internals. The [initial migration](migration.md) documents the origins of the API. | Keep attribution and exclude companion files. The [source comparison](#daily-engine-comparison) closes the engineering review of this component. |
| Literature evidence | The [v2 cards](literature.md#文献与版本) contain original summaries, bibliographic metadata and locators. The excerpt fields are empty. | Preserve the references. Keep prior studies with their original revision. The new cards, plans and citations have different digests. |
| Market facts and results | The [three-security example](historical_universe.md#真实样本的依据和边界) records selected public facts. The [AAPL ledger](tiingo.md#august-2020-aapl-reconciliation) reads prices from the user's verified snapshot. Its tests use fictitious prices. | Exclude provider archives, account journals and research snapshots. Check [data terms](tiingo.md#licensing-and-verification) before storing inputs or sharing [research results](research_evidence.md). |
| Synthetic fixtures | The ten DEMO bars date to `f500387`. The packaged copy arrived in `970f52d`. The instrument and futures JSON examples label their inputs synthetic. | Include the reviewed examples and test fixtures. Review new files individually. |
| Numerical references and native code | [QuantEcon comparisons](economics.md#ce2) reproduce parameters and numerical benchmarks. The C++20 [tick and replay modules](../native/CMakeLists.txt) use project headers and the standard library. | Retain method citations. No upstream source tree was identified in these components. Check any future copied source and required notices separately. |

### Daily engine comparison

The initial commit `f500387` names *Successful Algorithmic Trading* by
Michael Halls-Moore. The locally supplied book and 44 companion Python
files (37 distinct by content) were available after S6. No edition number
or explicit redistribution terms for the code were found in those materials.
The comparison was local. Neither the book nor the scripts are build inputs.

- Compared the initial tree, S6 at `1fe9f75` and the replacement through
  `ac3b0de`. The scan covered tracked Python files, including early examples,
  strategies, performance metrics, parameter searches and tests. No complete
  file matched by bytes and no complete function or class matched by Python
  syntax tree with source positions omitted in any of those revisions.
- Longest contiguous matches of Python names, operators, numeric tokens
  and strings were 40, 39 and 18 tokens respectively. The S6 match involved
  strategy and portfolio construction. The later match consists of NumPy
  and pandas imports and the Sharpe function signature. Remaining matching
  statements include invoking strategy and snapshot callbacks and setting
  up account fields through the compatibility methods.
- The replacement follows the [replay contract](native_replay.md#n1).
  Preserve the public interfaces and attribution. No companion file is
  proposed for redistribution. This review concerns the current source,
  without changing earlier commits or the original tag. Similarity checks
  describe observed matches and cannot establish authorship or license terms.

### Dependency scope

[Python dependencies](../pyproject.toml) are installed separately. The
[Julia manifest](../src/quant_engine/economics/julia/Manifest.toml) includes
22 entries. The five external packages pinned by tree hash are JSON 1.12.2,
Parsers 3.0.0, PrecompileTools 1.3.4, Preferences 1.6.1 and StructUtils 2.11.1.
Their installed license files contain MIT terms. The distributions contain
the manifest and project Julia sources. Bundling dependency source, wheels,
native libraries or a Julia depot would require a separate inventory.

## Files to review

- Include `src/qfe_infra/`, `src/quant_engine/`, `native/`, `tests/`, `examples/`, `docs/`, `README.md`,
  `AGENTS.md`, `pyproject.toml`, `.gitignore`, `LICENSE`, `NOTICE.md`, `MANIFEST.in`,
  `CITATION.cff`, `CONTRIBUTING.md`, `SECURITY.md`, `tools/check_dco.py`
  and `tools/check_release.py` in the source distribution.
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

## Release candidate

The first planned QFE Infra release is `0.2.0`. The local candidate
`0.2.0rc1` is available from source. No package index, public tag or hosted
release is assumed.

1. Keep [package metadata](../pyproject.toml), [replay version](../src/quant_engine/_version.py)
   and [software citation](../CITATION.cff) in sync. Validate the citation
   against the [CFF 1.2.0 schema](https://github.com/citation-file-format/citation-file-format/blob/1.2.0/schema.json).
   Only add a release date or DOI once it exists.
2. Review the [source inventory](#scope-and-provenance), run the
   [regression checks](#validation) and [build from the committed revision](#check-a-local-build).
   Record the commit, environment, SHA-256 digests and any untested paths.
3. For an evaluation, provide the checked wheel, matching source archive,
   digests and [first-run instructions](getting_started.md#evaluate-a-candidate).
   Keep confidential research and provider inputs separate. Collect
   reproducible discrepancies before choosing the final release commit.
4. Before making an existing repository public, review the [historical
   path findings](validation.md#s6-source-and-distribution-checks) and
   earlier versions of third-party material. The package checks cover
   one snapshot. Verify that evaluators can reach a [private security
   contact](../SECURITY.md) and that maintainers can [check sign-offs](../CONTRIBUTING.md#review-sign-offs).
5. For a final version, update all version references, repeat validation
   and rebuild. Publishing a repository, creating a tag and uploading
   packages are separate maintainer decisions.

## Check a local build

Use a trusted checkout with Git and Python 3.11 or later. Install
`setuptools>=77.0.3` in the active environment. This checker calls the
build backend directly. An isolated pip build may have installed its
own copy in a temporary environment.

Run from the checkout after committing all intended source changes.
The [checker](../tools/check_release.py) uses the tracked snapshot at
`HEAD` and ignores staged, unstaged and untracked changes. Use a fresh path.

```bash
work=$(mktemp -d)
python tools/check_release.py "$work/dist" > "$work/build.json"
cat "$work/build.json"
python -m venv "$work/installed"
"$work/installed/bin/python" -m pip install "$work"/dist/*.whl
"$work/installed/bin/python" -m pip check
(cd "$work" && installed/bin/qfe demo)
```

The checker rejects unrecognized paths and compares every tracked file
with the source distribution. It verifies the SPDX license expression,
the two license file entries and their bytes under `.dist-info/licenses/`.
It compares package bytes, metadata and wheel RECORD hashes, then requires
byte-identical wheels from the snapshot and the unpacked source distribution
under one toolchain.
It uses the commit timestamp for `SOURCE_DATE_EPOCH`. Source archive hashes
can change on rebuild. The JSON identifies the particular files checked.
Review contents separately for sensitive material and applicable terms.
The command creates no tag and performs no upload.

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
If a secret has been exposed, revoke it immediately. Removing a file leaves
previous commits intact.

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
