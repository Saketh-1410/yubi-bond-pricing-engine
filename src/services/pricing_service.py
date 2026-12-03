"""
Application-layer pricing service.

Orchestrates validation, pricing, and response assembly.
Separates HTTP concerns (in api/) from business logic.
"""
from __future__ import annotations

from datetime import date

from src.domain.models import (
    BatchPriceRequest,
    BatchPriceResponse,
    PriceRequest,
    PriceResult,
)
from src.engine.batch import price_batch
from src.engine.pricer import BondPricer
from src.monitoring.logger import get_logger

logger = get_logger(__name__)

_pricer = BondPricer()


def price_single(request: PriceRequest) -> PriceResult:
    """Price a single bond and return the result."""
    logger.info("price_single_request", isin=request.bond.isin)
    return _pricer.price(request)


def price_multiple(request: BatchPriceRequest) -> BatchPriceResponse:
    """Price a batch of bonds."""
    n = len(request.requests)
    logger.info("batch_request", n_bonds=n)

    # Choose worker count based on batch size
    workers = min(8, max(1, n // 10 + 1))
    return price_batch(request, max_workers=workers)


def health_check() -> dict:
    """Liveness check: attempt to price a canonical bond."""
    from datetime import date as _date
    from src.domain.enums import DayCountConvention, CouponFrequency, BondType
    from src.domain.models import BondTermSheet, MarketData, YieldCurvePoint

    bond = BondTermSheet(
        isin="IN0000000001",
        bond_type=BondType.FIXED_RATE,
        face_value=100.0,
        coupon_rate=0.07,
        issue_date=_date(2020, 1, 1),
        maturity_date=_date(2030, 1, 1),
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count=DayCountConvention.ACT_ACT_ICMA,
    )
    market = MarketData(
        valuation_date=_date(2025, 1, 1),
        yield_curve=[
            YieldCurvePoint(tenor_years=1.0, yield_rate=0.065),
            YieldCurvePoint(tenor_years=5.0, yield_rate=0.07),
            YieldCurvePoint(tenor_years=10.0, yield_rate=0.075),
        ],
    )
    req = PriceRequest(bond=bond, market_data=market)
    result = _pricer.price(req)
    return {"status": "ok", "sample_ytm": result.yield_to_maturity, "sample_price": result.clean_price}
