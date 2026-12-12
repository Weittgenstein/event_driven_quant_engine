"""Daily examples using close-to-close returns including cash dividends and splits."""

from . import operators as op
from .base import Factor
from .registry import FactorRegistry


def _momentum(periods):
    return Factor(
        f"MOM_{periods}", ("returns",), periods + 1,
        lambda x: op.compound_returns(x["returns"], periods),
        description=f"Compounded return over {periods} sessions",
    )


def _illiquidity(inputs):
    turnover = inputs["close"] * inputs["volume"]
    impact = inputs["returns"].abs() * 1_000_000 / turnover.where(turnover > 0)
    return op.ts_mean(impact, 20)


def default_registry():
    """Fresh definitions for each engine, with explicit units and history lengths."""
    return FactorRegistry([
        _momentum(20),
        _momentum(60),
        Factor("REV_5", ("returns",), 6, lambda x: -op.compound_returns(x["returns"], 5),
               description="Negative compounded five-session return"),
        Factor("VOL_20", ("returns",), 21, lambda x: op.ts_std(x["returns"], 20),
               description="Sample standard deviation of 20 daily returns, unannualized"),
        Factor("ILLIQ_20", ("returns", "close", "volume"), 21, _illiquidity,
               description="20-session mean absolute return per million USD of close times volume"),
    ])
