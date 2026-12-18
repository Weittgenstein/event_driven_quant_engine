"""Hand-calculated cash, order outcomes and common-mark risk for replay ABI v2."""
from decimal import Decimal

import numpy as np
import pytest

from qfe_infra import BacktestConfig
from qfe_infra._replay_abi import Inputs, NativeReplay


def account(opens, quantities, *, closes=None, capital=1000, minimum=0, per_share=0, **settings):
    opening = np.array(opens, dtype=np.float64)
    closing = opening.copy() if closes is None else np.array(closes, dtype=np.float64)
    times = np.arange(len(opening), dtype=np.int64)
    ratio = np.ones(opening.shape, dtype=np.int64)
    symbols = tuple(f"S{i}" for i in range(opening.shape[1]))
    cfg = BacktestConfig(".", symbols, initial_capital=capital, minimum_commission=minimum,
                         commission_per_share=per_share, **settings)
    return Inputs(cfg, times, opening, closing, np.zeros_like(ratio), ratio.copy(), ratio, ratio.copy(),
                  np.array([quantities], dtype=np.int64))


@pytest.fixture
def replay(replay_library):
    return NativeReplay(replay_library)


@pytest.mark.parametrize("second,minimum,accepted", [
    ("39.8", 0, False), ("39.7", 0, True), ("39.7", 1, False),
])
def test_later_buy_depends_on_slippage_and_both_fees(replay, second, minimum, accepted):
    # Reconstruct the hypothetical two-fill balance sheet at unadjusted opening marks.
    b = Decimal(second)
    cost_a = 300 * Decimal("1.01") + minimum
    cost_b = 10 * b * Decimal("1.01") + minimum
    opening_nav = 1000 - cost_a - cost_b + 300 + 10 * b
    assert (10 * b <= Decimal("0.4") * opening_nav) == accepted

    data = account([[30, 39], [30, float(b)]], [[10, 10], [0, 0]],
                   closes=[[30, 39], [31, 35]], slippage_bps=100,
                   max_position_weight=.4, minimum=minimum)
    out = replay.run(data)
    assert out.status.tolist() == [[[1, 1 if accepted else 20], [0, 0]]]
    assert out.positions.tolist() == [[[0, 0], [10, 10 if accepted else 0]]]
    np.testing.assert_allclose(out.reserved[0], [696.9 + 2 * minimum, 0], rtol=0, atol=1e-10)
    cash = 1000 - cost_a - (cost_b if accepted else 0)
    assert out.cash[0, 1] == pytest.approx(float(cash), abs=1e-10)
    assert out.nav[0, 1] == pytest.approx(float(cash + 310 + 350 * accepted), abs=1e-10)
    assert out.commission.tolist() == [[0, minimum * (1 + accepted)]]
    assert out.fees.tolist() == [[[minimum, minimum * accepted], [0, 0]]]
    np.testing.assert_allclose(out.prices[0], [[30.3, float(b) * 1.01 * accepted], [0, 0]],
                               rtol=0, atol=1e-10)


def test_partial_sale_does_not_remark_remaining_shares_at_sale_price(replay):
    data = account([[30, 39], [30, 39], [30, 39.63]], [[10, 0], [-5, 10], [0, 0]],
                   slippage_bps=100, max_position_weight=.4)
    out = replay.run(data)
    # Five unsold shares remain worth 150. Marking them at 148.50 would reject B.
    cash = Decimal("1000") - 303 + Decimal("148.50") - Decimal("396.30") * Decimal("1.01")
    nav = cash + 150 + Decimal("396.30")
    assert Decimal(".4") * (nav - Decimal("1.5")) < Decimal("396.30") < Decimal(".4") * nav
    assert out.status.tolist() == [[[1, 0], [1, 1], [0, 0]]]
    assert out.positions.tolist() == [[[0, 0], [10, 0], [5, 10]]]
    assert out.nav[0, -1] == pytest.approx(float(nav), abs=1e-10)
    assert out.cash[0, -1] == pytest.approx(float(cash), abs=1e-10)


def test_split_releases_later_reservation_before_gap_and_permits_odd_lot_exit(replay):
    data = account([[10, 10], [10, 10], [13, 40], [np.nan, 44], [12, 40]],
                   [[0, 20], [60, 20], [0, -5], [10, 5], [10, -10]],
                   closes=[[10, 10], [10, 10], [12, 40], [np.nan, 44], [12, 40]], lot_size=10)
    data.dividend_units[2, 1] = 1
    data.denominator[2, 1] = 4
    out = replay.run(data)
    # The dividend pays on 20 shares. A's gap costs 780 and needs B's released 200.
    # The following gap in A carries its last mark. Only a full exit can sell five B.
    assert out.status.tolist() == [[[0, 1], [1, 3], [0, 1], [5, 6], [2, 7]]]
    assert out.positions.tolist() == [[[0, 0], [0, 20], [60, 5], [60, 0], [60, 0]]]
    assert out.cash.tolist() == [[1000, 800, 40, 260, 260]]
    assert out.nav.tolist() == [[1000, 1000, 960, 980, 980]]
    assert out.reserved.tolist() == [[200, 800, 0, 0, 0]]
    assert out.prices.tolist() == [[[0, 10], [13, 0], [0, 44], [0, 0], [0, 0]]]


def test_missing_open_cancels_in_submission_order_and_frees_cash_for_next_close(replay):
    data = account([[10, 10], [11, np.nan], [10, 10]], [[50, 50], [100, 0], [0, 1]],
                   closes=[[10, 10], [10, np.nan], [10, 10]])
    out = replay.run(data)
    # The second reservation is active when the first opening fill is checked.
    assert out.status.tolist() == [[[19, 4], [1, 0], [0, 9]]]
    assert out.reserved.tolist() == [[1000, 1000, 0]]
    assert out.cash.tolist() == [[1000, 1000, 0]]
    assert out.nav.tolist() == [[1000, 1000, 1000]]


def test_sell_commission_must_be_funded_at_close_and_again_at_open(replay):
    data = account([[10], [10], [.05], [10]], [[100], [-100], [-100], [0]],
                   capital=1010, minimum=10)
    out = replay.run(data)
    assert out.status.tolist() == [[[1], [18], [8], [0]]]
    assert out.commission.tolist() == [[0, 10, 10, 10]]
    assert out.cash.tolist() == [[1010, 0, 0, 0]]
    assert out.nav.tolist() == [[1010, 1000, 5, 1000]]


def test_close_weight_check_includes_inventory_and_commissions(replay):
    data = account([[10], [10], [10], [11]], [[30], [10], [-5], [0]],
                   max_position_weight=.4, minimum=1, per_share=.1)
    out = replay.run(data)
    # Ten more shares would reach exactly 40% of initial capital, but exceed
    # 40% of equity after fees. The last sale pays the minimum commission.
    assert out.status.tolist() == [[[1], [10], [1], [0]]]
    assert out.fees.tolist() == [[[3], [0], [1], [0]]]
    assert out.reserved.tolist() == [[303, 0, 0, 0]]
    assert out.cash.tolist() == [[1000, 697, 697, 751]]
    assert out.nav.tolist() == [[1000, 997, 997, 1026]]


@pytest.mark.parametrize("numerator,denominator,reason", [
    (1, 3, "fractional shares"), (2**63 - 1, 1, "overflow"),
])
def test_unrepresentable_share_count_aborts_replay(replay, numerator, denominator, reason):
    data = account([[10], [10], [10]], [[2], [0], [0]])
    data.numerator[2, 0] = numerator
    data.denominator[2, 0] = denominator
    with pytest.raises(ValueError, match=reason):
        replay.run(data)


def test_signed_changes_agree_with_callback_engine(replay, make_config):
    from qfe_infra import Backtest
    from qfe_infra.strategy import Strategy

    changes = [[10, 10], [-5, 2], [10, -30], [1, 0]]

    class Signed(Strategy):
        def calculate_signals(self, event):
            for symbol, shares in zip(self.symbol_list, changes[self.bars.bar_index - 1]):
                if shares:
                    self.emit_shares(symbol, shares)

    prices = (15, 18, 25, 23)
    cfg = make_config(symbols=("A", "B"), opens=prices, slippage_bps=50, initial_capital=1000,
                      max_position_weight=.3)
    book = Backtest(cfg, strategy=Signed).simulate_trading()
    data = account([[p, p] for p in prices], changes, minimum=1.3, per_share=.013, slippage_bps=50,
                   max_position_weight=.3)
    out = replay.run(data)
    assert book.signals.shares.tolist() == [10, 10, -5, 2, 10, -30, 1]
    assert out.status.tolist() == [[[1, 1], [1, 1], [10, 7], [2, 0]]]
    assert book.orders.status.tolist() == ["FILLED"] * 4 + ["REJECTED", "REJECTED", "CANCELLED"]
    assert book.orders.reason.iloc[4:6].tolist() == [
        "max_position_weight exceeded", "short selling is not supported in cash-only v1"]
    np.testing.assert_array_equal(out.positions[0], book.positions.iloc[1:])
    for array, column in [(out.cash, "cash"), (out.nav, "total"), (out.commission, "commission"),
                          (out.reserved, "reserved_cash")]:
        np.testing.assert_allclose(array[0], book.equity[column].iloc[1:], rtol=0, atol=1e-9)
    np.testing.assert_allclose(out.prices[out.status == 1], book.fills.fill_price)
    np.testing.assert_allclose(out.fees[out.status == 1], book.fills.commission)
