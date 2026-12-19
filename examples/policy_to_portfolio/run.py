"""Policy news, household exposure and a simulated investment account."""
import argparse
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
from uuid import uuid4

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from qfe_infra import Backtest, BacktestConfig
from qfe_infra.control import Limits, solve_costs
from qfe_infra.econometrics import block_mean_interval
from qfe_infra.strategy import Strategy

STATES = ("easing", "steady", "tightening")
TRAIN, TEST = 240, 120
CAPITAL, GAMMA, CAP = 100_000., 3., .75

# CE12 first-period (aggregate consumption in goods, equity price / steady price - 1).
# Each experiment starts at steady state. Keep the three exposure designs paired.
REFERENCE = {
    "fixed": [(0.901856378528599, .00384967710894846), (.9, 0.), (0.898149693631532, -.00383593440026719)],
    "reset": [(0.901905323789050, .00383399157210040), (.9, 0.), (0.898100649709397, -.00382031856675058)],
    "reverse": [(0.901806446114966, .00386568522885167), (.9, 0.), (0.898199728487326, -.00385186799610615)],
}


def impacts(depot=None):
    if depot is None:
        return REFERENCE, {"source": "CE12 reference"}
    from qfe_infra.economics.macro_finance import macro_finance_study

    report, tables = macro_finance_study(depot=depot)
    paths = tables["paths"]
    rows = {}
    for design in REFERENCE:
        rows[design] = [paths.loc[(design, s, 1), ["consumption", "equity_return"]].tolist()
                        for s in STATES]
        np.testing.assert_allclose(rows[design], REFERENCE[design], rtol=0, atol=1e-10)
    return rows, {"source": "CE12 recomputed", "julia": report["julia"],
                  "snapshot": report["snapshot_sha256"], "sources": report["source_sha256"]}


def events(seed, n=TRAIN + TEST):
    """One private survey reading per close, policy news arrives after the following open."""
    signals, shocks = np.random.SeedSequence(seed).spawn(2)
    survey = np.random.default_rng(signals).integers(-1, 2, n)
    u = np.random.default_rng(shocks).random(n)
    # P(easing | z) = .30 - .12 z, P(steady | z) = .40.
    state = (u >= .30 - .12*survey).astype(int) + (u >= .70 - .12*survey)
    dates = pd.bdate_range("2000-01-03", periods=len(state)+1, tz="UTC", name="close")
    return pd.DataFrame({"survey": survey, "state": state, "news_session": dates[1:]}, index=dates[:-1])


def fit(training, as_of):
    """Only matured outcomes enter the fit. Freeze the three possible survey forecasts."""
    if not ((training.news_session > training.index) & (training.news_session <= as_of)).all():
        raise ValueError("Expected mature policy outcomes after each survey")
    y = training.state.to_numpy()
    if set(y) != {0, 1, 2}:
        raise ValueError("All policy states must occur before the cutoff")
    estimator = LogisticRegression().fit(training[["survey"]], y)
    grid = pd.DataFrame({"survey": [-1, 0, 1]})
    pooled = np.bincount(y) / len(y)
    return {"pooled": np.tile(pooled, (3, 1)), "survey": estimator.predict_proba(grid)}


class Allocation(Strategy):
    """The callback receives a dated survey, never the upcoming event state."""
    def __init__(self, bars, events, *, observations, bands):
        super().__init__(bars, events)
        self.observations, self.bands = observations, bands
        self.cash = CAPITAL
        self.decisions = []

    def on_fill(self, fill):
        super().on_fill(fill)
        signed = fill.quantity if fill.direction == "BUY" else -fill.quantity
        self.cash -= signed * fill.fill_price + fill.commission

    def calculate_signals(self, event):
        date = self.bars.current_datetime
        if date not in self.observations:
            return
        survey = self.observations[date]
        price = self.bars.get_latest_bar_value("INDEX", "close")
        held = self.positions["INDEX"]
        value = held * price
        trade = self.bands[survey + 1].execute(self.cash + value, value / (self.cash + value))
        # Round the post-trade holding down to whole shares at the known close.
        change = int(np.floor((value + trade.trade) / price + 1e-9)) - held
        self.decisions.append((date, survey, trade.weight, change))
        if change:
            self.emit_shares("INDEX", change)


def replay(folder, dates, survey, gross, probabilities, cost):
    bands = [solve_costs(gross, p, safe_gross=1., gamma=GAMMA, periods=1, cost=cost,
                         limits=Limits(max_gross=CAP), nodes=51).bands[0] for p in probabilities]
    config = BacktestConfig(folder, ("INDEX",), initial_capital=CAPITAL, slippage_bps=cost*10_000,
                            minimum_commission=0., commission_per_share=0., max_position_weight=CAP)
    engine = Backtest(config, strategy=Allocation, strat_params_dict={
        "observations": survey.to_dict(), "bands": bands})
    result = engine.simulate_trading()
    if not result.orders.status.eq("FILLED").all():
        raise ValueError("Unexpected execution failure")
    decisions = pd.DataFrame(engine.strategy.decisions, columns=["close", "survey", "target", "change"])
    ledger = decisions.set_index("close")
    ledger["next_session"] = dates[1:]
    ledger["fill"] = result.fills.set_index("timeindex").fill_price.reindex(dates[1:], fill_value=0.).to_numpy()
    ledger["shares"] = result.positions.loc[dates[1:], "INDEX"].to_numpy()
    ledger[["cash", "nav"]] = result.equity.loc[dates[1:], ["cash", "total"]].to_numpy()
    return ledger


def scenario(folder, impact, test, forecasts, cost):
    consumption, response = np.array(impact).T
    # An illustrative external pricing kernel. HANK households do not share one marginal utility.
    prior = forecasts["pooled"][0]
    marginal = (consumption / .9)**-GAMMA
    sdf = marginal / (prior @ marginal)
    price = (prior * sdf) @ (1 + response)
    gross = (1 + response) / price
    realized = gross[test.state]
    dates = test.index[:1].append(pd.DatetimeIndex(test.news_session))
    if not dates.is_monotonic_increasing or not dates.is_unique or not dates[:-1].equals(test.index):
        raise ValueError("Expected consecutive decision and realization sessions")
    close = 100 * np.r_[1., np.cumprod(realized)]
    opening = np.r_[close[0], close[:-1]]
    bars = pd.DataFrame(dict(datetime=dates, open=opening, close=close, high=np.maximum(opening, close),
                            low=np.minimum(opening, close), volume=100_000))
    bars.to_csv(folder / "INDEX.csv", index=False)
    # Price a separate unit of tightening insurance. Score only on held-out realizations.
    premium = prior[2] * sdf[2]
    moment = sdf[test.state] * ((test.state == 2).to_numpy() - premium)
    report = {"price": price, "insurance": premium, "euler": float(moment.mean()), "rules": {}}
    losses = {}
    for rule, probabilities in forecasts.items():
        ledger = replay(folder, dates, test.survey, gross, probabilities, cost)
        ledger["state"] = test.state
        ledger["forecast"] = (probabilities @ gross)[test.survey + 1]
        ledger["realized"] = realized
        error = ledger.forecast - realized
        losses[rule] = error.pow(2)
        returns = ledger.nav.to_numpy() / np.r_[CAPITAL, ledger.nav.to_numpy()[:-1]]
        ledger["slippage"] = ledger.change.abs() * opening[1:] * cost
        report["rules"][rule] = dict(mae=float(error.abs().mean()), mse=float(losses[rule].mean()),
                                     final_nav=float(ledger.nav.iloc[-1]),
                                     slippage=float(ledger.slippage.sum()),
                                     fills=int(ledger.change.ne(0).sum()),
                                     certainty_equivalent_gross=float(np.mean(returns**(1-GAMMA))**(1/(1-GAMMA))))
        ledger.to_csv(folder / f"{rule}.csv")
    report["paired_mse_gap"] = block_mean_interval(losses["survey"] - losses["pooled"], block=5)
    return report


def run(output, seed, cost_bps, depot=None):
    if not 0 <= cost_bps <= 100:
        raise ValueError("Expected 0 to 100 basis points per trade")
    responses, source = impacts(depot)
    sample = events(seed)
    training, test = sample.iloc[:TRAIN], sample.iloc[TRAIN:]
    forecasts = fit(training, test.index[0])
    result = {"source": source, "responses": responses, "states": STATES, "seed": seed,
              "training": TRAIN, "test": TEST, "last_training_signal": str(training.index[-1]),
              "fit_at": str(test.index[0]), "cost_bps": cost_bps,
              "forecasts": {k: p.tolist() for k, p in forecasts.items()}, "designs": {},
              "python": platform.python_version(), "script_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
              "versions": {name: version(name) for name in ("qfe-infra", "numpy", "pandas", "scipy", "scikit-learn")}}
    destination = output / uuid4().hex
    destination.mkdir(parents=True)
    sample.to_csv(destination / "events.csv")
    for design, impact in responses.items():
        folder = destination / design
        folder.mkdir()
        result["designs"][design] = scenario(folder, impact, test, forecasts, cost_bps/10_000)
    (destination / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("outputs"))
    parser.add_argument("--seed", type=int, default=123)
    parser.add_argument("--cost-bps", type=float, default=2.)
    parser.add_argument("--julia-depot", type=Path, help="Recompute the reference impacts with a prepared Julia depot")
    args = parser.parse_args()
    print(run(args.output, args.seed, args.cost_bps, args.julia_depot))
