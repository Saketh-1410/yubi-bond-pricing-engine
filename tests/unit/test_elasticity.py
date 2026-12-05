"""Unit tests for Price Elasticity of Demand module."""
from __future__ import annotations

import math
import pytest

from src.core.elasticity import (
    ElasticityPoint,
    compute_demand_curve,
    compute_yield_elasticity_of_price,
)


class TestYieldElasticityOfPrice:
    def test_basic_formula(self):
        assert compute_yield_elasticity_of_price(7.0, 0.065) == pytest.approx(-7.0 * 0.065)

    def test_zero_ytm(self):
        assert compute_yield_elasticity_of_price(5.0, 0.0) == pytest.approx(0.0)

    def test_zero_duration(self):
        assert compute_yield_elasticity_of_price(0.0, 0.05) == pytest.approx(0.0)

    def test_negative_for_positive_inputs(self):
        result = compute_yield_elasticity_of_price(6.5, 0.07)
        assert result < 0

    def test_longer_duration_more_negative(self):
        short = compute_yield_elasticity_of_price(3.0, 0.05)
        long_ = compute_yield_elasticity_of_price(10.0, 0.05)
        assert long_ < short

    def test_higher_ytm_more_negative(self):
        low_y = compute_yield_elasticity_of_price(7.0, 0.04)
        high_y = compute_yield_elasticity_of_price(7.0, 0.09)
        assert high_y < low_y


class TestComputeDemandCurve:
    @pytest.fixture
    def base_params(self):
        return dict(
            base_ytm=0.065,
            base_clean_price=98.5,
            base_modified_duration=7.2,
        )

    def test_base_demand_is_one(self, base_params):
        pts = compute_demand_curve(
            **base_params,
            ytm_points=[0.065],
            clean_price_points=[98.5],
            modified_duration_points=[7.2],
        )
        assert len(pts) == 1
        assert pts[0].modelled_demand == pytest.approx(1.0)

    def test_higher_yield_higher_demand(self, base_params):
        # 5.5% < 6.5% base < 7.5%  → demand[0] < 1.0 < demand[2]
        ytms = [0.055, 0.065, 0.075]
        prices = [99.0, 98.5, 98.0]
        durs = [7.2, 7.2, 7.2]
        pts = compute_demand_curve(
            **base_params,
            ytm_points=ytms,
            clean_price_points=prices,
            modified_duration_points=durs,
        )
        demands = [p.modelled_demand for p in pts]
        assert demands[0] < demands[1] < demands[2]

    def test_ped_always_negative(self, base_params):
        ytms = [0.055, 0.065, 0.075]
        prices = [99.0, 98.5, 98.0]
        durs = [7.2, 7.2, 7.2]
        pts = compute_demand_curve(
            **base_params,
            ytm_points=ytms,
            clean_price_points=prices,
            modified_duration_points=durs,
        )
        for pt in pts:
            if math.isfinite(pt.price_elasticity_of_demand):
                assert pt.price_elasticity_of_demand < 0, "PED must be negative"

    def test_ped_closed_form(self, base_params):
        # Verify: PED = -β / ((y - y_floor) × ModDur)
        y = 0.07
        mod_dur = 7.2
        beta = 1.5
        floor = max(0.001, 0.5 * 0.065)
        pts = compute_demand_curve(
            **base_params,
            ytm_points=[y],
            clean_price_points=[98.0],
            modified_duration_points=[mod_dur],
            floor_rate=floor,
            demand_beta=beta,
        )
        expected = -beta / ((y - floor) * mod_dur)
        assert pts[0].price_elasticity_of_demand == pytest.approx(expected, rel=1e-6)

    def test_yield_elasticity_of_price_in_curve(self, base_params):
        y = 0.07
        mod_dur = 7.2
        pts = compute_demand_curve(
            **base_params,
            ytm_points=[y],
            clean_price_points=[98.0],
            modified_duration_points=[mod_dur],
        )
        expected_yep = -mod_dur * y
        assert pts[0].yield_elasticity_of_price == pytest.approx(expected_yep, rel=1e-6)

    def test_invalid_demand_beta_zero(self, base_params):
        with pytest.raises(ValueError, match="demand_beta must be positive"):
            compute_demand_curve(
                **base_params,
                ytm_points=[0.065],
                clean_price_points=[98.5],
                modified_duration_points=[7.2],
                demand_beta=0.0,
            )

    def test_invalid_demand_beta_negative(self, base_params):
        with pytest.raises(ValueError, match="demand_beta must be positive"):
            compute_demand_curve(
                **base_params,
                ytm_points=[0.065],
                clean_price_points=[98.5],
                modified_duration_points=[7.2],
                demand_beta=-1.0,
            )

    def test_invalid_floor_above_base(self, base_params):
        with pytest.raises(ValueError, match="floor_rate"):
            compute_demand_curve(
                **base_params,
                ytm_points=[0.065],
                clean_price_points=[98.5],
                modified_duration_points=[7.2],
                floor_rate=0.08,  # above base_ytm = 0.065
            )

    def test_invalid_floor_equal_base(self, base_params):
        with pytest.raises(ValueError, match="floor_rate"):
            compute_demand_curve(
                **base_params,
                ytm_points=[0.065],
                clean_price_points=[98.5],
                modified_duration_points=[7.2],
                floor_rate=0.065,  # equal to base_ytm
            )

    def test_mismatched_lengths(self, base_params):
        with pytest.raises(ValueError):
            compute_demand_curve(
                **base_params,
                ytm_points=[0.065, 0.07],
                clean_price_points=[98.5],
                modified_duration_points=[7.2],
            )

    def test_negative_base_ytm_raises(self):
        with pytest.raises(ValueError, match="base_ytm must be positive"):
            compute_demand_curve(
                base_ytm=-0.01,
                base_clean_price=98.5,
                base_modified_duration=7.2,
                ytm_points=[-0.01],
                clean_price_points=[98.5],
                modified_duration_points=[7.2],
            )

    def test_demand_at_floor_collapses(self, base_params):
        # When y ≤ y_floor, demand should be near-zero (1e-6)
        floor = max(0.001, 0.5 * 0.065)
        pts = compute_demand_curve(
            **base_params,
            ytm_points=[floor - 0.001],  # below floor
            clean_price_points=[100.0],
            modified_duration_points=[7.2],
            floor_rate=floor,
        )
        assert pts[0].modelled_demand < 0.01

    def test_beta_affects_demand_shape(self, base_params):
        # Higher beta → demand more sensitive to yield deviations
        ytms = [0.08]
        prices = [97.0]
        durs = [7.2]
        pts_low = compute_demand_curve(
            **base_params,
            ytm_points=ytms, clean_price_points=prices, modified_duration_points=durs,
            demand_beta=1.0,
        )
        pts_high = compute_demand_curve(
            **base_params,
            ytm_points=ytms, clean_price_points=prices, modified_duration_points=durs,
            demand_beta=3.0,
        )
        # At y > base_ytm, higher beta means higher demand (curve steeper)
        assert pts_high[0].modelled_demand > pts_low[0].modelled_demand

    def test_returns_elasticity_points(self, base_params):
        pts = compute_demand_curve(
            **base_params,
            ytm_points=[0.065, 0.07],
            clean_price_points=[98.5, 98.0],
            modified_duration_points=[7.2, 7.1],
        )
        assert len(pts) == 2
        for pt in pts:
            assert isinstance(pt, ElasticityPoint)
