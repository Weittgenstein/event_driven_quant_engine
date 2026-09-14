# Tiingo EOD ingestion

The Tiingo adapter downloads **one US-listed ticker per command**, preserves the
original successful HTTP response bodies, validates raw OHLCV, and imports an
action-free interval into PostgreSQL. It does not modify the backtest loop.

## Prerequisites and credentials

Install the project's `database` extra and initialize its schema as described in
[the database guide](datasets.md). The HTTP adapter uses Python's standard library;
no Tiingo SDK or additional HTTP dependency is required.

Create the project environment first using the [README](../README.md). Provision
the database and login role before running these one-time setup commands in
Windows PowerShell, from the project root:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[database,test]"
.\.venv\Scripts\python.exe -m quant_engine.datasets check
.\.venv\Scripts\python.exe -m quant_engine.datasets migrate
```

Proceed only after each command succeeds. `migrate` creates the schema and tables,
not the database or role. Run it again when new migrations are added. `seed-demo`
is optional and not required before downloading real data.

## Download and import

From the project root, run in Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m quant_engine.datasets fetch-tiingo --symbol AAPL --start 2024-01-02 --end 2024-01-31
```

This is an example request, not a guaranteed result or investment recommendation.
The command asks for the database password and Tiingo API token without echoing
them. Do not paste either into chat. Alternatively, securely supply
`QUANT_DB_PASSWORD` and `TIINGO_API_TOKEN` through the process environment.
The project does not automatically read `.env` files.

On WSL/Linux, replace the interpreter path with `.venv/bin/python`.
The database connection is checked before API requests are made.
No new schema migration is required beyond `001_initial.sql`.

## Export and replay

A successful result includes the ticker, canonical exchange code, batch ID,
inserted/unchanged counts, and the local archive directory. Use the **returned**
exchange code when exporting, for example if the command returned `XNAS`:

```powershell
.\.venv\Scripts\python.exe -m quant_engine.datasets export --vendor TIINGO --exchange XNAS --symbols AAPL --start 2024-01-02 --end 2024-01-31 --output-dir market_data/snapshots
```

After export succeeds, copy its printed directory and paste it at this prompt:

```powershell
$snapshotPath = Read-Host "Paste the exported snapshot directory (without surrounding quotes)"
.\.venv\Scripts\python.exe -m quant_engine --csv-dir "$snapshotPath" --symbols AAPL --strategy buyhold --output-dir outputs
```

Use the actual path, not the literal text `SNAPSHOT_DIRECTORY`. In WSL/Linux Bash,
run earlier Python commands using `.venv/bin/python`; replace the PowerShell
prompt and replay commands with:

```bash
read -r -p "Paste the exported snapshot directory (without surrounding quotes): " snapshot_path
.venv/bin/python -m quant_engine --csv-dir "$snapshot_path" --symbols AAPL --strategy buyhold --output-dir outputs
```

Replay needs neither the database nor the API. Reuse the snapshot for other
strategies or parameters. Export another range if it is already stored; download
only when additional data is needed. Identical reimports do not duplicate price
rows, but still consume API requests and create new successful audit batches.

Unlike DEMO, real market data has no fixed expected final equity. The `Saved to:`
line identifies the new result directory. Check `orders.csv` and `fills.csv` for
next-bar execution and fees, `positions.csv` for holdings, and `equity.csv` for
cash plus marked holdings equaling total equity. `summary.json` records the
configuration and metrics. Open positions are valued at the last close, not
automatically sold; ending profit may include unrealized gains or losses.

## Provider contract

The implementation follows Tiingo's official
[authentication](https://www.tiingo.com/documentation/general/connecting) and
[EOD](https://www.tiingo.com/documentation/end-of-day) documentation.

- The token is sent only in the HTTPS `Authorization: Token ...` header, never
  in the URL. Redirects are rejected to avoid forwarding credentials.
- Two successful requests are normally needed: ticker metadata and daily prices.
- Requests have a 20-second timeout and a 20 MiB response limit.
- Connection errors and HTTP 5xx errors receive at most three attempts, with
  one- and two-second backoff. HTTP 429 stops immediately; it is not retried.
- Authentication/permission errors stop immediately. Error response bodies and
  request headers are not archived or printed.
- This CLI does not coordinate quota across processes or track account-wide
  hourly/daily/monthly usage. Run small requests sequentially and observe your
  [account limits](https://www.tiingo.com/about/pricing); do not launch bulk loops.
- Lowercase metadata tickers are compared case-insensitively to the requested
  uppercase ticker. Symbol punctuation is not silently rewritten.
- The initial exchange allowlist maps NASDAQ to XNAS, NYSE to XNYS, NYSE ARCA to
  ARCX, and NYSE MKT/NYSE AMERICAN/AMEX to XASE. Unknown exchange codes fail closed.
  This is a limited US/USD mapping, not a worldwide security master.

## Dates, prices, and corporate actions

Dates must be a date-only value or a UTC-midnight label returned by the EOD API.
They are not converted to New York local time, which would shift midnight to
the previous calendar date. Ambiguous/nonmidnight labels fail instead of being guessed.

The requested start/end dates are inclusive. The end must precede the current
New York date to avoid ingesting today's unfinished EOD values. Out-of-range
records, empty responses, missing required fields, duplicate dates, invalid OHLC
bounds, and invalid volume fail validation. Missing sessions and exchange-calendar
completeness are not checked in this version.

JSON numbers are decoded directly to Decimal, then validated using the database
module's precision rules. Raw OHLCV goes into `daily_price`; adjusted OHLCV remains
in the original response and is not substituted for execution prices.

Every returned bar must include valid `divCash` and `splitFactor` fields.
If any dividend is nonzero or any split factor differs from one, the **whole
interval is rejected before database ingestion**. Its responses and the action
summary remain archived. Choose a genuinely action-free interval or implement
corporate-action accounting; do not drop individual event rows to bypass the check.

This check concerns reported events in the returned rows only. It does not prove
the provider returned every session/event. Independently importing disjoint ranges
does not establish that the gap between them is safe to backtest. The generic
exporter and backtest engine do not perform provider-aware corporate-action checks.
There is intentionally no unsafe override flag in the Tiingo import command.

## Archives and provenance

Each attempt uses a new UUID directory under `market_data/raw/tiingo/`:

```text
<download-id>/
  metadata.json
  prices.json
  manifest.json
```

Available successful response bodies are preserved byte-for-byte, including
adjusted fields and corporate-action fields. A failed request may leave only the
metadata response. The manifest records safe request scope, response hashes,
status, and the successful database batch ID where available.

Statuses include `imported`, `rejected_corporate_actions`, and `failed`.
An interrupted attempt may have no manifest. No raw exception text, authorization
headers, or credentials are written to the manifest.

Each successful database batch's `source_label` includes the download ID and price
response hash, linking it to the archive. The batch's existing `content_sha256`
still hashes normalized bars. Retain archives separately from Git for auditability.

Database commits and filesystem writes are not a distributed transaction.
If final manifest writing fails after a database commit, reconcile using the batch's
source label. Repeating the same import is safe for price rows but consumes API
requests and creates another audit batch. Changed historical values are rejected;
automatic revisions/upserts are not implemented.

## Licensing and verification

Tiingo data is subject to your account's license. Do not publish real response
bodies, snapshots, or credentials to GitHub; the default `market_data/` directory
is ignored. If overriding archive/output paths, ensure those paths are also ignored.
Tests use entirely synthetic response bodies, not downloaded licensed data.

Automated tests exercise fake HTTP responses and a separate PostgreSQL integration
database. Successful tests do **not** verify a particular account's token, subscription
permissions, or live response availability. The first real request is an explicit
local verification step performed with your own token.
