"""Optional financial inputs shared by the research and forecast demos."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from quant_engine.fundamentals import Statement, attach_statements, read_statements


def demo_statements(symbols):
    rng = np.random.default_rng(91)
    for symbol in symbols:
        for q in pd.period_range("2019Q3", "2023Q1", freq="Q"):
            end = q.end_time.normalize()
            published = end.tz_localize("UTC") + pd.Timedelta(days=35, hours=22)
            revenue = rng.uniform(80, 120) * 1e6
            income = revenue * rng.uniform(-.02, .18)
            assets = rng.uniform(200, 400) * 1e6
            liabilities = assets * rng.uniform(.25, .65)
            row = Statement(symbol, f"{symbol}-{q}", q.year, q.quarter, end.date(),
                            published, published + pd.Timedelta(hours=3), revenue, income,
                            income + rng.uniform(1, 8) * 1e6, revenue * .03, assets,
                            liabilities, assets - liabilities)
            yield row
            if str(q) == "2022Q2":
                revision = published + pd.Timedelta(days=110)
                yield replace(row, filing_id=row.filing_id + "-R", published_at=revision,
                              available_at=revision, net_income=income * .8)


def add_options(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--demo-statements", action="store_true")
    group.add_argument("--statements", type=Path, help="Normalized quarterly CSV for the snapshot")
    parser.add_argument("--max-age-days", type=int, default=180)


def enrich(panel, args, parser):
    if args.demo_statements and args.snapshot:
        parser.error("Use synthetic statements with synthetic prices only")
    if args.statements and not args.snapshot:
        parser.error("Provide --snapshot for a real statement CSV")
    if not (args.demo_statements or args.statements):
        return None
    rows = read_statements(args.statements) if args.statements else demo_statements(panel.symbols)
    result = attach_statements(panel, rows, max_age_days=args.max_age_days)
    print(result.audit.status.value_counts().to_string())
    return result
