"""Long-only allocation with annualized covariance and explicitly dated inputs."""

from dataclasses import dataclass
from math import isfinite

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from .attribution import aligned
from .estimate import covariance_array


@dataclass(frozen=True)
class Limits:
    budget: float = 1.
    max_weight: float = 1.

    def __post_init__(self):
        if not 0 < self.budget <= 1 or not 0 < self.max_weight <= 1:
            raise ValueError("Invalid invested budget or weight cap")


def optimize(covariance, *, method="min_variance", limits=Limits(), expected=None,
             risk_aversion=5.):
    """Solve for a fixed invested fraction, keeping the remaining wealth in cash."""
    matrix = covariance_array(covariance)
    names = covariance.index
    n = len(names)
    budget, cap = limits.budget, limits.max_weight
    if n * cap < budget - 1e-12:
        raise ValueError("Infeasible weight cap")
    if method not in ("min_variance", "risk_parity", "mean_variance"):
        raise ValueError("Unknown portfolio objective")
    if method != "mean_variance" and expected is not None:
        raise ValueError("Expected returns only apply to mean_variance")
    start = np.full(n, budget / n)
    scale = max(float(matrix.diagonal().max()), 1e-12)
    floor = 0.
    if method == "risk_parity":
        if np.linalg.eigvalsh(matrix)[0] <= 0:
            raise ValueError("Risk parity requires positive definite covariance")
        floor = min(1e-10, budget / (2 * n))

        def objective(w):
            # Scale-invariant risk budgeting. The interior optimum equalizes w_i (Cw)_i.
            product = matrix @ w
            variance = w @ product
            return (.5 * np.log(variance) - np.log(w).mean(),
                    product / variance - 1 / (n * w))
    else:
        reward = np.zeros(n)
        if method == "mean_variance":
            if not isfinite(risk_aversion) or risk_aversion <= 0:
                raise ValueError("Risk aversion must be positive")
            reward = aligned(expected, names, "annual returns") / risk_aversion

        def objective(w):
            product = matrix @ w
            return ((.5 * product - reward) @ w / scale, (product - reward) / scale)

    constraints = [dict(type="eq", fun=lambda w: w.sum() - budget, jac=lambda w: np.ones(n))]
    solution = minimize(objective, start, method="SLSQP", jac=True,
                        bounds=[(floor, cap)] * n, constraints=constraints,
                        options={"ftol": 1e-12, "maxiter": 500})
    if not solution.success or not np.isfinite(solution.x).all():
        raise ValueError(f"Optimization failed: {solution.message}")
    w = solution.x
    if abs(w.sum() - budget) > 1e-10 or w.min() < 0 or w.max() > cap + 1e-12:
        raise ValueError("Solution violates portfolio bounds")
    return pd.Series(w * (budget / w.sum()), index=names, name="target_weight")
