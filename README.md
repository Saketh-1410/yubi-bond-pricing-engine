# High-Precision Bond Pricing Engine

**VIT × Yubi Engineering Campus Challenge — Problem 1**

A production-grade bond pricing API supporting fixed-rate, zero-coupon, and amortizing bonds. Implements market-standard ICMA pricing with five day-count conventions, Newton-Raphson yield solving, and analytical risk metrics (duration, DV01, convexity).

---

## Problem Statement

Build a deterministic, high-throughput bond pricing system that handles:
- Complex term-sheet conventions and day-count fractions
- Cash-flow schedule generation
- Clean/dirty price computation
- YTM solving and risk analytics
- Market data handling (yield curves)

---

## Objectives

1. Mathematically correct ICMA bond pricing
2. Five day-count conventions (ACT/ACT ICMA/ISDA, ACT/360, ACT/365, 30/360)
3. All bond types: fixed-rate bullet, zero-coupon, amortizing
4. Risk metrics: Macaulay/modified duration, DV01, convexity
5. Nelson-Siegel + cubic spline yield curve models
6. High-throughput batch pricing (>1,700 bonds/sec)
7. Automated invariant verification (118 tests)

---

## Main Features

- Clean/dirty price from YTM **or** YTM from clean price (yield solving)
- Semi-annual, annual, quarterly, monthly coupon schedules
- Full cash flow schedule with present values in every response
- Batch pricing of up to 10,000 bonds with per-bond error isolation
- REST API with OpenAPI documentation (`/docs`)
- Structured JSON logging with per-request latency

---

## Architecture

```mermaid
graph TD
    Client["HTTP Client"] --> API["FastAPI Layer\nsrc/api/"]
    API --> Service["Services Layer\nsrc/services/"]
    Service --> Engine["Pricing Engine\nsrc/engine/"]
    Engine --> Core["Core Math\nsrc/core/"]
    Engine --> Curve["Yield Curve\nsrc/data/"]
    Core --> Domain["Domain Models\nsrc/domain/"]
    Engine --> Monitor["Monitoring\nsrc/monitoring/"]
```

**Layers:**
- `src/domain/` — Pydantic models + enums (all input validation)
- `src/core/` — Day-count, cash flows, pricing math (pure functions)
- `src/data/` — Yield curve models (linear, cubic spline, Nelson-Siegel)
- `src/engine/` — BondPricer orchestrator + ThreadPool batch pricer
- `src/services/` — Application service layer
- `src/api/` — FastAPI routes + middleware

---

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Language | Python 3.11+ |
| API | FastAPI 0.115 |
| Validation | Pydantic v2 |
| Math | NumPy, SciPy |
| Dates | python-dateutil |
| Logging | structlog |
| Testing | pytest |
| Container | Docker |

---

## Directory Structure

```
yubi-challenge/
├── src/
│   ├── core/          # day_count.py, cash_flows.py, pricing.py
│   ├── domain/        # models.py, enums.py
│   ├── data/          # yield_curve.py
│   ├── engine/        # pricer.py, batch.py
│   ├── api/           # main.py, routes/
│   ├── services/      # pricing_service.py
│   ├── monitoring/    # logger.py
│   └── config/        # settings.py
├── tests/
│   ├── unit/          # day count, cash flows, pricing math
│   ├── integration/   # API endpoint tests
│   ├── invariants/    # mathematical invariant proofs
│   ├── edge_cases/    # boundary and extreme inputs
│   └── adversarial/   # malformed inputs, injection attempts
├── benchmarks/        # benchmark.py + results/
├── data/sample/       # bonds.json, market_data.json
├── docs/              # ARCHITECTURE.md, DESIGN_DECISIONS.md, SYSTEM_INVARIANTS.md
└── scripts/           # run_demo.py
```

---

## Installation

```bash
# Clone and enter directory
cd yubi-challenge

# Install (requires Python 3.11+)
pip install -e ".[test]"
```

---

## One-Command Execution

```bash
make run
```

This installs dependencies, prices all sample bonds, verifies all invariants, and prints results.

Alternatively:
```bash
python scripts/run_demo.py
```

---

## API Documentation

After starting the server (`make api`), visit `http://localhost:8000/docs`.

### Key Endpoints

#### Price a single bond
```
POST /pricing/price
```

**Request body:**
```json
{
  "bond": {
    "isin": "IN0020251001",
    "bond_type": "fixed_rate",
    "face_value": 100.0,
    "coupon_rate": 0.07,
    "issue_date": "2020-01-01",
    "maturity_date": "2030-01-01",
    "coupon_frequency": 2,
    "day_count": "ACT/ACT ICMA"
  },
  "market_data": {
    "valuation_date": "2025-01-02",
    "yield_curve": [
      {"tenor_years": 1.0, "yield_rate": 0.065},
      {"tenor_years": 10.0, "yield_rate": 0.075}
    ]
  }
}
```

**Response:**
```json
{
  "clean_price": 100.153,
  "dirty_price": 103.439,
  "accrued_interest": 3.286,
  "yield_to_maturity": 0.06953,
  "macaulay_duration": 4.157,
  "modified_duration": 4.049,
  "dv01": 0.04189,
  "convexity": 20.518,
  "cash_flows": [...]
}
```

#### Price to yield (solve YTM from clean price)
Add `"target_price": 98.5` to the request.

#### Batch pricing
```
POST /pricing/batch
Body: { "requests": [ <PriceRequest>, ... ] }
```

---

## Testing

```bash
# All tests
make test

# By category
make test-unit          # 37 tests: day count, cash flows, pricing math
make test-integration   # 16 tests: API endpoints
make test-invariants    # 25 tests: mathematical invariant proofs
make test-edge          # 24 tests: boundary conditions, extreme values
make test-adversarial   # 10 tests: malformed inputs, error handling

# With coverage
make test-cov
```

---

## Benchmarks

```bash
make benchmark
```

**Measured results (Python 3.14, Windows 11):**

| Metric | Value |
|--------|-------|
| Single-bond avg latency | 0.38 ms |
| Single-bond P95 latency | 0.47 ms |
| Single-bond P99 latency | 0.69 ms |
| Single-bond throughput | 2,609 bonds/sec |
| Batch 1000 bonds | 1,752 bonds/sec |
| YTM solver avg | 0.045 ms |

---

## Sample Output

```
  ISIN           Type         Coupon   Maturity    Clean Px   YTM     ModDur
  IN0020251001   fixed_rate   6.990%   2030-01-15  100.1530  6.953%   4.049
  IN0020251002   fixed_rate   6.240%   2027-04-01   99.0940  6.676%   2.024
  IN0020251003   zero_coupon  0.000%   2033-01-01   56.3862  7.169%   7.715
  IN0020251004   fixed_rate   8.500%   2034-07-01 1081.5876  7.269%   6.279
  IN0020251005   fixed_rate   5.800%   2026-01-01   99.3342  6.498%   0.955
```

---

## System Limitations

1. No holiday calendar (settlement = T + N calendar days, not business days)
2. Floating-rate bonds require external rate reset schedules (not currently supported)
3. Yield curve extrapolation is flat beyond the last quoted tenor
4. No real-time market data feeds — market data must be provided per request
5. No persistent storage — stateless; use Redis for caching at scale

---

## Future Improvements

1. Business-day calendars (RBI, NSE, etc.)
2. OAS (Option-Adjusted Spread) for callable bonds
3. Full floating-rate / MIBOR-linked bond support
4. Bootstrapped zero-coupon curve from par rates
5. Redis caching layer for high-throughput scenarios
6. Async pricing with asyncio for better throughput under concurrent load
