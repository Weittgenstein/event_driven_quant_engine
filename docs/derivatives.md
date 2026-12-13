# Stochastic analysis and European pricing

## Brownian increments and stock paths

The [shared routines](../src/quant_engine/stochastic.py) use model years.
The numerical grid is independent of exchange sessions. Supply a strictly
increasing grid starting at zero. Prices are in one currency per share,
drifts and continuously compounded rates in decimals per year and volatility
in decimals per square root year.

```python
from quant_engine.stochastic import GBM, brownian_increments

times = [0, .25, .5, 1]
dw = brownian_increments(times, paths=8192, seed=1601,
                         correlation=[[1, -.4], [-.4, 1]])
physical = GBM(spot=100, volatility=.2, drift=.08, measure="P")
pricing = GBM(spot=100, volatility=.2, drift=.05, measure="Q")
levels = physical.paths(times, dw[:, :, 0])
mean, variance = physical.moments(1)
```

The array axes are path, interval and Brownian factor. The covariance in
each interval is its length times the specified correlation matrix. Use a
local [NumPy Generator](https://numpy.org/doc/stable/reference/random/generator.html)
with PCG64. Hold the seed, grid, factor ordering, code and numerical environment
fixed for replay. Cholesky handles positive definite inputs. Singular
correlations use a symmetric eigendecomposition and clip only roundoff-scale
negative eigenvalues. Reject an indefinite matrix.

For a non-dividend-paying stock with constant coefficients,
`dS/S = b dt + σ dW`. A path includes the initial spot and uses the exact
transition `S(t) = S(0) exp((b − σ²/2)t + σ W(t))`. Its level mean is
`m = S(0) exp(bt)` and variance is `m² expm1(σ²t)`. This eliminates time
discretization bias for these observations. To compare coarse and fine
paths with the same noise, sum the fine increments within each coarse step.

Under P, b is the physical expected return. Under Q, b is the constant
short rate r with the money-market account as numeraire. Discounted prices
are martingales under Q. The two processes specify separate laws.
Sharing shocks is a numerical coupling. No likelihood ratio or empirical
forecast is inferred. See the [P/Q boundary](architecture.md#shared-state-and-the-pq-boundary).

## European claims

```python
from quant_engine.derivatives import EuropeanOption, black_scholes, monte_carlo

option = EuropeanOption(kind="call", strike=100, maturity=1)
analytic = black_scholes(pricing, option)
estimate = monte_carlo(pricing, option, paths=100_000, seed=1604)
```

All pricers require Q and value the payoff on one share in today's currency.
For a [European option under Black–Scholes](https://ocw.mit.edu/courses/18-642-topics-in-mathematics-with-applications-in-finance-fall-2024/resources/18642-lecture-21-version-2_mp4/),
the value is the expectation of the terminal payoff discounted by `exp(−rT)`.
Both `call` and `put` accept zero remaining time, zero volatility and negative
rates. In deterministic cases apply the payoff sign to spot minus discounted
strike, floored at zero. For stochastic claims the analytic reference
uses the normal tail function and put–call parity. Tests also integrate
each discounted payoff directly against the normal density.

Monte Carlo uses one exact step and independent paths. The reported standard
error is the sample standard deviation of discounted payoffs divided by the
square root of the path count. The 95% interval uses a normal approximation.
Inspect `positive_payoffs`. Rare events can make this approximation poor.
A stochastic sample with no measured dispersion reports unavailable error
and interval (`None`). Only deterministic values have a known zero error.

## Finite differences

Install the optional solver with `.venv/bin/python -m pip install -e ".[pricing]"`.
It uses SciPy's [public banded solver](https://docs.scipy.org/doc/scipy/reference/generated/scipy.linalg.solve_banded.html)
and imports SciPy only for a nondegenerate PDE solve. The GBM, analytic and
Monte Carlo APIs need only the base environment.

```python
from quant_engine.derivatives import finite_difference

price = finite_difference(pricing, option, space_steps=640, time_steps=256, log_width=2)
```

In the backward pricing equation let τ be time remaining, B = K exp(−rτ),
y = S/B and V = B u(y,τ). The drift and discount terms cancel, leaving

```text
∂u/∂τ = (σ² y² / 2) ∂²u/∂y²
u(y,0) = max(±(y − 1), 0)
```

The application fixes the far boundaries at scaled intrinsic value. Use
an even number of equal log intervals on [−L,L] so the payoff kink sits
at y=1. The solver differentiates and interpolates in y, preserving affine
payoffs and hence parity up to roundoff. The default L is the absolute log
forward moneyness plus eight total standard deviations and σ²T/2. When
setting `log_width` explicitly, check truncation by expanding L at fixed
spacing. A forward outside the open interval fails.

The shared `diffusion_generator` centers the first and second derivatives
on nonuniform nodes and rejects negative off-diagonal weights. The
[pricing solver](../src/quant_engine/derivatives/difference.py) uses
[Rannacher startup](https://people.maths.ox.ac.uk/~gilesm/files/giles_carter.pdf)
to damp the payoff kink. Four backward Euler half steps replace the first
two full intervals. Crank–Nicolson covers the rest. Tests compare a small
banded solve with dense equations whose coefficients come from matching
the action of the generator on constant, linear and quadratic functions.
