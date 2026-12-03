# System Invariants

This document lists the non-negotiable mathematical and system correctness invariants of the bond pricing engine.

## Pricing Invariants

| ID | Invariant | Verification |
|----|-----------|-------------|
| P1 | Clean price > 0 for any valid bond | `tests/invariants/test_invariants.py::TestInvariant_PricePositive` |
| P2 | Dirty price > 0 for any valid bond | Same test |
| P3 | Dirty = Clean + Accrued Interest | `TestInvariant_DirtyCleanRelation` |
| P4 | Accrued Interest in [0, full coupon period) | `TestInvariant_AccruedInterestBounds` |
| P5 | Yield-price relationship is strictly decreasing | `tests/unit/test_pricing.py::TestYieldPriceMonotonicity` |
| P6 | At YTM = coupon rate, par bond prices at par | `TestParPricing::test_par_at_coupon_date` |
| P7 | Zero-coupon bond: P = F × exp(−y × T) exactly | `TestZeroCouponPricing` |
| P8 | Dirty Price = sum of discounted cash flows | `TestInvariant_CashFlowSumOfPV` |

## Round-Trip Invariants

| ID | Invariant | Verification |
|----|-----------|-------------|
| R1 | P(y) → solve(P(y)) = y to 10^-8 precision | `TestInvariant_RoundTrip` |
| R2 | solve(P) → price(solve(P)) = P to 10^-6 precision | `TestPriceYieldRoundTrip::test_yield_then_price` |

## Duration/Risk Invariants

| ID | Invariant | Verification |
|----|-----------|-------------|
| D1 | Modified Duration < Macaulay Duration for y > 0 | `TestRiskMetrics::test_modified_duration_lt_macaulay` |
| D2 | DV01 matches finite difference to within 10% | `TestRiskMetrics::test_dv01_definition` |
| D3 | Duration approximation accurate to 1% for 1bp move | `TestInvariant_ModifiedDuration` |
| D4 | Longer maturity → higher duration | `TestRiskMetrics::test_longer_maturity_higher_duration` |

## Input Validation Invariants

| ID | Invariant | Verification |
|----|-----------|-------------|
| V1 | Maturity must be strictly after issue date | `TestInputValidation::test_maturity_before_issue_rejected` |
| V2 | Face value must be strictly positive | `TestInputValidation::test_negative_face_value_rejected` |
| V3 | Coupon rate in [0, 1] | `TestInputValidation::test_coupon_above_100pct_rejected` |
| V4 | Zero-coupon bond must have coupon rate = 0 | `TestInputValidation::test_zero_coupon_nonzero_rate_rejected` |
| V5 | ISIN must be exactly 12 characters | `TestInputValidation::test_invalid_isin_length_rejected` |
| V6 | Yield override limited to [-10%, +50%] | `TestInputValidation::test_yield_override_gt_50pct_rejected` |
| V7 | Yield curve must have at least 2 points | `TestInputValidation::test_single_yield_curve_point_rejected` |

## Batch Processing Invariants

| ID | Invariant | Verification |
|----|-----------|-------------|
| B1 | Per-bond error isolation: one failure does not abort batch | `TestBatchEndpoint::test_batch_error_isolation` |
| B2 | Priced count + error count = total request count | `BatchPriceResponse` model |

## Day-Count Invariants

| ID | Invariant | Verification |
|----|-----------|-------------|
| DC1 | ACT/ACT ICMA: ai_frac + rem_frac = 1.0 exactly | `TestAccrualFraction::test_sums_to_one_icma` |
| DC2 | AI = 0 at last coupon date | `TestAccrualFraction::test_at_last_coupon` |
| DC3 | AI = full coupon at next coupon date | `TestAccrualFraction::test_at_next_coupon` |
| DC4 | 30/360: full year = exactly 1.0 | `TestThirty360::test_full_year` |

## Running Invariant Tests

```bash
pytest tests/invariants/ -v
```

All invariants are automated and produce clear PASS/FAIL output.
