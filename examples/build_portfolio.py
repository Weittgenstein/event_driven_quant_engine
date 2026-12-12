"""Build daily long-only targets from synthetic close-time factors."""

from pathlib import Path
from tempfile import TemporaryDirectory

from run_factors import synthetic_panel

from quant_engine.allocation import score_factors, top_k_weights
from quant_engine.factors import FactorEngine


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        panel = synthetic_panel(Path(directory))
    day = panel.sessions[-1]
    weights = {"MOM_20": 2, "VOL_20": -1, "REV_5": 1}
    raw = FactorEngine(panel).compute(list(weights), as_of=day, eligible_only=False)
    eligible = panel.to_long(as_of=day)["eligible"]
    scores = score_factors(raw, weights=weights, min_factors=2, eligible=eligible)
    targets = top_k_weights(scores.score, 2, cash_reserve=.1, max_weight=.5)
    latest = scores.join(targets).loc[day]
    print(f"Targets at {day.date()} close")
    print(latest.to_string())
    print(f"Cash: {1 - latest.target_weight.sum():.2%}")
