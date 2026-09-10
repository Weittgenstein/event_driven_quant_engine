import pandas as pd
import pytest

from quant_engine import BacktestConfig


@pytest.fixture
def make_config(tmp_path):
    def make(opens=(100, 101, 102), closes=None, symbols=("AAPL",), dates=None, **kwargs):
        closes = opens if closes is None else closes
        dates = pd.date_range("2024-01-01", periods=len(opens), tz="UTC") if dates is None else dates
        for symbol in symbols:
            pd.DataFrame({
                "datetime": dates, "open": opens,
                "high": [max(o, c) + 1 for o, c in zip(opens, closes)],
                "low": [min(o, c) - 1 for o, c in zip(opens, closes)],
                "close": closes, "adj_close": closes, "volume": [10000] * len(opens),
            }).to_csv(tmp_path / f"{symbol}.csv", index=False)
        return BacktestConfig(tmp_path, symbols, **kwargs)
    return make

