"""
System invariant tests.

These tests verify non-negotiable correctness properties across a large
range of inputs, ensuring the pricing engine maintains mathematical guarantees.
"""
import math
import pytest
from datetime import date, timedelta
from typing import List

from src.core.cash_flows import find_last_next_coupon, generate_cash_flows
from src.core.day_count import accrual_fraction
from src.core.pricing import price_from_yield, yield_from_price, compute_risk_metrics
from src.domain.enums import BondType, CouponFrequency, DayCountConvention
from src.domain.models import BondTermSheet, MarketData, PriceRequest, YieldCurvePoint
from src.engine.pricer import BondPricer


def make_bond(
    coupon_rate=0.07,
    maturity=date(2030, 1, 1),
    issue=date(2020, 1, 1),
    frequency=CouponFrequency.SEMI_ANNUAL,
    bond_type=BondType.FIXED_RATE,
    face=100.0,
    isin="IN0000000001",
) -> BondTermSheet:
    return BondTermSheet(
        isin=isin,
        bond_type=bond_type,
        face_value=face,
        coupon_rate=coupon_rate,
        issue_date=issue,
        maturity_date=maturity,
        coupon_frequency=frequency,
        day_count=DayCountConvention.ACT_ACT_ICMA,
    )


MARKET = MarketData(
    valuation_date=date(2025, 1, 1),
    yield_curve=[
        YieldCurvePoint(tenor_years=0.5, yield_rate=0.062),
        YieldCurvePoint(tenor_years=1.0, yield_rate=0.065),
        YieldCurvePoint(tenor_years=2.0, yield_rate=0.067),
        YieldCurvePoint(tenor_years=5.0, yield_rate=0.070),
        YieldCurvePoint(tenor_years=10.0, yield_rate=0.075),
        YieldCurvePoint(tenor_years=20.0, yield_rate=0.078),
        YieldCurvePoint(tenor_years=30.0, yield_rate=0.080),
    ],
)

pricer = BondPricer()


class TestInvariant_PricePositive:
    """INVARIANT: Bond price must always be positive."""

    @pytest.mark.parametrize("ytm", [0.001, 0.05, 0.10, 0.20, 0.40])
    @pytest.mark.parametrize("coupon", [0.0, 0.03, 0.07, 0.15])
    def test_price_always_positive(self, ytm, coupon):
        bond_type = BondType.ZERO_COUPON if coupon == 0.0 else BondType.FIXED_RATE
        freq = CouponFrequency.ZERO if coupon == 0.0 else CouponFrequency.SEMI_ANNUAL
        bond = make_bond(coupon_rate=coupon, bond_type=bond_type, frequency=freq)
        settlement = date(2025, 1, 3)
        flows = generate_cash_flows(bond, settlement)
        if not flows:
            return
        prev, nxt = find_last_next_coupon(bond, settlement)
        dirty, clean, ai, _ = price_from_yield(bond, settlement, ytm, flows, nxt, prev)
        assert dirty > 0, f"Dirty price must be positive, got {dirty}"
        assert clean > 0, f"Clean price must be positive, got {clean}"


class TestInvariant_AccruedInterestBounds:
    """INVARIANT: Accrued interest must be in [0, full coupon period amount)."""

    def test_ai_non_negative(self):
        bond = make_bond()
        for day_offset in range(0, 185, 7):
            settlement = date(2025, 1, 1) + timedelta(days=day_offset)
            flows = generate_cash_flows(bond, settlement)
            if not flows:
                continue
            prev, nxt = find_last_next_coupon(bond, settlement)
            _, _, ai, _ = price_from_yield(bond, settlement, 0.07, flows, nxt, prev)
            assert ai >= -1e-10, f"Negative accrued interest {ai} at settlement {settlement}"

    def test_ai_lt_full_coupon(self):
        bond = make_bond()
        full_coupon = bond.face_value * bond.coupon_rate / 2  # semi-annual
        for day_offset in range(0, 180, 10):
            settlement = date(2025, 1, 1) + timedelta(days=day_offset)
            flows = generate_cash_flows(bond, settlement)
            if not flows:
                continue
            prev, nxt = find_last_next_coupon(bond, settlement)
            _, _, ai, _ = price_from_yield(bond, settlement, 0.07, flows, nxt, prev)
            assert ai < full_coupon + 1e-9, (
                f"AI {ai} exceeds full coupon {full_coupon} at settlement {settlement}"
            )


class TestInvariant_DirtyCleanRelation:
    """INVARIANT: Dirty = Clean + Accrued Interest."""

    def test_dirty_equals_clean_plus_ai(self):
        bond = make_bond()
        settlement = date(2025, 3, 15)
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)
        dirty, clean, ai, _ = price_from_yield(bond, settlement, 0.07, flows, nxt, prev)
        assert abs(dirty - (clean + ai)) < 1e-10, (
            f"Dirty={dirty} ≠ Clean+AI={clean+ai}"
        )


class TestInvariant_RoundTrip:
    """INVARIANT: Price → Yield → Price must be a perfect round-trip."""

    @pytest.mark.parametrize("coupon_rate", [0.03, 0.07, 0.10, 0.12])
    @pytest.mark.parametrize("ytm_input", [0.02, 0.07, 0.12])
    def test_round_trip(self, coupon_rate, ytm_input):
        bond = make_bond(coupon_rate=coupon_rate)
        settlement = date(2025, 2, 15)
        flows = generate_cash_flows(bond, settlement)
        if not flows:
            return
        prev, nxt = find_last_next_coupon(bond, settlement)
        dirty, _, _, _ = price_from_yield(bond, settlement, ytm_input, flows, nxt, prev)
        recovered_ytm = yield_from_price(bond, settlement, dirty, flows, nxt, prev, guess=0.07)
        assert abs(recovered_ytm - ytm_input) < 1e-8, (
            f"Round-trip failed: input={ytm_input}, recovered={recovered_ytm}"
        )


class TestInvariant_ModifiedDuration:
    """INVARIANT: Modified duration must relate to price sensitivity."""

    def test_duration_approximation(self):
        """ΔP ≈ -ModDur × P × Δy for small Δy."""
        bond = make_bond()
        settlement = date(2025, 1, 3)
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)
        ytm = 0.07
        dy = 0.0001  # 1 basis point

        dirty_base, _, _, df_exps = price_from_yield(bond, settlement, ytm, flows, nxt, prev)
        dirty_up, _, _, _ = price_from_yield(bond, settlement, ytm + dy, flows, nxt, prev)

        _, mod_dur, _, _ = compute_risk_metrics(
            bond, settlement, ytm, dirty_base, flows, df_exps
        )

        approx_dp = -mod_dur * dirty_base * dy
        actual_dp = dirty_up - dirty_base

        rel_error = abs(approx_dp - actual_dp) / abs(actual_dp) if actual_dp != 0 else 0
        assert rel_error < 0.01, (
            f"Duration approximation error too large: {rel_error:.4%}"
        )


class TestInvariant_CashFlowSumOfPV:
    """INVARIANT: Dirty price = Σ PV(cash flows)."""

    def test_pv_sum_equals_dirty(self):
        bond = make_bond()
        settlement = date(2025, 1, 3)
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)
        ytm = 0.07

        dirty, _, _, df_exps = price_from_yield(bond, settlement, ytm, flows, nxt, prev)
        pv_sum = sum(cf.total * df for cf, (_, df) in zip(flows, df_exps))
        assert abs(pv_sum - dirty) < 1e-9, (
            f"Sum of PVs {pv_sum} ≠ dirty price {dirty}"
        )


class TestInvariant_NegativeYield:
    """INVARIANT: System handles negative (but bounded) yields correctly."""

    def test_negative_yield_price_gt_par(self):
        """Bond with negative yield and positive coupon must price above par."""
        bond = make_bond(coupon_rate=0.07)
        settlement = date(2025, 1, 3)
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)
        dirty, clean, ai, _ = price_from_yield(bond, settlement, -0.01, flows, nxt, prev)
        assert clean > 100.0, f"Negative yield → price above par; got {clean}"
        assert dirty > 0.0


class TestInvariant_FullPricerPipeline:
    """End-to-end invariant check using the full BondPricer."""

    def test_full_pipeline_invariants(self):
        bond = make_bond()
        req = PriceRequest(
            bond=bond,
            market_data=MARKET,
            settlement_date=date(2025, 1, 3),
        )
        result = pricer.price(req)

        assert result.clean_price > 0
        assert result.dirty_price > 0
        assert result.accrued_interest >= 0
        assert abs(result.dirty_price - result.clean_price - result.accrued_interest) < 1e-6
        assert result.macaulay_duration > 0
        assert result.modified_duration > 0
        assert result.modified_duration < result.macaulay_duration
        assert result.dv01 > 0
        assert result.convexity > 0
        assert len(result.cash_flows) > 0
        assert result.cash_flows[-1].principal == bond.face_value
        assert all(cf.discount_factor > 0 for cf in result.cash_flows)
        assert all(cf.discount_factor <= 1 for cf in result.cash_flows)
