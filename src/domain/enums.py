"""Domain enumerations for bond pricing."""
from enum import Enum


class DayCountConvention(str, Enum):
    ACT_ACT_ICMA = "ACT/ACT ICMA"
    ACT_ACT_ISDA = "ACT/ACT ISDA"
    ACT_360 = "ACT/360"
    ACT_365 = "ACT/365"
    THIRTY_360 = "30/360"
    THIRTY_E_360 = "30E/360"


class CouponFrequency(int, Enum):
    ANNUAL = 1
    SEMI_ANNUAL = 2
    QUARTERLY = 4
    MONTHLY = 12
    ZERO = 0


class BondType(str, Enum):
    FIXED_RATE = "fixed_rate"
    ZERO_COUPON = "zero_coupon"
    FLOATING_RATE = "floating_rate"
    AMORTIZING = "amortizing"


class YieldConvention(str, Enum):
    ANNUAL = "annual"
    SEMI_ANNUAL = "semi_annual"
    CONTINUOUS = "continuous"
