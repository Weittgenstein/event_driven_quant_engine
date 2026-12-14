"""Reproduce the Phase 14E synthetic demand IV with independent Julia demeaning."""
import json

import numpy as np
import pandas as pd

from quant_engine.economics.demand import Holding
from quant_engine.economics.julia_bridge import verify_demand


def panel():
    rng = np.random.default_rng(1415)
    rows = []
    for t, day in enumerate(pd.date_range("2020", periods=36, freq="MS", tz="UTC")):
        for j in range(28):
            supply, demand = rng.normal(size=2)
            price = 4 + .01*j + .02*t - .65*supply + .5*demand
            for i in range(2):
                log_q = 10 + .1*i + .01*j + .02*t - 1.2*price + demand + .1*rng.normal()
                rows.append(Holding(str(i), f"A{j}", day.date(), np.exp(log_q), np.exp(price),
                                    supply, day, day + pd.Timedelta(days=5), "fixture", "first"))
    return rows


if __name__ == "__main__":
    result = verify_demand(panel(), as_of="2023-01-01T00:00Z",
                           identification="Independent simulated supply moves price only")
    print(json.dumps(result, indent=2, allow_nan=False))
