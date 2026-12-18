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
