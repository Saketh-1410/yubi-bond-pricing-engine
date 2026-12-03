"""
Unit tests for bond pricing math.

Tests fundamental pricing identities:
  - Par bond at coupon = par price
  - Yield-price monotonicity
  - Price-yield round-trip consistency
  - Zero-coupon closed-form check
  - Accrued interest bounds
"""
import pytest
from datetime import date

from src.core.cash_flows import find_last_next_coupon, generate_cash_flows
from src.core.pricing import price_from_yield, yield_from_price, compute_risk_metrics
from src.domain.enums import BondType, CouponFrequency, DayCountConvention
from src.domain.models import BondTermSheet


def make_bond(
    coupon_rate=0.07,
    maturity=date(2030, 1, 1),
    issue=date(2020, 1, 1),
    frequency=CouponFrequency.SEMI_ANNUAL,
    bond_type=BondType.FIXED_RATE,
    day_count=DayCountConvention.ACT_ACT_ICMA,
) -> BondTermSheet:
    return BondTermSheet(
        isin="IN0000000001",
        bond_type=bond_type,
        face_value=100.0,
        coupon_rate=coupon_rate,
        issue_date=issue,
        maturity_date=maturity,
        coupon_frequency=frequency,
        day_count=day_count,
    )


SETTLEMENT = date(2025, 1, 3)  # Regular business day, well inside bond life


class TestParPricing:
    """Bond priced at coupon rate = par (100) exactly on coupon date."""

    def test_par_at_coupon_date(self):
        """Fundamental invariant: P(YTM=coupon) = par for bullet bond at coupon date."""
        bond = make_bond(coupon_rate=0.07)
        # Use a coupon date as settlement so AI = 0
        settlement = date(2025, 7, 1)  # This is a coupon date in the schedule
        flows = generate_cash_flows(bond, settlement)
        if not flows:
            pytest.skip("No flows — adjust settlement")
        prev, nxt = find_last_next_coupon(bond, settlement)
        dirty, clean, ai, df_exps = price_from_yield(bond, settlement, 0.07, flows, nxt, prev)
        # At coupon date AI = 0, so clean == dirty
        assert abs(dirty - 100.0) < 1e-6, f"Expected par 100, got {dirty}"

    def test_premium_bond(self):
        """Coupon > YTM → price > par."""
        bond = make_bond(coupon_rate=0.10)
        settlement = SETTLEMENT
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)
        dirty, clean, ai, _ = price_from_yield(bond, settlement, 0.07, flows, nxt, prev)
        assert clean > 100.0, f"Premium bond should have clean price > 100, got {clean}"

    def test_discount_bond(self):
        """Coupon < YTM → price < par."""
        bond = make_bond(coupon_rate=0.05)
        settlement = SETTLEMENT
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)
        dirty, clean, ai, _ = price_from_yield(bond, settlement, 0.08, flows, nxt, prev)
        assert clean < 100.0, f"Discount bond should have clean price < 100, got {clean}"


class TestYieldPriceMonotonicity:
    """P(y) must be strictly decreasing in y."""

    def test_monotone_decreasing(self):
        bond = make_bond(coupon_rate=0.07)
        settlement = SETTLEMENT
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)
        yields = [0.01, 0.03, 0.05, 0.07, 0.09, 0.12, 0.20]
        prices = [
            price_from_yield(bond, settlement, y, flows, nxt, prev)[0]
            for y in yields
        ]
        for i in range(len(prices) - 1):
            assert prices[i] > prices[i + 1], (
                f"Price not monotone: P({yields[i]})={prices[i]:.6f} "
                f"<= P({yields[i+1]})={prices[i+1]:.6f}"
            )


class TestPriceYieldRoundTrip:
    """Pricing and yield solving must be exact inverses."""

    @pytest.mark.parametrize("ytm", [0.03, 0.07, 0.10, 0.15])
    def test_price_then_yield(self, ytm: float):
        bond = make_bond(coupon_rate=0.07)
        settlement = SETTLEMENT
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)

        dirty, _, _, _ = price_from_yield(bond, settlement, ytm, flows, nxt, prev)
        recovered_ytm = yield_from_price(bond, settlement, dirty, flows, nxt, prev, guess=ytm)
        assert abs(recovered_ytm - ytm) < 1e-8, (
            f"Round-trip failed: input YTM={ytm}, recovered={recovered_ytm}"
        )

    def test_yield_then_price(self):
        """Given a target clean price, solve YTM, re-price, verify round-trip."""
        bond = make_bond(coupon_rate=0.07)
        settlement = SETTLEMENT
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)

        target_clean = 98.50
        from src.core.day_count import accrual_fraction
        ai_frac, _ = accrual_fraction(prev, settlement, nxt, bond.day_count)
        coupon_per_period = bond.face_value * bond.coupon_rate / 2
        ai = coupon_per_period * ai_frac
        dirty_target = target_clean + ai

        ytm = yield_from_price(bond, settlement, dirty_target, flows, nxt, prev)
        dirty_recovered, clean_recovered, _, _ = price_from_yield(
            bond, settlement, ytm, flows, nxt, prev
        )
        assert abs(clean_recovered - target_clean) < 1e-6, (
            f"Round-trip failed: target={target_clean}, recovered={clean_recovered}"
        )


class TestZeroCouponPricing:
    """Zero-coupon bond: P = F × exp(-y × T) exactly."""

    def test_zero_coupon_formula(self):
        import math
        bond = make_bond(
            coupon_rate=0.0,
            bond_type=BondType.ZERO_COUPON,
            frequency=CouponFrequency.ZERO,
        )
        settlement = date(2025, 1, 1)
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)

        ytm = 0.065
        dirty, clean, ai, df_exps = price_from_yield(bond, settlement, ytm, flows, nxt, prev)

        from src.core.day_count import year_fraction
        t = year_fraction(settlement, bond.maturity_date, DayCountConvention.ACT_ACT_ISDA)
        expected = 100.0 * math.exp(-ytm * t)
        assert abs(dirty - expected) < 1e-6, f"Expected {expected}, got {dirty}"
        assert ai == pytest.approx(0.0, abs=1e-10), "Zero-coupon bond has no accrued interest"


class TestRiskMetrics:
    def test_duration_positive(self):
        bond = make_bond(coupon_rate=0.07)
        settlement = SETTLEMENT
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)
        dirty, _, _, df_exps = price_from_yield(bond, settlement, 0.07, flows, nxt, prev)
        mac, mod, dv01, conv = compute_risk_metrics(bond, settlement, 0.07, dirty, flows, df_exps)
        assert mac > 0
        assert mod > 0
        assert dv01 > 0
        assert conv > 0

    def test_modified_duration_lt_macaulay(self):
        """Modified duration < Macaulay duration for positive yield."""
        bond = make_bond(coupon_rate=0.07)
        settlement = SETTLEMENT
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)
        dirty, _, _, df_exps = price_from_yield(bond, settlement, 0.07, flows, nxt, prev)
        mac, mod, _, _ = compute_risk_metrics(bond, settlement, 0.07, dirty, flows, df_exps)
        assert mod < mac, f"mod_dur={mod} should be < mac_dur={mac}"

    def test_dv01_definition(self):
        """DV01 ≈ price change for 1bp shift."""
        bond = make_bond(coupon_rate=0.07)
        settlement = SETTLEMENT
        flows = generate_cash_flows(bond, settlement)
        prev, nxt = find_last_next_coupon(bond, settlement)
        ytm = 0.07

        dirty_base, _, _, df_exps = price_from_yield(bond, settlement, ytm, flows, nxt, prev)
        dirty_up, _, _, _ = price_from_yield(bond, settlement, ytm + 0.0001, flows, nxt, prev)

        actual_dv01 = dirty_base - dirty_up
        _, _, computed_dv01, _ = compute_risk_metrics(
            bond, settlement, ytm, dirty_base, flows, df_exps
        )
        # Should match within 10% (finite difference approximation)
        assert abs(actual_dv01 - computed_dv01) / actual_dv01 < 0.10, (
            f"DV01 mismatch: computed={computed_dv01:.6f}, actual finite diff={actual_dv01:.6f}"
        )

    def test_longer_maturity_higher_duration(self):
        """Longer-dated bond has higher duration."""
        settlement = SETTLEMENT
        bond_short = make_bond(maturity=date(2027, 1, 1))
        bond_long = make_bond(maturity=date(2035, 1, 1))

        for bond in [bond_short, bond_long]:
            flows = generate_cash_flows(bond, settlement)
            prev, nxt = find_last_next_coupon(bond, settlement)
            dirty, _, _, df_exps = price_from_yield(bond, settlement, 0.07, flows, nxt, prev)
            mac, mod, _, _ = compute_risk_metrics(bond, settlement, 0.07, dirty, flows, df_exps)
            if bond is bond_short:
                mac_short = mac
            else:
                mac_long = mac

        assert mac_long > mac_short
