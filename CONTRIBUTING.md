# Contributing to QFE Infra

A useful contribution can be a minimal reproduction, a clearer assumption,
a numerical counterexample, a documentation correction or a patch. For a
new model or a change to execution semantics, describe the intended behavior
and an independent check before starting a large implementation. See the
[architecture](docs/architecture.md) and [roadmap](docs/roadmap.md).

Read [how decisions are made](GOVERNANCE.md) and the
[code of conduct](CODE_OF_CONDUCT.md). Independent reviews are welcome
even if you do not plan to submit code.

## Report a problem

Include the revision or wheel version, Python and OS versions, relevant
dependencies, a small synthetic input, the command, and expected and observed
results. For a model discrepancy, state the data available at decision time,
units, benchmark and tolerance. Use the [security policy](SECURITY.md) for
sensitive reports.

Keep real prices, filings, API responses, account records, model weights,
private prompts and credentials out of issues, logs, patches and tests.
Check rights to any third-party material. Cite references and identify
copied or adapted code with its license and any required notices.

## Propose a model

Open a model proposal issue with the question, references, assumptions,
input timing and units, and the smallest independent calculation that could
disprove the implementation. Identify the reusable interface and the
parameters or fitted state that stay in a [user project](docs/architecture.md#infrastructure-and-user-projects).

For example, consider a proposed order arrival model with a baseline rate
of 2 events per second. Each arrival adds 0.5 events per second to the rate,
with a one-second half-life. After one observed arrival at second 1, the
rate at second 2 should be 2.25 events per second. Check it to an absolute
tolerance of `1e-12` in those units. Appending an arrival at second 3 must
leave the earlier result unchanged. This synthetic check tests timing and
decay. Claims about actual order flow need a separate empirical test.

For a new model family, update the [model index](docs/models.md) and link
the [evidence](docs/research_evidence.md) to its data, tests and limitations.

## AI-assisted contributions

Review generated code, references and numerical claims yourself. Describe
material assistance and what you verified in the pull request. Keep private
inputs out of prompts sent to external services. Only the human author can
make their [DCO certification](#sign-your-contributions).

## Develop and verify

1. Follow the [editable installation and initial tests](README.md#contributing).
   If you plan to submit changes from a fork, clone your fork and use the
   upstream repository as the pull request target. Create a topic branch
   from the target revision and install any [additional dependencies](docs/configuration.md#choose-resources-by-task)
   your change needs.
2. Add a focused test or a reproducible documentation example. Compare
   model results with an independent formula, reference implementation or
   ledger. Preserve timing, units and the distinction between forecasts,
   pricing and investment decisions. Label synthetic and historical results.
3. Run the relevant tests. For a change to the installed interface, run
   `qfe demo` and [check its ledger](docs/getting_started.md#verify-a-replay).
   For changes that affect users, update the [release notes](CHANGELOG.md)
   with compatibility or migration details where applicable. Follow the
   [full validation guide](docs/publishing.md#validation) for wider changes.
   Database tests require a disposable `quant_test_*` database.
4. Review the staged diff and run `git diff --cached --check`. Sign your
   own commits as described below, push the topic branch to your fork or
   authorized remote and open a pull request against `main`. Describe the
   change, evidence, skipped checks and any effect on previously recorded
   studies or public interfaces. Address review comments and CI failures.

## Sign your contributions

We accept contributions under [Apache-2.0](LICENSE). Section 5 covers
intentional submissions for inclusion. Read the
[Developer Certificate of Origin 1.1](https://developercertificate.org/)
before contributing. Check that you have the right to submit the work,
including any work done for an employer or university.

Each new commit in a pull request, including a merge commit on the branch,
requires its author's `Signed-off-by` trailer. If you can make the DCO
certification, check your Git author and committer identity and use
`git commit -s`. Your name and email address will be part of the public
history. Configure a suitable public address before committing. Sign only
for yourself. A sign-off records your certification. It does not transfer
copyright or cryptographically verify your identity.

For a clone of the upstream repository the usual target is `origin/main`.
If `origin` is your fork, use the current upstream target branch in the
last command, such as `upstream/main`.

```bash
git diff --cached --check
git commit -s -m "Test the next-open execution rule"
python tools/check_dco.py origin/main HEAD
```

## Review sign-offs

Use a complete local Git history and the checker from the trusted target
branch. Pass the actual target and contributor tips, for example
`python tools/check_dco.py main topic`. Use the contributor's branch tip
even when the hosting service also provides a temporary merge commit.
The check covers commits reachable from the second tip and absent from
the first. It leaves earlier history alone.

The final trailer block follows a blank line and contains one
`Key: value` per line. The sign-off must match the commit author's
original name and email. Exit code 0 means all commits match, 1 identifies
commits with missing or incorrect sign-offs, and 2 reports an empty or
unverifiable range. Ask the original author to correct missing sign-offs.
Review provenance and third-party notices separately before merging.
