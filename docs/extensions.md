# Run your own strategy

Install the [base package](getting_started.md) and activate its environment.
Save the following as `my_strategy.py` in a directory outside the checkout.
It creates a temporary CSV and runs entirely offline. The strategy buys after
an up day and exits after a down day, using each day's open as the reference.

```python
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory

from qfe_infra import Backtest, BacktestConfig
from qfe_infra.strategy import Strategy


class UpDay(Strategy):
    def calculate_signals(self, event):
        symbol = self.symbol_list[0]
        if not self.bars.trading_enabled or symbol in self.pending_symbols:
            return
        opening = self.bars.get_latest_bar_value(symbol, "open")
        close = self.bars.get_latest_bar_value(symbol, "close")
        if close > opening and self.positions[symbol] == 0:
            self.emit_signal(symbol, "LONG")
        elif close < opening and self.positions[symbol] > 0:
            self.emit_signal(symbol, "EXIT")


def replay(csv_dir, symbol):
    config = BacktestConfig(
        csv_dir=csv_dir, symbol_list=(symbol,), initial_capital=10_000,
        base_quantity=10, minimum_commission=1.30, slippage_bps=0,
    )
    return Backtest(config, strategy=UpDay).simulate_trading()


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        Path(folder, "ABC.csv").write_text(
            "datetime,open,high,low,close,volume\n"
            "2024-01-02,98,101,97,100,10000\n"
            "2024-01-03,103,104,99,101,12000\n"
            "2024-01-04,106,108,103,105,11000\n",
            encoding="utf-8",
        )
        result = replay(folder, "ABC")

    assert result.fills.direction.tolist() == ["BUY", "SELL"]
    assert result.fills.fill_price.tolist() == [103, 106]
    assert result.positions["ABC"].iloc[-1] == 0
    assert isclose(result.metrics["total_commission"], 2.60)
    assert isclose(result.metrics["final_equity"], 10_027.40)
    print(f"Final equity USD {result.metrics['final_equity']:,.2f}")
```

Run `python my_strategy.py`. Expect `Final equity USD 10,027.40`.
The January 2 close triggers a buy at the January 3 open. That day's close
triggers a sale at the January 4 open. Ten shares earn USD 30 before two
USD 1.30 commissions. This checks [event timing](backtesting.md#event-timing-and-execution)
and accounting on synthetic data.

## Use private data

In another script in the same directory, use `from my_strategy import replay`.
Call `result = replay("data", "XYZ")` with your own `data/XYZ.csv`. Use
[raw daily bars](backtesting.md#csv-data-and-date-ranges) and supply
[dividends and splits](backtesting.md#daily-dividends-and-splits) when applicable.
The assertions above apply only to ABC. Inspect `result.orders` for
rejections or cancellations and `result.fills` for simulated trades.

Use `result.save("runs")` to write a new directory for each replay. Keep the
strategy revision and source data alongside your results. Review absolute
paths and private observations before sharing any [exports](backtesting.md#result-files).

## Other extension points

Supply components explicitly in Python. QFE Infra does not scan user directories
for plugins.

- Pass a strategy class to `Backtest` and use `strat_params_dict` for constructor
  options. If you override fill or order callbacks, call the parent methods so
  positions and pending orders stay synchronized. Emit signals only from
  `calculate_signals` at a tradable close.
- Pass a [data handler](migration.md#data-adapters) for a custom replay feed.
  Fetch external data before replay and preserve publication and availability
  times. The [snapshot format](datasets.md#csv-snapshot-contract) supports
  offline reuse of stored observations.
- Supply `execution_handler` or `portfolio` to model other trading assumptions.
  Check the [execution contract](migration.md#execution-handlers) and reconcile
  each fill against cash and positions.
- For a new signal definition, [register a factor](factors.md#register-and-test-a-definition)
  and check that later observations leave earlier values unchanged.
