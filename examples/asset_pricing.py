"""Estimate factor prices, test spanning and score a frozen SDF on later returns."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from quant_engine.asset_pricing.study import run_study, save_study
from quant_engine.universe import MarketPanel


def demo():
    """A traded two-factor economy with known unconditional and conditional prices."""
    rng = np.random.default_rng(1201)
    days = pd.bdate_range("2018", periods=1200, tz="UTC", name="datetime")
    symbols = [f"S{i:02d}" for i in range(16)]
    state = pd.DataFrame({"state": rng.normal(size=len(days))}, index=days)
    means = {"market": .001, "spread": -.0005}
    slopes = {"market": .004, "spread": -.002}
    conditional = np.outer(state.state.shift(1, fill_value=0), list(slopes.values()))
    factors = pd.DataFrame(conditional + list(means.values()) + rng.normal(0, .009, (len(days), 2)),
                           days, list(means))
    beta = rng.normal(size=(2, len(symbols)))
    noise = rng.normal(0, .003, (len(days), len(symbols)))
    returns = pd.DataFrame(factors.to_numpy() @ beta + noise, days, symbols)
    source = dict(kind="synthetic", seed=1201, true_premia=means, true_state_slopes=slopes)
    return returns, factors, state, source, days


def snapshot(args):
    if not args.benchmark or not args.holdout or args.cash_return is None:
        raise ValueError("Snapshots require --benchmark, --holdout and --cash-return per session")
    panel = MarketPanel.from_snapshot(args.snapshot)
    if not set(args.benchmark).issubset(panel.symbols):
        raise ValueError("Benchmark missing from snapshot")
    # Raw close-to-close returns include prior-share dividends and split corrections.
    r = panel.history("returns", as_of=args.as_of or panel.sessions[-1]).iloc[1:]
    r = r - args.cash_return
    source = dict(kind="snapshot", cash_return=args.cash_return, panel=panel.metadata)
    return r.drop(columns=args.benchmark), r[args.benchmark], None, source, panel.sessions[1:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--benchmark", nargs="+", help="Traded benchmark symbols in a snapshot")
    parser.add_argument("--cash-return", type=float, help="Assumed constant single-session cash return")
    parser.add_argument("--holdout", nargs="+")
    parser.add_argument("--train-end")
    parser.add_argument("--as-of")
    parser.add_argument("--lags", type=int, default=5)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--window", type=int, default=126)
    mode.add_argument("--moments-only", action="store_true", help="Run only spanning and SDF tests")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/asset_pricing"))
    args = parser.parse_args()
    try:
        if args.snapshot:
            returns, factors, states, source, calendar = snapshot(args)
        else:
            if args.benchmark or args.cash_return is not None:
                raise ValueError("Benchmark and cash-return options require a snapshot")
            returns, factors, states, source, calendar = demo()
        if len(returns) < 2:
            raise ValueError("Insufficient return history")
        study = run_study(
            returns, factors, train_end=args.train_end or calendar[int(len(calendar) * .7) - 1],
            holdout=args.holdout or list(returns.columns[-4:]), lags=args.lags, as_of=args.as_of,
            window=None if args.moments_only else args.window,
            states=None if args.moments_only else states,
        )
        study.summary["source"] = source
        destination = save_study(study, args.output_dir)
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
    print((destination / "summary.json").resolve())


if __name__ == "__main__":
    main()
