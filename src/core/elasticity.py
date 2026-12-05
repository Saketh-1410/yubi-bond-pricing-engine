"""
Price Elasticity of Demand for bonds.

Background
----------
In standard microeconomics, price elasticity of demand (PED) measures how
responsive the quantity demanded of a good is to its price:

    PED = (ΔQ / Q) / (ΔP / P) = (dQ/dP) × (P / Q)

For bonds, investor demand (Q) is not directly observable. We use a
theoretically-grounded proxy model, clearly labelled MODELLED, based on
the stylised observation that investors demand more bonds when yields are
high (prices are low) and less when yields are low (prices are high).

Demand Model
------------
Investor demand is modelled as a power function of excess yield:

    Q(y) = Q₀ × ((y − y_floor) / (y₀ − y_floor))^β          ... (1)

where:
  y₀      = base yield (current market YTM, normalises Q to 1.0 at base)
  y_floor = minimum yield below which investor demand collapses
            (default: 0.5 × y₀, never negative)
  β       = demand-sensitivity exponent (default 1.5; higher = more elastic)

Assumptions / Limitations
--------------------------
* This is a stylised model — real investor demand embeds credit views,
  liability matching, regulatory requirements, and supply/demand dynamics
  that are not modelled here.
* y_floor and β are model parameters, NOT calibrated to observed demand data.
* All results are labelled MODELLED and must not be quoted as market data.
* PED < 0 always holds in this model: when price rises (yield falls), demand falls.

Closed-form PED
---------------
From (1):
    dQ/dy = Q × β / (y − y_floor)

From bond mathematics (first-order price-yield relationship):
    dP/dy ≈ −ModifiedDuration × P

Therefore:
    PED = (dQ/dP) × (P / Q)
        = (dQ/dy) / (dP/dy) × (P / Q)
        = [Q × β / (y − y_floor)] / [−ModDur × P] × (P / Q)
        = −β / ((y − y_floor) × ModDur)

This is exact (not approximate) for the assumed demand model.

Yield Elasticity of Bond Price
-------------------------------
A distinct, deterministic metric (no demand model needed):

    εP,y = (dP / P) / (dy / y) = −ModifiedDuration × y

Measures: a 1% proportional change in yield (e.g. 5% → 5.05%) causes
a εP,y percent change in bond price.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional


@dataclass(frozen=True)
class ElasticityPoint:
    """PED evaluation at one price-yield combination."""
    clean_price: float
    ytm: float
    modelled_demand: float              # relative demand (1.0 at base)
    price_elasticity_of_demand: float   # PED = -β / ((y - y_floor) × ModDur)
    yield_elasticity_of_price: float    # εP,y = -ModDur × y


def compute_yield_elasticity_of_price(modified_duration: float, ytm: float) -> float:
    """
    Deterministic yield-elasticity of bond price.

    εP,y = -ModifiedDuration × y

    A 1% change in yield (from 5.00% to 5.05%) changes bond price by εP,y%.
    Valid for any bond with known modified duration and YTM.
    """
    return -modified_duration * ytm


def compute_demand_curve(
    base_ytm: float,
    base_clean_price: float,
    base_modified_duration: float,
    ytm_points: List[float],
    clean_price_points: List[float],
    modified_duration_points: List[float],
    *,
    floor_rate: Optional[float] = None,
    demand_beta: float = 1.5,
) -> List[ElasticityPoint]:
    """
    Compute the PED demand curve across a range of price-yield points.

    Parameters
    ----------
    base_ytm, base_clean_price, base_modified_duration:
        Bond characteristics at the base (current market) price.
    ytm_points, clean_price_points, modified_duration_points:
        Corresponding values at each evaluation point. All lists must be
        the same length.
    floor_rate:
        Minimum yield floor. If None, defaults to max(0.0, 0.5 × base_ytm).
    demand_beta:
        Demand-sensitivity exponent β. Must be > 0. Default 1.5.

    Returns
    -------
    List of ElasticityPoint, one per evaluation point.
    """
    if demand_beta <= 0:
        raise ValueError(f"demand_beta must be positive, got {demand_beta}")
    if base_ytm <= 0:
        raise ValueError("base_ytm must be positive for demand model (negative yields unsupported)")

    if floor_rate is None:
        floor_rate = max(0.0, 0.5 * base_ytm)

    if floor_rate >= base_ytm:
        raise ValueError(
            f"floor_rate ({floor_rate:.4f}) must be less than base_ytm ({base_ytm:.4f})"
        )

    n = len(ytm_points)
    if not (n == len(clean_price_points) == len(modified_duration_points)):
        raise ValueError(
            "ytm_points, clean_price_points and modified_duration_points must have equal length"
        )

    results: List[ElasticityPoint] = []
    base_excess = base_ytm - floor_rate  # denominator normaliser

    for y, p, mod_dur in zip(ytm_points, clean_price_points, modified_duration_points):
        excess = y - floor_rate

        # Modelled demand: Q(y) = ((y - y_floor) / (y₀ - y_floor))^β
        if excess <= 0:
            # Yield at or below floor: demand collapses to near-zero
            demand = 1e-6
        else:
            demand = (excess / base_excess) ** demand_beta

        # PED at this point: -β / ((y - y_floor) × ModDur)
        if excess > 0 and mod_dur > 0:
            ped = -demand_beta / (excess * mod_dur)
        else:
            ped = float('-inf')  # undefined / demand collapses

        yep = compute_yield_elasticity_of_price(mod_dur, y)

        results.append(ElasticityPoint(
            clean_price=p,
            ytm=y,
            modelled_demand=demand,
            price_elasticity_of_demand=ped,
            yield_elasticity_of_price=yep,
        ))

    return results
