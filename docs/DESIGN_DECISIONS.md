# Design Decisions

## 1. ICMA Pricing Convention (not ISDA)

**Decision:** Use the ICMA (International Capital Market Association) method for bond pricing.

**Rationale:** ICMA is the market standard for most fixed-income instruments traded in secondary markets (government bonds, corporate bonds, Eurobonds). Bloomberg and Reuters both default to ICMA. ISDA is used for interest-rate swaps, not bonds.

**Mathematical significance:** ICMA uses the actual coupon period as the reference for both accrual and discounting, ensuring the formula reduces exactly to par when YTM = coupon on a coupon date.

## 2. Separate Zero-Coupon Pricing Path

**Decision:** Zero-coupon bonds use `exp(-y × T)` continuous compounding with ACT/ACT ISDA year fraction, regardless of the bond's stated day-count convention.

**Rationale:** ACT/ACT ICMA is undefined for zero-coupon bonds (there is no coupon period). The continuous compounding formula is the market standard for zeros. This was discovered during testing when the ICMA formula produced T ≈ 0.25 instead of T ≈ 5 years because it divided by the full bond life × frequency.

## 3. Newton-Raphson with Brent Fallback

**Decision:** Use Newton-Raphson for yield solving, falling back to Brent's method.

**Rationale:** NR converges in ~3-5 iterations for well-behaved yield curves. The analytical derivative (from modified duration) is cheap to compute. Brent is added as a fallback for robustness: NR can fail when the initial guess is very far from the true yield (gradient near zero), while Brent always converges in [a, b] = [-10%, 50%].

## 4. ThreadPoolExecutor for Batch Pricing

**Decision:** Use Python's ThreadPoolExecutor for parallel batch pricing.

**Rationale:** NumPy releases the GIL during vectorized operations. For the mostly-Python pricing logic, true parallelism is limited on CPython, but thread-based I/O overlap still reduces wall-clock time for large batches. ProcessPoolExecutor would provide true parallelism but adds serialization overhead for small batches. For a submission environment with 1-4 cores, ThreadPoolExecutor is the right balance.

## 5. Pydantic Validation at the Boundary

**Decision:** All input validation is handled by Pydantic models, not scattered through business logic.

**Rationale:** Centralizes validation, produces consistent error messages, eliminates defensive coding inside the core math. The core pricing functions can trust their inputs.

## 6. Cubic Spline as Default Curve Model

**Decision:** Default yield curve interpolation is natural cubic spline (C2-smooth), not linear.

**Rationale:** Linear interpolation produces kinks at tenor nodes that create arbitrage-free violations in forward rates. Cubic spline is the minimum smoothness that avoids this. Nelson-Siegel is available as an alternative when a parametric model is needed for extrapolation or factor analysis.

## 7. Immutable BondTermSheet

**Decision:** BondTermSheet is frozen (Config.frozen = True).

**Rationale:** Bond term sheets don't change during pricing. Immutability allows safe caching and concurrent use.

## 8. No External Database

**Decision:** The engine is stateless; there is no database or persistent cache.

**Rationale:** Bond pricing is a pure function: Price = f(TermSheet, MarketData). There is no state that needs to be persisted between requests. A Redis cache can be added in front of the API if needed (the Config supports it), but the core engine has no dependencies beyond its inputs.

## Trade-offs

| Decision | Benefit | Cost |
|----------|---------|------|
| ICMA pricing | Market-accurate | More complex than simple yield discounting |
| Newton-Raphson | Fast (3-5 iterations) | Requires analytical gradient; Brent fallback needed |
| ThreadPoolExecutor | Easy to reason about | GIL limits CPU parallelism on CPython |
| Cubic spline | Smooth, arbitrage-free | No extrapolation beyond last tenor |
| Stateless design | Simple, testable, scalable | No caching; each call recalculates |
