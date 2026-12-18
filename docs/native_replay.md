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

## N2

Build from source on Linux using CMake 3.20+ and a C++20 compiler.

```bash
cmake -S native -B build/n -DCMAKE_BUILD_TYPE=Release
cmake --build build/n --parallel
ctest --test-dir build/n --output-on-failure
```

[ABI v1](../native/replay.h) uses synchronous row-major NumPy buffers in
native byte order. UTC nanoseconds have shape `(sessions,)`. Quotes, cash
dividends and reduced split fractions have shape `(sessions, symbols)`.
Signed share instructions have shape `(accounts, sessions, symbols)`.
The Python binding checks alignment, shape and dtype before passing addresses.
The C++ side checks sizes, values and time order. Direct C callers must supply
the stated lengths and keep the arrays alive and unmodified during each call.

Load only a trusted local build. The Linux loader uses a private temporary
copy to bind the reported SHA-256 to the loaded bytes even after an in-place
rebuild. The default Python workflow does not load or build a library.
The source package includes both C++ kernels. Wheels contain Python bindings
and require a separate library for optional acceleration.

GCC 13.3 Release on the N1 machine with fast math and contraction disabled
took 8.16 µs per validation at one session and 25.21 µs at 300 sessions
(12 symbols, 16 accounts, constant prices, no actions or orders, median
of seven groups of 500 calls including Python layout checks). Batch the
whole horizon to amortize interface costs. These timings exclude simulation.

## N3

The [CSV adapter](../src/quant_engine/data.py) prepares columns on the
aligned calendar and publishes one prefix at a time. Scalar reads index a
column directly. Windows and returned rows are independent copies.
`latest_symbol_data` materializes a snapshot on request. The undocumented
`symbol_data` iterator over future rows was removed. Python extensions
remain trusted code with access to their own process and files.

The [session driver](../src/quant_engine/backtest.py) consumes the market
event, applies opening actions, books each execution before resuming the
matcher, and drains fixed batches of signals then orders at the close.
Notifications cannot add or remove queue items. A strategy cannot inject
a nested market event. The close snapshot follows order submission.
The HFT CSV adapter still uses the same phases for intraday bars.

The two N1 ledger digests matched in full under the same environment and
nine-repeat protocol. No native library participated.

| Input | Init ms | Loop ms | Report ms | Total ms | Total p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Synthetic | 42.40 | 33.85 | 6.13 | 82.19 | 99.76 |
| Historical | 22.32 | 42.37 | 7.66 | 72.61 | 95.59 |

One intentional correction concerns gaps in a union calendar. A published
split or dividend now adjusts every earlier observed close in the requested
window, including the observation immediately before a missing session.
The missing price stays missing. See the [gap and cutoff tests](../tests/test_bar_cursor.py).

## N4

The Python [account](../src/quant_engine/portfolio.py) keeps each order's
latest immutable update and a separate index of active symbols. An update
must identify the submitted order before it can release cash. The
[matcher](../src/quant_engine/execution.py) produces one outcome at a time.
Existing directional and target strategies retain their sizing rules.
A Python strategy can also call `self.emit_shares(symbol, change)` during
a trading close. Use a nonzero signed integer. A positive value can add
to a position, a negative value can sell part of it. One active order per
symbol is allowed. Turnover-constrained rebalances require target weights.

The [C++ account](../native/replay.cpp) checks fixed signed instructions
in symbol order and reserves funded purchases at the close. At the next
open it credits dividends on prior shares, applies exact split ratios,
cancels split orders and checks the remaining orders sequentially. Slippage
changes cash. NAV always uses the same opening marks during that sequence.
A missing bar permits carry valuation only. A market order fills in full
or terminates. The last close releases all remaining reservations.

[Independent checks](../tests/test_native_account.py) cover funding, sell fees,
common marks after a partial sale, a split releasing cash for an earlier order,
gaps, odd-lot exits, fractional shares, overflow and signed callback parity.
The S5 historical [Decimal check](../examples/open_limits.py) still produced
422 and 416 fills at 0 and 50 bps with maximum absolute cash or NAV error
below USD 4.52e-10. Both complete N1 table digests were unchanged.
