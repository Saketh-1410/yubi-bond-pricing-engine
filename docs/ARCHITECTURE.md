# Architecture — High-Precision Bond Pricing Engine

## Overview

The system is a layered, stateless pricing engine. Each layer has a single responsibility; layers communicate only through typed Pydantic models.

```
HTTP Client
     |
   FastAPI (src/api/)
     |
   Services Layer (src/services/)
     |
   Engine Layer (src/engine/)
     |
   Core Math (src/core/)        <-->  Domain Models (src/domain/)
     |                               Market Data (src/data/)
   Monitoring (src/monitoring/)
```

## Component Descriptions

### src/domain/
- `enums.py` — Enumeration types (BondType, DayCountConvention, CouponFrequency)
- `models.py` — Pydantic models for all data transfer objects; validates all inputs at the boundary

### src/core/
- `day_count.py` — Implements 5 day-count conventions with mathematical precision
- `cash_flows.py` — Generates coupon + principal schedules for all bond types
- `pricing.py` — Core pricing formula (ICMA), yield solver (Newton-Raphson + Brent), risk metrics

### src/data/
- `yield_curve.py` — Linear, cubic spline, and Nelson-Siegel curve models

### src/engine/
- `pricer.py` — Orchestrates: settlement calculation → cash flows → curve → pricing → risk
- `batch.py` — ThreadPoolExecutor-based parallel batch pricer with per-bond error isolation

### src/services/
- `pricing_service.py` — Application service: routes single/batch requests, health check

### src/api/
- `main.py` — FastAPI app with CORS middleware
- `routes/pricing.py` — POST /pricing/price, POST /pricing/batch
- `routes/health.py` — GET /health, GET /ready

### src/monitoring/
- `logger.py` — structlog-based structured JSON logging, PricingMetrics collector

### src/config/
- `settings.py` — pydantic-settings environment config with sane defaults

## Data Flow: Single Bond Pricing

```
PriceRequest (validated by Pydantic)
    -> BondPricer.price()
        -> _settlement_date()                    # T + settlement_days
        -> generate_cash_flows(bond, settlement)  # schedule all future CFs
        -> find_last_next_coupon(bond, settlement) # bracket for accrual
        -> build_curve(market_data)               # Nelson-Siegel / cubic spline
        -> ytm = curve.yield_at(tenor)            # or yield_override or solve from price
        -> price_from_yield(...)                  # ICMA pricing formula
        -> compute_risk_metrics(...)              # duration, DV01, convexity
        -> build structured PriceResult
```

## Pricing Formula

**ICMA Method (market standard):**

```
Dirty Price = sum over i: CF_i / (1 + y/f)^(w + i)
```

where:
- `w` = remaining fraction of first coupon period (settlement → next coupon)
- `f` = coupon frequency
- `y` = yield to maturity (annual, same compounding convention as frequency)

**Clean Price** = Dirty Price − Accrued Interest

**Accrued Interest** = (Coupon per period) × ai_fraction

ai_fraction = days(last_coupon → settlement) / days(last_coupon → next_coupon) [ICMA]

**Zero-coupon:** `Dirty = F × exp(−y × T)` using ACT/ACT ISDA year fraction.

## Yield Solver

Newton-Raphson with analytical gradient (from modified duration):

```
y_{n+1} = y_n − (P(y_n) − P_target) / P'(y_n)
```

Convergence tolerance: 10^-10. Falls back to Brent's method if Newton diverges.

## Risk Metrics

```
Macaulay Duration  = (1/P) × sum(t_i × PV_i)
Modified Duration  = Macaulay Duration / (1 + y/f)
DV01               = Modified Duration × Dirty Price × 0.0001
Convexity          = (1/P) × sum(t_i × (t_i + 1/f) × PV_i) / (1 + y/f)^2
```
