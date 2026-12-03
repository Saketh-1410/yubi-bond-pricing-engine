"""Health and readiness check routes."""
from fastapi import APIRouter

from src.services.pricing_service import health_check

router = APIRouter(tags=["health"])


@router.get("/health", summary="Liveness check")
def liveness() -> dict:
    return {"status": "alive"}


@router.get("/ready", summary="Readiness check — prices a canonical bond")
def readiness() -> dict:
    return health_check()
