# Tiingo EOD ingestion

The Tiingo adapter downloads US-listed tickers sequentially, preserves the
original successful HTTP response bodies, validates raw OHLCV, and imports prices
and reported dividends and splits into PostgreSQL. It does not modify the backtest loop.

## Prerequisites and credentials

Install the project's `database` extra and initialize its schema as described in
[the database guide](datasets.md). The HTTP adapter uses Python's standard library;
no Tiingo SDK or additional HTTP dependency is required.

Create the project environment first using the [README](../README.md). Provision
the database and login role before running these one-time setup commands in
WSL Bash, from the project root:

```bash
cd /home/linwei/projects/event_driven_quant_engine
.venv/bin/python -m pip install -e ".[database,test]"
.venv/bin/python -m quant_engine.datasets check
.venv/bin/python -m quant_engine.datasets migrate
```

Proceed only after each command succeeds. `migrate` creates the schema and tables,
not the database or role. Run it again when new migrations are added. `seed-demo`
is optional and not required before downloading real data.

## Download and import

From the project root, run in WSL Bash:

```bash
.venv/bin/python -m quant_engine.datasets fetch-tiingo --symbol AAPL --start 2024-01-02 --end 2024-01-31
```

This is an example request, not a guaranteed result or investment recommendation.
The command asks for the database password and Tiingo API token without echoing
them. Do not paste either into chat. Alternatively, securely supply
`QUANT_DB_PASSWORD` and `TIINGO_API_TOKEN` through the process environment.
The project does not automatically read `.env` files.

The database connection is checked before API requests are made.
Run `datasets migrate` to apply `002_corporate_actions.sql` before importing.

## Incremental updates

Use `update-tiingo` for a list of symbols on one exchange. Run the database
migrations first. Preview the plan with a read-only query. This mode creates
no files, requires no provider token and makes no HTTP requests.

```bash
.venv/bin/python -m quant_engine.datasets update-tiingo --exchange XNAS --symbols AAPL MSFT --start 2024-01-02 --end 2024-01-31 --dry-run
```

Choose the budget and spacing for your account before running the download.
These example values are local controls, independent of provider quotas.

```bash
.venv/bin/python -m quant_engine.datasets update-tiingo --exchange XNAS --symbols AAPL MSFT --start 2024-01-02 --end 2024-01-31 --max-requests 10 --min-interval 2
```

- Dates are inclusive. Omitting `--end` selects yesterday in New York. Keep the
  same start to repair internal gaps and extend the tail on subsequent runs.
- The planner compares stored TIINGO dates with the shared XNYS calendar.
  Consecutive missing sessions form a request range even across weekends.
  An empty symbol starts with the entire expected session range. Existing
  sessions are skipped, including dates with corporate actions. Existing
  unexpected dates are flagged and left intact.
- Each range uses a metadata request and a price request. `minimum_requests`
  estimates the cost of completing the plan without retries. The default
  interval between HTTP starts is one second. The optional per-run budget
  includes retries. A range needs at least two remaining requests to start.
  HTTP 401, 403 or 429, exhausted budget and storage failures stop the run.
  A symbol or exchange mismatch prevents insertion. Other data errors are
  isolated to that range. A partial response is saved and rechecked for gaps.
- The command prints JSON and maintains a separate report under
  `<archive-dir>/updates/<id>.json` for each non-preview run. This includes
  per-range status, successful batch IDs, archive paths and request counts.
  On interruption the last checkpoint may still show `running`. Rerun the
  command to plan from committed rows. Never edit the report to resume.
- Exit 0 indicates a successful preview or complete run, 1 a stopped run or
  setup failure, 2 invalid syntax and 3 unresolved gaps, failed ranges or
  unexpected dates. Check listing dates, suspensions and provider coverage
  before retrying persistent gaps. The command never synthesizes bars.

## Export and replay

A successful result includes the ticker, canonical exchange code, batch ID,
inserted/unchanged counts, and the local archive directory. Use the **returned**
exchange code when exporting, for example if the command returned `XNAS`:

```bash
.venv/bin/python -m quant_engine.datasets export --vendor TIINGO --exchange XNAS --symbols AAPL --start 2024-01-02 --end 2024-01-31 --output-dir market_data/snapshots
```

After export succeeds, copy its printed directory and paste it at this prompt:

```bash
read -r -p "Paste the exported snapshot directory (without surrounding quotes): " snapshot_path
.venv/bin/python -m quant_engine --csv-dir "$snapshot_path" --symbols AAPL --strategy buyhold --output-dir outputs
```

Use the actual path, not the literal text `SNAPSHOT_DIRECTORY`.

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
bounds, and invalid volume fail validation. After ingestion, run the
[daily session check](datasets.md#daily-session-validation) to detect gaps.
Downloads do not run this check automatically.

JSON numbers are decoded directly to Decimal, then validated using the database
module's precision rules. Raw OHLCV goes into `daily_price`; adjusted OHLCV remains
in the original response and is not substituted for execution prices.

Every returned bar must include valid `divCash` and `splitFactor` fields.
The importer stores each event day with its raw bar in a single transaction.
The result includes `action_days` and `inserted_action_days`. A split and dividend
on the same date count as one day. The archive retains the provider fields.

Inspect stored events for the requested interval with the returned exchange code.

```bash
.venv/bin/python -m quant_engine.datasets actions --vendor TIINGO --exchange XNAS --symbols AAPL --start 2024-01-02 --end 2024-01-31
```

The command reports decimal strings and the original price batch ID. A symbol
with prices and no reported events returns an empty list. A symbol with no
prices fails the query. Calendar validation can run across events. Snapshot
export requires `--include-actions` for intervals containing stored events.
Use this option to preserve the event fields through [replay](../README.md#daily-dividends-and-splits).

```bash
.venv/bin/python -m quant_engine.datasets export --vendor TIINGO --exchange XNAS --symbols AAPL --start 2024-01-02 --end 2024-01-31 --include-actions --validate
```

Neither check establishes that the provider reported every event.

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

New attempts record `imported` or `failed`. Older archives marked
`rejected_corporate_actions` are not automatically imported by the migration.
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
local verification step performed with your own token. The WSL verification on
2026-09-18 ran synthetic provider tests; it did not make a live Tiingo request.

## August 2020 AAPL reconciliation

The optional [verification script](../examples/verify_aapl.py) reads a format-2
snapshot without credentials or a database. To reproduce with an authorized
Tiingo download, use a migrated research database and run the following commands.
The first command uses provider quota. Skip it if the interval is already stored.

```bash
.venv/bin/python -m quant_engine.datasets fetch-tiingo --symbol AAPL --start 2020-08-03 --end 2020-08-31
snapshot=$(.venv/bin/python -m quant_engine.datasets export --vendor TIINGO --exchange XNAS --symbols AAPL --start 2020-08-03 --end 2020-08-31 --include-actions --validate) &&
.venv/bin/python examples/verify_aapl.py "$snapshot"
```

The script checks the CSV hash, all 21 sessions, one entry, both event dates,
daily cash, share counts, marked equity and cumulative return. It writes
`reconciliation.json` alongside the backtest results. The reference ledger
assumes $100,000 starting cash, 100 shares bought at $436.53 on August 4,
a $1.30 fee, $82 credited on August 7 and 400 shares after the August 31 split.
At $129.04 per share the expected final equity is $108,043.70.
Intermediate market prices come from the snapshot itself. This check validates
accounting and does not independently certify every quote.

The initial offline check used the five-session Tiingo example in
[Figure 25](https://jfedweb.org/issues/AFE/open/AFE2022.pdf#page=94)
and a separate full-month reconstruction. The latter retained those first five
sessions and used a [public AAPL series](https://gist.github.com/mthang1801/36bc95e37b7813ab1e8a480fd695b1ce)
for the remaining sessions. Before August 31, split-adjusted prices were
multiplied by four and volume divided by four, with prices rounded to cents.
The dividend amount and split were checked against
[Apple's history](https://investor.apple.com/dividend-history/default.aspx).
These offline checks did not exercise Tiingo authentication or the live API.
