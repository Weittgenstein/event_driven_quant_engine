"""Compare the original cash book and the opt-in ledger over five raw daily observations."""
import argparse
from dataclasses import fields
import json
from pathlib import Path

from quant_engine import Backtest, BacktestConfig
from quant_engine.accounts.audit import reconcile_equities
from quant_engine.accounts.equity import Policy, Session, replay_equities
from quant_engine.comparison import reconcile
from quant_engine.event import OrderEvent
from quant_engine.strategies import PeriodicTargetStrategy
from quant_engine.universe import MarketPanel


def check(snapshot=None):
    root = snapshot or Path(__file__).with_name("data")
    panel = MarketPanel.from_snapshot(root) if snapshot else MarketPanel.from_csv(root, ["DEMO"])
    days = panel.sessions[:5]
    if len(days) != 5:
        raise ValueError("Need five sessions")
    sessions = [Session.from_panel(panel, d) for d in days]
    symbols = panel.symbols
    config = BacktestConfig(root, symbols, end_date=days[-1], commission_per_share=.01)
    targets = {days[0].date().isoformat(): dict.fromkeys(symbols, .6 / len(symbols)),
               days[2].date().isoformat(): dict.fromkeys(symbols, 0)}
    original = Backtest(config, strategy=PeriodicTargetStrategy,
                        strat_params_dict={"schedule": targets}).simulate_trading()
    reconcile(original, panel)
    orders = [OrderEvent(**{f.name: getattr(r, f.name) for f in fields(OrderEvent)})
              for r in original.orders.itertuples()]
    policy = Policy(minimum="1.30", per_share=".01")
    case = dict(sessions=sessions, orders=orders, capital=100_000, policy=policy)
    rows = replay_equities(**case)
    reconcile_equities(rows, **case)
    actual = [fill for row in rows for fill in row.fills]
    if len(actual) != 2 * len(symbols):
        raise ArithmeticError("Expected a round trip per symbol")
    errors = []
    for f, r in zip(actual, original.fills.itertuples(), strict=True):
        if (f.day, f.order.order_id, f.quantity, f.order.direction, f.order.symbol) != (
                r.timeindex.date(), r.order_id, r.quantity, r.direction, r.symbol):
            raise ArithmeticError("Trade mismatch")
        errors.extend([float(f.fee) - r.commission, float(f.price) - r.fill_price])
    fees = 0
    for row, stamp in zip(rows, days, strict=True):
        fees += row.commissions
        book = original.equity.loc[stamp]
        errors.extend([float(row.balance.cash) - book.cash, float(row.balance.nav) - book.total,
                       float(fees) - book.commission, float(row.reserved) - book.reserved_cash])
        for symbol in symbols:
            if dict(row.positions).get(symbol, 0) != original.positions.at[stamp, symbol]:
                raise ArithmeticError("Position mismatch")
    worst = max(map(abs, errors))
    if worst > 1e-8:
        raise ArithmeticError("Cash account mismatch")
    return dict(source="snapshot" if snapshot else "synthetic", sessions=len(days), symbols=len(symbols),
                fills=len(actual), max_abs_error_usd=float(worst))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    print(json.dumps(check(parser.parse_args().snapshot)))
