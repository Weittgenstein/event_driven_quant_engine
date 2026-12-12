"""Econometric research tools. Install the econometrics extra."""
from .regression import Regression, ols
from .panel import factor_regression, panel_regression

__all__ = ["Regression", "ols", "factor_regression", "panel_regression"]
