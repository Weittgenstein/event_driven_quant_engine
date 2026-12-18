# Reporting a security issue

Please report suspected vulnerabilities privately. Examples include a
tool escaping its granted directory, an agent reading a sealed holdout,
a bypass of order limits, or a credential appearing in logs.

## Contact

Use **Report a vulnerability** on the repository's
[Security page](https://github.com/Weittgenstein/qfe-infra/security)
when that option is available. If it is unavailable, ask the maintainer
Weittgenstein through your existing contact channel for a private way to
share the report. If you have no private contact, use a repository issue
only to request a private channel. Omit all vulnerability details.

Never post an exploit, a token, an account identifier or unredacted logs
in an issue or pull request. If a credential was exposed, revoke or rotate
it through the provider promptly.

## What to include privately

- Identify the affected commit or package version, operating system,
  Python version and relevant optional components.
- Describe the expected boundary, observed behavior and potential impact.
- Provide minimal steps using synthetic inputs and a disposable local
  environment. Redact private paths and secrets. Do not test against other
  users' systems, live brokers or real accounts.

Reports are assessed against the current development branch and release
candidate. There is no maintenance commitment for historical tags. Please
coordinate disclosure with the maintainer while a fix is being evaluated.
