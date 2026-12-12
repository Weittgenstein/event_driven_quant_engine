"""Compute aligned factors and preserve gaps until the final selection step."""

import numpy as np
import pandas as pd
from pandas.api.types import is_float_dtype, is_integer_dtype

from .registry import FactorRegistry


class FactorEngine:
    def __init__(self, panel, registry=None):
        self.panel = panel
        self.registry = FactorRegistry() if registry is None else registry

    def compute(self, names, *, as_of=None, eligible_only=True):
        """Return a (datetime, symbol) table with one numeric column per factor."""
        if isinstance(names, str):
            raise ValueError("Pass a sequence of factor names")
        names = tuple(names)
        if not names or len(names) != len(set(names)):
            raise ValueError("Request one or more distinct factor names")
        factors = [self.registry.get(name) for name in names]
        cutoff = self.panel.sessions[-1] if as_of is None else as_of
        cache = {}

        def field(name):
            if name not in cache:
                try:
                    cache[name] = self.panel.history(name, as_of=cutoff)
                except KeyError:
                    raise ValueError(f"Unknown panel field: {name}") from None
            return cache[name]

        observed = field("observed")
        if observed.empty:
            raise ValueError("No sessions through the requested cutoff")
        index = pd.MultiIndex.from_product([observed.index, observed.columns])
        output = {}
        for factor in factors:
            inputs = {name: field(name).copy() for name in factor.inputs}
            values = factor.formula(inputs)
            if (not isinstance(values, pd.DataFrame) or not values.index.equals(observed.index)
                    or not values.columns.equals(observed.columns)):
                raise ValueError(f"{factor.name}: expected the original date and symbol axes")
            if not all(is_float_dtype(t) or is_integer_dtype(t) for t in values.dtypes):
                raise TypeError(f"{factor.name}: expected real numeric factor values")
            values = values.astype(float)
            if np.isinf(values.to_numpy()).any():
                raise ValueError(f"{factor.name}: infinite factor values")
            ready = observed.rolling(factor.lookback).sum().eq(factor.lookback)
            output[factor.name] = values.where(ready).to_numpy().reshape(-1)
        result = pd.DataFrame(output, index=index)
        if eligible_only:
            result = result.loc[field("eligible").to_numpy().reshape(-1)]
        result.attrs["factors"] = [factor.metadata() for factor in factors]
        return result
