"""Unit tests for day-count convention implementations."""
import pytest
from datetime import date

from src.core.day_count import year_fraction, accrual_fraction
from src.domain.enums import DayCountConvention


class TestActAct:
    def test_icma_half_year(self):
        """6 months in a semi-annual bond = exactly 0.5."""
        d1 = date(2024, 1, 1)
        d2 = date(2024, 7, 1)
        # 181 days / (181 days × 2) = 0.5
        yf = year_fraction(d1, d2, DayCountConvention.ACT_ACT_ICMA,
                           ref_start=d1, ref_end=d2, frequency=2)
        assert abs(yf - 0.5) < 1e-10

    def test_icma_full_year_annual(self):
        d1 = date(2024, 1, 1)
        d2 = date(2025, 1, 1)
        yf = year_fraction(d1, d2, DayCountConvention.ACT_ACT_ICMA,
                           ref_start=d1, ref_end=d2, frequency=1)
        assert abs(yf - 1.0) < 1e-10

    def test_isda_non_leap(self):
        d1 = date(2023, 1, 1)
        d2 = date(2024, 1, 1)
        yf = year_fraction(d1, d2, DayCountConvention.ACT_ACT_ISDA)
        assert abs(yf - 1.0) < 1e-10

    def test_isda_spans_leap(self):
        """2024 is a leap year — 366 days."""
        d1 = date(2024, 1, 1)
        d2 = date(2025, 1, 1)
        yf = year_fraction(d1, d2, DayCountConvention.ACT_ACT_ISDA)
        assert abs(yf - 1.0) < 1e-10


class TestAct360:
    def test_basic(self):
        d1 = date(2024, 1, 1)
        d2 = date(2024, 7, 1)
        yf = year_fraction(d1, d2, DayCountConvention.ACT_360)
        expected = 182 / 360
        assert abs(yf - expected) < 1e-10

    def test_zero_days(self):
        d = date(2024, 1, 1)
        assert year_fraction(d, d, DayCountConvention.ACT_360) == 0.0


class TestAct365:
    def test_full_year(self):
        d1 = date(2023, 1, 1)
        d2 = date(2024, 1, 1)
        yf = year_fraction(d1, d2, DayCountConvention.ACT_365)
        assert abs(yf - 365 / 365) < 1e-10


class TestThirty360:
    def test_full_year(self):
        """360 days under 30/360 = exactly 1 year."""
        d1 = date(2024, 1, 1)
        d2 = date(2025, 1, 1)
        yf = year_fraction(d1, d2, DayCountConvention.THIRTY_360)
        assert abs(yf - 1.0) < 1e-10

    def test_end_of_month_adjustment_31(self):
        """Day 31 is adjusted to 30."""
        d1 = date(2024, 1, 31)
        d2 = date(2024, 7, 31)
        yf = year_fraction(d1, d2, DayCountConvention.THIRTY_360)
        # (0 + 6×30 + 0) / 360 = 0.5
        assert abs(yf - 0.5) < 1e-10

    def test_symmetry(self):
        """Reversed dates produce negative result."""
        d1 = date(2024, 3, 15)
        d2 = date(2024, 9, 15)
        yf_fwd = year_fraction(d1, d2, DayCountConvention.THIRTY_360)
        yf_rev = year_fraction(d2, d1, DayCountConvention.THIRTY_360)
        assert abs(yf_fwd + yf_rev) < 1e-10


class TestAccrualFraction:
    def test_sums_to_one_icma(self):
        last = date(2024, 1, 1)
        settlement = date(2024, 4, 1)
        nxt = date(2024, 7, 1)
        ai_frac, rem_frac = accrual_fraction(
            last, settlement, nxt, DayCountConvention.ACT_ACT_ICMA
        )
        assert abs(ai_frac + rem_frac - 1.0) < 1e-10

    def test_at_last_coupon(self):
        last = date(2024, 1, 1)
        nxt = date(2024, 7, 1)
        ai_frac, rem_frac = accrual_fraction(
            last, last, nxt, DayCountConvention.ACT_ACT_ICMA
        )
        assert abs(ai_frac) < 1e-10
        assert abs(rem_frac - 1.0) < 1e-10

    def test_at_next_coupon(self):
        last = date(2024, 1, 1)
        nxt = date(2024, 7, 1)
        ai_frac, rem_frac = accrual_fraction(
            last, nxt, nxt, DayCountConvention.ACT_ACT_ICMA
        )
        assert abs(ai_frac - 1.0) < 1e-10
        assert abs(rem_frac) < 1e-10

    def test_ai_non_negative(self):
        last = date(2024, 1, 1)
        nxt = date(2024, 7, 1)
        for days in [0, 1, 30, 90, 181]:
            from datetime import timedelta
            settlement = last + timedelta(days=days)
            if settlement > nxt:
                break
            ai, rem = accrual_fraction(
                last, settlement, nxt, DayCountConvention.ACT_ACT_ICMA
            )
            assert ai >= 0.0
            assert rem >= 0.0
