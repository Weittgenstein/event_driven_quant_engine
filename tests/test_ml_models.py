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


@pytest.mark.parametrize("kind", ["forest", "boosting"])
def test_nonlinear_reproducible_and_predicts_unlabeled(sample, kind):
    engine, features, data = sample
    spec = ModelSpec(kind, trees=8, depth=2, min_leaf=2, seed=7)
    x, y = data.samples("train")
    first = fit_model(spec, x, y[1], horizon=1)
    again = select_model(data, [spec], horizon=1).model
    assert len(first.pipeline[-1].estimators_) == 8
    latest = features.predict_input(engine, as_of=engine.panel.sessions[-1])
    assert latest.index.intersection(data.y.index).empty
    pd.testing.assert_series_equal(first.predict(latest), again.predict(latest))
    assert len(first.pipeline[-1].feature_importances_) == x.shape[1]
