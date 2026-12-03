"""Application-layer pricing service with in-memory request counter."""
from __future__ import annotations

import time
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

# In-memory stats
_stats: dict = {
    "total_priced": 0,
    "total_errors": 0,
    "last_ytm": None,
    "last_price": None,
    "start_time": time.time(),
    "recent": [],  # list of dicts: {isin, clean_price, ytm, timestamp, status}
}


def get_stats() -> dict:
    return dict(_stats)


def price_single(request: PriceRequest) -> PriceResult:
    logger.info("price_single_request", isin=request.bond.isin)
    result = _pricer.price(request)
    _stats["total_priced"] += 1
    _stats["last_ytm"] = result.yield_to_maturity
    _stats["last_price"] = result.clean_price
    entry = {
        "isin": result.isin,
        "clean_price": round(result.clean_price, 4),
        "ytm": round(result.yield_to_maturity * 100, 4),
        "timestamp": date.today().isoformat(),
        "status": "success",
    }
    _stats["recent"] = ([entry] + _stats["recent"])[:20]
    return result


def price_multiple(request: BatchPriceRequest) -> BatchPriceResponse:
    n = len(request.requests)
    logger.info("batch_request", n_bonds=n)
    workers = min(8, max(1, n // 10 + 1))
    resp = price_batch(request, max_workers=workers)
    _stats["total_priced"] += resp.total_priced
    _stats["total_errors"] += resp.total_errors
    return resp


def health_check() -> dict:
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
