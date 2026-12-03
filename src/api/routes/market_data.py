"""Market data routes — serve Treasury yield curve data from loaded CSV."""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query

from src.data.csv_loader import (
    available_dates,
    get_market_data,
    latest_date,
    load_csv,
)
from src.domain.models import MarketData, YieldCurvePoint

router = APIRouter(prefix="/market-data", tags=["market-data"])

# Load once at module import time
_CSV_PATH = Path(__file__).parent.parent.parent.parent / "data" / "sample" / "yield-curve-rates-1990-2024.csv"
_CURVE_DB: dict = {}

try:
    _CURVE_DB = load_csv(_CSV_PATH)
except Exception as e:
    import warnings
    warnings.warn(f"Could not load yield curve CSV: {e}")


@router.get("/latest", summary="Latest available yield curve")
def get_latest():
    if not _CURVE_DB:
        raise HTTPException(status_code=503, detail="Yield curve data not loaded")
    ld = latest_date(_CURVE_DB)
    pts = _CURVE_DB[ld]
    return {
        "date": ld.isoformat(),
        "points": [{"tenor_years": p.tenor_years, "yield_rate": p.yield_rate} for p in pts],
    }


@router.get("/available-dates", summary="List available curve dates (most recent 200)")
def get_available_dates():
    if not _CURVE_DB:
        raise HTTPException(status_code=503, detail="Yield curve data not loaded")
    dates = available_dates(_CURVE_DB)
    recent = dates[-200:]
    recent.reverse()
    return {
        "total": len(_CURVE_DB),
        "returned": len(recent),
        "dates": [d.isoformat() for d in recent],
        "earliest": dates[0].isoformat(),
        "latest": dates[-1].isoformat(),
    }


@router.get("/yield-curve", summary="Yield curve for a specific date")
def get_yield_curve(date_str: str = Query(alias="date", default=None)):
    if not _CURVE_DB:
        raise HTTPException(status_code=503, detail="Yield curve data not loaded")

    if date_str:
        try:
            val_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Invalid date format: {date_str}. Use YYYY-MM-DD")
    else:
        val_date = latest_date(_CURVE_DB)

    md = get_market_data(_CURVE_DB, val_date)
    if md is None:
        raise HTTPException(status_code=404, detail=f"No yield curve data near {date_str}")

    return {
        "requested_date": val_date.isoformat(),
        "points": [{"tenor_years": p.tenor_years, "yield_rate": p.yield_rate} for p in md.yield_curve],
    }
