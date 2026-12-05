"""Elasticity route — Price Elasticity of Demand analysis for bonds."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.core.elasticity import compute_demand_curve, compute_yield_elasticity_of_price
from src.domain.models import BondTermSheet, MarketData, PriceRequest
from src.engine.pricer import BondPricer

router = APIRouter(prefix="/analytics", tags=["analytics"])
_pricer = BondPricer()


class ElasticityRequest(BaseModel):
    bond: BondTermSheet
    market_data: MarketData
    settlement_date: Optional[str] = None
    floor_rate: Optional[float] = Field(
        default=None, ge=0.0, le=0.3,
        description=(
            "Minimum yield floor for demand model. "
            "If omitted, defaults to max(0.001, 0.5 × base YTM). "
            "MODELLED parameter — not market-calibrated."
        ),
    )
    demand_beta: float = Field(
        default=1.5, gt=0.0, le=10.0,
        description=(
            "Demand-sensitivity exponent β in Q(y) = Q₀ × ((y−y_floor)/(y₀−y_floor))^β. "
            "β=1 → linear demand; β>1 → convex (demand accelerates as yields rise). "
            "MODELLED parameter — not calibrated to observed market demand."
        ),
    )
    price_range_pct: float = Field(
        default=10.0, gt=0.0, le=30.0,
        description="Symmetric price range to scan, as % of base clean price (default ±10%).",
    )
    n_points: int = Field(
        default=21, ge=5, le=100,
        description="Number of price points to evaluate across the range.",
    )


class ElasticityPointResponse(BaseModel):
    clean_price: float
    ytm: float
    modelled_demand: float
    price_elasticity_of_demand: float
    yield_elasticity_of_price: float


class ElasticityResponse(BaseModel):
    isin: str
    base_ytm: float
    base_clean_price: float
    base_modified_duration: float
    base_convexity: float
    yield_elasticity_of_price: float
    demand_model: str = "MODELLED"
    demand_beta: float
    floor_rate: float
    assumptions: List[str]
    demand_curve: List[ElasticityPointResponse]


@router.post("/elasticity", response_model=ElasticityResponse, summary="Price Elasticity of Demand analysis")
def compute_elasticity(request: ElasticityRequest):
    """
    Compute the Price Elasticity of Demand (PED) for a bond across a price range.

    **Important:** investor demand is not directly observable. This endpoint uses
    a theoretically-grounded demand proxy model (see `src/core/elasticity.py`).
    All results are labelled MODELLED and are not calibrated to market data.

    Two elasticity metrics are returned per point:

    - **price_elasticity_of_demand** — from the demand model: how much modelled
      investor demand changes (%) when the bond price changes (%). Always < 0.
    - **yield_elasticity_of_price** — deterministic bond mathematics: how much
      the bond price changes (%) when the yield changes (%). No model needed.
    """
    # 1. Price at base
    try:
        settlement_date = (
            datetime.strptime(request.settlement_date, "%Y-%m-%d").date()
            if request.settlement_date else None
        )
        base_req = PriceRequest(
            bond=request.bond,
            market_data=request.market_data,
            settlement_date=settlement_date,
        )
        base = _pricer.price(base_req)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Failed to price bond at base: {e}")

    base_ytm = base.yield_to_maturity
    base_clean = base.clean_price
    base_mod_dur = base.modified_duration

    if base_ytm <= 0:
        raise HTTPException(
            status_code=422,
            detail=(
                "Price Elasticity of Demand model requires positive base YTM. "
                "Negative or zero YTM bonds are outside this model's domain."
            ),
        )

    if base_mod_dur <= 0:
        raise HTTPException(
            status_code=422,
            detail="Bond has zero modified duration — PED is undefined.",
        )

    # 2. Determine floor rate
    floor_rate = request.floor_rate
    if floor_rate is None:
        floor_rate = max(0.001, 0.5 * base_ytm)

    if floor_rate >= base_ytm:
        raise HTTPException(
            status_code=422,
            detail=(
                f"floor_rate ({floor_rate:.4f}) must be less than base YTM ({base_ytm:.4f}). "
                "Either provide a lower floor_rate or use a bond with higher yield."
            ),
        )

    # 3. Build price-point grid: ±price_range_pct% around base clean price
    half_range = base_clean * request.price_range_pct / 100.0
    price_grid = np.linspace(
        max(base_clean - half_range, 0.1),
        base_clean + half_range,
        request.n_points,
    ).tolist()

    # 4. Reprice at each point to get YTM and modified duration
    ytm_points = []
    clean_price_points = []
    mod_dur_points = []

    for target_clean in price_grid:
        try:
            req = PriceRequest(
                bond=request.bond,
                market_data=request.market_data,
                settlement_date=settlement_date,
                target_price=target_clean,
            )
            result = _pricer.price(req)
            ytm_points.append(result.yield_to_maturity)
            clean_price_points.append(result.clean_price)
            mod_dur_points.append(result.modified_duration)
        except Exception:
            continue

    if len(ytm_points) < 3:
        raise HTTPException(
            status_code=422,
            detail="Could not reprice bond at enough price points. Try a narrower price_range_pct.",
        )

    # 5. Compute elasticity curve
    try:
        curve = compute_demand_curve(
            base_ytm=base_ytm,
            base_clean_price=base_clean,
            base_modified_duration=base_mod_dur,
            ytm_points=ytm_points,
            clean_price_points=clean_price_points,
            modified_duration_points=mod_dur_points,
            floor_rate=floor_rate,
            demand_beta=request.demand_beta,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    # 6. Build response
    floor_supplied = request.floor_rate is not None
    beta_supplied = request.demand_beta != 1.5
    assumptions = [
        "Demand model is MODELLED: actual market demand observations are not used.",
        f"Demand proxy: Q(y) = Q₀ × ((y − {floor_rate:.4f}) / (y₀ − {floor_rate:.4f}))^{request.demand_beta}",
        f"Floor rate y_floor = {floor_rate:.4f} ({'user-supplied' if floor_supplied else 'auto = max(0.001, 0.5 × base_YTM)'})",
        f"Demand-sensitivity β = {request.demand_beta} ({'user-supplied' if beta_supplied else 'default'})",
        "PED = -β / ((y − y_floor) × ModifiedDuration) — exact for the assumed demand model.",
        "YieldElasticityOfPrice = -ModifiedDuration × y — deterministic, no demand model needed.",
    ]

    return ElasticityResponse(
        isin=request.bond.isin,
        base_ytm=base_ytm,
        base_clean_price=base_clean,
        base_modified_duration=base_mod_dur,
        base_convexity=base.convexity,
        yield_elasticity_of_price=compute_yield_elasticity_of_price(base_mod_dur, base_ytm),
        demand_beta=request.demand_beta,
        floor_rate=floor_rate,
        assumptions=assumptions,
        demand_curve=[
            ElasticityPointResponse(
                clean_price=pt.clean_price,
                ytm=pt.ytm,
                modelled_demand=pt.modelled_demand,
                price_elasticity_of_demand=pt.price_elasticity_of_demand,
                yield_elasticity_of_price=pt.yield_elasticity_of_price,
            )
            for pt in curve
        ],
    )
