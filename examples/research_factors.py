"""Compute, persist, preprocess and audit the full daily factor library."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from quant_engine.factors import FactorEngine, FactorStore, audit_factors, preprocess
from quant_engine.universe import MarketPanel
from run_factors import synthetic_panel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, help="US daily snapshot, otherwise 270 synthetic sessions")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/factors"))
    parser.add_argument("--cache-dir", type=Path, default=Path("market_data/factors"))
    parser.add_argument("--cutoffs", nargs="+", help="Check selected YYYY-MM-DD dates instead of every prefix")
    args = parser.parse_args()
    if args.snapshot:
        panel = MarketPanel.from_snapshot(args.snapshot)
    else:
        with TemporaryDirectory() as tmp:
            panel = synthetic_panel(Path(tmp), periods=270)
    engine = FactorEngine(panel)
    names = [f["name"] for f in engine.registry.catalog()]
    store = FactorStore(args.cache_dir)
    raw = store.compute(engine, names)
    processed = preprocess(raw)
    audit = audit_factors(engine, names, cutoffs=args.cutoffs, transform=preprocess)
    report = dict(created_at=datetime.now(timezone.utc).isoformat(), panel=panel.metadata,
                  cache_key=raw.attrs["cache_key"], definitions=engine.registry.catalog(),
                  preprocessing=processed.attrs["preprocessing"], rows=len(raw),
                  raw_counts=raw.count().to_dict(), processed_counts=processed.count().to_dict(),
                  audit=audit)
    destination = args.output_dir / uuid4().hex
    destination.mkdir(parents=True)
    processed.to_parquet(destination / "processed.parquet", engine="pyarrow", index=True)
    (destination / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(destination.resolve())
    print(f"{len(names)} factors, {len(audit['cutoffs'])} cutoffs, {audit['status']}")
    return {"PASS": 0, "FAIL": 1, "INCONCLUSIVE": 3}[audit["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
