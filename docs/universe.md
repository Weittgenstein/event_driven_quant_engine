# Daily research panels and dynamic universes

Run this offline example from the project root with the local package installed.

```bash
.venv/bin/python examples/research_panel.py
.venv/bin/python examples/research_panel.py --as-of 2024-01-04
```

The first stock has a suspension on January 4. The second stock starts trading on
January 3, but membership becomes known on January 4. With two observations
required, only BBB qualifies at the January 4 close. Both qualify the next day.

## Load daily inputs

```python
from quant_engine.universe import MarketPanel, UniverseChange

changes = [
    UniverseChange("AAA", effective="2024-01-02", known_on="2024-01-02", member=True),
    UniverseChange("BBB", effective="2024-01-03", known_on="2024-01-04", member=True),
    UniverseChange("AAA", effective="2024-01-04", known_on="2024-01-04", suspended=True),
    UniverseChange("AAA", effective="2024-01-05", known_on="2024-01-05", suspended=False),
]
panel = MarketPanel.from_csv("daily", ["AAA", "BBB"], changes=changes, min_history=2)
prices = panel.history("close", as_of="2024-01-04")
pool = panel.eligible_symbols("2024-01-04")
today = panel.cross_section("2024-01-04", eligible_only=True)
training_rows = panel.to_long(as_of="2024-01-04", eligible_only=True)
```

Each symbol needs its own standard daily CSV with UTC-midnight labels.
The default timeline is the union of observed dates. Supply an ordered
`sessions` sequence covering all bars to reveal dates absent from every file.
Unexpected dates raise an error. Missing bars remain missing.

For a [US equity snapshot](datasets.md#csv-snapshot-contract) use
`MarketPanel.from_snapshot(directory, changes=changes, min_history=2)` with
changes for the snapshot symbols. This checks SHA-256, row counts and action
column presence against the manifest. The database extra supplies the XNYS
calendar for the full requested interval. No database connection is required.

## Information available at each close

Each state change takes effect on the later of its effective date and the
first session when the information was available at the close. Map announcements
after the close to the next session. A late report for an older effective date
cannot override a newer known state. Changes to the same state on the same
effective date for one symbol are rejected. Membership and suspension change
independently and persist until explicitly changed.

With explicit changes, every symbol starts outside the universe and unsuspended.
An empty list leaves the pool empty. If changes are omitted, membership starts
with the first observed bar and persists even through gaps. This fallback is
useful for exploration. It cannot establish historical index membership, IPO
or delisting dates. Supply historical symbols, including former constituents,
and their dated changes for studies of an index. A list of today's survivors
can introduce survivorship bias.

| Field | Meaning at the close |
| --- | --- |
| `observed` | A validated bar is available |
| `member` | Membership state known by that close |
| `suspended` | Latest known suspension state |
| `tradable` | Observed, positive volume and no known suspension |
| `history_ready` | At least `min_history` consecutive observed bars including today |
| `eligible` | Member, tradable and history ready |

The history count includes pre-membership bars and zero-volume observations.
A gap resets it. The tradability filter uses daily volume known at the close
and cannot be used to claim execution at that day's open.

## Prices and returns

`history` returns a date-by-symbol matrix. `cross_section` selects an exact
session. `to_long` returns a DataFrame indexed by datetime and symbol.
The latter two include ineligible rows unless filtered. Every history cutoff
is inclusive. Keep the full calendar while calculating rolling features so
a missing session cannot disappear through early filtering.

Raw OHLCV, div_cash, split_factor and one-session returns are available.
Ordinary observations without action columns assume zero cash and factor one.
Returns use `(close * split_factor + div_cash) / prior_close - 1` and remain
undefined when either adjacent observation is absent. Provider-adjusted closes
are excluded. Research matrices use float64. Execution retains its existing
accounting and common-timeline rules.

This is an offline research API. Callers choose the cutoff and must not use
future sessions or the full symbol inventory as historical features. Source
revisions cannot be reconstructed from a single snapshot. Union replay
preserves gaps as described below.

## Daily union replay

Use `BacktestConfig(directory, symbols, alignment="union")` for standard
daily UTC-midnight bars. The default remains intersection. Union keeps
every observed date. Supply `sessions=panel.sessions` to include even
market-wide gaps. The calendar must cover the input bars through the end
date. Start, end and warm-up apply to sessions, including gaps.

Missing rows expose NaN prices, volume and returns. A gap breaks rolling
price windows. Corporate actions only apply on observed rows. Unobserved
holdings retain their last closing mark for valuation. This may overstate
or understate equity. No trade can use that mark. A missing next open
cancels the order and releases its reservation. A subsequent trading close
requires a fresh instruction. At a missing or zero-volume close, the
portfolio skips target changes and rejects fixed-size orders. Opening
checks never inspect that session's full-day volume.
