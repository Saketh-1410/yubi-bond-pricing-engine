"""Analytics routes — scenario analysis and summary stats."""
from __future__ import annotations

import time
from typing import List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.domain.models import BondTermSheet, MarketData, PriceRequest
from src.engine.pricer import BondPricer
from src.services.pricing_service import get_stats

router = APIRouter(prefix="/analytics", tags=["analytics"])
_pricer = BondPricer()


class ScenarioRequest(BaseModel):
    bond: BondTermSheet
    market_data: MarketData
    yield_shocks: List[float]  # e.g. [-0.02, -0.01, 0, 0.01, 0.02]
    settlement_date: str | None = None


@router.get("/summary", summary="Pricing engine summary statistics")
def get_summary():
    stats = get_stats()
    uptime_s = time.time() - stats["start_time"]
    return {
        "total_bonds_priced": stats["total_priced"],
        "total_errors": stats["total_errors"],
        "last_ytm": stats["last_ytm"],
        "last_clean_price": stats["last_price"],
        "uptime_seconds": round(uptime_s, 1),
        "pricing_engine_status": "operational",
        "recent_activity": stats["recent"][:10],
    }


@router.post("/scenario", summary="Rate shock scenario analysis")
def run_scenario(request: ScenarioRequest):
    from datetime import datetime
    results = []
    base_result = None

    # Find base (zero shock)
    for shock in request.yield_shocks:
        if abs(shock) < 1e-9:
            try:
                req = PriceRequest(
                    bond=request.bond,
                    market_data=request.market_data,
                    settlement_date=datetime.strptime(request.settlement_date, "%Y-%m-%d").date()
                    if request.settlement_date else None,
                )
                base_result = _pricer.price(req)
            except Exception:
                pass
            break

    if base_result is None:
        # Price at first shock=0 or use override=mid-curve
        from src.data.yield_curve import build_curve
        curve = build_curve(request.market_data)
        import math
        t_mat = (request.bond.maturity_date - request.market_data.valuation_date).days / 365.25
        base_ytm = curve.yield_at(max(t_mat, 0.01))
        try:
            req = PriceRequest(
                bond=request.bond,
                market_data=request.market_data,
                yield_override=base_ytm,
            )
            base_result = _pricer.price(req)
        except Exception as e:
            raise HTTPException(status_code=422, detail=str(e))

    base_price = base_result.dirty_price
    mod_dur = base_result.modified_duration
    convexity = base_result.convexity

    for shock in request.yield_shocks:
        # Analytical approximation: ΔP ≈ -ModDur·P·Δy + 0.5·Convexity·P·(Δy)²
        approx_dp = (-mod_dur * base_price * shock
                     + 0.5 * convexity * base_price * shock ** 2)
        approx_price = base_price + approx_dp

        # Exact repricing
        shocked_ytm = base_result.yield_to_maturity + shock
        try:
            req = PriceRequest(
                bond=request.bond,
                market_data=request.market_data,
                yield_override=shocked_ytm,
            )
            exact = _pricer.price(req)
            exact_price = exact.dirty_price
            exact_dp = exact_price - base_price
            approx_error_pct = abs(approx_dp - exact_dp) / abs(exact_dp) * 100 if abs(exact_dp) > 1e-6 else 0
        except Exception:
            exact_price = None
            exact_dp = None
            approx_error_pct = None

        results.append({
            "shock_bp": round(shock * 10000),
            "shock": shock,
            "base_ytm": base_result.yield_to_maturity,
            "shocked_ytm": shocked_ytm,
            "base_price": round(base_price, 6),
            "approx_price": round(approx_price, 6),
            "approx_dp": round(approx_dp, 6),
            "exact_price": round(exact_price, 6) if exact_price is not None else None,
            "exact_dp": round(exact_dp, 6) if exact_dp is not None else None,
            "approx_error_pct": round(approx_error_pct, 4) if approx_error_pct is not None else None,
        })

    return {
        "base_isin": request.bond.isin,
        "base_ytm": base_result.yield_to_maturity,
        "base_clean_price": base_result.clean_price,
        "base_dirty_price": base_result.dirty_price,
        "modified_duration": base_result.modified_duration,
        "convexity": base_result.convexity,
        "scenarios": results,
    }
