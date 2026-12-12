"""Daily price and volume factors. All returns are fractions."""

import numpy as np

from . import operators as op
from .base import Factor
from .registry import FactorRegistry


def _dollars(x):
    return x["close"] * x["volume"]


def _illiquidity(x, n):
    turnover = _dollars(x)
    impact = x["returns"].abs() * 1_000_000 / turnover.where(turnover > 0)
    return op.ts_mean(impact, n)


def _relative_volume(x, n):
    # Express share volumes in the same units before comparing across splits.
    volume = x["volume"] / x["split_factor"].cumprod()
    mean = op.ts_mean(volume, n)
    return volume / mean.where(mean > 0)


def _overnight(x, n):
    value = x["open"] * x["split_factor"] + x["div_cash"]
    return op.ts_mean(value / op.delay(x["close"]) - 1, n)


def _windows(n):
    r = ("returns",)
    dollars = ("close", "volume")
    return [
        Factor(f"MOM_{n}", r, n + 1, lambda x: op.compound_returns(x["returns"], n),
               description=f"Compounded return over {n} sessions"),
        Factor(f"VOL_{n}", r, n + 1, lambda x: op.ts_std(x["returns"], n),
               description=f"Sample standard deviation of {n} daily returns, unannualized"),
        Factor(f"ILLIQ_{n}", r + dollars, n + 1, lambda x: _illiquidity(x, n),
               description=f"{n}-session mean absolute return per million USD of close times volume"),
        Factor(f"DOWNSIDE_{n}", r, n + 1,
               lambda x: np.sqrt(op.ts_mean(x["returns"].clip(upper=0) ** 2, n)),
               description=f"Root mean square of negative return parts over {n} sessions"),
        Factor(f"RANGE_{n}", ("high", "low", "open"), n,
               lambda x: op.ts_mean((x["high"] - x["low"]) / x["open"], n),
               description=f"{n}-session mean high-low spread divided by open"),
        Factor(f"DOLLAR_VOL_{n}", dollars, n, lambda x: op.ts_mean(_dollars(x), n),
               description=f"{n}-session mean close times volume in USD"),
        Factor(f"REL_VOLUME_{n}", ("volume", "split_factor"), n,
               lambda x: _relative_volume(x, n),
               description=f"Split-adjusted volume relative to its {n}-session mean"),
        Factor(f"PV_CORR_{n}", r + dollars, n + 1,
               lambda x: op.correlation(x["returns"], op.delta(op.log(_dollars(x))), n),
               description=f"{n}-session correlation of return and change in log dollar volume"),
        Factor(f"TREND_{n}", r, n + 1, lambda x: op.decay_linear(x["returns"], n),
               description=f"Linearly weighted mean of {n} daily returns, newest highest"),
        Factor(f"UP_FREQ_{n}", r, n + 1,
               lambda x: op.ts_mean(op.sign(x["returns"]).clip(lower=0), n),
               description=f"Fraction of strictly positive returns in {n} sessions"),
        Factor(f"MAX_RET_{n}", r, n + 1, lambda x: op.ts_max(x["returns"], n),
               description=f"Largest daily return over {n} sessions"),
        Factor(f"INTRADAY_{n}", ("close", "open"), n,
               lambda x: op.ts_mean(x["close"] / x["open"] - 1, n),
               description=f"{n}-session mean open-to-close return"),
        Factor(f"OVERNIGHT_{n}", ("close", "open", "split_factor", "div_cash"), n + 1,
               lambda x: _overnight(x, n),
               description=f"{n}-session mean prior-close to open return including events"),
    ]


def _reversal(n):
    return Factor(f"REV_{n}", ("returns",), n + 1,
                  lambda x: -op.compound_returns(x["returns"], n),
                  description=f"Negative compounded {n}-session return")


def default_registry():
    """Return a new, independently extensible library."""
    return FactorRegistry([
        *_windows(20), *_windows(60), *(_reversal(n) for n in (1, 5, 10)),
        Factor("MOM_252_21", ("returns",), 253,
               lambda x: op.delay(op.compound_returns(x["returns"], 231), 21),
               description="252-session momentum excluding the latest 21 sessions"),
    ])
