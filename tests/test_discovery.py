from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quant_engine.experiments import FactorTrial, Registry, SearchSpace
from quant_engine.experiments.discovery import DiscoveryPlan, validate
from quant_engine.ml import FeatureSpec
from quant_engine.ml.models import ModelSpec, fit_model
from quant_engine.research import forward_returns
from quant_engine.research.demo import demo
from quant_engine.universe import MarketPanel


@pytest.fixture
def setup(tmp_path):
    panel = demo(tmp_path, count=7, periods=120, seed=77)
    db = Registry(tmp_path / "db")
    plan = DiscoveryPlan(horizon=2, min_days=10, refit_every=9, max_features=2)
    args = dict(train_end=panel.sessions[60], validation_end=panel.sessions[93],
                hypothesis="Increment beyond reversal", data_seed=77, source_kind="synthetic")
    return panel, db, plan, SearchSpace(budget=5), args


def test_predeclared_validation_is_paired_and_mature(setup, monkeypatch):
    panel, db, plan, search, args = setup
    original = MarketPanel.history

    def guard(self, field, *, as_of):
        assert as_of <= args["validation_end"]
        return original(self, field, as_of=as_of)

    monkeypatch.setattr(MarketPanel, "history", guard)
    key = plan.declare(db, panel, search, **args)
    assert replace(plan, ridge=20).declare(db, panel, search, **args) != key
    study = validate(db, key)
    assert study.initial.cutoff == args["train_end"]
    assert study.final.cutoff == args["validation_end"]
    assert list(study.tests.index) == list(search.propose())
    assert len(study.selections) == len(study.folds) * search.budget
    assert len(study.folds) == 4
    assert (study.folds.maturity <= study.folds.cutoff).all()
    assert study.predictions.index.get_level_values("datetime").max() == panel.sessions[90]
    _, engine = db.inputs(key)
    for fold, row in study.folds.iterrows():
        assert panel.sessions.get_loc(row["first"]) - panel.sessions.get_loc(row.cutoff) == 3
        cols = row.features.split(",")
        expected = plan.select(engine, tuple(search.propose()), row.cutoff)
        assert tuple(cols[1:]) == expected.kept[:plan.max_features]
        features = FeatureSpec(tuple(cols), scale="rank")
        y = forward_returns(engine.panel, [2], as_of=row.cutoff)[2].dropna()
        x = features._grid(engine, row.cutoff)[0].loc[y.index].dropna()
        model = fit_model(ModelSpec("ridge", alpha=10.), x, y.loc[x.index], horizon=2)
        first = features.predict_input(engine, as_of=row["first"])
        np.testing.assert_allclose(study.predictions.augmented.loc[first.index], model.predict(first))
    diffs = study.predictions[["baseline", "augmented"]].sub(study.predictions.actual, axis=0)
    pd.testing.assert_series_equal(study.metrics.mse, diffs.pow(2).mean(), check_names=False)
    assert study.winner == study.metrics.mse.idxmin()


def test_future_revision_does_not_change_selection_or_earlier_forecasts(setup, tmp_path):
    panel, db, plan, search, args = setup
    before = validate(db, plan.declare(db, panel, search, **args))
    path = tmp_path / "DEMO00.csv"
    bars = pd.read_csv(path)
    for start in (94, 76):
        bars.loc[start:, ["open", "high", "low", "close"]] *= 2
        bars.to_csv(path, index=False)
        revised = MarketPanel.from_csv(tmp_path, panel.symbols)
        after = validate(db, plan.declare(db, revised, search, **args))
        pd.testing.assert_frame_equal(before.tests, after.tests)
        if start == 94:
            pd.testing.assert_frame_equal(before.final.decisions, after.final.decisions)
            pd.testing.assert_frame_equal(before.predictions, after.predictions)
        else:
            pd.testing.assert_frame_equal(before.selections.loc[0], after.selections.loc[0])
            pd.testing.assert_frame_equal(before.predictions.loc[:panel.sessions[72]],
                                          after.predictions.loc[:panel.sessions[72]])


def test_no_survivor_retains_baseline_and_protocol_is_required(setup):
    panel, db, plan, search, args = setup
    study = validate(db, replace(plan, min_days=200).declare(db, panel, search, **args))
    assert not study.final.kept and not study.tests.testable.any()
    assert study.winner == "baseline"
    assert (study.metrics.mse_gain == 0).all()
    with pytest.raises(ValueError, match="registered discovery"):
        validate(db, db.declare(panel, [FactorTrial("REV_5")], **args))
    for options in (dict(minimum=2), dict(block_size=1), dict(max_features=0), dict(ridge=-1)):
        with pytest.raises(ValueError):
            replace(plan, **options)
