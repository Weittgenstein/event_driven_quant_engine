import numpy as np
import pandas as pd
import pytest

pytest.importorskip("scipy")

from quant_engine.risk import attribute
from quant_engine.risk.optimizer import Limits, optimize


@pytest.fixture
def cov():
    return pd.DataFrame(np.diag([.04, .01]), index=["X", "Y"], columns=["X", "Y"])


def test_inverse_variance_and_equal_risk(cov):
    assert optimize(cov).tolist() == pytest.approx([.2, .8])
    w = optimize(cov, method="risk_parity", limits=Limits(budget=.9))
    assert w.tolist() == pytest.approx([.3, .6], abs=1e-6)
    assert attribute(cov, w).assets.risk_share.tolist() == pytest.approx([.5, .5], abs=1e-6)
    assert optimize(cov, limits=Limits(max_weight=.55)).tolist() == pytest.approx([.45, .55])
    with pytest.raises(ValueError, match="Infeasible"):
        optimize(cov, limits=Limits(max_weight=.4))
    with pytest.raises(ValueError, match="positive definite"):
        optimize(cov * 0, method="risk_parity")


def test_mean_variance_tradeoff(cov):
    mu = pd.Series([.1, .05], index=cov.index)
    w = optimize(cov, method="mean_variance", expected=mu, risk_aversion=2)
    assert w.tolist() == pytest.approx([.7, .3])
    safer = optimize(cov, method="mean_variance", expected=mu, risk_aversion=10)
    assert safer.X < w.X
    with pytest.raises(ValueError, match="aligned"):
        optimize(cov, method="mean_variance", expected=mu[::-1])
    with pytest.raises(ValueError, match="aversion"):
        optimize(cov, method="mean_variance", expected=mu, risk_aversion=0)
