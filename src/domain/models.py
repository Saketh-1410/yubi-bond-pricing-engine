"""Pydantic data models for bonds, market data, and pricing results."""
from __future__ import annotations

from datetime import date
from typing import Dict, List, Optional, Sequence

from pydantic import BaseModel, Field, field_validator, model_validator

from src.domain.enums import (
    BondType,
    CouponFrequency,
    DayCountConvention,
    YieldConvention,
)


# ---------------------------------------------------------------------------
# Bond term sheet
# ---------------------------------------------------------------------------

class AmortizationSchedule(BaseModel):
    """Principal repayment at a specific date."""
    date: date
    principal: float = Field(gt=0)


class BondTermSheet(BaseModel):
    """Complete specification of a bond instrument."""
    isin: str = Field(..., min_length=12, max_length=12, description="ISO 6166 ISIN")
    bond_type: BondType = BondType.FIXED_RATE
    face_value: float = Field(default=100.0, gt=0)
    coupon_rate: float = Field(ge=0.0, le=1.0, description="Annual coupon as decimal (0.05 = 5%)")
    issue_date: date
    maturity_date: date
    first_coupon_date: Optional[date] = None
    coupon_frequency: CouponFrequency = CouponFrequency.SEMI_ANNUAL
    day_count: DayCountConvention = DayCountConvention.ACT_ACT_ICMA
    settlement_days: int = Field(default=2, ge=0, le=5)
    # For amortizing bonds
    amortization: Optional[List[AmortizationSchedule]] = None
    # For callable bonds
    call_date: Optional[date] = None
    call_price: Optional[float] = Field(default=None, gt=0)

    @field_validator("maturity_date")
    @classmethod
    def maturity_after_issue(cls, v: date, info) -> date:
        if "issue_date" in info.data and v <= info.data["issue_date"]:
            raise ValueError("maturity_date must be after issue_date")
        return v

    @field_validator("first_coupon_date")
    @classmethod
    def first_coupon_valid(cls, v: Optional[date], info) -> Optional[date]:
        if v is not None and "issue_date" in info.data:
            if v <= info.data["issue_date"]:
                raise ValueError("first_coupon_date must be after issue_date")
        return v

    @model_validator(mode="after")
    def zero_coupon_has_zero_rate(self) -> "BondTermSheet":
        if self.bond_type == BondType.ZERO_COUPON and self.coupon_rate != 0.0:
            raise ValueError("Zero-coupon bond must have coupon_rate = 0.0")
        return self

    class Config:
        frozen = True


# ---------------------------------------------------------------------------
# Market data
# ---------------------------------------------------------------------------

class YieldCurvePoint(BaseModel):
    tenor_years: float = Field(gt=0)
    yield_rate: float = Field(ge=-0.1, le=0.5)


class MarketData(BaseModel):
    """Snapshot of market data at a valuation date."""
    valuation_date: date
    yield_curve: List[YieldCurvePoint] = Field(min_length=2)
    base_currency: str = Field(default="INR", min_length=3, max_length=3)

    @field_validator("yield_curve")
    @classmethod
    def curve_sorted_by_tenor(cls, v: List[YieldCurvePoint]) -> List[YieldCurvePoint]:
        return sorted(v, key=lambda p: p.tenor_years)


# ---------------------------------------------------------------------------
# Pricing request / response
# ---------------------------------------------------------------------------

class PriceRequest(BaseModel):
    bond: BondTermSheet
    market_data: MarketData
    settlement_date: Optional[date] = None
    yield_override: Optional[float] = Field(
        default=None, ge=-0.1, le=0.5,
        description="If provided, price the bond at this YTM instead of curve-implied yield"
    )
    target_price: Optional[float] = Field(
        default=None, gt=0,
        description="If provided, solve for YTM given this clean price"
    )


class CashFlow(BaseModel):
    date: date
    coupon: float
    principal: float
    total: float
    discount_factor: float = Field(description="Discount factor; may exceed 1.0 under negative yields")
    present_value: float


class PriceResult(BaseModel):
    isin: str
    valuation_date: date
    settlement_date: date
    clean_price: float = Field(description="Clean (flat) price as % of face value")
    dirty_price: float = Field(description="Full price including accrued interest")
    accrued_interest: float = Field(ge=0)
    yield_to_maturity: float
    macaulay_duration: float = Field(ge=0)
    modified_duration: float = Field(ge=0)
    dv01: float = Field(description="Dollar value of 1bp, as absolute price change")
    convexity: float = Field(ge=0)
    cash_flows: List[CashFlow]
    pricing_method: str
    warnings: List[str] = Field(default_factory=list)


class BatchPriceRequest(BaseModel):
    requests: List[PriceRequest] = Field(min_length=1, max_length=10_000)


class BatchPriceResponse(BaseModel):
    results: List[PriceResult]
    errors: Dict[str, str] = Field(default_factory=dict)
    total_priced: int
    total_errors: int
    elapsed_ms: float
