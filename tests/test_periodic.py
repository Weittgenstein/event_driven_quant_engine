import pandas as pd
import pytest

from quant_engine import Backtest
from quant_engine.strategies import PeriodicTargetStrategy


DAYS = ["2024-12-27", "2024-12-30", "2024-12-31", "2025-01-02",
        "2025-01-03", "2025-01-07", "2025-02-03"]


def replay(make_config, frequency, *, missing=(), **kwargs):
    config = make_config(opens=[10] * len(DAYS), dates=DAYS, **kwargs)
    schedule = {day: {"AAPL": .5} for day in DAYS if day not in missing}
    return Backtest(config, strategy=PeriodicTargetStrategy,
                    strat_params_dict=dict(schedule=schedule, frequency=frequency)).simulate_trading()


@pytest.mark.parametrize("frequency,indices", [
    ("daily", range(7)), ("weekly", [0, 1, 5, 6]), ("monthly", [0, 3, 6]),
])
def test_first_session_including_short_weeks_and_iso_year(make_config, frequency, indices):
    result = replay(make_config, frequency)
    assert result.signals.datetime.tolist() == [pd.Timestamp(DAYS[i], tz="UTC") for i in indices]
    assert result.fills.timeindex.iloc[0] == pd.Timestamp(DAYS[1], tz="UTC")


def test_warmup_does_not_consume_first_decision_and_missing_date_skips_period(make_config):
    result = replay(make_config, "monthly", warmup_bars=1, missing=[DAYS[3]])
    assert result.signals.datetime.dt.strftime("%Y-%m-%d").tolist() == [DAYS[1], DAYS[6]]


def test_bad_frequency(make_config):
    with pytest.raises(ValueError, match="frequency"):
        replay(make_config, "quarterly")
