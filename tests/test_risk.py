import numpy as np
import pandas as pd
import pytest

from quant_engine.risk import estimate_risk
from quant_engine.universe import MarketPanel


def panel_for(make_config, prices):
    cfg = make_config(opens=prices, symbols=("B", "A"))
    make_config(opens=[100, 101, 99, 103, 95, 90], symbols=("A",))
    return MarketPanel.from_csv(cfg.csv_dir, cfg.symbol_list)


def test_common_sample_shrinkage_and_prefix(make_config):
    panel = panel_for(make_config, [100, 101, 104, 102, 103, 105])
    opts = dict(as_of=panel.sessions[4], window=4, minimum=4)
    result = estimate_risk(panel, shrinkage=0, **opts)
    np.testing.assert_allclose(result.covariance, result.returns.cov() * 252)
    assert result.effective_samples == 4 and result.returns.columns.tolist() == ["B", "A"]
    diagonal = estimate_risk(panel, shrinkage=1, **opts).covariance
    np.testing.assert_allclose(diagonal, np.diag(result.covariance.values.diagonal()))
    changed = panel_for(make_config, [100, 101, 104, 102, 103, 999])
    pd.testing.assert_frame_equal(result.covariance, estimate_risk(changed, shrinkage=0, **opts).covariance)


def test_gaps_decay_and_minimum(make_config):
    cfg = make_config(opens=[100, 105, 100, 105, 101, 103, 107])
    path = cfg.csv_dir / "AAPL.csv"
    pd.read_csv(path).drop(index=3).to_csv(path, index=False)
    panel = MarketPanel.from_csv(cfg.csv_dir, cfg.symbol_list,
                                 sessions=pd.date_range("2024-01-01", periods=7))
    opts = dict(as_of=panel.sessions[-1], window=6, half_life=1, periods=1)
    result = estimate_risk(panel, minimum=4, **opts)
    assert result.returns.index.equals(panel.sessions[[1, 2, 5, 6]])
    expected = np.cov(result.returns.AAPL, aweights=[1, 2, 16, 32])
    assert result.covariance.iloc[0, 0] == pytest.approx(expected)
    with pytest.raises(ValueError, match="Insufficient"):
        estimate_risk(panel, minimum=5, **opts)
