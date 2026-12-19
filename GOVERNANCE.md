# QFE Infra governance

QFE Infra is a founder-led project. **Weittgenstein** is the founder and
current sole maintainer. The maintainer sets the roadmap, decides what to
merge and takes responsibility for releases.

## Who can contribute

Anyone can propose a model, submit a patch, reproduce a result or challenge
an assumption. A domain reviewer can assess a derivation, data convention or
benchmark without repository write access. State what you reviewed, what
you checked independently and any relevant collaboration or conflict.

We credit implementation through Git history and record independent checks
in the issue or pull request. Ask before naming a reviewer in documentation.
Cite the original research separately. A contribution does not imply
endorsement by a contributor's institution.

Contributors who have maintained a component or reviewed changes over time
can propose a wider role in an issue. Describe the scope and evidence of
past work. The founder records appointments and changes of responsibility
here. Review roles carry no automatic merge, publishing or account access.

## How we decide

1. For a new model, a change to execution semantics or a public API break,
   discuss the proposed behavior and an independent test in an issue.
   See the [model proposal example](CONTRIBUTING.md#propose-a-model).
   Small corrections can go straight to a pull request.
2. Use a topic branch and a pull request into `main`, including for the
   maintainer's changes. Resolve review threads and pass author sign-off,
   core tests and distribution checks before merging. With one maintainer,
   the required approval count is zero. The maintainer reviews the diff
   and the evidence and decides whether to merge.
3. For disputed results, record the competing assumptions and the smallest
   calculation or dataset that distinguishes them. The maintainer explains
   the decision and remaining uncertainty in the issue or pull request.
   New evidence can reopen the discussion.
4. Merging a change leaves publication to a separate
   [release decision](docs/publishing.md#manage-versions-and-release-notes).

Follow the [code of conduct](CODE_OF_CONDUCT.md). Report suspected
vulnerabilities through the [private reporting process](SECURITY.md).

## Maintaining the branch rules

The [ruleset](.github/main-rules.json) records the settings for `main`.
GitHub enforces them on the server. Editing this file alone does not
change the repository settings. Force pushes and deletion are blocked.
The pull request must be up to date with `main`. Required checks come
from GitHub Actions. Changing a job name or Python matrix also changes
the check names. Coordinate any transition with the maintainer and
verify the [active rules](https://github.com/Weittgenstein/qfe-infra/rules)
before retiring a required job.
