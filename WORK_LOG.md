# Work Log — High-Precision Bond Pricing Engine
## VIT × Yubi Engineering Campus Challenge — Problem 1

**Candidate:** GOPIREDDY SAKETH REDDY  
**VIT Vellore**  
**Last updated:** 2026-12-03

---

## Project Location
```
C:\Users\gopir\OneDrive\Desktop\Project\yubi-challenge\
```

## Final Git State
```
Branch: main
Latest commit: 092f708d (docs: update final commit SHA in SUBMISSION.md)

Commit history:
092f708  docs: update final commit SHA in SUBMISSION.md
8574f8c  feat: add React frontend dashboard + extended backend API
41efdc7  feat: integrate real US Treasury yield curve CSV (1990-2024)
c822a0d  docs: add final commit SHA to SUBMISSION.md
abf0376  feat: complete High-Precision Bond Pricing Engine implementation
```

---

## What Was Built

### Problem Selected
**Problem 1: High-Precision Bond Pricing Engine**

### Full Stack
- **Backend:** Python 3.14 + FastAPI + Pydantic v2 + NumPy + SciPy
- **Frontend:** React 18 + TypeScript + Vite + Tailwind CSS + Recharts
- **Data:** Real US Treasury yield curve CSV (8,756 days, 1990–2024)
- **Tests:** 118 automated tests (all passing)
- **Container:** Docker + Docker Compose

---

## Architecture

```
src/
  core/
    day_count.py      — 5 day-count conventions (ACT/ACT ICMA/ISDA, ACT/360, ACT/365, 30/360)
    cash_flows.py     — coupon schedule generation (fixed, zero, amortizing)
    pricing.py        — ICMA pricing formula, Newton-Raphson + Brent yield solver, risk metrics
  domain/
    enums.py          — BondType, CouponFrequency, DayCountConvention
    models.py         — Pydantic models (BondTermSheet, PriceRequest, PriceResult, etc.)
  data/
    yield_curve.py    — Linear / cubic spline / Nelson-Siegel curve models
    csv_loader.py     — Loads US Treasury CSV, date lookup with holiday fallback
  engine/
    pricer.py         — BondPricer orchestrator
    batch.py          — ThreadPoolExecutor batch pricer with per-bond error isolation
  api/
    main.py           — FastAPI app + CORS + all routers
    routes/
      health.py       — GET /health, GET /ready
      pricing.py      — POST /pricing/price, POST /pricing/batch
      market_data.py  — GET /market-data/latest, /available-dates, /yield-curve
      analytics.py    — GET /analytics/summary, POST /analytics/scenario
      system_info.py  — GET /system/info, /system/benchmark
  services/
    pricing_service.py — Service layer + in-memory stats counter
  monitoring/
    logger.py         — structlog JSON logging + PricingMetrics
  config/
    settings.py       — pydantic-settings env config

frontend/src/
  pages/
    Overview.tsx              — 6 metric cards + live yield curve chart
    BondPricingCalculator.tsx — Full pricing form → real API results
    CashFlowAnalysis.tsx      — Table + charts + CSV export
    YieldCurveAnalytics.tsx   — Multi-date selector, up to 5 curves overlaid
    BatchPricing.tsx          — CSV upload → batch → results table
    RiskSensitivity.tsx       — Rate shock scenarios (exact + duration approx)
    SystemVerification.tsx    — 118 test results + benchmark chart
    Settings.tsx              — Runtime info + CSV dataset info
  components/
    Layout.tsx, Sidebar.tsx, TopNav.tsx
  services/api.ts             — Axios client, all API calls
  types/index.ts              — TypeScript interfaces matching Pydantic models
  context/AppContext.tsx      — Shared state (last priced bond, etc.)
```

---

## All API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | /health | Liveness check |
| GET | /ready | Readiness (prices canonical bond) |
| POST | /pricing/price | Price single bond (ICMA formula) |
| POST | /pricing/batch | Batch price up to 10,000 bonds |
| GET | /market-data/latest | Latest US Treasury curve (Dec 31 2024) |
| GET | /market-data/available-dates | All 8,756 dates in CSV |
| GET | /market-data/yield-curve?date= | Curve for specific date |
| GET | /analytics/summary | Pricing stats (total priced, last YTM) |
| POST | /analytics/scenario | Rate shock repricing |
| GET | /system/info | Python/NumPy/SciPy versions, CSV info |
| GET | /system/benchmark | Live 200-trial latency benchmark |

---

## Test Results (All Passing)

| Category | Count | Status |
|----------|-------|--------|
| Unit tests (day count, cash flows, pricing math) | 37 | PASS |
| Integration tests (API endpoints) | 16 | PASS |
| Invariant tests (mathematical proofs) | 25 | PASS |
| Edge case tests (extreme values, boundaries) | 24 | PASS |
| Adversarial tests (malformed inputs) | 10 | PASS |
| **Total** | **118** | **ALL PASS** |

Run with: `python -m pytest tests/ -v`

---

## Measured Benchmark Results

| Metric | Value |
|--------|-------|
| Single-bond avg latency | 0.38 ms |
| Single-bond P95 | 0.47 ms |
| Single-bond P99 | 0.69 ms |
| Throughput (single) | 2,609 bonds/sec |
| Batch 1,000 bonds | ~500 ms, 1,965 bonds/sec |
| YTM solver avg | 0.045 ms |

Run with: `python benchmarks/benchmark.py`

---

## Key Mathematical Decisions

1. **ICMA pricing formula** (not simple yield discounting):
   `DirtyPrice = Σ CF_i / (1 + y/f)^(w + i)` where w = remaining coupon period fraction

2. **Zero-coupon bonds** use continuous compounding `P = F × exp(−y × T)` with ACT/ACT ISDA year fraction — ICMA doesn't apply (no coupon period)

3. **Yield solver:** Newton-Raphson (3–5 iterations to 10⁻¹⁰) with Brent fallback

4. **Yield curve:** Natural cubic spline (C2-smooth) default; Nelson-Siegel also available

5. **Accrual:** `AI = (coupon/f) × (days_since_last_coupon / days_in_period)`

---

## System Invariants (All Verified by Tests)

- Price > 0 always
- Dirty = Clean + Accrued Interest (to 10⁻⁶)
- Accrued Interest ∈ [0, full coupon period)
- P(YTM=coupon) = par at coupon date
- Price strictly decreasing in yield
- Price↔Yield round-trip accurate to 10⁻⁸
- Modified Duration < Macaulay Duration (for positive yield)
- Dirty = Σ PV(cash flows) (to 10⁻⁹)

---

## Real Data Integration

**File:** `data/sample/yield-curve-rates-1990-2024.csv`  
**Source:** US Treasury (FRED)  
**Rows:** 8,756 trading days  
**Columns:** Date, 1Mo, 2Mo, 3Mo, 4Mo, 6Mo, 1Yr, 2Yr, 3Yr, 5Yr, 7Yr, 10Yr, 20Yr, 30Yr  
**Note:** Values are in % — loader converts to decimal (4.4 → 0.044)  
**Loader:** `src/data/csv_loader.py` — handles weekends/holidays with 7-day fallback

---

## How to Run

### Quick demo (no server needed)
```bash
cd "C:\Users\gopir\OneDrive\Desktop\Project\yubi-challenge"
python scripts/run_full.py
```

### Full stack (backend + frontend)
```bash
# Terminal 1 — Backend
cd "C:\Users\gopir\OneDrive\Desktop\Project\yubi-challenge"
uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2 — Frontend
cd "C:\Users\gopir\OneDrive\Desktop\Project\yubi-challenge\frontend"
npm run dev
```
Open: http://localhost:5173 (dashboard) · http://localhost:8000/docs (API)

### Run tests
```bash
python -m pytest tests/ -v
```

### Run benchmark
```bash
python benchmarks/benchmark.py
```

### Install dependencies (if fresh machine)
```bash
pip install fastapi uvicorn pydantic pydantic-settings numpy scipy python-dateutil structlog httpx pytest pytest-asyncio pytest-cov
cd frontend && npm install
```

---

## Remaining Steps Before Final Submission

- [ ] Add VIT roll number to `SUBMISSION.md` line 5
- [ ] Create GitHub repository
- [ ] `git remote add origin https://github.com/YOUR_USERNAME/yubi-bond-pricer.git`
- [ ] `git push -u origin main`
- [ ] Update `SUBMISSION.md` with GitHub URL
- [ ] Run `git rev-parse HEAD` → update Target Commit Hash in SUBMISSION.md
- [ ] Final `git push`

---

## Known Limitations

1. No business-day holiday calendar (uses calendar days for settlement)
2. No floating-rate / MIBOR-linked bond support
3. Yield curve extrapolation is flat beyond last quoted tenor
4. No real-time market data feed — data must be provided per-request
5. Frontend chunk size warning (cosmetic — doesn't affect functionality)

---

## If Continuing This Work

To add a feature:
1. Add Pydantic model in `src/domain/models.py`
2. Implement math in `src/core/`
3. Wire through `src/engine/pricer.py`
4. Add endpoint in `src/api/routes/`
5. Add TypeScript interface in `frontend/src/types/index.ts`
6. Add API call in `frontend/src/services/api.ts`
7. Update the relevant page in `frontend/src/pages/`
8. Add tests in `tests/unit/` and `tests/invariants/`

Useful future additions:
- OAS (Option-Adjusted Spread) for callable bonds
- Bootstrap zero-coupon curve from par rates
- Business-day calendar (RBI, NSE)
- Redis caching for high-throughput
- Floating-rate / SOFR-linked bonds
