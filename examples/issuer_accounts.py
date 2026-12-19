"""Reconcile two versions of a synthetic issuer's financial statements offline."""
import argparse
import json
from pathlib import Path
from uuid import uuid4

from qfe_infra.corporate.accounting import benchmark, require_balanced, snapshot
from qfe_infra.fundamentals import fingerprint


def study():
    opening, first, amended = benchmark()
    early = snapshot([opening, first, amended], amended.published_at)
    late = snapshot([opening, first, amended], amended.known_at)
    if early != [opening, first] or late != [opening, amended]:
        raise ValueError("Unexpected amendment visibility")
    return dict(unit="USD", versions=[row.record() for row in (opening, first, amended)],
                checks={row.filing_id: require_balanced(row, opening) for row in (first, amended)},
                snapshots=[dict(as_of=stamp.isoformat(), filings=[s.filing_id for s in rows],
                                sha256=fingerprint(rows))
                           for stamp, rows in ((amended.published_at, early), (amended.known_at, late))])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/issuer-accounts"))
    args = parser.parse_args()
    report = dict(synthetic=study())
    output = args.output_dir / uuid4().hex
    output.mkdir(parents=True)
    path = output / "summary.json"
    path.write_text(json.dumps(report, indent=2, allow_nan=False))
    print(path)


if __name__ == "__main__":
    main()
