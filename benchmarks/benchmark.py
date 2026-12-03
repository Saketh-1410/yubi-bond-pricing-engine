"""
Performance benchmark for the bond pricing engine.

Measures:
  - Single-bond pricing latency (avg, P50, P95, P99)
  - Batch pricing throughput (bonds/second)
  - Yield solver convergence iterations
  - Memory usage

Run with: python benchmarks/benchmark.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import date, timedelta
from pathlib import Path
from typing import List

import numpy as np

# Ensure src is importable
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.monitoring.logger import configure_logging
configure_logging("WARNING")  # suppress per-bond debug logs during benchmarking

from src.core.cash_flows import find_last_next_coupon, generate_cash_flows
from src.core.pricing import price_from_yield, yield_from_price, compute_risk_metrics
from src.domain.enums import BondType, CouponFrequency, DayCountConvention
from src.domain.models import (
    BatchPriceRequest,
    BondTermSheet,
    MarketData,
    PriceRequest,
    YieldCurvePoint,
)
from src.engine.batch import price_batch
from src.engine.pricer import BondPricer

# ---------------------------------------------------------------------------
# Synthetic bond universe
# ---------------------------------------------------------------------------

MARKET = MarketData(
    valuation_date=date(2025, 1, 2),
    yield_curve=[
        YieldCurvePoint(tenor_years=0.25, yield_rate=0.060),
        YieldCurvePoint(tenor_years=0.5, yield_rate=0.062),
        YieldCurvePoint(tenor_years=1.0, yield_rate=0.065),
        YieldCurvePoint(tenor_years=2.0, yield_rate=0.067),
        YieldCurvePoint(tenor_years=5.0, yield_rate=0.070),
        YieldCurvePoint(tenor_years=10.0, yield_rate=0.075),
        YieldCurvePoint(tenor_years=20.0, yield_rate=0.078),
        YieldCurvePoint(tenor_years=30.0, yield_rate=0.080),
    ],
)

ISSUE_DATE = date(2024, 1, 1)
SETTLEMENT = date(2025, 1, 4)
COUPON_RATES = np.linspace(0.03, 0.12, 10)
MATURITIES_YEARS = [2, 5, 7, 10, 15, 20, 30]  # all mature after SETTLEMENT


def _make_bond(coupon: float, maturity_years: int, idx: int) -> BondTermSheet:
    maturity = ISSUE_DATE + timedelta(days=int(maturity_years * 365.25))
    isin = f"IN{str(idx).zfill(10)}"
    return BondTermSheet(
        isin=isin,
        bond_type=BondType.FIXED_RATE,
        face_value=100.0,
        coupon_rate=float(coupon),
        issue_date=ISSUE_DATE,
        maturity_date=maturity,
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count=DayCountConvention.ACT_ACT_ICMA,
    )


def build_bond_universe(n: int) -> List[BondTermSheet]:
    bonds = []
    idx = 1
    coupons = np.linspace(0.03, 0.12, max(10, n // len(MATURITIES_YEARS)))
    for mat in MATURITIES_YEARS:
        for c in coupons:
            bonds.append(_make_bond(c, mat, idx))
            idx += 1
            if len(bonds) >= n:
                return bonds
    # Pad if needed
    while len(bonds) < n:
        c = np.random.uniform(0.03, 0.12)
        mat = np.random.choice(MATURITIES_YEARS)
        bonds.append(_make_bond(c, int(mat), idx))
        idx += 1
    return bonds[:n]


# ---------------------------------------------------------------------------
# Benchmark functions
# ---------------------------------------------------------------------------

def benchmark_single_bond(n_trials: int = 1000) -> dict:
    """Measure single-bond pricing latency."""
    bond = _make_bond(0.07, 10, 1)
    pricer = BondPricer()
    req = PriceRequest(
        bond=bond,
        market_data=MARKET,
        settlement_date=SETTLEMENT,
    )

    # Warmup
    for _ in range(10):
        pricer.price(req)

    latencies = []
    for _ in range(n_trials):
        t0 = time.perf_counter()
        pricer.price(req)
        latencies.append((time.perf_counter() - t0) * 1_000)

    latencies = np.array(latencies)
    return {
        "trial_count": n_trials,
        "avg_ms": float(np.mean(latencies)),
        "p50_ms": float(np.percentile(latencies, 50)),
        "p95_ms": float(np.percentile(latencies, 95)),
        "p99_ms": float(np.percentile(latencies, 99)),
        "min_ms": float(np.min(latencies)),
        "max_ms": float(np.max(latencies)),
        "throughput_per_sec": float(1000.0 / np.mean(latencies)),
    }


def benchmark_batch(sizes: List[int] = None) -> List[dict]:
    """Measure batch throughput at various batch sizes."""
    if sizes is None:
        sizes = [10, 50, 100, 500, 1000]

    results = []
    for n in sizes:
        bonds = build_bond_universe(n)
        requests_list = [
            PriceRequest(bond=b, market_data=MARKET, settlement_date=SETTLEMENT)
            for b in bonds
        ]
        batch_req = BatchPriceRequest(requests=requests_list)

        t0 = time.perf_counter()
        resp = price_batch(batch_req)
        elapsed = time.perf_counter() - t0

        results.append({
            "batch_size": n,
            "total_priced": resp.total_priced,
            "total_errors": resp.total_errors,
            "elapsed_sec": elapsed,
            "throughput_bonds_per_sec": resp.total_priced / elapsed if elapsed > 0 else 0,
            "avg_ms_per_bond": elapsed * 1000 / max(resp.total_priced, 1),
        })

    return results


def benchmark_yield_solver(n_trials: int = 500) -> dict:
    """Benchmark YTM solver speed for various clean prices."""
    bond = _make_bond(0.07, 10, 1)
    flows = generate_cash_flows(bond, SETTLEMENT)
    prev, nxt = find_last_next_coupon(bond, SETTLEMENT)

    prices = np.linspace(70.0, 130.0, n_trials)
    latencies = []

    for p in prices:
        from src.core.day_count import accrual_fraction
        ai_frac, _ = accrual_fraction(prev, SETTLEMENT, nxt, bond.day_count)
        coupon_per_period = bond.face_value * bond.coupon_rate / 2
        ai = coupon_per_period * ai_frac
        dirty = p + ai

        t0 = time.perf_counter()
        yield_from_price(bond, SETTLEMENT, dirty, flows, nxt, prev)
        latencies.append((time.perf_counter() - t0) * 1_000)

    latencies = np.array(latencies)
    return {
        "trial_count": n_trials,
        "avg_ms": float(np.mean(latencies)),
        "p99_ms": float(np.percentile(latencies, 99)),
        "min_ms": float(np.min(latencies)),
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("=" * 70)
    print("Bond Pricing Engine — Performance Benchmark")
    print("=" * 70)

    import platform
    print(f"\nEnvironment:")
    print(f"  Python: {sys.version.split()[0]}")
    print(f"  Platform: {platform.platform()}")
    print(f"  NumPy: {np.__version__}")
    try:
        import scipy
        print(f"  SciPy: {scipy.__version__}")
    except ImportError:
        pass

    print("\n--- Single-Bond Pricing Latency (1000 trials) ---")
    single = benchmark_single_bond(1000)
    for k, v in single.items():
        if isinstance(v, float):
            print(f"  {k:<30} {v:.4f}")
        else:
            print(f"  {k:<30} {v}")

    print("\n--- Batch Pricing Throughput ---")
    batch_results = benchmark_batch([10, 50, 100, 500, 1000])
    print(f"  {'Batch Size':<12} {'Priced':<8} {'Errors':<8} {'Elapsed(s)':<12} {'Bonds/sec':<12}")
    print("  " + "-" * 60)
    for r in batch_results:
        print(
            f"  {r['batch_size']:<12} {r['total_priced']:<8} {r['total_errors']:<8} "
            f"{r['elapsed_sec']:<12.3f} {r['throughput_bonds_per_sec']:<12.1f}"
        )

    print("\n--- YTM Solver Latency (500 price targets) ---")
    solver = benchmark_yield_solver(500)
    for k, v in solver.items():
        if isinstance(v, float):
            print(f"  {k:<30} {v:.4f}")
        else:
            print(f"  {k:<30} {v}")

    # Save results
    results_dir = Path(__file__).parent / "results"
    results_dir.mkdir(exist_ok=True)
    output = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
        },
        "single_bond": single,
        "batch": batch_results,
        "ytm_solver": solver,
    }
    outfile = results_dir / "benchmark_results.json"
    with open(outfile, "w") as f:
        json.dump(output, f, indent=2)
    print(f"\nResults saved to {outfile}")
    print("=" * 70)


if __name__ == "__main__":
    main()
