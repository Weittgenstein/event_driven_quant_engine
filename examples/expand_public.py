"""Reuse and audit a fixed FRED vintage window and five SEC issuers. Offline by default."""
import argparse
from dataclasses import asdict
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from uuid import uuid4

import pandas as pd

from quant_engine.datasets.macro import fred, vintage
from quant_engine.datasets.providers.public import archive, read_archive
from quant_engine.datasets.providers.sec import fiscal_year
from quant_engine.fundamentals import write_statements

ISSUERS = {"AAPL": 320193, "MSFT": 789019, "AMZN": 1018724, "JPM": 19617, "XOM": 34088}
UNITS = {
    "A191RL1Q225SBEA": "percent q/q SAAR", "INDPRO": "SA index", "PAYEMS": "SA thousands",
    "UNRATE": "SA percent", "CPIAUCSL": "SA index", "PCEPI": "SA chain index",
    "PCEC96": "chained billion USD SAAR", "DSPIC96": "chained billion USD SAAR",
    "PSAVERT": "percent SAAR", "FEDFUNDS": "percent", "MORTGAGE30US": "percent",
    "DGS2": "percent", "DGS10": "percent",
}
EARLY = "2023-07-02T00:00Z"
END = "2025-03-31T23:59:59Z"


def requests():
    for series in UNITS:
        start = "2022-01-01" if series in {"DGS2", "DGS10"} else "2010-01-01"
        yield series, "fred", dict(series_id=series, observation_start=start, observation_end="2024-12-31",
                                   realtime_start=start, realtime_end=END[:10])
    for symbol, cik in ISSUERS.items():
        yield symbol, "sec", {"cik": str(cik)}


def locate(root):
    """Select exact request matches only. Never choose a revision by directory order."""
    found = {}
    plan = list(requests())
    for folder in ("105", "economic", "expansion/macro_sec"):
        for item in (root / folder).glob("*-*/manifest.json"):
            meta = json.loads(item.read_text())
            for key, provider, params in plan:
                if meta.get("provider") == provider and meta.get("params") == params:
                    if key in found:
                        raise ValueError(f"Ambiguous archives for {key}")
                    read_archive(item.parent, provider)
                    found[key] = item.parent
    return found, [job for job in plan if job[0] not in found]


def acquire(root, missing, budget):
    if not 0 <= len(missing) <= budget:
        raise ValueError(f"{len(missing)} missing archives exceed request budget {budget}")
    for index, (_, provider, params) in enumerate(missing):
        if index:
            sleep(1)
        archive(root / "expansion/macro_sec", provider, params)


def macro_audit(rows):
    early = vintage(rows, EARLY)
    final = vintage(rows, END)
    # Independent selection from the bounded intervals, without any later observations.
    cutoff = pd.Timestamp(EARLY)
    visible = [r for r in rows if r.known <= cutoff and
               (r.valid_until is None or cutoff < r.valid_until)]
    if not final or not early or len(visible) != len(early) or set(visible) != set(early.values()):
        raise ValueError("Missing or inconsistent early/late vintages")
    return dict(versions=len(rows), periods=len({r.period for r in rows}),
                early=len(early), final=len(final), missing_final=sum(r.value is None for r in final.values()),
                changed=sum(k in final and r.value != final[k].value for k, r in early.items()))


def calendar(symbol, year):
    if symbol == "AAPL":
        # FY2020–24 only. Apple's extra FY2023 week was in Q1.
        anchor = date(year, 9, 30)
        end = anchor - timedelta(days=(anchor.weekday() - 5) % 7)
        start = end + timedelta(days=1, weeks=-53 if year == 2023 else -52)
        return start, [end - timedelta(weeks=13*i) for i in (3, 2, 1, 0)]
    if symbol == "MSFT":
        return date(year-1, 7, 1), [date(year-1, 9, 30), date(year-1, 12, 31),
                                   date(year, 3, 31), date(year, 6, 30)]
    return date(year, 1, 1), [date(year, m, d) for m, d in ((3, 31), (6, 30), (9, 30), (12, 31))]


def checked_flows(rows, trace):
    if [r.quarter for r in rows] != [1, 2, 3, 4] or [t["accession"] for t in trace] != [r.filing_id for r in rows]:
        raise ValueError("Expected four uniquely matched quarterly reports")
    checks = []
    for field, annual in trace[-1]["ytd"].items():
        values = [getattr(r, field) for r in rows]
        if None in values:
            continue
        if sum(Decimal(str(v)) for v in values) != Decimal(annual):
            raise ValueError("Annual flow mismatch")
        checks.append(field)
    if not checks:
        raise ValueError("No complete annual flows")
    return checks


def audit(root, paths, output):
    output.mkdir(parents=True, exist_ok=True)
    summary = dict(early=EARLY, as_of=END, archives={}, series={}, years=[])
    observations, statements, filings = [], [], []
    for key, provider, params in requests():
        path = paths[key]
        meta, data = read_archive(path, provider)
        if meta["params"] != params or (provider == "sec" and int(data["cik"]) != ISSUERS[key]):
            raise ValueError(f"Wrong request or issuer for {key}")
        summary["archives"][key] = dict(path=str(path.relative_to(root)), provider=provider, params=params,
                                        sha256=meta["sha256"], ingested_at=meta["ingested_at"])
        if provider == "fred":
            rows = fred(path, UNITS[key])
            summary["series"][key] = macro_audit(rows)
            observations.extend(asdict(r) for r in rows)
            continue
        for year in range(2020, 2025):
            item = dict(symbol=key, year=year)
            try:
                rows, trace = fiscal_year(path, key, year, *calendar(key, year))
                item["checked_flows"] = checked_flows(rows, trace)
            except ValueError as exc:
                item["rejected"] = str(exc)
            else:
                statements.extend(rows)
                filings.extend(trace)
            summary["years"].append(item)

    with TemporaryDirectory(dir=output) as tmp:
        stage = Path(tmp) / "report"
        stage.mkdir()
        pd.DataFrame(observations).to_parquet(stage / "vintages.parquet", index=False)
        write_statements(statements, stage / "statements.csv")
        (stage / "filings.json").write_text(json.dumps(filings, indent=2))
        summary.update(versions=len(observations), statements=len(statements),
                       rejected_years=sum("rejected" in y for y in summary["years"]),
                       files={f.name: sha256(f.read_bytes()).hexdigest() for f in sorted(stage.iterdir())})
        (stage / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False))
        return stage.rename(output / uuid4().hex) / "summary.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("market_data"))
    parser.add_argument("--output", type=Path, default=Path("outputs/expansion/macro_sec/audit"))
    parser.add_argument("--max-requests", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    paths, missing = locate(args.root)
    if args.dry_run:
        print(json.dumps(dict(reused=sorted(paths), missing=missing, requests=len(missing))))
        return
    acquire(args.root, missing, args.max_requests)
    if missing:
        paths, _ = locate(args.root)
    print(audit(args.root, paths, args.output))


if __name__ == "__main__":
    main()
