"""Offline snapshot diagnostics, optional AAPL FY2023 and Q1 GDP joins, measured scale run."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from tempfile import mkdtemp, TemporaryDirectory
from time import perf_counter
import tracemalloc

import pandas as pd

from quant_engine import Backtest, BacktestConfig
from quant_engine.comparison.audit import reconcile
from quant_engine.datasets.history import SecurityHistory
from quant_engine.datasets.macro import fred, vintage
from quant_engine.datasets.providers.sec import fiscal_year, shares
from quant_engine.datasets.providers.public import read_archive
from quant_engine.factors import FactorEngine
from quant_engine.fundamentals import attach_statements
from quant_engine.research import forward_returns
from quant_engine.universe import MarketPanel


def measure(function, *args):
    tracemalloc.start()
    start = perf_counter()
    try:
        data = function(*args)
        return dict(data, seconds=perf_counter() - start, peak_traced_bytes=tracemalloc.get_traced_memory()[1])
    finally:
        tracemalloc.stop()


def features(panel):
    factors = FactorEngine(panel).compute(["MOM_20", "VOL_20"], eligible_only=False)
    labels = forward_returns(panel, (5,))
    if not factors.index.equals(labels.index):
        raise ValueError("Misaligned features and labels")
    return factors.join(labels.rename(columns={5: "forward_5"}))


def scaled(snapshot, copies):
    # Replication is a computational stress test only. Never use clones for statistics.
    reference = MarketPanel.from_snapshot(snapshot)
    with TemporaryDirectory() as temp:
        symbols = []
        for symbol in reference.symbols:
            raw = (snapshot / f"{symbol}.csv").read_bytes()
            if sha256(raw).hexdigest() != reference.metadata["sources"][symbol]["sha256"]:
                raise ValueError("Source changed")
            for i in range(copies):
                name = f"S{len(symbols)}"
                symbols.append(name)
                (Path(temp) / f"{name}.csv").write_bytes(raw)
        panel = MarketPanel.from_csv(temp, symbols, sessions=reference.sessions)
        table = features(panel)
        if len(table) != len(reference.sessions) * len(symbols):
            raise ValueError("Scale grid mismatch")
        return dict(copies=copies, replicated_symbols=len(symbols), rows=len(table),
                    complete=int(table.notna().all(axis=1).sum()))


def diagnostics(snapshot, root, sec, gdp):
    panel = MarketPanel.from_snapshot(snapshot)
    days = panel.sessions
    sources = dict(panel.metadata["sources"])
    observed = panel.history("observed", as_of=days[-1])
    result = Backtest(BacktestConfig(snapshot, panel.symbols, alignment="union",
                                     sessions=tuple(days))).simulate_trading()
    ledger = reconcile(result, panel)
    if not ledger.index.equals(days):
        raise ValueError("Ledger does not span expected sessions")
    table = features(panel)
    if sec:
        if "AAPL" not in panel.symbols or int(read_archive(sec, "sec")[1]["cik"]) != 320193:
            raise ValueError("Expected AAPL snapshot and matching SEC archive")
        ends = [date.fromisoformat(d) for d in ("2022-12-31", "2023-04-01", "2023-07-01", "2023-09-30")]
        rows, trace = fiscal_year(sec, "AAPL", 2023, date(2022, 9, 25), ends)
        sources["sec_archive"] = trace[0]["archive"]
        (root / "filings.json").write_text(json.dumps(trace, indent=2))
        history = SecurityHistory(shares(sec, "AAPL"))
        enriched = history.enrich(attach_statements(panel, rows).panel)
        table = table.join(enriched.to_long(as_of=days[-1])[["market_cap", "pe_ttm", "price_to_book"]])
    if gdp:
        records = fred(gdp, "billion USD SAAR")
        if not any(r.period == date(2023, 1, 1) for r in records) or {r.series for r in records} != {"GDP"}:
            raise ValueError("Expected GDP archive")
        sources["gdp_archive"] = records[0].source
        # Use the UTC session label as a conservative cutoff before the US open.
        known = [vintage(records, day).get(("GDP", date(2023, 1, 1))) for day in days]
        table["gdp_q1_2023"] = pd.Series([r.value if r else None for r in known], index=days).reindex(
            table.index.get_level_values("datetime")).to_numpy()
    ledger.to_csv(root / "ledger.csv")
    table.to_csv(root / "study.csv")
    paired = table[["MOM_20", "forward_5"]].dropna()
    summary = {}
    for symbol, values in paired.groupby(level="symbol"):
        summary[symbol] = dict(pairs=len(values), mean_5_session_return=float(values.forward_5.mean()))
    return dict(vendor=panel.metadata["vendor"], sources=sources, start=str(days[0]), end=str(days[-1]),
                sessions=len(days), symbols=list(panel.symbols), rows=len(table),
                missing_bars=(~observed).sum().to_dict(), coverage=observed.mean().to_dict(),
                missing=table.isna().sum().to_dict(), descriptive=summary,
                fills=len(result.fills), action_count=len(result.corporate_actions),
                max_equity_error=float(ledger.equity_error.abs().max()),
                stale_sessions=int(ledger.stale_value.ne(0).sum()),
                limitation="Selected survivors. Overlapping labels. No population or alpha inference.")


def study(snapshot, output, copies=1, sec=None, gdp=None):
    if type(copies) is not int or copies < 1:
        raise ValueError("Expected positive copies")
    output.mkdir(parents=True, exist_ok=True)
    root = Path(mkdtemp(dir=output))
    report = dict(study=measure(diagnostics, snapshot, root, sec, gdp),
                  scale=measure(scaled, snapshot, copies))
    path = root / "study.json"
    path.write_text(json.dumps(report, indent=2, allow_nan=False))
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--output", type=Path, default=Path("outputs/data_study"))
    parser.add_argument("--copies", type=int, default=1)
    parser.add_argument("--sec", type=Path)
    parser.add_argument("--gdp", type=Path)
    print(study(**vars(parser.parse_args())))
