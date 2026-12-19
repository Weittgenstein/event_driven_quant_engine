"""Reconstruct the scores and account paths with the Python standard library only."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import fmean


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check(value, expected, label, tolerance=1e-10):
    if not math.isclose(float(value), expected, abs_tol=tolerance, rel_tol=0):
        raise ValueError(f"{label}: {value} != {expected}")


def read(path, n):
    with path.open(newline="") as source:
        rows = list(csv.DictReader(source))
    require(len(rows) == n, f"Incomplete {path.name}")
    return rows


def dot(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))


def optimal(weight, gross, p, cost):
    # Direct marginal utility per dollar traded, with a kink at zero trade.
    def derivative(y, sign):
        return dot(p, [(r-1-sign*cost) / (1+y*(r-1))**3 for r in gross])

    if weight <= .75 and derivative(weight, 1) <= 0 <= derivative(weight, -1):
        return weight
    sign = 1 if weight < .75 and derivative(weight, 1) > 0 else -1
    lo, hi = (weight, .75) if sign == 1 else (0., min(weight, .75))
    for _ in range(45):
        y = (lo+hi)/2
        if derivative(y, sign) > 0:
            lo = y
        else:
            hi = y
    return (lo+hi)/2


def account(rows, bars, events, probs, gross, cost, stats):
    cash = nav = 100_000.
    held = fills = 0
    costs = 0.
    errors, growth = [], []
    for row, bar, event in zip(rows, bars[1:], events, strict=True):
        require(row["close"] == event["close"] and row["next_session"] == event["news_session"]
                and row["next_session"] == bar["datetime"] and row["state"] == event["state"]
                and row["survey"] == event["survey"], "Mismatched decision or realization")
        p = probs[int(event["survey"])+1]
        check(sum(p), 1., "probability mass")
        require(min(p) > 0, "Expected positive probabilities")
        realized = gross[int(event["state"])]
        check(row["realized"], realized, "gross return")
        check(row["forecast"], dot(p, gross), "forecast")
        errors.append(abs(dot(p, gross)-realized))
        mark = float(bar["open"])
        target = float(row["target"])
        check(target, optimal(held*mark/nav, gross, p, cost), "CRRA target", 5e-5)
        # Invert the post-cost target to recover whole shares at the decision mark.
        sign = 1 if target*nav > held*mark else -1
        trade = (target*nav - held*mark) / (1+sign*cost*target)
        change = math.floor(trade/mark + 1e-9)
        require(change == int(row["change"]), "Order quantity differs from the target")
        check(row["fill"], mark*(1+sign*cost) if change else 0., "next open fill")
        friction = abs(change)*mark*cost
        check(row["slippage"], friction, "slippage")
        cash -= change*mark + friction
        held += change
        fills += int(change != 0)
        costs += friction
        require(held == int(row["shares"]) and held >= 0 and cash >= 0, "Invalid position")
        check(row["cash"], cash, "cash", 1e-6)
        updated = cash + held*mark*realized
        check(row["nav"], updated, "NAV", 1e-6)
        growth.append(updated / nav)
        nav = updated
    check(stats["final_nav"], nav, "final NAV", 1e-6)
    check(stats["slippage"], costs, "total slippage", 1e-6)
    check(stats["fills"], fills, "fills")
    check(stats["certainty_equivalent_gross"], fmean(x**-2 for x in growth)**-.5, "equivalent")
    check(stats["mae"], fmean(errors), "MAE")
    mse = fmean(e**2 for e in errors)
    check(stats["mse"], mse, "MSE", 1e-14)
    return mse


def verify(folder):
    result = json.loads((folder / "summary.json").read_text())
    require(result["states"] == ["easing", "steady", "tightening"], "Wrong state order")
    require((result["training"], result["test"]) == (240, 120), "Unexpected split")
    events = read(folder / "events.csv", 360)
    require(all(e["survey"] in ("-1", "0", "1") and e["state"] in ("0", "1", "2")
                and e["close"] < e["news_session"] for e in events), "Invalid news")
    require(all(a["news_session"] == b["close"] for a, b in zip(events, events[1:])), "Clock gap")
    train, test = events[:240], events[240:]
    require(train[-1]["close"] == result["last_training_signal"]
            and train[-1]["news_session"] == result["fit_at"] == test[0]["close"], "Invalid cutoff")
    prior = [sum(e["state"] == s for e in train)/240 for s in ("0", "1", "2")]
    cost = result["cost_bps"]/10_000
    require(0 <= cost <= .01, "Invalid cost")
    for row in result["forecasts"]["pooled"]:
        for value, expected in zip(row, prior, strict=True):
            check(value, expected, "training frequency")
    for design in ("fixed", "reset", "reverse"):
        report = result["designs"][design]
        consumption, shock = zip(*result["responses"][design], strict=True)
        marginal = [c**-3 for c in consumption]
        sdf = [m/dot(prior, marginal) for m in marginal]
        premium = prior[2]*sdf[2]
        check(report["insurance"], premium, "insurance price")
        states = [int(e["state"]) for e in test]
        check(report["euler"], fmean(sdf[s]*((s == 2)-premium) for s in states), "Euler error")
        gross = [(1+r)/report["price"] for r in shock]
        check(dot(prior, [m*r for m, r in zip(sdf, gross, strict=True)]), 1., "priced index")
        bars = read(folder / design / "INDEX.csv", 121)
        require(bars[0]["datetime"] == test[0]["close"], "Missing initial mark")
        check(bars[0]["close"], 100., "initial mark")
        for before, after, state in zip(bars[:-1], bars[1:], states, strict=True):
            check(after["open"], float(before["close"]), "overnight gap")
            check(after["close"], float(after["open"])*gross[state], "close")
        scores = {}
        for name in ("survey", "pooled"):
            ledger = read(folder / design / f"{name}.csv", 120)
            scores[name] = account(ledger, bars, test, result["forecasts"][name], gross, cost, report["rules"][name])
        check(report["paired_mse_gap"]["mean"], scores["survey"]-scores["pooled"], "paired gap", 1e-14)
    return result


def summary(result):
    """Render only after all six ledgers pass, including the last one."""
    lines = [
        "# From policy news to a portfolio",
        "",
        f"Synthetic experiment with seed {int(result['seed'])}, {result['cost_bps']:g} bp per side "
        "and USD 100,000 per account. All six ledgers passed the independent checks.",
        "",
        "## Impact of tightening and insurance pricing",
        "",
        "| Exposure | Consumption (goods) | Equity change (%) | Insurance premium | Test Euler moment |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name in ("fixed", "reset", "reverse"):
        c, r = result["responses"][name][2]
        report = result["designs"][name]
        lines.append(f"| {name} | {c:.6f} | {100*r:.5f} | {report['insurance']:.6f} | {report['euler']:.6f} |")
    lines.extend([
        "",
        "## Forecast and execution over 120 events",
        "",
        "| Exposure | Rule | MSE × 10⁶ | Fills | Slippage (USD) | Final NAV (USD) | CE gross return |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ])
    for name in ("fixed", "reset", "reverse"):
        for rule in ("pooled", "survey"):
            stats = result["designs"][name]["rules"][rule]
            lines.append(f"| {name} | {rule} | {stats['mse']*1e6:.4f} | {stats['fills']} | "
                         f"{stats['slippage']:,.2f} | {stats['final_nav']:,.2f} | "
                         f"{stats['certainty_equivalent_gross']:.7f} |")
    lines.extend([
        "",
        "The dealer prices insurance from training frequencies. The test Euler moment is the",
        "mean discounted excess payoff. CE measures the investor's one-period certainty",
        "equivalent. The simulated survey contains predictive information by construction.",
        "The audit takes the economic responses and fitted probabilities as inputs.",
    ])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(summary(verify(parser.parse_args().directory)))
