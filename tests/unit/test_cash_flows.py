"""Unit tests for cash flow schedule generation."""
import pytest
from datetime import date

from src.core.cash_flows import generate_cash_flows, find_last_next_coupon
from src.domain.enums import BondType, CouponFrequency, DayCountConvention
from src.domain.models import BondTermSheet


def make_bond(
    coupon_rate=0.07,
    maturity=date(2030, 1, 1),
    issue=date(2020, 1, 1),
    frequency=CouponFrequency.SEMI_ANNUAL,
    bond_type=BondType.FIXED_RATE,
) -> BondTermSheet:
    return BondTermSheet(
        isin="IN0000000001",
        bond_type=bond_type,
        face_value=100.0,
        coupon_rate=coupon_rate,
        issue_date=issue,
        maturity_date=maturity,
        coupon_frequency=frequency,
        day_count=DayCountConvention.ACT_ACT_ICMA,
    )


class TestCashFlowGeneration:
    def test_last_flow_includes_principal(self):
        bond = make_bond()
        settlement = date(2025, 1, 15)
        flows = generate_cash_flows(bond, settlement)
        assert flows[-1].principal == 100.0

    def test_intermediate_flows_no_principal(self):
        bond = make_bond()
        settlement = date(2025, 1, 15)
        flows = generate_cash_flows(bond, settlement)
        for f in flows[:-1]:
            assert f.principal == 0.0

    def test_all_flows_after_settlement(self):
        bond = make_bond()
        settlement = date(2025, 6, 1)
        flows = generate_cash_flows(bond, settlement)
        for f in flows:
            assert f.date > settlement

    def test_coupon_amount_correct(self):
        bond = make_bond(coupon_rate=0.07)
        settlement = date(2025, 1, 15)
        flows = generate_cash_flows(bond, settlement)
        expected_coupon = 100.0 * 0.07 / 2  # semi-annual
        for f in flows[:-1]:  # intermediate coupons
            assert abs(f.coupon - expected_coupon) < 1e-9

    def test_zero_coupon_single_cashflow(self):
        bond = make_bond(
            coupon_rate=0.0,
            bond_type=BondType.ZERO_COUPON,
            frequency=CouponFrequency.ZERO,
        )
        settlement = date(2025, 1, 15)
        flows = generate_cash_flows(bond, settlement)
        assert len(flows) == 1
        assert flows[0].coupon == 0.0
        assert flows[0].principal == 100.0
        assert flows[0].date == bond.maturity_date

    def test_no_flows_after_maturity(self):
        bond = make_bond(maturity=date(2024, 1, 1))
        settlement = date(2025, 1, 15)
        flows = generate_cash_flows(bond, settlement)
        assert flows == []

    def test_annual_frequency(self):
        bond = make_bond(frequency=CouponFrequency.ANNUAL)
        settlement = date(2025, 1, 15)
        flows = generate_cash_flows(bond, settlement)
        assert all(f.coupon == pytest.approx(100.0 * 0.07 / 1) for f in flows[:-1])


class TestLastNextCoupon:
    def test_bracket(self):
        bond = make_bond()
        settlement = date(2025, 3, 15)
        last, nxt = find_last_next_coupon(bond, settlement)
        assert last < settlement
        assert nxt > settlement

    def test_zero_coupon_bracket(self):
        bond = make_bond(
            coupon_rate=0.0,
            bond_type=BondType.ZERO_COUPON,
            frequency=CouponFrequency.ZERO,
        )
        settlement = date(2025, 3, 15)
        last, nxt = find_last_next_coupon(bond, settlement)
        assert last == bond.issue_date
        assert nxt == bond.maturity_date
