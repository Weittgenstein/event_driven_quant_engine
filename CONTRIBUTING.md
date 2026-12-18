# Contributing to QFE Infra

A useful contribution can be a minimal reproduction, a clearer assumption,
a numerical counterexample, a documentation correction or a patch. For a
new model or a change to execution semantics, describe the intended behavior
and an independent check before starting a large implementation. See the
[architecture](docs/architecture.md) and [roadmap](docs/roadmap.md).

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
4. Review the staged diff and run `git diff --cached --check`. In your
   pull request describe the change, evidence, skipped checks and any
   effect on previously recorded studies or public interfaces.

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
