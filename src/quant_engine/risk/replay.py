"""Risk-targeted rebalances using the actual pre-order account and audited forecasts."""

from dataclasses import asdict, dataclass, replace

import pandas as pd

from ..backtest import Backtest
from ..comparison import reconcile
from ..config import BacktestConfig
from ..ml.replay import forecast_config
from ..result import BacktestResult
from ..strategies import PeriodicTargetStrategy
from .attribution import attribute
from .estimate import estimate_risk
from .optimizer import Limits, optimize


@dataclass
class RiskReplay:
    config: BacktestConfig
    result: BacktestResult
    audit: pd.DataFrame
    decisions: pd.DataFrame
    assets: pd.DataFrame
    settings: dict


class _OptimizedStrategy(PeriodicTargetStrategy):
    def targets_for(self, day):
        return self.plan(day)


def replay_optimized(config, run, engine, *, method="mean_variance", frequency="weekly",
                     limits=Limits(), window=60, minimum=40, half_life=None, shrinkage=.1,
                     risk_aversion=5., sectors=None):
    """Optimize at the first close of each period. Fail closed on infeasible constraints."""
    config = forecast_config(config, run, engine)
    panel = engine.panel
    if limits.max_weight > config.max_position_weight:
        raise ValueError("Weight cap exceeds account limit")
    if sectors is not None:
        if (not isinstance(sectors, pd.DataFrame) or not sectors.index.equals(panel.sessions)
                or tuple(sectors.columns) != panel.symbols):
            raise ValueError("Expected sector history on exact panel axes")
    elif limits.max_sector is not None:
        raise ValueError("Missing sector history")
    turns = [v for v in (config.max_turnover, limits.max_turnover) if v is not None]
    turn = min(turns) if turns else None
    limits = replace(limits, max_turnover=turn)
    config = replace(config, max_turnover=turn)
    estimates = dict(window=window, minimum=minimum, half_life=half_life, shrinkage=shrinkage,
                     periods=config.periods_per_year)
    horizon = run.settings["horizon"]
    settings = dict(method=method, frequency=frequency, limits=asdict(limits), estimates=estimates,
                    risk_aversion=risk_aversion, horizon=horizon)
    backtest = Backtest(config, strategy=_OptimizedStrategy,
                        strat_params_dict=dict(schedule={}, frequency=frequency, strategy_id="optimized"))
    forecasts = run.predictions.prediction.unstack("symbol").reindex(
        index=run.sessions, columns=panel.symbols)
    decisions, assets = {}, {}

    def plan(day):
        book = backtest.portfolio.current_holdings
        current = pd.Series({s: book[s] / book["total"] for s in panel.symbols})
        current.index.name = "symbol"
        prediction = forecasts.loc[day].dropna()
        invested = current.sum()
        budget = limits.budget if turn is None else min(limits.budget, invested + turn)
        table = pd.DataFrame({"current": current, "prediction": prediction.reindex(current.index)})
        table["weight"] = 0.
        if sectors is not None:
            table["sector"] = sectors.loc[day]
        if prediction.empty or not budget:
            if turn is not None and invested > turn + 1e-9:
                raise ValueError(f"Infeasible exit turnover on {day}")
            record = dict(observations=0, effective_samples=0., volatility=0., candidates=0)
        else:
            risk = estimate_risk(panel, as_of=day, symbols=prediction.index, **estimates)
            names = risk.covariance.index
            labels = table.loc[names, "sector"] if sectors is not None else None
            expected = prediction.loc[names] * config.periods_per_year / horizon
            weights = optimize(risk.covariance, method=method, limits=replace(limits, budget=budget),
                               expected=expected if method == "mean_variance" else None,
                               risk_aversion=risk_aversion, sectors=labels, current=current)
            report = attribute(risk.covariance, weights)
            table.loc[names, "weight"] = weights
            table = table.join(report.assets.drop(columns="weight")).join(risk.coverage)
            record = dict(observations=len(risk.returns), effective_samples=risk.effective_samples,
                          volatility=report.volatility, candidates=len(names),
                          expected_return=float(weights @ expected))
        record.update(invested=invested, target=table.weight.sum())
        decisions[day] = record
        assets[day] = table
        return table.weight.to_dict()

    backtest.strategy.plan = plan
    result = backtest.simulate_trading()
    if not result.equity.index[1:].equals(run.sessions):
        raise ValueError("Unexpected optimized replay calendar")
    result.metadata["strategy_params"] = settings
    log = pd.DataFrame.from_dict(decisions, orient="index").rename_axis("datetime")
    log = log.join(result.rebalances.set_index("datetime")[["target_turnover", "planned_turnover", "filled_turnover"]])
    return RiskReplay(config, result, reconcile(result, panel), log,
                      pd.concat(assets, names=["datetime", "symbol"]), settings)
