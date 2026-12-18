# Bar replay and the native cash account

## N1

The S6 baseline is `1fe9f75`. [Contract tests](../tests/test_bar_contract.py)
exercise the injectable Python strategy and execution generator. They observe
the published warmup prefix, FIFO submissions, split cancellations, dividend
credit, fill and status callbacks, cash reservations, closing NAV and release
of the last reservation without a synthetic session. Additional checks cover
[opening weight limits](backtesting.md#opening-position-limits) using an
independent Decimal ledger.

Keep the CSV validation rules and public events. Replace the row iterator,
queue dispatch, component wiring, matching, risk and account mutations. Keep
the daily cash account separate from margin, derivatives, paper trading and
exchange message replay. A fixed signed share instruction at a close can be
simulated in bulk. A policy reacting to fills needs the Python callback path.

Run from a checkout. The second command requires the local three-stock snapshot.

```bash
python -m examples.benchmark_bars --profile
python -m examples.benchmark_bars --profile --snapshot "$snapshot"
```

On an AMD Ryzen AI 9 HX 370 under WSL, Python 3.12.3, NumPy 2.5.3 and
pandas 3.0.6, one warmup preceded nine timed runs per dataset. These are
milliseconds, with separate medians for each stage and the whole call.
Fixture loading for the schedule, digest checks and disk export are outside
the timer. Initialization includes CSV reading and validation. The strategies
rebalance every fifth close with 50 bps adverse slippage.

| S6 input | Orders / fills | Init | Loop | Report | Total | Total p95 | Ledger SHA-256 prefix |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Synthetic, 12 stocks × 300 bars | 507 / 507 | 46.12 | 218.71 | 7.71 | 274.48 | 302.09 | `3c2492bed6c3dd12` |
| Historical, three stocks × 753 sessions, 2022–24 | 426 / 416 | 21.78 | 206.96 | 8.30 | 236.95 | 263.73 | `ccc8784d78598aed` |

One additional historical profile spent 240 ms in bar publication and
157 ms in 7,618 scalar reads over a profiled 567 ms run. Scalar reads
copied whole pandas rows. Optimize that path before attributing any speedup
to native execution. The digest covers CSV serializations of nine result
tables under these dependencies. These are replay checks on selected inputs.
