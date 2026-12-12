import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")

from quant_engine.ml import FeatureSpec, build_dataset
from quant_engine.ml.models import ModelSpec, evaluate, fit_model, select_model
from quant_engine.factors import FactorEngine
from quant_engine.universe import MarketPanel


@pytest.fixture
def sample(make_config):
    config = make_config(opens=range(100, 160), symbols=("A", "B"))
    panel = MarketPanel.from_csv(config.csv_dir, config.symbol_list)
    engine = FactorEngine(panel)
    spec = FeatureSpec(["REV_5", "MOM_20"])
    data = build_dataset(engine, spec, train_end=panel.sessions[29],
                         validation_end=panel.sessions[44])
    return engine, spec, data


@pytest.mark.parametrize("kind", ["linear", "ridge", "lasso", "elastic"])
def test_train_only_scaling_and_selection(sample, kind):
    _, _, data = sample
    candidates = [ModelSpec(kind, alpha=.000001), ModelSpec("ridge", alpha=2)]
    result = select_model(data, candidates, horizon=1)
    x, y = data.samples("train")
    np.testing.assert_allclose(result.model.pipeline[0].mean_, x.mean())
    assert result.known_through == data.split.index[44]
    assert result.validation.selected.sum() == 1
    data.y.loc[data.samples("test")[0].index, 1] = 500
    again = select_model(data, candidates, horizon=1)
    pd.testing.assert_frame_equal(result.validation, again.validation)
    with pytest.raises(ValueError, match="ordered"):
        result.model.predict(x.iloc[:, ::-1])
    with pytest.raises(ValueError, match="aligned"):
        fit_model(candidates[0], x, y[1].iloc[::-1], horizon=1)


def test_error_and_ic(sample):
    x, y = sample[-1].samples("train")
    target = pd.Series(np.arange(len(x)), index=x.index, name=1)
    model = fit_model(ModelSpec("linear"), x, target, horizon=1)
    assert model.predict(x.iloc[:0]).empty
    metrics = evaluate(-target, target, minimum=2)
    assert metrics["ic"] == metrics["rank_ic"] == -1
    assert metrics["mse"] == pytest.approx((4 * target**2).mean())
    assert metrics["r2"] < 0
