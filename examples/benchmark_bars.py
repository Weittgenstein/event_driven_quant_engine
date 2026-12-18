"""Measure complete callback replays. Exclude fixture and schedule generation."""
import argparse
import cProfile
from hashlib import sha256
import json
from pathlib import Path
import pstats
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from qfe_infra import Backtest, BacktestConfig
from qfe_infra.research.demo import demo
from qfe_infra.strategies import PeriodicTargetStrategy
from qfe_infra.universe import MarketPanel


def workload(root, panel):
    days = panel.sessions
    symbols = sorted(panel.symbols)
    weights = (.395, .395, .10) if len(symbols) == 3 else (.5 / len(symbols),) * len(symbols)
    schedule = {str(day.date()): {s: weights[(i + j) % len(weights)] for j, s in enumerate(symbols)}
                for i, day in enumerate(days[:-1:5])}
    config = BacktestConfig(root, symbols, max_position_weight=.4, slippage_bps=50)

    def run():
        start = perf_counter_ns()
        engine = Backtest(config, strategy=PeriodicTargetStrategy, strat_params_dict={"schedule": schedule})
        ready = perf_counter_ns()
        engine._run_backtest()
        finished = perf_counter_ns()
        result = engine._output_performance()
        stop = perf_counter_ns()
        return result, np.array([ready-start, finished-ready, stop-finished, stop-start]) / 1e6

    return run


def digest(result):
    h = sha256()
    for name in ("orders", "fills", "signals", "order_updates", "positions", "equity",
                 "rebalances", "corporate_actions", "session_status"):
        h.update(getattr(result, name).to_csv().encode())
    return h.hexdigest()


def measure(run, repeats, profile):
    result, _ = run()
    expected = digest(result)
    samples = []
    for _ in range(repeats):
        current, elapsed = run()
        if digest(current) != expected:
            raise ArithmeticError("Replay changed across repetitions")
        samples.append(elapsed)
    print(json.dumps(dict(ledger=expected, **result.metadata["counts"], repeats=repeats,
                          median_ms=dict(zip(("init", "loop", "report", "total"), map(median, zip(*samples)))),
                          p95_ms=np.percentile(samples, 95, axis=0)[-1])))
    if profile:
        profiler = cProfile.Profile()
        profiler.runcall(run)
        pstats.Stats(profiler).strip_dirs().sort_stats("cumulative").print_stats(22)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--repeats", type=int, default=9)
    parser.add_argument("--profile", action="store_true")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("Expected positive repeats")
    with TemporaryDirectory() as directory:
        path = args.snapshot or Path(directory)
        panel = MarketPanel.from_snapshot(path) if args.snapshot else demo(path, count=12, periods=300)
        measure(workload(path, panel), args.repeats, args.profile)
