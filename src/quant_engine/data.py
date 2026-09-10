"""CSV adapters expose only replayed bars through the book's get_latest_* API."""

from abc import ABC, abstractmethod
from hashlib import sha256
from io import BytesIO
from queue import Queue

import numpy as np
import pandas as pd

from .config import BacktestConfig
from .event import MarketEvent


class DataHandler(ABC):
    @abstractmethod
    def update_bars(self) -> bool: ...

    @abstractmethod
    def get_latest_bar(self, symbol): ...

    @abstractmethod
    def get_latest_bars(self, symbol, N=1): ...

    @abstractmethod
    def get_latest_bar_datetime(self, symbol): ...

    @abstractmethod
    def get_latest_bar_value(self, symbol, val_type): ...

    @abstractmethod
    def get_latest_bars_values(self, symbol, val_type, N=1): ...


class HistoricCSVDataHandler(DataHandler):
    """Named columns, UTC timestamps, raw OHLC. No positional guessing or padding."""

    def __init__(self, events: Queue, config: BacktestConfig):
        self.events = events
        self.config = config
        self.symbol_list = config.symbol_list
        self.latest_symbol_data = {s: [] for s in self.symbol_list}
        self.continue_backtest = True
        self.bar_index = 0
        self.current_datetime = None
        self.trading_enabled = False
        self.metadata = {"alignment": config.alignment, "sources": {}}
        self._open_convert_csv_files()

    def _read_symbol(self, symbol):
        path = self.config.csv_dir / f"{symbol}.csv"
        raw = path.read_bytes()
        frame = pd.read_csv(BytesIO(raw))
        aliases = {"date": "datetime", "timestamp": "datetime", "adjusted_close": "adj_close"}
        columns = [str(c).strip().lower().replace(" ", "_") for c in frame.columns]
        columns = [aliases.get(c, c) for c in columns]
        if len(set(columns)) != len(columns):
            raise ValueError(f"{symbol}: duplicate normalized column names")
        frame.columns = columns
        required = {"datetime", "open", "high", "low", "close", "volume"}
        missing = required - set(frame.columns)
        if missing:
            raise ValueError(f"{symbol}: missing columns {sorted(missing)}")
        if frame.empty:
            raise ValueError(f"{symbol}: empty CSV")
        frame["datetime"] = pd.to_datetime(frame["datetime"], utc=True, errors="raise")
        if frame["datetime"].isna().any() or frame["datetime"].duplicated().any():
            raise ValueError(f"{symbol}: missing or duplicate timestamps")
        frame = frame.set_index("datetime").sort_index()
        numeric = [c for c in ("open", "high", "low", "close", "volume", "adj_close") if c in frame]
        for column in numeric:
            frame[column] = pd.to_numeric(frame[column], errors="raise")
        if not np.isfinite(frame[numeric].to_numpy(dtype=float)).all():
            raise ValueError(f"{symbol}: nonfinite market values")
        if (frame[["open", "high", "low", "close"]] <= 0).any().any() or (frame.volume < 0).any():
            raise ValueError(f"{symbol}: prices must be positive and volume nonnegative")
        if "adj_close" in frame and (frame.adj_close <= 0).any():
            raise ValueError(f"{symbol}: adj_close must be positive")
        if ((frame.high < frame[["open", "close", "low"]].max(axis=1)) |
                (frame.low > frame[["open", "close", "high"]].min(axis=1))).any():
            raise ValueError(f"{symbol}: inconsistent OHLC values")
        if self.config.end_date is not None:
            frame = frame.loc[frame.index <= self.config.end_date]
        self.metadata["sources"][symbol] = {
            "path": str(path), "sha256": sha256(raw).hexdigest(), "rows_before_alignment": len(frame)
        }
        return frame

    def _open_convert_csv_files(self):
        frames = {s: self._read_symbol(s) for s in self.symbol_list}
        timeline = frames[self.symbol_list[0]].index
        for frame in list(frames.values())[1:]:
            if self.config.alignment == "strict" and not timeline.equals(frame.index):
                raise ValueError("strict alignment requires identical timestamps")
            timeline = timeline.intersection(frame.index)
        timeline = timeline.sort_values()
        if self.config.start_date is None:
            first = self.config.warmup_bars
        else:
            first = int(timeline.searchsorted(self.config.start_date))
        if first >= len(timeline):
            raise ValueError("no trading bars in requested date range")
        if first < self.config.warmup_bars:
            raise ValueError("not enough common bars before start_date for warmup")
        self.first_trading_datetime = timeline[first]
        replay_timeline = timeline[max(0, first - self.config.warmup_bars):]
        self._trading_times = timeline[first:]
        self._timeline = iter(replay_timeline)
        self.symbol_data = {}
        for symbol, frame in frames.items():
            aligned = frame.reindex(replay_timeline).copy()
            aligned["returns"] = aligned["close"].pct_change(fill_method=None)
            self.symbol_data[symbol] = aligned.iterrows()
            self.metadata["sources"][symbol]["rows_in_replay"] = len(aligned)
        self.metadata.update({
            "warmup_bars": self.config.warmup_bars,
            "trading_bars": len(self._trading_times),
            "first_trading_datetime": self.first_trading_datetime.isoformat(),
            "last_trading_datetime": self._trading_times[-1].isoformat(),
            "price_basis": "raw OHLC; adj_close is never substituted for execution prices",
        })

    def update_bars(self):
        if not self.continue_backtest:
            return False
        stamp = next(self._timeline, None)
        if stamp is None:
            self.continue_backtest = False
            return False
        for symbol in self.symbol_list:
            bar = next(self.symbol_data[symbol])
            self.latest_symbol_data[symbol].append(bar)
        self.bar_index += 1
        self.current_datetime = stamp
        self.trading_enabled = stamp >= self.first_trading_datetime
        self.events.put(MarketEvent(stamp))
        return True

    def get_latest_bars(self, symbol, N=1):
        if type(N) is not int or N <= 0:
            raise ValueError("N must be a positive integer")
        # Copy Series so consumers cannot accidentally mutate the shared feed.
        return [(t, row.copy()) for t, row in self.latest_symbol_data[symbol][-N:]]

    def get_latest_bar(self, symbol):
        bars = self.get_latest_bars(symbol)
        if not bars:
            raise ValueError(f"no published bars for {symbol}")
        return bars[-1]

    def get_latest_bar_datetime(self, symbol):
        return self.get_latest_bar(symbol)[0]

    def get_latest_bar_value(self, symbol, val_type):
        return float(self.get_latest_bar(symbol)[1][val_type])

    def get_latest_bars_values(self, symbol, val_type, N=1):
        return np.asarray([row[val_type] for _, row in self.get_latest_bars(symbol, N)], dtype=float)


class HistoricCSVDataHandlerHFT(HistoricCSVDataHandler):
    """Compatibility adapter; named Polygon-style OHLC columns use the same replay code."""
