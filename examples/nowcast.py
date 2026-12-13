"""Reproduce a mixed-frequency study offline with synthetic or archived FRED vintages."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from quant_engine.datasets.macro import Observation
from quant_engine.economics.study import END, SPEC, TARGET, UNITS, archived_gdp, save_gdp_study


def demo():
    rng = np.random.default_rng(1401)
    months = pd.period_range("2014-06", "2024-12", freq="M")
    factor = rng.normal(size=len(months))
    for i in range(1, len(months)):
        factor[i] += .6 * factor[i-1]
    rows = []

    def publish(name, period, value, lag):
        stamp = (period + 1).start_time.tz_localize("UTC") + pd.Timedelta(days=lag)
        for version, amount in enumerate([value, value + rng.normal(0, .2)]):
            clock = stamp + pd.Timedelta(days=30 * version)
            rows.append(Observation(name, period.start_time.date(), amount, UNITS[name], clock,
                                    clock, clock, str(version), "synthetic"))

    for name, lag in zip(SPEC["monthly"], (15, 6)):
        levels = 100 * np.exp(np.cumsum(.002 + .01*(factor + rng.normal(size=len(months)))))
        for month, level in zip(months, levels):
            publish(name, month, level, lag)
    for q, values in zip(months[1::3].asfreq("Q"), factor[1:].reshape(-1, 3)):
        publish(TARGET, q, 2 + 3*values.mean() + rng.normal(), 25)
    return rows, dict(kind="synthetic", seed=1401)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fred", nargs=3, type=Path, metavar=("GDP_GROWTH", "INDPRO", "PAYEMS"))
    parser.add_argument("--as-of", default=END)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/nowcast"))
    args = parser.parse_args()
    try:
        rows, source = archived_gdp(args.fred, args.as_of) if args.fred else demo()
        path = save_gdp_study(rows, source, args.output_dir, as_of=args.as_of)
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
    print((path / "summary.json").resolve())


if __name__ == "__main__":
    main()
