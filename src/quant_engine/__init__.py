"""Book-style event-driven architecture with explicit backtest semantics."""

from .backtest import Backtest
from .config import BacktestConfig
from .result import BacktestResult

__all__ = ["Backtest", "BacktestConfig", "BacktestResult"]

