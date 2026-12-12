"""Daily examples using close-to-close returns including cash dividends and splits."""

import numpy as np

from .base import Factor
from .registry import FactorRegistry


def _compound(returns, periods):
    # Sum log growth over full windows. Missing sessions invalidate the window.
    return np.expm1(np.log1p(returns).rolling(periods).sum())


def _momentum(periods):
    return Factor(
        f"MOM_{periods}", ("returns",), periods + 1,
        lambda x: _compound(x["returns"], periods),
        description=f"Compounded return over {periods} sessions",
    )


def _illiquidity(inputs):
    turnover = inputs["close"] * inputs["volume"]
    impact = inputs["returns"].abs() * 1_000_000 / turnover.where(turnover > 0)
    return impact.rolling(20).mean()


def default_registry():
    """Fresh definitions for each engine, with explicit units and history lengths."""
    return FactorRegistry([
        _momentum(20),
        _momentum(60),
        Factor("REV_5", ("returns",), 6, lambda x: -_compound(x["returns"], 5),
               description="Negative compounded five-session return"),
        Factor("VOL_20", ("returns",), 21, lambda x: x["returns"].rolling(20).std(ddof=1),
               description="Sample standard deviation of 20 daily returns, unannualized"),
        Factor("ILLIQ_20", ("returns", "close", "volume"), 21, _illiquidity,
               description="20-session mean absolute return per million USD of close times volume"),
    ])
