"""
Adversarial tests — verify system robustness under malformed and hostile inputs.
"""
import pytest
from datetime import date

from pydantic import ValidationError

from src.domain.enums import BondType, CouponFrequency, DayCountConvention
from src.domain.models import BondTermSheet, MarketData, PriceRequest, YieldCurvePoint
from src.engine.pricer import BondPricer

pricer = BondPricer()


def make_market():
    return MarketData(
        valuation_date=date(2025, 1, 1),
        yield_curve=[
            YieldCurvePoint(tenor_years=1.0, yield_rate=0.065),
            YieldCurvePoint(tenor_years=10.0, yield_rate=0.075),
        ],
    )


class TestInputValidation:
    def test_maturity_before_issue_rejected(self):
        with pytest.raises(ValidationError):
            BondTermSheet(
                isin="IN0000000001",
                bond_type=BondType.FIXED_RATE,
                face_value=100.0,
                coupon_rate=0.07,
                issue_date=date(2025, 1, 1),
                maturity_date=date(2020, 1, 1),  # before issue!
                coupon_frequency=CouponFrequency.SEMI_ANNUAL,
                day_count=DayCountConvention.ACT_ACT_ICMA,
            )

    def test_negative_face_value_rejected(self):
        with pytest.raises(ValidationError):
            BondTermSheet(
                isin="IN0000000001",
                bond_type=BondType.FIXED_RATE,
                face_value=-100.0,  # negative!
                coupon_rate=0.07,
                issue_date=date(2020, 1, 1),
                maturity_date=date(2030, 1, 1),
                coupon_frequency=CouponFrequency.SEMI_ANNUAL,
                day_count=DayCountConvention.ACT_ACT_ICMA,
            )

    def test_coupon_above_100pct_rejected(self):
        with pytest.raises(ValidationError):
            BondTermSheet(
                isin="IN0000000001",
                bond_type=BondType.FIXED_RATE,
                face_value=100.0,
                coupon_rate=1.5,  # 150% — rejected
                issue_date=date(2020, 1, 1),
                maturity_date=date(2030, 1, 1),
                coupon_frequency=CouponFrequency.SEMI_ANNUAL,
                day_count=DayCountConvention.ACT_ACT_ICMA,
            )

    def test_zero_coupon_nonzero_rate_rejected(self):
        with pytest.raises(ValidationError):
            BondTermSheet(
                isin="IN0000000001",
                bond_type=BondType.ZERO_COUPON,
                face_value=100.0,
                coupon_rate=0.07,  # nonzero for zero-coupon — rejected
                issue_date=date(2020, 1, 1),
                maturity_date=date(2030, 1, 1),
                coupon_frequency=CouponFrequency.ZERO,
                day_count=DayCountConvention.ACT_ACT_ICMA,
            )

    def test_invalid_isin_length_rejected(self):
        with pytest.raises(ValidationError):
            BondTermSheet(
                isin="SHORT",  # too short
                bond_type=BondType.FIXED_RATE,
                face_value=100.0,
                coupon_rate=0.07,
                issue_date=date(2020, 1, 1),
                maturity_date=date(2030, 1, 1),
                coupon_frequency=CouponFrequency.SEMI_ANNUAL,
                day_count=DayCountConvention.ACT_ACT_ICMA,
            )

    def test_yield_override_gt_50pct_rejected(self):
        bond = BondTermSheet(
            isin="IN0000000001",
            bond_type=BondType.FIXED_RATE,
            face_value=100.0,
            coupon_rate=0.07,
            issue_date=date(2020, 1, 1),
            maturity_date=date(2030, 1, 1),
            coupon_frequency=CouponFrequency.SEMI_ANNUAL,
            day_count=DayCountConvention.ACT_ACT_ICMA,
        )
        with pytest.raises(ValidationError):
            PriceRequest(
                bond=bond,
                market_data=make_market(),
                yield_override=0.99,  # > 0.5 limit
            )

    def test_single_yield_curve_point_rejected(self):
        with pytest.raises(ValidationError):
            MarketData(
                valuation_date=date(2025, 1, 1),
                yield_curve=[YieldCurvePoint(tenor_years=5.0, yield_rate=0.07)],
                # only 1 point — min_length=2
            )


class TestNumericalEdgeCases:
    def test_matured_bond_raises(self):
        bond = BondTermSheet(
            isin="IN0000000001",
            bond_type=BondType.FIXED_RATE,
            face_value=100.0,
            coupon_rate=0.07,
            issue_date=date(2010, 1, 1),
            maturity_date=date(2020, 6, 1),  # already matured
            coupon_frequency=CouponFrequency.SEMI_ANNUAL,
            day_count=DayCountConvention.ACT_ACT_ICMA,
        )
        req = PriceRequest(
            bond=bond,
            market_data=make_market(),
            settlement_date=date(2025, 1, 3),
        )
        with pytest.raises(ValueError, match="no future cash flows"):
            pricer.price(req)

    def test_extreme_ytm_negative(self):
        bond = BondTermSheet(
            isin="IN0000000001",
            bond_type=BondType.FIXED_RATE,
            face_value=100.0,
            coupon_rate=0.07,
            issue_date=date(2020, 1, 1),
            maturity_date=date(2030, 1, 1),
            coupon_frequency=CouponFrequency.SEMI_ANNUAL,
            day_count=DayCountConvention.ACT_ACT_ICMA,
        )
        req = PriceRequest(
            bond=bond,
            market_data=make_market(),
            settlement_date=date(2025, 1, 3),
            yield_override=-0.05,  # negative yield — valid but unusual
        )
        result = pricer.price(req)
        assert result.clean_price > 100.0  # negative yield → premium
        assert result.dirty_price > 0
