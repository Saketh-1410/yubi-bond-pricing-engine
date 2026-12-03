"""Pricing API routes."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from src.domain.models import (
    BatchPriceRequest,
    BatchPriceResponse,
    PriceRequest,
    PriceResult,
)
from src.monitoring.logger import get_logger
from src.services.pricing_service import price_multiple, price_single

logger = get_logger(__name__)
router = APIRouter(prefix="/pricing", tags=["pricing"])


@router.post(
    "/price",
    response_model=PriceResult,
    summary="Price a single bond",
    description=(
        "Price a single bond given its term sheet, market data, and optional yield override."
        " Returns clean/dirty price, accrued interest, duration, DV01, convexity, and full cash flow schedule."
    ),
)
def price_bond(request: PriceRequest) -> PriceResult:
    try:
        return price_single(request)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    except Exception as exc:
        logger.error("unexpected_pricing_error", error=str(exc))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal pricing error")


@router.post(
    "/batch",
    response_model=BatchPriceResponse,
    summary="Price a batch of bonds",
    description=(
        "Price up to 10,000 bonds in a single request."
        " Per-bond errors are captured without aborting the batch."
    ),
)
def price_batch_endpoint(request: BatchPriceRequest) -> BatchPriceResponse:
    try:
        return price_multiple(request)
    except Exception as exc:
        logger.error("batch_pricing_error", error=str(exc))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))
