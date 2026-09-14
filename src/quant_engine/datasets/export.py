"""Write a new CSV snapshot; never modify an existing snapshot or fill missing bars."""

import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import mkdtemp


def export_snapshot(store, output_dir, *, vendor, exchange, tickers, start, end):
    tickers = tuple(tickers)
    records = store.query(vendor=vendor, exchange=exchange, tickers=tickers, start=start, end=end)
    root = Path(output_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    # A crashed write remains visibly incomplete. Publish via directory rename only at the end.
    staging = Path(mkdtemp(prefix=".incomplete-", dir=root))
    manifest = {
        "format_version": 1, "created_at": datetime.now(timezone.utc).isoformat(),
        "vendor": vendor, "exchange": exchange, "price_basis": "raw", "currency": "USD",
        "requested_start": start.isoformat(), "requested_end": end.isoformat(),
        "date_semantics": "UTC midnight is a trading-date label, not an exchange timestamp",
        "calendar_validation": "not performed; rows are not forward-filled",
        "files": {},
    }
    for ticker, rows in records.items():
        path = staging / f"{ticker}.csv"
        with path.open("x", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(["datetime", "open", "high", "low", "close", "volume"])
            for row in rows:
                writer.writerow([row[0].isoformat() + "T00:00:00Z", *row[1:6]])
        manifest["files"][path.name] = {
            "sha256": sha256(path.read_bytes()).hexdigest(), "rows": len(rows),
            "first_session": rows[0][0].isoformat(), "last_session": rows[-1][0].isoformat(),
            "batch_ids": sorted({str(row[6]) for row in rows}),
            "exchange_timezone": rows[0][7],
        }
    (staging / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    destination = root / ("snapshot-" + staging.name.removeprefix(".incomplete-"))
    if destination.exists():
        raise FileExistsError("Snapshot destination already exists")
    staging.rename(destination)
    return destination
