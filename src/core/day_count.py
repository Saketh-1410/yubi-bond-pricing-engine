"""
Day-count convention implementations for bond pricing.

Supported conventions:
  ACT/ACT ICMA  — market standard for government bonds
  ACT/ACT ISDA  — ISDA swap convention
  ACT/360       — money-market / floating rate
  ACT/365       — sterling / gilts
  30/360        — corporate bonds (US)
  30E/360       — Eurobonds (European)
"""
from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Tuple

from src.domain.enums import DayCountConvention


def _actual_days(d1: date, d2: date) -> int:
    """Calendar days between two dates (d2 − d1)."""
    return (d2 - d1).days


def _days_30_360(d1: date, d2: date) -> int:
    """30/360 day count (ISDA 2006 US corporate variant)."""
    y1, m1, dd1 = d1.year, d1.month, d1.day
    y2, m2, dd2 = d2.year, d2.month, d2.day

    # Adjust day-of-month per 30/360 rules
    if dd1 == 31:
        dd1 = 30
    if dd2 == 31 and dd1 == 30:
        dd2 = 30

    return 360 * (y2 - y1) + 30 * (m2 - m1) + (dd2 - dd1)


def _days_30e_360(d1: date, d2: date) -> int:
    """30E/360 (Eurobond) day count — end-of-month adjustment."""
    y1, m1, dd1 = d1.year, d1.month, d1.day
    y2, m2, dd2 = d2.year, d2.month, d2.day

    if dd1 == 31:
        dd1 = 30
    if dd2 == 31:
        dd2 = 30

    return 360 * (y2 - y1) + 30 * (m2 - m1) + (dd2 - dd1)


def _year_fraction_act_act_icma(
    d1: date, d2: date, ref_start: date, ref_end: date, frequency: int
) -> float:
    """
    ACT/ACT ICMA year fraction.

    fraction = actual_days / (days_in_reference_period × frequency)

    ref_start / ref_end define the coupon period that contains the interval.
    """
    if frequency == 0:
        # Zero-coupon: fall back to ACT/ACT ISDA
        return _year_fraction_act_act_isda(d1, d2)

    numerator = _actual_days(d1, d2)
    denominator = _actual_days(ref_start, ref_end) * frequency
    if denominator == 0:
        raise ValueError(
            f"Zero-length reference period: {ref_start} → {ref_end}"
        )
    return numerator / denominator


def _year_fraction_act_act_isda(d1: date, d2: date) -> float:
    """ACT/ACT ISDA year fraction — counts leap/non-leap days separately."""
    if d1 == d2:
        return 0.0

    leap_days = 0
    non_leap_days = 0

    # Iterate year by year for correctness
    cur = d1
    while cur.year < d2.year:
        year_end = date(cur.year + 1, 1, 1)
        days = (year_end - cur).days
        if calendar.isleap(cur.year):
            leap_days += days
        else:
            non_leap_days += days
        cur = year_end

    # Remaining days in final year
    days = (d2 - cur).days
    if calendar.isleap(cur.year):
        leap_days += days
    else:
        non_leap_days += days

    return leap_days / 366.0 + non_leap_days / 365.0


def year_fraction(
    d1: date,
    d2: date,
    convention: DayCountConvention,
    *,
    ref_start: date | None = None,
    ref_end: date | None = None,
    frequency: int = 2,
) -> float:
    """
    Compute the year fraction between d1 and d2 under the given convention.

    For ACT/ACT ICMA, ref_start/ref_end define the enclosing coupon period.
    """
    if d1 > d2:
        return -year_fraction(
            d2, d1, convention,
            ref_start=ref_start, ref_end=ref_end, frequency=frequency
        )

    if convention == DayCountConvention.ACT_ACT_ICMA:
        if ref_start is None or ref_end is None:
            raise ValueError("ref_start/ref_end required for ACT/ACT ICMA")
        return _year_fraction_act_act_icma(
            d1, d2, ref_start, ref_end, frequency
        )

    if convention == DayCountConvention.ACT_ACT_ISDA:
        return _year_fraction_act_act_isda(d1, d2)

    if convention == DayCountConvention.ACT_360:
        return _actual_days(d1, d2) / 360.0

    if convention == DayCountConvention.ACT_365:
        return _actual_days(d1, d2) / 365.0

    if convention == DayCountConvention.THIRTY_360:
        return _days_30_360(d1, d2) / 360.0

    if convention == DayCountConvention.THIRTY_E_360:
        return _days_30e_360(d1, d2) / 360.0

    raise ValueError(f"Unknown day-count convention: {convention}")


def accrual_fraction(
    last_coupon: date,
    settlement: date,
    next_coupon: date,
    convention: DayCountConvention,
    frequency: int = 2,
) -> Tuple[float, float]:
    """
    Return (accrual_fraction, remaining_fraction) for accrued interest.

    accrual_fraction = fraction of coupon period elapsed to settlement
    remaining_fraction = fraction of coupon period from settlement to next coupon
    Both fractions must sum to 1.0 for ACT/ACT ICMA.
    """
    if convention == DayCountConvention.ACT_ACT_ICMA:
        # For ICMA the reference period is the full coupon period
        total = _actual_days(last_coupon, next_coupon)
        if total == 0:
            raise ValueError("Zero-length coupon period")
        ai_days = _actual_days(last_coupon, settlement)
        rem_days = _actual_days(settlement, next_coupon)
        # Sum guaranteed to equal total
        return ai_days / total, rem_days / total

    # For other conventions use standard year_fraction ratio
    ai_yf = year_fraction(last_coupon, settlement, convention, frequency=frequency)
    period_yf = year_fraction(last_coupon, next_coupon, convention, frequency=frequency)
    if period_yf == 0:
        raise ValueError("Zero-length coupon period year fraction")
    ai_frac = ai_yf / period_yf
    return ai_frac, 1.0 - ai_frac
