"""
Main pricing engine — orchestrates cash flow generation, curve lookup, and pricing math.

Thread-safe. The BondPricer is stateless aside from optional LRU cache.
"""
from __future__ import annotations

import time
from datetime import date, timedelta
from functools import lru_cache
from typing import List, Optional

from src.core.cash_flows import find_last_next_coupon, generate_cash_flows
from src.core.pricing import (
    compute_risk_metrics,
    price_from_yield,
    yield_from_price,
)
from src.data.yield_curve import build_curve
from src.domain.enums import CouponFrequency
from src.domain.models import (
    BondTermSheet,
    CashFlow,
    MarketData,
    PriceRequest,
    PriceResult,
)
from src.monitoring.logger import get_logger

logger = get_logger(__name__)


class BondPricer:
    """
    Stateless bond pricing engine.

    Workflow:
      1. Determine settlement date (trade_date + settlement_days).
      2. Generate cash flow schedule from term sheet.
      3. Build yield curve from market data.
      4. Determine pricing yield (from curve or override).
      5. Compute dirty/clean price, accrued interest.
      6. Compute risk metrics (duration, DV01, convexity).
      7. Return structured PriceResult.
    """

    def price(self, request: PriceRequest) -> PriceResult:
        t0 = time.monotonic()
        bond = request.bond
        market = request.market_data

        # 1. Settlement date
        settlement = request.settlement_date or self._settlement_date(
            market.valuation_date, bond.settlement_days
        )

        # 2. Cash flows
        flows = generate_cash_flows(bond, settlement)
        if not flows:
            raise ValueError(
                f"Bond {bond.isin} has no future cash flows after settlement {settlement}"
            )

        # 3. Bracket coupon dates for accrual
        prev_coupon, next_coupon = find_last_next_coupon(bond, settlement)

        # 4. Yield determination
        if request.target_price is not None:
            # Solve for YTM given clean price
            face = bond.face_value
            frequency = int(bond.coupon_frequency) if bond.coupon_frequency != CouponFrequency.ZERO else 2

            # Need accrued to convert clean→dirty before solving
            from src.core.day_count import accrual_fraction
            ai_frac, _ = accrual_fraction(
                prev_coupon, settlement, next_coupon, bond.day_count,
                frequency=frequency
            )
            coupon_per_period = face * bond.coupon_rate / max(frequency, 1)
            accrued = coupon_per_period * ai_frac
            dirty_target = request.target_price + accrued

            ytm = yield_from_price(
                bond, settlement, dirty_target, flows, next_coupon, prev_coupon
            )
        elif request.yield_override is not None:
            ytm = request.yield_override
        else:
            # Curve-implied yield (use midpoint tenor)
            curve = build_curve(market)
            t_maturity = (bond.maturity_date - settlement).days / 365.25
            ytm = curve.yield_at(max(t_maturity, 0.01))

        # 5. Price
        dirty, clean, accrued, df_exps = price_from_yield(
            bond, settlement, ytm, flows, next_coupon, prev_coupon
        )

        # 6. Risk metrics
        mac_dur, mod_dur, dv01, convexity = compute_risk_metrics(
            bond, settlement, ytm, dirty, flows, df_exps
        )

        # 7. Build structured cash flows
        structured_cfs = [
            CashFlow(
                date=cf.date,
                coupon=cf.coupon,
                principal=cf.principal,
                total=cf.total,
                discount_factor=df,
                present_value=cf.total * df,
            )
            for cf, (_, df) in zip(flows, df_exps)
        ]

        warnings = self._build_warnings(bond, settlement, ytm, clean, accrued)

        elapsed_ms = (time.monotonic() - t0) * 1000
        logger.debug(
            "bond_priced",
            isin=bond.isin,
            ytm=round(ytm, 6),
            clean_price=round(clean, 6),
            elapsed_ms=round(elapsed_ms, 3),
        )

        return PriceResult(
            isin=bond.isin,
            valuation_date=market.valuation_date,
            settlement_date=settlement,
            clean_price=round(clean, 8),
            dirty_price=round(dirty, 8),
            accrued_interest=round(accrued, 8),
            yield_to_maturity=round(ytm, 8),
            macaulay_duration=round(mac_dur, 6),
            modified_duration=round(mod_dur, 6),
            dv01=round(dv01, 8),
            convexity=round(convexity, 6),
            cash_flows=structured_cfs,
            pricing_method=(
                "yield_override" if request.yield_override is not None
                else "ytm_from_price" if request.target_price is not None
                else "curve_implied"
            ),
            warnings=warnings,
        )

    @staticmethod
    def _settlement_date(valuation: date, settlement_days: int) -> date:
        """Add settlement_days calendar days (simplified — ignores holidays)."""
        return valuation + timedelta(days=settlement_days)

    @staticmethod
    def _build_warnings(
        bond: BondTermSheet, settlement: date, ytm: float, clean: float, accrued: float
    ) -> List[str]:
        warnings = []
        if clean < 50.0:
            warnings.append(f"Deep discount bond: clean price = {clean:.4f}")
        if clean > 150.0:
            warnings.append(f"Unusually high premium bond: clean price = {clean:.4f}")
        if ytm < 0:
            warnings.append(f"Negative yield: YTM = {ytm:.4%}")
        if accrued < 0:
            warnings.append("Negative accrued interest detected — check settlement date")
        days_to_maturity = (bond.maturity_date - settlement).days
        if days_to_maturity < 7:
            warnings.append(f"Bond matures in {days_to_maturity} days")
        return warnings
