"""
Core bond pricing mathematics.

Implements the ICMA (market-standard) bond pricing formula:

    DirtyPrice = Σ CF_i / (1 + y/f)^(w + (i-1))

where:
  w   = remaining fraction of first coupon period (from settlement to next coupon)
  f   = coupon frequency
  y   = yield to maturity (annual, same compounding as coupon frequency)

For yield-solving we use a bracketed Newton-Raphson with Brent fallback.

Risk metrics (duration, convexity, DV01) are computed analytically.
"""
from __future__ import annotations

import math
from typing import List, Optional, Tuple

import numpy as np

from src.core.cash_flows import (
    RawCashFlow,
    find_last_next_coupon,
    generate_cash_flows,
)
from src.core.day_count import accrual_fraction, year_fraction
from src.domain.enums import CouponFrequency, DayCountConvention
from src.domain.models import BondTermSheet, CashFlow, PriceResult

_CONVERGENCE_TOL = 1e-10
_MAX_ITER = 100
_MIN_YIELD = -0.09999  # -9.999%
_MAX_YIELD = 0.49999   # 49.999%


# ---------------------------------------------------------------------------
# Discount factor helpers
# ---------------------------------------------------------------------------

def compound_df(yield_annual: float, t_periods: float, frequency: int) -> float:
    """
    Discrete compounding discount factor.

    df = 1 / (1 + y/f)^(t × f)   [t in years, f = coupon frequency]
    """
    return (1.0 + yield_annual / frequency) ** (-t_periods * frequency)


def continuous_df(yield_annual: float, t_years: float) -> float:
    """Continuous compounding discount factor: exp(-y × t)."""
    return math.exp(-yield_annual * t_years)


# ---------------------------------------------------------------------------
# Period time helpers
# ---------------------------------------------------------------------------

def _period_exponents(
    bond: BondTermSheet,
    settlement: date,
    flows: List[RawCashFlow],
    *,
    next_coupon: date,
    prev_coupon: date,
) -> Tuple[List[float], float]:
    """
    Compute (exponents, ai_fraction) for the ICMA pricing formula.

    exponent[i] = w + (i)   where w = remaining fraction of first period
    ai_fraction = fraction elapsed since last coupon = 1 - w
    """
    from datetime import date as _date

    frequency = int(bond.coupon_frequency) if bond.coupon_frequency != CouponFrequency.ZERO else 1

    # Accrual fraction: (ai_frac, rem_frac) = (elapsed, remaining) of current period
    ai_frac, rem_frac = accrual_fraction(
        last_coupon=prev_coupon,
        settlement=settlement,
        next_coupon=next_coupon,
        convention=bond.day_count,
        frequency=frequency,
    )

    w = rem_frac  # remaining fraction of FIRST period (settlement → next coupon)

    exponents = []
    for i, cf in enumerate(flows):
        exponents.append(w + i)  # i-th cash flow: 0-indexed after settlement

    return exponents, ai_frac


# ---------------------------------------------------------------------------
# Main pricing function
# ---------------------------------------------------------------------------

def price_from_yield(
    bond: BondTermSheet,
    settlement,
    ytm: float,
    flows: List[RawCashFlow],
    next_coupon,
    prev_coupon,
) -> Tuple[float, float, float, List[Tuple[float, float]]]:
    """
    Price a bond from yield-to-maturity.

    Returns:
        (dirty_price, clean_price, accrued_interest, [(exponent, discount_factor), ...])
    All prices are per unit of face value (i.e., as % if face=100).
    """
    if not flows:
        # Bond has matured or no future cash flows
        return 0.0, 0.0, 0.0, []

    frequency = int(bond.coupon_frequency) if bond.coupon_frequency != CouponFrequency.ZERO else 1

    exponents, ai_frac = _period_exponents(
        bond, settlement, flows,
        next_coupon=next_coupon, prev_coupon=prev_coupon
    )

    # Coupon per period (as % of face)
    coupon_per_period = bond.face_value * bond.coupon_rate / max(frequency, 1)
    accrued = bond.face_value * bond.coupon_rate / max(frequency, 1) * ai_frac

    dirty = 0.0
    df_list: List[Tuple[float, float]] = []

    if bond.coupon_frequency == CouponFrequency.ZERO:
        # Zero-coupon: ACT/ACT ICMA is undefined (no coupon period); use ISDA year fraction.
        from src.core.day_count import _year_fraction_act_act_isda
        t_years = _year_fraction_act_act_isda(settlement, flows[0].date)
        df = continuous_df(ytm, t_years)
        dirty = flows[0].principal * df
        df_list.append((t_years, df))
    else:
        for i, (cf, exp) in enumerate(zip(flows, exponents)):
            df = (1.0 + ytm / frequency) ** (-exp)
            pv = cf.total * df
            dirty += pv
            df_list.append((exp / frequency, df))  # store time in years

    clean = dirty - accrued
    return dirty, clean, accrued, df_list


# ---------------------------------------------------------------------------
# Yield solver
# ---------------------------------------------------------------------------

def _dirty_price_derivative(
    bond: BondTermSheet,
    flows: List[RawCashFlow],
    exponents: List[float],
    ytm: float,
) -> Tuple[float, float]:
    """
    Compute (dirty_price, dP/dy) analytically.

    dP/dy = -Σ exp_i × CF_i / (1 + y/f)^(exp_i + 1) / f
    """
    frequency = int(bond.coupon_frequency) if bond.coupon_frequency != CouponFrequency.ZERO else 1
    pv = 0.0
    dpv = 0.0

    if bond.coupon_frequency == CouponFrequency.ZERO:
        # Handled separately in Newton loop
        return 0.0, 0.0

    for cf, exp in zip(flows, exponents):
        base = 1.0 + ytm / frequency
        df = base ** (-exp)
        pv += cf.total * df
        dpv += -exp * cf.total * df / (base * frequency)

    return pv, dpv


def yield_from_price(
    bond: BondTermSheet,
    settlement,
    target_dirty_price: float,
    flows: List[RawCashFlow],
    next_coupon,
    prev_coupon,
    *,
    guess: float = 0.05,
) -> float:
    """
    Solve YTM via Newton-Raphson with Brent fallback.

    Finds y such that price_from_yield(..., y) == target_dirty_price.
    """
    if not flows:
        raise ValueError("Cannot solve yield for bond with no future cash flows")

    frequency = int(bond.coupon_frequency) if bond.coupon_frequency != CouponFrequency.ZERO else 1

    exponents, _ = _period_exponents(
        bond, settlement, flows,
        next_coupon=next_coupon, prev_coupon=prev_coupon
    )

    if bond.coupon_frequency == CouponFrequency.ZERO:
        # Zero-coupon: closed-form inversion of continuous discounting.
        from src.core.day_count import _year_fraction_act_act_isda
        t_years = _year_fraction_act_act_isda(settlement, flows[0].date)
        if t_years <= 0:
            raise ValueError("Zero-coupon bond settlement at or after maturity")
        return -math.log(target_dirty_price / flows[0].principal) / t_years

    def f(y: float) -> Tuple[float, float]:
        pv, dpv = _dirty_price_derivative(bond, flows, exponents, y)
        return pv - target_dirty_price, dpv

    y = guess
    for _ in range(_MAX_ITER):
        residual, deriv = f(y)
        if abs(residual) < _CONVERGENCE_TOL:
            return y
        if abs(deriv) < 1e-15:
            break  # degenerate gradient — fall through to Brent
        y_new = y - residual / deriv
        y_new = max(_MIN_YIELD, min(_MAX_YIELD, y_new))
        if abs(y_new - y) < _CONVERGENCE_TOL:
            return y_new
        y = y_new

    # Brent's method fallback for robustness
    return _brent_solve(lambda y_: f(y_)[0], _MIN_YIELD, _MAX_YIELD)


def _brent_solve(func, a: float, b: float, tol: float = 1e-10) -> float:
    """Brent's root-finding method (guaranteed convergence on [a, b])."""
    fa, fb = func(a), func(b)
    if fa * fb > 0:
        raise ValueError(
            f"Brent: f(a) and f(b) must have opposite signs. "
            f"f({a:.4f})={fa:.6f}, f({b:.4f})={fb:.6f}"
        )

    if abs(fa) < abs(fb):
        a, b = b, a
        fa, fb = fb, fa

    c, fc = a, fa
    mflag = True
    s = d = 0.0

    for _ in range(_MAX_ITER):
        if abs(b - a) < tol:
            return b

        if fa != fc and fb != fc:
            # Inverse quadratic interpolation
            s = (
                a * fb * fc / ((fa - fb) * (fa - fc))
                + b * fa * fc / ((fb - fa) * (fb - fc))
                + c * fa * fb / ((fc - fa) * (fc - fb))
            )
        else:
            s = b - fb * (b - a) / (fb - fa)

        cond1 = not (3 * a + b) / 4 < s < b and not b < s < (3 * a + b) / 4
        cond2 = mflag and abs(s - b) >= abs(b - c) / 2
        cond3 = not mflag and abs(s - b) >= abs(c - d) / 2
        cond4 = mflag and abs(b - c) < tol
        cond5 = not mflag and abs(c - d) < tol

        if cond1 or cond2 or cond3 or cond4 or cond5:
            s = (a + b) / 2
            mflag = True
        else:
            mflag = False

        fs = func(s)
        d, c, fc = c, b, fb

        if fa * fs < 0:
            b, fb = s, fs
        else:
            a, fa = s, fs

        if abs(fa) < abs(fb):
            a, b = b, a
            fa, fb = fb, fa

    return b


# ---------------------------------------------------------------------------
# Risk metrics
# ---------------------------------------------------------------------------

def compute_risk_metrics(
    bond: BondTermSheet,
    settlement,
    ytm: float,
    dirty_price: float,
    flows: List[RawCashFlow],
    df_exponents: List[Tuple[float, float]],  # (time_in_years, discount_factor)
) -> Tuple[float, float, float, float]:
    """
    Compute (Macaulay duration, modified duration, DV01, convexity).

    All durations are in years.
    DV01 is absolute price change per 1 basis point move (dollar value of 1 bp).
    """
    if not flows or dirty_price <= 0:
        return 0.0, 0.0, 0.0, 0.0

    frequency = int(bond.coupon_frequency) if bond.coupon_frequency != CouponFrequency.ZERO else 2

    face = bond.face_value

    # Macaulay duration = (1/P) × Σ t_i × PV(CF_i)
    mac_dur = 0.0
    conv = 0.0

    for cf, (t_years, df) in zip(flows, df_exponents):
        pv_cf = cf.total * df
        mac_dur += t_years * pv_cf
        # Convexity = (1/P) × Σ t_i × (t_i + dt) × PV(CF_i) / (1+y/f)^2
        # where dt = 1/f (one period)
        dt = 1.0 / frequency
        conv += t_years * (t_years + dt) * pv_cf

    mac_dur /= dirty_price
    conv /= dirty_price * (1.0 + ytm / frequency) ** 2

    # Modified duration = Macaulay duration / (1 + y/f)
    mod_dur = mac_dur / (1.0 + ytm / frequency)

    # DV01 = modified_duration × dirty_price × 0.0001
    dv01 = mod_dur * dirty_price * 0.0001

    return mac_dur, mod_dur, dv01, conv
