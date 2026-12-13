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
