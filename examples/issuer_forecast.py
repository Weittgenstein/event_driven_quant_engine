"""Compare quarterly cash flow forecasts on frozen first releases."""
import argparse
from dataclasses import asdict
from datetime import date
import json
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd

from qfe_infra.corporate.accounting import Account
from qfe_infra.corporate.forecast import Plan, study
from qfe_infra.corporate.projection import Drivers, project
from qfe_infra.economics.product_market import bertrand


def operations(t, deviation):
    """One product of issuer B, two rival products. Demand and costs are observable in this experiment."""
    population = [9000, 9500, 10200, 12000][t % 4] * 1.005**t
    costs = [1.1, 1.3, 1.2 + float(deviation[1])]
    market = bertrand([2.1, 1.8, 1.95 + deviation[0]], costs, ["A", "A", "B"], 1.25)
    volume = float(population * market["share"][2])
    price = float(market["price"][2])
    return Drivers(price, volume, costs[2], 450, round(.12 * price * volume),
                   120, round(.03 * price * volume), 100, .25)


def synthetic(quarters=48, seed=31):
    rng = np.random.default_rng(seed)
    deviation = np.zeros(2)
    p = Account("B", "opening", 2011, 4, date(2011, 12, 31), "2012-01-15T12:00Z", "2012-01-15T12:00Z",
                cash=10000, assets=19600, current_assets=10600, equipment=9000, liabilities=0,
                equity=19600, retained_earnings=0, short_debt=0, long_debt=0, current_liabilities=0)
    rows, plans = [], {}
    for t in range(quarters):
        deviation = .65 * deviation + rng.normal(0., [.17, .08])
        result, = project(p, [operations(t, deviation)])
        stamp = pd.Timestamp(result.period_end, tz="UTC") + pd.Timedelta(days=35)
        # Only the market with the realized innovation supplies simulated history.
        p = Account(**dict(asdict(result), filing_id=f"B-{t}", published_at=stamp, available_at=stamp))
        rows.append(p)
        # Mean-reverting primitives. Never substitute subsequently realized innovations.
        future = tuple(operations(t+h, deviation * .65**h) for h in range(1, 5))
        plans[p.symbol, p.ordinal] = Plan(stamp.isoformat(), future)
    return rows, plans


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Local market_data root with archived SEC Company Facts")
    parser.add_argument("--as-of", default="2026-01-01T00:00Z")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/issuer-forecast"))
    args = parser.parse_args()
    if args.archive:
        from qfe_infra.corporate.filings import history
        rows, plans = history(args.archive), None
    else:
        rows, plans = synthetic()
    result = study(rows, args.as_of, plans=plans)
    result["source"] = "archived" if args.archive else "synthetic"
    output = args.output_dir / uuid4().hex
    output.mkdir(parents=True)
    for key in ("forecasts", "targets", "exclusions"):
        (output / f"{key}.json").write_text(json.dumps(result.pop(key), indent=2, allow_nan=False))
    path = output / "summary.json"
    path.write_text(json.dumps(result, indent=2, allow_nan=False))
    print(path)


if __name__ == "__main__":
    main()
