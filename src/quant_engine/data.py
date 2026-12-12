"""CSV adapters expose only replayed bars through the book's get_latest_* API."""

from abc import ABC, abstractmethod
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import BytesIO
from queue import Queue

import numpy as np
import pandas as pd

from .config import BacktestConfig
from .event import MarketEvent


def read_symbol_csv(path, symbol, *, data_format="standard"):
    """Validate one unaligned file and hash the exact bytes parsed."""
    raw = path.read_bytes()
    headers = pd.read_csv(BytesIO(raw), nrows=0).columns
    aliases = {"date": "datetime", "timestamp": "datetime", "adjusted_close": "adj_close",
               "divcash": "div_cash", "splitfactor": "split_factor"}
    columns = [str(c).strip().lower().replace(" ", "_") for c in headers]
    columns = [aliases.get(c, c) for c in columns]
    if len(set(columns)) != len(columns):
        raise ValueError(f"{symbol}: duplicate normalized column names")
    # Avoid a float round trip for split ratios and cash amounts.
    action_columns = {"div_cash", "split_factor"}
    types = {name: str for name, column in zip(headers, columns) if column in action_columns}
    frame = pd.read_csv(BytesIO(raw), dtype=types)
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
    if action_columns.intersection(frame.columns):
        if not action_columns.issubset(frame.columns):
            raise ValueError(f"{symbol}: require both div_cash and split_factor")
        if data_format != "standard" or not frame.index.equals(frame.index.normalize()):
            raise ValueError("Corporate actions require daily UTC-midnight session labels")
        for field in action_columns:
            try:
                values = frame[field].map(Decimal)
            except (InvalidOperation, TypeError, ValueError):
                raise ValueError(f"{symbol}: invalid {field}") from None
            if any(not x.is_finite() or x < 0 or x >= Decimal("1e20")
                   or x.as_tuple().exponent < -12 or (field == "split_factor" and not x)
                   for x in values):
                raise ValueError(f"{symbol}: invalid {field}")
            frame[field] = values
    return frame, sha256(raw).hexdigest()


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
        frame, digest = read_symbol_csv(path, symbol, data_format=self.config.data_format)
        if self.config.end_date is not None:
            frame = frame.loc[frame.index <= self.config.end_date]
        self.metadata["sources"][symbol] = {
            "path": str(path), "sha256": digest, "rows_before_alignment": len(frame)
        }
        return frame

    def _open_convert_csv_files(self):
        frames = {s: self._read_symbol(s) for s in self.symbol_list}
        timeline = frames[self.symbol_list[0]].index
        if self.config.alignment == "union":
            for frame in frames.values():
                if not frame.index.equals(frame.index.normalize()):
                    raise ValueError("union requires daily UTC-midnight labels")
                timeline = timeline.union(frame.index)
            if self.config.sessions is not None:
                calendar = pd.DatetimeIndex(self.config.sessions, name="datetime")
                if len(timeline.difference(calendar)):
                    raise ValueError("Bar outside supplied sessions")
                end = self.config.end_date
                timeline = calendar if end is None else calendar[calendar <= end]
        else:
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
            raise ValueError("not enough bars before start_date for warmup")
        self.first_trading_datetime = timeline[first]
        replay_timeline = timeline[max(0, first - self.config.warmup_bars):]
        if self.config.alignment == "union":
            from .universe.membership import universe_masks

            observed = pd.DataFrame({s: timeline.isin(f.index) for s, f in frames.items()},
                                    index=timeline)
            changes = self.config.universe_changes
            self._open_masks = universe_masks(observed, changes, at_open=True)
            self._close_masks = universe_masks(observed, changes)
            self.session_records = []
        self._trading_times = timeline[first:]
        self._timeline = iter(replay_timeline)
        self.symbol_data = {}
        for symbol, frame in frames.items():
            aligned = frame.reindex(replay_timeline).copy()
            if "div_cash" in frame:
                events = frame.index[(frame.div_cash != 0) | (frame.split_factor != 1)]
                lost = events[events >= replay_timeline[0]].difference(replay_timeline)
                if len(lost):
                    raise ValueError(f"{symbol}: alignment drops corporate action on {lost[0]}")
                value = aligned.close * aligned.split_factor.astype(float) + aligned.div_cash.astype(float)
                aligned["returns"] = value / aligned.close.shift() - 1
            else:
                aligned["returns"] = aligned["close"].pct_change(fill_method=None)
            self.symbol_data[symbol] = aligned.iterrows()
            self.metadata["sources"][symbol]["rows_in_replay"] = int(aligned.close.count())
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
        self.current_actions = {}
        self.observed = set()
        for symbol in self.symbol_list:
            bar = next(self.symbol_data[symbol])
            self.latest_symbol_data[symbol].append(bar)
            row = bar[1]
            if pd.isna(row.close):
                continue
            self.observed.add(symbol)
            if "div_cash" in row and (row.div_cash or row.split_factor != 1):
                self.current_actions[symbol] = (row.div_cash, row.split_factor)
        self.bar_index += 1
        self.current_datetime = stamp
        self.trading_enabled = stamp >= self.first_trading_datetime
        if self.config.alignment == "union":
            self._open_state = self._states_at(self._open_masks, stamp)
            self._close_state = self._states_at(self._close_masks, stamp)
            if self.trading_enabled:
                for symbol in self.symbol_list:
                    member, suspended, delisted = self._close_state[symbol]
                    self.session_records.append(dict(
                        datetime=stamp, symbol=symbol, observed=symbol in self.observed,
                        member=member, suspended=suspended, delisted=delisted,
                        open_buy_block=self.open_blocker(symbol, "BUY"),
                        open_sell_block=self.open_blocker(symbol, "SELL"),
                        close_buy_block=self.close_blocker(symbol, "BUY"),
                        close_sell_block=self.close_blocker(symbol, "SELL"),
                    ))
        self.events.put(MarketEvent(stamp))
        return True

    def _states_at(self, masks, stamp):
        rows = (mask.loc[stamp].tolist() for mask in masks)
        return dict(zip(self.symbol_list, zip(*rows)))

    @staticmethod
    def _state_blocker(state, direction):
        member, suspended, delisted = state
        if delisted:
            return "delisted"
        if suspended:
            return "suspended"
        if direction == "BUY" and not member:
            return "outside universe"
        return ""

    def open_blocker(self, symbol, direction):
        if self.config.alignment == "union":
            reason = self._state_blocker(self._open_state[symbol], direction)
            if reason:
                return reason
        return "" if symbol in self.observed else "missing opening bar"

    def close_blocker(self, symbol, direction):
        if self.config.alignment == "union":
            reason = self._state_blocker(self._close_state[symbol], direction)
            if reason:
                return reason
        if symbol not in self.observed:
            return "missing closing bar"
        if self.config.alignment == "union" and self.latest_symbol_data[symbol][-1][1].volume == 0:
            return "zero volume at close"
        return ""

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

    def get_adjusted_closes(self, symbol, N):
        """Rebase only published closes to the latest share and dividend basis."""
        bars = self.get_latest_bars(symbol, N)
        prices = np.asarray([row.close for _, row in bars], dtype=float)
        if bars and "div_cash" in bars[-1][1]:
            scale = 1.0
            for i in range(len(bars) - 1, 0, -1):
                row = bars[i][1]
                if pd.isna(row.close):
                    continue
                scale /= float(row.split_factor) + float(row.div_cash) / float(row.close)
                prices[i - 1] *= scale
        return prices

    def get_latest_bars_values(self, symbol, val_type, N=1):
        return np.asarray([row[val_type] for _, row in self.get_latest_bars(symbol, N)], dtype=float)


class HistoricCSVDataHandlerHFT(HistoricCSVDataHandler):
    """Compatibility adapter; named Polygon-style OHLC columns use the same replay code."""
