"""Compare a terminal forward with the actual timing of Phase 15C settlement."""
from datetime import date
from decimal import Decimal
import json

from examples.futures_account import roll
from quant_engine.accounts.clearing import clear_futures, reconcile_futures
from quant_engine.derivatives import DiscountCurve, ParRate, forward


def check():
    expiry = date(2024, 3, 18)
    close = "2024-03-11T21:00Z"
    quote = ParRate(payments=(expiry,), rate=.05, observed_at=close,
                    published_at=close, available_at=close, revision="demo")
    curve = DiscountCurve(as_of=close, quotes=(quote,))
    # Choose spot so no-arbitrage carry gives precisely the tradeable 100 tick.
    spot = 100 / (1 + .05*7/365)
    fair = forward(curve, spot=spot, maturity=expiry)
    scenario = roll()
    scenario["orders"] = scenario["orders"][:1]
    scenario["cutoffs"][expiry] = "2024-03-18T21:00Z"
    rows = clear_futures(**scenario)
    reconcile_futures(rows, **scenario)
    flows = [r.variation + sum(c.amount for c in r.corrections) for r in rows]
    entry, = rows[0].fills
    final, = rows[-1].clearing
    payoff = entry.signed * final.contract.multiplier * (final.mark.price - entry.price)
    fees = sum(r.fees for r in rows)
    if (abs(fair.value(float(entry.price))) > 1e-12 or final.mark.kind != "final"
            or payoff != sum(flows) or rows[-1].cash != Decimal(scenario["capital"]) + payoff - fees):
        raise ArithmeticError("Forward or settlement mismatch")
    return dict(synthetic=True, as_of=close, spot=spot, delivery=fair.delivery_price,
                dates=curve.dates, factors=curve.factors, gross_usd=payoff, fees=fees,
                daily_usd={str(r.day): v for r, v in zip(rows, flows)},
                pv_daily=sum(float(v)*curve.discount(r.day) for r, v in zip(rows, flows)),
                pv_terminal=float(payoff)*fair.discount, ending_cash=rows[-1].cash)


if __name__ == "__main__":
    print(json.dumps(check(), default=str, indent=2))
