"""Two expiry slices priced from the independent discounted payoff formula."""
from datetime import date, timedelta
import json
from math import exp, log, sqrt
from statistics import NormalDist

from quant_engine.derivatives import DiscountCurve, OptionQuote, ParRate, calibrate_surface


def inputs():
    day = date(2024, 3, 11)
    cutoff = "2024-03-11T21:00Z"
    stamp = dict(observed_at=cutoff, published_at=cutoff, available_at=cutoff, revision="first")
    pillars, quotes, held_out = [], [], []
    cdf = NormalDist().cdf
    for days, rate, vol in [(182, .03, .22), (365, .04, .24)]:
        expiry = day + timedelta(days=days)
        t = days / 365
        df = exp(-rate*t)
        pillars.append(ParRate(payments=(expiry,), rate=(1/df-1)/t, **stamp))
        held_out.append((expiry, 105))
        for strike in (85, 95, 100, 105, 115):
            d2 = (log(100/strike) + (rate-.5*vol**2)*t) / (vol*sqrt(t))
            call = 100*cdf(d2+vol*sqrt(t)) - strike*df*cdf(d2)
            for kind, amount in [("call", call), ("put", call-100+strike*df)]:
                quotes.append(OptionQuote(expiry=expiry, strike=strike, kind=kind, premium=amount, **stamp))
    return dict(curve=DiscountCurve(as_of=cutoff, quotes=pillars), spot=100, quotes=quotes, held_out=held_out)


if __name__ == "__main__":
    result = calibrate_surface(**inputs())
    print(json.dumps(dict(as_of=str(result.curve.as_of), synthetic=True, train_rmse=result.train_rmse,
                          holdout_rmse=result.holdout_rmse,
                          held_out=[(str(r.quote.expiry), r.quote.kind, r.implied_vol, r.fitted_vol, r.error)
                                    for r in result.rows if r.held_out]), indent=2))
