"""
Cash flow schedule generation for all bond types.

Generates coupon and principal cash flows from a BondTermSheet and settlement date.
Handles:
  - Regular semi-annual / annual / quarterly / monthly fixed coupons
  - Stub periods (short first coupon from first_coupon_date)
  - Zero-coupon (single terminal cash flow)
  - Amortizing schedules
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from dateutil.relativedelta import relativedelta
from typing import List, Optional, Tuple

from src.domain.enums import BondType, CouponFrequency
from src.domain.models import BondTermSheet


@dataclass(frozen=True)
class RawCashFlow:
    date: date
    coupon: float
    principal: float

    @property
    def total(self) -> float:
        return self.coupon + self.principal


def _add_months(d: date, months: int) -> date:
    """Add calendar months respecting end-of-month."""
    return (d + relativedelta(months=months)).replace()


def _period_months(frequency: CouponFrequency) -> int:
    """Months between coupon dates for a given frequency."""
    if frequency == CouponFrequency.ANNUAL:
        return 12
    if frequency == CouponFrequency.SEMI_ANNUAL:
        return 6
    if frequency == CouponFrequency.QUARTERLY:
        return 3
    if frequency == CouponFrequency.MONTHLY:
        return 1
    raise ValueError(f"Cannot determine period for frequency {frequency}")


def build_coupon_schedule(
    bond: BondTermSheet,
    settlement: date,
) -> Tuple[List[date], List[date]]:
    """
    Return (coupon_dates, prev_coupon_dates) in chronological order.

    coupon_dates[i]       = cash-flow date for coupon i (all dates > settlement)
    prev_coupon_dates[i]  = start of that coupon period (for day-count purposes)
    """
    if bond.coupon_frequency == CouponFrequency.ZERO:
        return [], []

    months = _period_months(bond.coupon_frequency)

    # Build schedule backwards from maturity
    coupon_dates: List[date] = []
    dt = bond.maturity_date
    while dt > bond.issue_date:
        coupon_dates.append(dt)
        dt = _add_months(dt, -months)

    coupon_dates.reverse()

    # If first_coupon_date is specified, adjust
    if bond.first_coupon_date is not None:
        coupon_dates = [
            d for d in coupon_dates if d >= bond.first_coupon_date
        ]
        if not coupon_dates or coupon_dates[0] != bond.first_coupon_date:
            coupon_dates.insert(0, bond.first_coupon_date)

    # Build prev_coupon_dates (the start of each period)
    prev_dates: List[date] = []
    for i, cd in enumerate(coupon_dates):
        if i == 0:
            prev = bond.issue_date if bond.first_coupon_date is None else bond.issue_date
            # Previous quasi-coupon date before first coupon
            prev = _add_months(cd, -months)
            if prev < bond.issue_date:
                prev = bond.issue_date
        else:
            prev = coupon_dates[i - 1]
        prev_dates.append(prev)

    # Filter to only future cash flows (> settlement)
    future_idx = [i for i, d in enumerate(coupon_dates) if d > settlement]
    coupon_dates = [coupon_dates[i] for i in future_idx]
    prev_dates = [prev_dates[i] for i in future_idx]

    return coupon_dates, prev_dates


def generate_cash_flows(
    bond: BondTermSheet,
    settlement: date,
) -> List[RawCashFlow]:
    """
    Generate all cash flows after settlement for the given bond.

    Returns list sorted by date ascending.
    """
    face = bond.face_value
    frequency = int(bond.coupon_frequency)
    coupon_per_period = face * bond.coupon_rate / max(frequency, 1)

    # --- Zero coupon ---
    if bond.bond_type == BondType.ZERO_COUPON or bond.coupon_frequency == CouponFrequency.ZERO:
        if bond.maturity_date > settlement:
            return [RawCashFlow(date=bond.maturity_date, coupon=0.0, principal=face)]
        return []

    coupon_dates, _ = build_coupon_schedule(bond, settlement)

    if not coupon_dates:
        return []

    # --- Amortizing bond ---
    if bond.bond_type == BondType.AMORTIZING and bond.amortization:
        amort_map = {s.date: s.principal for s in bond.amortization}
        remaining_principal = face
        flows: List[RawCashFlow] = []
        for cd in coupon_dates:
            cpn = remaining_principal * bond.coupon_rate / max(frequency, 1)
            princ_repay = amort_map.get(cd, 0.0)
            if cd == bond.maturity_date:
                princ_repay = remaining_principal  # repay whatever remains
            flows.append(RawCashFlow(date=cd, coupon=cpn, principal=princ_repay))
            remaining_principal -= princ_repay
            if remaining_principal < 1e-6:
                break
        return flows

    # --- Standard fixed-rate bullet ---
    flows = []
    for i, cd in enumerate(coupon_dates):
        is_last = cd == bond.maturity_date
        flows.append(
            RawCashFlow(
                date=cd,
                coupon=coupon_per_period,
                principal=face if is_last else 0.0,
            )
        )

    return flows


def find_last_next_coupon(
    bond: BondTermSheet,
    settlement: date,
) -> Tuple[date, date]:
    """
    Return (last_coupon_date, next_coupon_date) surrounding settlement.

    Used for accrued interest calculation.
    """
    if bond.coupon_frequency == CouponFrequency.ZERO:
        # Zero coupon: last coupon = issue, next coupon = maturity
        return bond.issue_date, bond.maturity_date

    months = _period_months(bond.coupon_frequency)

    # Walk backwards from maturity to find the bracket
    dt = bond.maturity_date
    all_dates = [dt]
    while dt > bond.issue_date:
        dt = _add_months(dt, -months)
        all_dates.append(dt)

    if bond.first_coupon_date:
        all_dates = [d for d in all_dates if d >= bond.first_coupon_date]
        if not all_dates or all_dates[-1] != bond.first_coupon_date:
            all_dates.append(bond.first_coupon_date)

    all_dates.sort()

    # Find bracket
    last_c = bond.issue_date
    next_c = bond.maturity_date
    for i, d in enumerate(all_dates):
        if d <= settlement:
            last_c = d
        else:
            next_c = d
            break

    return last_c, next_c
