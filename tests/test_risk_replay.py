import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")

from quant_engine.factors import FactorEngine
from quant_engine.ml import FeatureSpec
from quant_engine.ml.models import ModelSpec
from quant_engine.ml.rolling import walk_forward
from quant_engine.risk.optimizer import Limits
from quant_engine.risk.replay import replay_optimized
from quant_engine.universe import MarketPanel


@pytest.fixture
def inputs(make_config):
    rng = np.random.default_rng(10)
    symbols = ("B", "A", "C", "D")
    cfg = make_config(opens=range(100, 160), symbols=symbols, alignment="union",
                      max_turnover=.25, slippage_bps=5)
    for name in symbols:
        make_config(opens=100*np.exp(rng.normal(0, .01, 60).cumsum()), symbols=(name,))
    panel = MarketPanel.from_csv(cfg.csv_dir, symbols)
    engine = FactorEngine(panel)
    run = walk_forward(engine, FeatureSpec(["REV_5"]), [ModelSpec("ridge")], horizon=2,
                       train_end=panel.sessions[29], validation_end=panel.sessions[44])
    return cfg, run, engine


@pytest.mark.parametrize("method", ["min_variance", "risk_parity", "mean_variance"])
def test_account_weights_and_risk_at_each_close(inputs, method):
    cfg, run, engine = inputs
    history = pd.DataFrame([list("TTFF")]*60, index=engine.panel.sessions, columns=cfg.symbol_list)
    replay = replay_optimized(*inputs, method=method, limits=Limits(budget=.8, max_sector=.5,
                              max_weight=.4), sectors=history, window=20, minimum=15)
    assert replay.result.fills.timeindex.min() == run.sessions[1]
    log = replay.decisions
    assert log.target.iloc[0] == pytest.approx(.25)
    assert (log.target_turnover <= .25 + 1e-9).all()
    assert (log.planned_turnover <= .25 + 1e-9).all()
    assert replay.assets.groupby(["datetime", "sector"]).weight.sum().max() <= .5 + 1e-9
    np.testing.assert_allclose(replay.assets.groupby("datetime").contribution.sum(), log.volatility)
    for day in log.index:
        actual = replay.result.equity.loc[day]
        for symbol in cfg.symbol_list:
            assert replay.assets.at[(day, symbol), "current"] == pytest.approx(actual[symbol]/actual.total)
    assert replay.audit.equity_error.abs().max() < 1e-8


def test_reject_unverified_inputs(inputs):
    with pytest.raises(ValueError, match="sector history"):
        replay_optimized(*inputs, limits=Limits(max_sector=.4))
    inputs[1].predictions.iloc[0, 0] += .001
    with pytest.raises(ValueError, match="Prediction"):
        replay_optimized(*inputs)
