"""Reconcile synthetic accounts and optionally audit a local SEC archive offline."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4

from qfe_infra.corporate.accounting import benchmark, require_balanced, snapshot
from qfe_infra.corporate.analysis import analyze
from qfe_infra.corporate.filings import audit, collect
from qfe_infra.fundamentals import fingerprint


def _analysis(rows, cutoff, issuers, tax):
    return dict(nonfinancial=issuers, tax_rate=tax,
                scenarios=[dict(operating_cash_fraction=fraction,
                                quarters=analyze(rows, cutoff, nonfinancial=issuers,
                                                 tax_rate=tax, operating_cash_fraction=fraction))
                           for fraction in (0., 1.)])


def study():
    opening, first, amended = benchmark()
    early = snapshot([opening, first, amended], amended.published_at)
    late = snapshot([opening, first, amended], amended.known_at)
    if early != [opening, first] or late != [opening, amended]:
        raise ValueError("Unexpected amendment visibility")
    return dict(unit="USD", versions=[row.record() for row in (opening, first, amended)],
                checks={row.filing_id: require_balanced(row, opening) for row in (first, amended)},
                snapshots=[dict(as_of=stamp.isoformat(), filings=[s.filing_id for s in rows],
                                analysis=_analysis(rows, stamp, ["PLANT"], 0.),
                                sha256=fingerprint(rows))
                           for stamp, rows in ((amended.published_at, early), (amended.known_at, late))])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/issuer-accounts"))
    parser.add_argument("--sec-root", type=Path, help="Study five archived Company Facts requests under this directory")
    parser.add_argument("--as-of", action="append", help="SEC cutoff with timezone, repeatable")
    args = parser.parse_args()
    report = dict(synthetic=study())
    if args.as_of and args.sec_root is None:
        parser.error("--as-of requires --sec-root")
    if args.sec_root is not None:
        records = collect(args.sec_root)
        dates = args.as_of or ["2023-07-02T00:00Z", "2025-03-31T23:59:59Z"]
        reports = [audit(records, stamp) for stamp in dates]
        for item in reports:
            item["analysis"] = _analysis([d.account for d in records], item["as_of"],
                                         ["AAPL", "AMZN", "MSFT", "XOM"], .21)
        selected = {(item["symbol"], item["accession"]) for report_at in reports for item in report_at["checks"]}
        source = [d.record() for d in records if (d.account.symbol, d.account.filing_id) in selected]
        data = json.dumps(source, indent=2, allow_nan=False).encode()
        report["sec"] = dict(clock="SEC filing day end in New York", cutoffs=reports,
                             filings_sha256=sha256(data).hexdigest())
    output = args.output_dir / uuid4().hex
    output.mkdir(parents=True)
    if args.sec_root is not None:
        (output / "filings.json").write_bytes(data)
    path = output / "summary.json"
    path.write_text(json.dumps(report, indent=2, allow_nan=False))
    print(path)


if __name__ == "__main__":
    main()
