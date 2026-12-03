"""Edge-case and boundary condition tests."""
import pytest
from datetime import date, timedelta

from src.core.cash_flows import find_last_next_coupon, generate_cash_flows
from src.core.pricing import price_from_yield, yield_from_price
from src.domain.enums import BondType, CouponFrequency, DayCountConvention
from src.domain.models import BondTermSheet, MarketData, PriceRequest, YieldCurvePoint
from src.engine.pricer import BondPricer

pricer = BondPricer()


def make_bond(**kwargs):
    defaults = dict(
        isin="IN0000000001",
        bond_type=BondType.FIXED_RATE,
        face_value=100.0,
        coupon_rate=0.07,
        issue_date=date(2020, 1, 1),
        maturity_date=date(2030, 1, 1),
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count=DayCountConvention.ACT_ACT_ICMA,
    )
    defaults.update(kwargs)
    return BondTermSheet(**defaults)


def make_market(val_date=date(2025, 1, 1)):
    return MarketData(
        valuation_date=val_date,
        yield_curve=[
            YieldCurvePoint(tenor_years=1.0, yield_rate=0.065),
            YieldCurvePoint(tenor_years=5.0, yield_rate=0.070),
            YieldCurvePoint(tenor_years=10.0, yield_rate=0.075),
        ],
    )


class TestNearMaturity:
    """Bond pricing when settlement is very close to maturity."""

    def test_1_day_to_maturity(self):
        maturity = date(2025, 6, 15)
        bond = make_bond(maturity_date=maturity)
        settlement = maturity - timedelta(days=1)
        flows = generate_cash_flows(bond, settlement)
        if not flows:
            pytest.skip("No flows 1 day before maturity")
        prev, nxt = find_last_next_coupon(bond, settlement)
        dirty, clean, ai, _ = price_from_yield(bond, settlement, 0.07, flows, nxt, prev)
        assert dirty > 0

    def test_settlement_on_coupon_date(self):
        """Settlement exactly on a coupon date → AI = 0."""
        bond = make_bond()
        settlement = date(2025, 7, 1)
        flows = generate_cash_flows(bond, settlement)
        if not flows:
            pytest.skip("No flows")
        prev, nxt = find_last_next_coupon(bond, settlement)
        _, _, ai, _ = price_from_yield(bond, settlement, 0.07, flows, nxt, prev)
        # AI should be 0 or negligible at exact coupon date
        assert ai < 0.01, f"Expected near-zero AI at coupon date, got {ai}"


class TestExtremeYields:
    """Pricing at extreme yield values."""

    @pytest.mark.parametrize("ytm", [0.0001, 0.001, 0.30, 0.45])
    def test_extreme_yield_produces_valid_price(self, ytm):
        bond = make_bond()
        settlement = date(2025, 1, 3)
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)
        dirty, clean, ai, _ = price_from_yield(bond, settlement, ytm, flows, nxt, prev)
        assert dirty > 0 and math.isfinite(dirty)
        assert clean > 0 and math.isfinite(clean)


class TestVeryHighCoupon:
    def test_high_coupon_bond(self):
        bond = make_bond(coupon_rate=0.25)
        settlement = date(2025, 1, 3)
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)
        dirty, clean, ai, _ = price_from_yield(bond, settlement, 0.07, flows, nxt, prev)
        assert clean > 100.0  # premium because coupon >> yield

    def test_very_low_coupon_bond(self):
        bond = make_bond(coupon_rate=0.001)
        settlement = date(2025, 1, 3)
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)
        dirty, clean, ai, _ = price_from_yield(bond, settlement, 0.07, flows, nxt, prev)
        assert clean < 100.0  # discount because coupon << yield


class TestDifferentFaceValues:
    @pytest.mark.parametrize("face", [1.0, 10.0, 1000.0, 10_000.0, 1_000_000.0])
    def test_price_scales_with_face(self, face):
        settlement = date(2025, 1, 3)
        bond_base = make_bond(face_value=100.0)
        bond_scaled = make_bond(face_value=face)
        flows_base = generate_cash_flows(bond_base, settlement)
        flows_scaled = generate_cash_flows(bond_scaled, settlement)
        prev_b, nxt_b = find_last_next_coupon(bond_base, settlement)
        prev_s, nxt_s = find_last_next_coupon(bond_scaled, settlement)
        dirty_base, _, _, _ = price_from_yield(bond_base, settlement, 0.07, flows_base, nxt_b, prev_b)
        dirty_scaled, _, _, _ = price_from_yield(bond_scaled, settlement, 0.07, flows_scaled, nxt_s, prev_s)
        ratio = dirty_scaled / dirty_base
        assert abs(ratio - face / 100.0) < 1e-6, f"Price scaling failed: ratio={ratio}, expected={face/100}"


class TestDayCountConventions:
    @pytest.mark.parametrize("dc", [
        DayCountConvention.ACT_ACT_ICMA,
        DayCountConvention.ACT_360,
        DayCountConvention.ACT_365,
        DayCountConvention.THIRTY_360,
    ])
    def test_all_day_counts_produce_valid_price(self, dc):
        bond = make_bond(day_count=dc)
        market = make_market()
        req = PriceRequest(
            bond=bond,
            market_data=market,
            settlement_date=date(2025, 1, 3),
            yield_override=0.07,
        )
        result = pricer.price(req)
        assert result.clean_price > 0
        assert result.dirty_price > result.accrued_interest


class TestYieldSolverConvergence:
    """Newton-Raphson must converge for typical inputs."""

    @pytest.mark.parametrize("target_clean", [60.0, 80.0, 95.0, 100.0, 110.0, 130.0])
    def test_yield_solver_converges(self, target_clean):
        bond = make_bond()
        market = make_market()
        req = PriceRequest(
            bond=bond,
            market_data=market,
            settlement_date=date(2025, 1, 3),
            target_price=target_clean,
        )
        result = pricer.price(req)
        # Verify re-price confirms round-trip
        verify_req = PriceRequest(
            bond=bond,
            market_data=market,
            settlement_date=date(2025, 1, 3),
            yield_override=result.yield_to_maturity,
        )
        verify = pricer.price(verify_req)
        assert abs(verify.clean_price - target_clean) < 1e-5, (
            f"Round-trip failed: target={target_clean}, recovered={verify.clean_price}"
        )


import math
