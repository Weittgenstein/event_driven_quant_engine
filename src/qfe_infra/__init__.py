"""QFE Infra public API. Keep a single implementation for old and new imports."""

import quant_engine as _engine
from quant_engine import Backtest, BacktestConfig, BacktestResult, __version__

from . import _aliases

__all__ = ["Backtest", "BacktestConfig", "BacktestResult"]

# Expose the implementation tree to package discovery tools such as pkgutil.
__path__ = [*__path__, *_engine.__path__]
