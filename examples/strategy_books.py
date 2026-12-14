"""Compare frozen and adaptive strategy budgets, with and without shared commissions."""
import argparse
import json
from pathlib import Path
from uuid import uuid4

import numpy as np

from quant_engine.accounts.equity import Policy
from quant_engine.accounts.sleeves import CAPITAL, FEES, journal, metrics, replay, synthetic


def study(root):
    root.mkdir(parents=True)
    pairs = []
    for seed in range(21401, 21417):
        tape = synthetic(seed)
        row = {"seed": seed}
        for policy, label in ((FEES, "paid"), (Policy(), "free")):
            for rule in ("fixed", "minimum"):
                run = replay(tape, lambda ctx: rule, policy=policy)
                row[f"{label}_{rule}"] = metrics(run)
                if seed == 21401:
                    (root/f"{label}_{rule}.json").write_text(json.dumps(journal(run), allow_nan=False))
            row[label+"_difference"] = row[label+"_minimum"]["nav"]-row[label+"_fixed"]["nav"]
        pairs.append(row)
    delta = np.array([r["paid_difference"] for r in pairs])
    summary = dict(sample="synthetic USD cents", capital=CAPITAL*100, pairs=pairs,
                   mean_paired_difference=delta.mean(), path_se=delta.std(ddof=1)/np.sqrt(len(delta)))
    path = root/"summary.json"
    path.write_text(json.dumps(summary, indent=2, allow_nan=False))
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/strategy-books"))
    print(study(parser.parse_args().output_dir/uuid4().hex).resolve())
