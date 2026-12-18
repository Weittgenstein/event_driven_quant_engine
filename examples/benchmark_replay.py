"""Compare fixed instructions on two backends and reconstruct the first account in Decimal."""
import argparse
from dataclasses import fields
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from qfe_infra import BacktestConfig
from qfe_infra.replay import ReplayBatch
from qfe_infra.research.demo import demo
from qfe_infra.universe import MarketPanel


def instructions(shape, every):
    # Independent of realized prices. Stagger sizes and phases between accounts.
    changes = np.zeros(shape, dtype=np.int64)
    for a, path in enumerate(changes):
        size = 1 + (a + np.arange(shape[-1])) % 7
        path[a % every::2*every] = size
        path[a % every + every::2*every] = -size
    return changes


def verify(result, panel):
    """Audit the first account on complete histories, including raw fills and corporate actions."""
    data = {field: panel.history(field, as_of=result.sessions[-1]).loc[:, list(result.symbols)].to_numpy()
            for field in ("open", "close", "div_cash", "split_factor")}
    positions = [0] * len(result.symbols)
    cash = Decimal("100000")
    commission = Decimal(0)
    book = result.ledger
    error = 0.
    for t in range(len(result.sessions)):
        nav = Decimal(0)
        for s, held in enumerate(positions):
            cash += held * Decimal(str(data["div_cash"][t, s]))
            post = held * Decimal(str(data["split_factor"][t, s]))
            if post != int(post):
                raise ArithmeticError("Fractional share")
            positions[s] = int(post)
            if t and book.status[0, t-1, s] == 1:
                qty = int(result.quantities[0, t-1, s])
                rate = Decimal("1.005") if qty > 0 else Decimal("0.995")
                price = Decimal(str(data["open"][t, s])) * rate
                fee = max(Decimal("1.30"), abs(qty) * Decimal("0.013"))
                error = max(error, abs(float(price) - book.prices[0, t-1, s]),
                            abs(float(fee) - book.fees[0, t-1, s]))
                positions[s] += qty
                cash -= qty * price + fee
                commission += fee
            nav += positions[s] * Decimal(str(data["close"][t, s]))
        if positions != book.positions[0, t].tolist():
            raise ArithmeticError(f"Position mismatch on session {t}")
        error = max(error, abs(float(cash) - book.cash[0, t]), abs(float(cash + nav) - book.nav[0, t]),
                    abs(float(commission) - book.commission[0, t]))
    if error > 1e-8:
        raise ArithmeticError(f"Ledger discrepancy {error}")
    return float(error)


def compare(python, native):
    for key in ("sources", "quantities_sha256", "config", "source_sha256"):
        if python.metadata[key] != native.metadata[key]:
            raise ValueError(f"Mismatched inputs or implementation for {key}")
    maximum = 0.
    for field in fields(python.ledger):
        left, right = (getattr(r.ledger, field.name) for r in (python, native))
        if left.dtype.kind == "f":
            np.testing.assert_allclose(left, right, rtol=0, atol=1e-8)
            maximum = max(maximum, float(np.abs(left-right).max()))
        else:
            np.testing.assert_array_equal(left, right)
    return maximum


def measure(root, panel, args):
    cfg = BacktestConfig(root, panel.symbols, alignment="strict", max_position_weight=.4,
                         slippage_bps=50)
    shape = (args.accounts, len(panel.sessions), len(cfg.symbol_list))
    signed = instructions(shape, args.every)
    libraries = {"python": None, "native": args.library}
    timings = {key: [] for key in libraries}
    sources = {s: record["sha256"] for s, record in panel.metadata["sources"].items()}
    error = 0.
    results = {}
    for i in range(args.repeats + 1):
        for key in (list(libraries) if i % 2 else reversed(libraries)):
            start = perf_counter_ns()
            engine = ReplayBatch(cfg, library=libraries[key])
            ready = perf_counter_ns()
            result = engine.run(signed)
            stop = perf_counter_ns()
            if i:
                timings[key].append([(stop - ready) / 1e6, (stop - start) / 1e6])
            if result.metadata["sources"] != sources or not panel.sessions.equals(result.sessions):
                raise ValueError("Expected the same complete snapshot throughout the run")
            results[key] = result
        error = max(error, compare(**results))

    result = results["native"]
    output = dict(shape=shape, every=args.every, repeats=args.repeats,
                  instructions=int(np.count_nonzero(signed)), fills=int((result.ledger.status == 1).sum()),
                  max_backend_error=error, first_account_decimal_error=verify(result, panel),
                  library_sha256=result.metadata["library_sha256"],
                  ledger_bytes=sum(getattr(result.ledger, f.name).nbytes for f in fields(result.ledger)))
    for key, samples in timings.items():
        (prepared, total), (_, p95) = np.percentile(samples, [50, 95], axis=0)
        output[key] = dict(prepared_ms=prepared, total_ms=total, total_p95_ms=p95,
                           cells_per_second=int(signed.size * 1000 / total))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=9)
    parser.add_argument("--accounts", type=int, default=8)
    parser.add_argument("--every", type=int, default=5)
    args = parser.parse_args()
    if min(args.repeats, args.accounts, args.every) < 1:
        parser.error("Expected positive repeats, accounts and interval")
    with TemporaryDirectory() as directory:
        root = args.snapshot or Path(directory)
        panel = MarketPanel.from_snapshot(root) if args.snapshot else demo(root, periods=300, count=12)
        print(json.dumps(measure(root, panel, args), allow_nan=False))
