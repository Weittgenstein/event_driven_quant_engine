"""Publication, copy and time boundaries of the indexed CSV adapter."""

from decimal import Decimal
from queue import Queue

import numpy as np
import pandas as pd
import pytest

from qfe_infra.data import HistoricCSVDataHandler, HistoricCSVDataHandlerHFT


def test_publication_starts_empty_and_windows_own_their_storage(make_config):
    feed = HistoricCSVDataHandler(Queue(), make_config(opens=(9.5, 10.5, 99.5)))
    assert feed.latest_symbol_data == {"AAPL": []}
    assert feed.get_latest_bars_values("AAPL", "close", 10).size == 0
    assert feed.get_adjusted_closes("AAPL", 10).size == 0
    for accessor, args in [(feed.get_latest_bar, ()), (feed.get_latest_bar_datetime, ()),
                           (feed.get_latest_bar_value, ("close",))]:
        with pytest.raises(ValueError, match="no published bars"):
            accessor("AAPL", *args)

    for n in (0, -1, True, 1.5):
        with pytest.raises(ValueError, match="positive integer"):
            feed.get_latest_bars("AAPL", n)
        with pytest.raises(ValueError, match="positive integer"):
            feed.get_latest_bars_values("AAPL", "close", n)
        with pytest.raises(ValueError, match="positive integer"):
            feed.get_adjusted_closes("AAPL", n)

    assert feed.update_bars()
    window = feed.get_latest_bars_values("AAPL", "close", 99)
    snapshot = feed.latest_symbol_data
    assert feed.update_bars()
    assert window.tolist() == [9.5]
    assert len(snapshot["AAPL"]) == 1
    window[0] = 300
    snapshot["AAPL"][0][1]["close"] = 400
    feed.get_adjusted_closes("AAPL", 2)[0] = 500
    _, latest = feed.get_latest_bars("AAPL", 2)[1]
    latest["close"] = 600
    assert feed.get_latest_bars_values("AAPL", "close", 9).tolist() == [9.5, 10.5]
    assert feed.get_latest_bar_value("AAPL", "close") == 10.5
    assert feed.get_latest_bar_datetime("AAPL") == feed.current_datetime
    assert not hasattr(feed, "symbol_data")  # No public iterator over unpublished rows.


def test_adjustment_crosses_missing_sessions_but_stops_at_published_cutoff(make_config):
    dates = pd.date_range("2024-01-01", periods=6, tz="UTC")
    config = make_config(opens=(100, 104, 103, 52, 50, 25), dates=dates, warmup_bars=2,
                         alignment="union", sessions=dates)
    path = config.csv_dir / "AAPL.csv"
    pd.read_csv(path).drop(2).assign(
        div_cash=[0, 0, 0, 2, 0], split_factor=[1, 1, 2, 1, 2]
    ).to_csv(path, index=False)
    feed = HistoricCSVDataHandler(Queue(), config)
    for _ in range(3):
        assert feed.update_bars()
    assert feed.observed == set()
    assert feed.current_actions == {}
    np.testing.assert_equal(feed.get_adjusted_closes("AAPL", 6), [100, 104, np.nan])
    assert feed.update_bars()
    assert feed.current_actions == {"AAPL": (Decimal(0), Decimal(2))}
    feed.current_actions.clear()
    np.testing.assert_equal(feed.get_adjusted_closes("AAPL", 6), [50, 52, np.nan, 52])
    assert np.isnan(feed.get_latest_bar_value("AAPL", "returns"))
    assert feed.update_bars()
    np.testing.assert_allclose(feed.get_adjusted_closes("AAPL", 4), [50, np.nan, 50, 50])
    assert feed.update_bars()
    np.testing.assert_allclose(feed.get_adjusted_closes("AAPL", 6),
                               [25 * 50 / 52, 25, np.nan, 25, 25, 25])
    np.testing.assert_equal(feed.get_latest_bars_values("AAPL", "close", 6),
                            [100, 104, np.nan, 52, 50, 25])


def test_union_eligibility_precedes_replay_start(make_config):
    dates = pd.date_range("2024-01-01", periods=5, tz="UTC")
    config = make_config(dates=dates, opens=(10,) * 5, alignment="union", sessions=dates,
                         start_date=dates[3], warmup_bars=1)
    path = config.csv_dir / "AAPL.csv"
    pd.read_csv(path).drop([1, 2, 3]).to_csv(path, index=False)
    feed = HistoricCSVDataHandler(Queue(), config)
    assert feed.update_bars() and not feed.trading_enabled
    assert feed.session_records == []
    assert feed.update_bars() and feed.trading_enabled
    assert feed.session_records[0]["member"]
    assert feed.open_blocker("AAPL", "BUY") == "missing opening bar"
    assert feed.get_latest_bars_values("AAPL", "open", 9).shape == (2,)
    assert feed.update_bars()
    assert feed.open_blocker("AAPL", "BUY") == ""


def test_injected_intraday_columns_are_read_without_materializing_history(make_config, monkeypatch):
    class CustomFeed(HistoricCSVDataHandlerHFT):
        def _read_symbol(self, symbol):
            return super()._read_symbol(symbol).assign(signal=[5, 7, 11])

    times = pd.date_range("2024-01-01 10:15", periods=3, freq="min", tz="Australia/Sydney")
    feed = CustomFeed(Queue(), make_config(dates=times, data_format="hft"))

    def unexpected(*args, **kwargs):
        pytest.fail("Column and timestamp access must not copy pandas rows")

    monkeypatch.setattr(feed, "get_latest_bars", unexpected)
    monkeypatch.setattr(feed, "get_latest_bar", unexpected)
    assert feed.update_bars()
    assert feed.get_latest_bar_datetime("AAPL") == times[0].tz_convert("UTC")
    assert feed.get_latest_bar_value("AAPL", "signal") == 5
    assert feed.update_bars()
    assert feed.get_latest_bars_values("AAPL", "signal", 3).tolist() == [5, 7]
