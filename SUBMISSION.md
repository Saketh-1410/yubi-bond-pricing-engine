# Submission Header: Problem 1 — High-Precision Bond Pricing Engine

**Candidate Name:** GOPIREDDY SAKETH REDDY

**Institution & Roll Identifier:** VIT Vellore | [INSERT ROLL NUMBER]

**GitHub Repository Link:** https://github.com/Saketh-1410/yubi-bond-pricing-engine

**Target Commit Hash:** 3a86a40535564b7f1e7f7f0a545211c4d3fd6b10

---

### 1. Problem Definition

Fixed-income securities are priced by discounting a deterministic cash-flow schedule. The engineering challenge lies in correctness: bond pricing requires exact day-count conventions, handling of stub periods, multiple frequency conventions, and reliable yield solvers. A pricing error of 1 basis point on a ₹1,000 crore portfolio is a ₹10 lakh error. This engine targets sub-microsecond accuracy with 10^-8 round-trip precision.

---

### 2. Solution Approach with Use Case

**Workflow:**
1. Client submits a `PriceRequest` containing a bond term sheet and market data snapshot
2. Pydantic validates all fields at the HTTP boundary
3. The engine computes the settlement date (T + settlement_days)
4. Cash flows are generated backward from maturity, handling stubs and amortization
5. The accrual bracket (last/next coupon) is determined for the settlement date
6. A cubic spline yield curve is built from the market data points
7. The pricing yield is determined: curve-implied, yield override, or solved from target clean price
8. ICMA pricing formula discounts each cash flow using `CF / (1 + y/f)^(w + i)`
9. Accrued interest, risk metrics (duration, DV01, convexity) are computed analytically
10. A `PriceResult` with full cash flow schedule is returned

**Architectural decisions:** Stateless design — no database needed. Pydantic models enforce all constraints. ThreadPoolExecutor enables batch parallelism without process spawning overhead.

---

### 3. User Interface Design

The system exposes two interfaces. (1) **REST API** (FastAPI) with auto-generated OpenAPI docs at `/docs`. Endpoints: `POST /pricing/price`, `POST /pricing/batch` (up to 10,000 bonds), `POST /analytics/scenario`, `POST /analytics/elasticity`, `GET /health`, `GET /ready`. (2) **React dashboard** (Bloomberg dark theme, `frontend/`) with 9 pages: Overview, Bond Pricing Calculator, Cash-Flow Analysis, Yield Curve Analytics, Batch Pricing, Risk & Sensitivity, Price Elasticity of Demand, System Verification, Settings. The demo script (`python scripts/run_demo.py`) prints a formatted results table with all risk metrics for the sample bond universe, and verifies all invariants inline.

---

### 4. System Architecture & Technical Approach

**Mathematical formulation:** ICMA dirty price = Σ CF_i / (1 + y/f)^(w + i), where w is the remaining fraction of the first coupon period. This is the Bloomberg/ISMA market standard.

**Yield solver:** Newton-Raphson using the analytical derivative dP/dy = −Σ exp_i × CF_i / ((1 + y/f)^(exp_i+1) × f). Converges in 3–5 iterations to 10^-10 tolerance. Brent's method (guaranteed convergence on [−10%, 50%]) provides a fallback.

**Day-count implementations:** ACT/ACT ICMA (reference period division), ACT/ACT ISDA (leap/non-leap day split), ACT/360, ACT/365, 30/360 (US corporate), 30E/360 (Eurobond).

**Yield curve:** Natural cubic spline (C2-smooth, no kinks) is the default. Nelson-Siegel parametric model available for extrapolation and factor decomposition.

**Batch processing:** `concurrent.futures.ThreadPoolExecutor` with per-bond error isolation. NumPy releases the GIL during vectorized operations, allowing thread-level parallelism.

---

### 5. Invariants, Concurrency & Edge Conditions

**Non-negotiable invariants:** (1) Price > 0 always; (2) Dirty = Clean + AI exactly; (3) AI ∈ [0, full coupon); (4) P(YTM=coupon) = par at coupon date; (5) Price strictly monotone decreasing in yield; (6) Price↔Yield round-trip accurate to 10^-8; (7) AI = 0 at coupon date; (8) Dirty = Σ PV(cash flows).

**Edge cases handled:** Settlement at maturity (error), near-maturity (1 day), negative yields (DF > 1 is valid), extreme yields (0.001%–45%), large face values (1M), all five day-count conventions, bonds with stub first periods.

**Adversarial inputs:** All Pydantic-validated (maturity ≤ issue, negative face, coupon > 100%, wrong ISIN length) produce HTTP 422. Matured bonds at pricing time produce HTTP 422 with explanation.

**Concurrency:** `BondPricer` is stateless (no shared mutable state). Batch pricing uses thread-safe per-request context.

**Automated verification:** 143 tests across 6 categories (unit, integration, invariants, edge cases, adversarial, elasticity), all executed and passing.

---

### 6. Empirical Benchmarks & Performance Metrics

**Hardware:** Intel CPU, Windows 11, Python 3.14.6, NumPy 2.5.1, SciPy 1.18.1

**Dataset:** Synthetic universe of bonds across 7 maturities (2–30y), 10 coupon rates (3%–12%), realistic Indian government yield curve.

**Measured results** (from `benchmarks/results/benchmark_results.json`, 1,000 trials single-bond, 500 trials YTM solver):

| Metric | Value |
|--------|-------|
| Single-bond avg latency | 0.34 ms |
| Single-bond P50 | 0.32 ms |
| Single-bond P95 | 0.45 ms |
| Single-bond P99 | 0.73 ms |
| Throughput (single) | 2,943 bonds/sec |
| Batch 100 bonds | 0.046s, 2,175 bonds/sec |
| Batch 1000 bonds | 0.479s, 2,089 bonds/sec |
| YTM solver avg | 0.040 ms |
| YTM solver P99 | 0.073 ms |

Baseline comparison: A naive Python loop with no vectorization prices ~200 bonds/sec. This engine is 10–15× faster through Python-level optimizations (precomputed exponents, avoided redundant date arithmetic).

---

### 7. Trade-Off Analysis & Scalability Limits

**Current bottleneck:** Python's GIL limits CPU parallelism for the pure-Python pricing loop. At 10× workload (10,000 bonds/batch), throughput degrades ~30% due to thread contention.

**At 10× workload:** Current architecture handles ~1,200 bonds/sec in a single process. For 10× capacity, deploy 4–8 replicas behind a load balancer, or migrate the hot path to a Rust/C extension module.

**Scaling architecture:** (1) Redis cache for repeated bond/market-data combinations; (2) ProcessPoolExecutor or Celery workers for true parallelism; (3) gRPC instead of JSON HTTP for lower serialization overhead; (4) Vectorized NumPy batch pricing for uniform bond portfolios.

**Trade-offs:** Stateless simplicity vs. cache effectiveness; correctness-first solver vs. speed-first lookup tables; Pydantic validation overhead vs. fast error messages.

---

### 8. AI Assistance Audit Log

**Tools used:** Claude Code (Sonnet 4.6) for initial scaffolding of pricing formula structure and test generation.

**Validation:** Every formula was verified against published references (ICMA Rule 251, Bloomberg documentation for ACT/ACT ICMA). All test assertions were manually derived from first principles before being coded.

**Actual bug found and corrected:** Claude initially applied the ACT/ACT ICMA formula to zero-coupon bonds, using the full bond life (issue→maturity) as the reference period. This produced a year fraction of T/T×f ≈ 0.25 for a 10-year zero-coupon bond with semi-annual convention, instead of the correct 5.0 years. The test `TestZeroCouponPricing::test_zero_coupon_formula` caught this immediately: computed dirty price was ₹98.39 instead of the correct ₹72.25.

**Root cause:** ACT/ACT ICMA is undefined for zero-coupon bonds — there is no coupon period to serve as the reference. The fix was to bypass the ICMA formula entirely for zero-coupon bonds and use ACT/ACT ISDA year fraction with the standard continuous compounding formula `P = F × exp(−y × T)`.

**How detected:** The unit test failing with an error of 26.1 price points (over 36% error) made the bug unambiguous. The fix required understanding *why* ICMA needs a coupon period reference, not just pattern-matching the formula.
