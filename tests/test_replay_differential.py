"""Match all session ledgers and make future bars irrelevant to earlier decisions."""
from dataclasses import fields, replace

import numpy as np
import pandas as pd
import pytest

from qfe_infra import BacktestConfig
from qfe_infra.replay import ReplayBatch


def compare(left, right):
    for field in fields(left.ledger):
        x, y = (getattr(result.ledger, field.name) for result in (left, right))
        if x.dtype.kind == "f":
            np.testing.assert_allclose(x, y, rtol=0, atol=1e-8)
        else:
            np.testing.assert_array_equal(x, y)
    for account in range(len(left.quantities)):
        pd.testing.assert_frame_equal(left.orders(account), right.orders(account), rtol=0, atol=1e-10)


@pytest.mark.parametrize("seed", [5, 71, 105, 227, 282, 509, 913, 1010])
def test_differential_and_cutoff(tmp_path, seed, replay_library):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2020-01-02", periods=45, tz="UTC")
    symbols = ("ZZ", "DD", "BB", "AA")
    for symbol in symbols:
        opens, closes = rng.uniform(5, 25, (2, len(days))).round(2)
        table = pd.DataFrame(dict(datetime=days, open=opens, high=np.maximum(opens, closes),
                                  low=np.minimum(opens, closes), close=closes, volume=1000,
                                  div_cash=rng.choice([0, .15, .23], len(days)), split_factor=1))
        table.loc[[12, 27], "split_factor"] = 2
        table.loc[rng.random(len(days)) > .10].to_csv(tmp_path / f"{symbol}.csv", index=False)
    config = BacktestConfig(tmp_path, symbols, alignment="union", sessions=days, warmup_bars=2,
                            initial_capital=1200., max_position_weight=.45, lot_size=1+seed%3,
                            minimum_commission=seed%2, slippage_bps=seed%137)
    shape = (4, len(days)-2, len(symbols))
    changes = rng.integers(-12, 22, shape, dtype=np.int64) * config.lot_size
    changes[rng.random(shape) < .45] = 0
    changes[0, 4:10, 0] = 5
    python = ReplayBatch(config).run(changes)
    native = ReplayBatch(config, library=replay_library).run(changes)
    compare(python, native)
    assert (native.ledger.positions >= 0).all()
    assert (native.ledger.cash >= -1e-8).all()
    assert ((native.ledger.status != 0) == (changes != 0)).all()

    # Cutting the series short only cancels that final close's accepted orders.
    # Their terminal status, fill values and released reservations are horizon dependent.
    n = 21
    cfg = replace(config, end_date=native.sessions[n-1])
    shorter = ReplayBatch(cfg, library=replay_library).run(changes[:, :n])
    for field in fields(native.ledger):
        stop = n - int(field.name in {"status", "reserved", "fees", "prices"})
        np.testing.assert_array_equal(getattr(shorter.ledger, field.name)[:, :stop],
                                      getattr(native.ledger, field.name)[:, :stop])
