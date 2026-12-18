"""Cross-check the daily cash account's opening buy limits with a Decimal ledger."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from qfe_infra import Backtest, BacktestConfig
from qfe_infra.comparison import reconcile
from qfe_infra.research.demo import demo
from qfe_infra.strategies import PeriodicTargetStrategy
from qfe_infra.universe import MarketPanel


def check(root, panel, bps):
    days = panel.sessions
    symbols = sorted(panel.symbols)
    if len(symbols) != 3 or len(days) < 2:
        raise ValueError("Expected three stocks with at least two complete sessions")
    # Exercise the cap with two large positions and keep a cash buffer.
    weights = (.395, .395, .10)
    schedule = {str(day.date()): {s: weights[(i + j) % 3] for j, s in enumerate(symbols)}
                for i, day in enumerate(days[:-1:5])}
    config = BacktestConfig(root, symbols, initial_capital=100_000, max_position_weight=.4,
                            commission_per_share=.013, minimum_commission=1.30, slippage_bps=bps)
    result = Backtest(config, strategy=PeriodicTargetStrategy,
                      strat_params_dict={"schedule": schedule}).simulate_trading()
    reconcile(result, panel)
    if not days.equals(result.equity.index[1:]):
        raise ValueError("This check requires complete daily bars for all three stocks")

    fields = {k: panel.history(k, as_of=days[-1]).map(lambda x: Decimal(str(x)))
              for k in ("open", "close", "div_cash", "split_factor")}
    orders = defaultdict(list)
    for order in result.orders.itertuples():
        orders[order.updated_at].append(order)
    cash = Decimal(100_000)
    shares = dict.fromkeys(symbols, 0)
    counts = Counter()
    error = 0.
    mismatches = []
    for day in days:
        for s in symbols:
            cash += shares[s] * fields["div_cash"].at[day, s]
            adjusted = shares[s] * fields["split_factor"].at[day, s]
            if adjusted != int(adjusted):
                raise ValueError("Expected whole shares after a split")
            shares[s] = int(adjusted)
        opening = fields["open"].loc[day]
        filled = False
        for order in orders[day]:
            s = order.symbol
            counts[order.status] += 1
            if order.status == "CANCELLED" and fields["split_factor"].at[day, s] != 1:
                continue
            sign = 1 if order.direction == "BUY" else -1
            price = opening[s] * (1 + sign * Decimal(bps) / 10_000)
            fee = max(Decimal("1.30"), order.quantity * Decimal(".013"))
            after = cash - sign * order.quantity * price - fee
            proposed = shares.copy()
            proposed[s] += sign * order.quantity
            weight_rejection = (sign > 0 and order.status == "REJECTED"
                                and order.reason == "max_position_weight exceeded")
            if after < 0 or (order.status != "FILLED" and not weight_rejection):
                raise ValueError("Expected a fully funded batch with only weight or split constraints")
            if sign > 0:
                counts["buys"] += 1
                counts["after_fill"] += int(filled)
                nav = after + sum(proposed[k] * opening[k] for k in symbols)
                allowed = proposed[s] * opening[s] <= Decimal(".4") * nav + Decimal("1e-8")
                if allowed != (order.status == "FILLED"):
                    mismatches.append((str(day.date()), s, order.status))
            # Follow the observed branch so a wrong rejection doesn't mask later errors.
            if order.status == "FILLED":
                cash, shares, filled = after, proposed, True
        if any(shares[s] != result.positions.at[day, s] for s in symbols):
            raise ArithmeticError(f"Position mismatch on {day.date()}")
        nav = cash + sum(shares[s] * fields["close"].at[day, s] for s in symbols)
        error = max(error, abs(float(cash) - result.equity.at[day, "cash"]),
                    abs(float(nav) - result.equity.at[day, "total"]))
    if mismatches or error > 1e-8 or not counts["after_fill"]:
        raise ArithmeticError(f"Buy mismatches {mismatches}, max USD error {error}, counts {counts}")
    return dict(sessions=len(days), slippage_bps=bps, counts=counts, max_abs_error_usd=error)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    snapshot = parser.parse_args().snapshot
    with TemporaryDirectory() as tmp:
        root = snapshot or Path(tmp)
        panel = MarketPanel.from_snapshot(root) if snapshot else demo(root, periods=120, count=3)
        for bps in (0, 50):
            print(json.dumps(check(root, panel, bps), allow_nan=False))
