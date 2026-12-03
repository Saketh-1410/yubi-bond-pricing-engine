"""
Yield curve models and interpolation.

Implements:
  1. Linear interpolation on input curve points
  2. Nelson-Siegel parametric model
  3. Bootstrap from par rates

All yields are expressed as annual rates (decimal).
"""
from __future__ import annotations

import math
from typing import List, Optional, Tuple

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import minimize

from src.domain.models import MarketData, YieldCurvePoint


class LinearInterpolatedCurve:
    """Piecewise-linear yield curve interpolation with flat extrapolation."""

    def __init__(self, points: List[YieldCurvePoint]) -> None:
        pts = sorted(points, key=lambda p: p.tenor_years)
        self._tenors = np.array([p.tenor_years for p in pts])
        self._yields = np.array([p.yield_rate for p in pts])

    def yield_at(self, tenor: float) -> float:
        """Return interpolated/extrapolated yield at given tenor (years)."""
        return float(np.interp(tenor, self._tenors, self._yields))

    def discount_factor(self, tenor: float) -> float:
        """Continuously compounded discount factor exp(-y × t)."""
        y = self.yield_at(tenor)
        return math.exp(-y * tenor) if tenor > 0 else 1.0

    def spot_rate(self, tenor: float) -> float:
        return self.yield_at(tenor)


class CubicSplineCurve:
    """Natural cubic spline interpolation — C2-smooth."""

    def __init__(self, points: List[YieldCurvePoint]) -> None:
        pts = sorted(points, key=lambda p: p.tenor_years)
        tenors = np.array([p.tenor_years for p in pts])
        yields = np.array([p.yield_rate for p in pts])
        self._cs = CubicSpline(tenors, yields, bc_type="natural")
        self._min_t = tenors[0]
        self._max_t = tenors[-1]
        self._min_y = yields[0]
        self._max_y = yields[-1]

    def yield_at(self, tenor: float) -> float:
        if tenor < self._min_t:
            return float(self._min_y)
        if tenor > self._max_t:
            return float(self._max_y)
        return float(self._cs(tenor))

    def discount_factor(self, tenor: float) -> float:
        y = self.yield_at(tenor)
        return math.exp(-y * tenor) if tenor > 0 else 1.0


class NelsonSiegelCurve:
    """
    Nelson-Siegel parametric yield curve.

    y(t) = β₀ + (β₁ + β₂) × (τ/t) × (1 - exp(-t/τ)) - β₂ × exp(-t/τ)

    Parameters:
      β₀  — long-run level
      β₁  — short-term component (slope)
      β₂  — medium-term hump
      τ   — decay parameter (> 0)
    """

    def __init__(self, beta0: float, beta1: float, beta2: float, tau: float) -> None:
        if tau <= 0:
            raise ValueError(f"Nelson-Siegel τ must be > 0, got {tau}")
        self.beta0 = beta0
        self.beta1 = beta1
        self.beta2 = beta2
        self.tau = tau

    @classmethod
    def fit(cls, points: List[YieldCurvePoint]) -> "NelsonSiegelCurve":
        """Least-squares calibration to observed yield curve points."""
        tenors = np.array([p.tenor_years for p in points])
        yields = np.array([p.yield_rate for p in points])

        def model(t: np.ndarray, b0: float, b1: float, b2: float, tau: float) -> np.ndarray:
            et = np.exp(-t / tau)
            factor = (1 - et) / (t / tau)
            return b0 + (b1 + b2) * factor - b2 * et

        def objective(params: np.ndarray) -> float:
            b0, b1, b2, log_tau = params
            tau = math.exp(log_tau)
            pred = model(tenors, b0, b1, b2, tau)
            return float(np.sum((pred - yields) ** 2))

        # Initial guess: β₀ ≈ long yield, β₁ ≈ -(long-short), τ = 2 years
        b0_init = yields[-1]
        b1_init = yields[0] - yields[-1]
        result = minimize(
            objective,
            x0=[b0_init, b1_init, 0.0, math.log(2.0)],
            method="L-BFGS-B",
            bounds=[
                (-0.05, 0.3),   # β₀
                (-0.3, 0.3),    # β₁
                (-0.3, 0.3),    # β₂
                (math.log(0.1), math.log(20)),  # log τ
            ],
            options={"maxiter": 1000, "ftol": 1e-12},
        )
        b0, b1, b2, log_tau = result.x
        return cls(b0, b1, b2, math.exp(log_tau))

    def yield_at(self, tenor: float) -> float:
        if tenor <= 0:
            return self.beta0 + self.beta1  # instantaneous forward
        et = math.exp(-tenor / self.tau)
        factor = (1 - et) / (tenor / self.tau)
        return self.beta0 + (self.beta1 + self.beta2) * factor - self.beta2 * et

    def discount_factor(self, tenor: float) -> float:
        y = self.yield_at(tenor)
        return math.exp(-y * tenor) if tenor > 0 else 1.0

    def forward_rate(self, t1: float, t2: float) -> float:
        """Continuously compounded forward rate from t1 to t2."""
        if t2 <= t1:
            raise ValueError("t2 must be > t1")
        df1 = self.discount_factor(t1)
        df2 = self.discount_factor(t2)
        return -math.log(df2 / df1) / (t2 - t1)


def build_curve(market_data: MarketData, model: str = "cubic") -> object:
    """
    Factory: build a yield curve from market data.

    model: 'linear' | 'cubic' | 'nelson_siegel'
    """
    pts = market_data.yield_curve
    if model == "linear":
        return LinearInterpolatedCurve(pts)
    if model == "cubic":
        return CubicSplineCurve(pts)
    if model == "nelson_siegel":
        return NelsonSiegelCurve.fit(pts)
    raise ValueError(f"Unknown curve model: {model}")
