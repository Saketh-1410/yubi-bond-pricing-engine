"""System info, benchmark, and test results routes."""
from __future__ import annotations

import sys
import time
from datetime import date, timedelta
from pathlib import Path
from typing import List

import numpy as np
from fastapi import APIRouter

router = APIRouter(prefix="/system", tags=["system"])

_start_time = time.time()

# Cache test results at startup
_test_results_cache: dict | None = None
_benchmark_cache: dict | None = None


def _run_tests_once() -> dict:
    """Run pytest once at startup, cache results."""
    global _test_results_cache
    if _test_results_cache is not None:
        return _test_results_cache

    import subprocess
    project_root = Path(__file__).parent.parent.parent.parent

    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "-v", "--tb=no", "-q", "--no-header"],
        capture_output=True, text=True, cwd=str(project_root), timeout=120,
    )

    lines = (result.stdout + result.stderr).split("\n")
    tests = []
    categories = {
        "unit": [],
        "integration": [],
        "invariants": [],
        "edge_cases": [],
        "adversarial": [],
    }

    for line in lines:
        line = line.strip()
        if (" PASSED" in line or " FAILED" in line or " ERROR" in line):
            status = "PASSED" if "PASSED" in line else ("FAILED" if "FAILED" in line else "ERROR")
            name = line.split("::")[1].replace(" PASSED", "").replace(" FAILED", "").replace(" ERROR", "").strip() if "::" in line else line
            path = line.split("::")[0] if "::" in line else ""
            cat = "unit"
            if "integration" in path:
                cat = "integration"
            elif "invariant" in path:
                cat = "invariants"
            elif "edge" in path:
                cat = "edge_cases"
            elif "adversarial" in path:
                cat = "adversarial"
            entry = {"name": name, "status": status, "category": cat}
            tests.append(entry)
            categories[cat].append(entry)

    # Parse summary line
    summary_line = ""
    for line in reversed(lines):
        if "passed" in line or "failed" in line:
            summary_line = line.strip()
            break

    _test_results_cache = {
        "tests": tests,
        "categories": {k: v for k, v in categories.items()},
        "summary": summary_line,
        "total": len(tests),
        "passed": sum(1 for t in tests if t["status"] == "PASSED"),
        "failed": sum(1 for t in tests if t["status"] != "PASSED"),
        "return_code": result.returncode,
    }
    return _test_results_cache


def _run_benchmark_once() -> dict:
    """Run a quick 100-bond benchmark, cache result."""
    global _benchmark_cache
    if _benchmark_cache is not None:
        return _benchmark_cache

    from src.domain.enums import BondType, CouponFrequency, DayCountConvention
    from src.domain.models import BondTermSheet, MarketData, PriceRequest, YieldCurvePoint
    from src.engine.pricer import BondPricer

    pricer = BondPricer()
    market = MarketData(
        valuation_date=date(2025, 1, 2),
        yield_curve=[
            YieldCurvePoint(tenor_years=1.0, yield_rate=0.042),
            YieldCurvePoint(tenor_years=5.0, yield_rate=0.044),
            YieldCurvePoint(tenor_years=10.0, yield_rate=0.046),
            YieldCurvePoint(tenor_years=30.0, yield_rate=0.048),
        ],
    )

    bond = BondTermSheet(
        isin="US9128284N34",
        bond_type=BondType.FIXED_RATE,
        face_value=100.0,
        coupon_rate=0.045,
        issue_date=date(2023, 1, 1),
        maturity_date=date(2033, 1, 1),
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count=DayCountConvention.ACT_ACT_ICMA,
    )
    req = PriceRequest(bond=bond, market_data=market)

    # Warmup
    for _ in range(5):
        pricer.price(req)

    n = 200
    latencies = []
    for _ in range(n):
        t0 = time.perf_counter()
        pricer.price(req)
        latencies.append((time.perf_counter() - t0) * 1000)

    lat = np.array(latencies)
    _benchmark_cache = {
        "n_trials": n,
        "avg_ms": round(float(np.mean(lat)), 4),
        "p50_ms": round(float(np.percentile(lat, 50)), 4),
        "p95_ms": round(float(np.percentile(lat, 95)), 4),
        "p99_ms": round(float(np.percentile(lat, 99)), 4),
        "min_ms": round(float(np.min(lat)), 4),
        "max_ms": round(float(np.max(lat)), 4),
        "throughput_per_sec": round(float(1000.0 / np.mean(lat)), 1),
        "latency_buckets": [round(float(x), 4) for x in lat[:50]],  # first 50 for histogram
    }
    return _benchmark_cache


@router.get("/info", summary="System and environment info")
def system_info():
    import platform
    try:
        import scipy
        scipy_ver = scipy.__version__
    except ImportError:
        scipy_ver = "not installed"
    try:
        import pandas
        pandas_ver = pandas.__version__
    except ImportError:
        pandas_ver = "not installed"

    csv_path = Path(__file__).parent.parent.parent.parent / "data" / "sample" / "yield-curve-rates-1990-2024.csv"

    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "numpy_version": np.__version__,
        "scipy_version": scipy_ver,
        "pandas_version": pandas_ver,
        "uptime_seconds": round(time.time() - _start_time, 1),
        "api_version": "1.0.0",
        "csv_data": {
            "path": str(csv_path),
            "exists": csv_path.exists(),
            "size_mb": round(csv_path.stat().st_size / 1024 / 1024, 2) if csv_path.exists() else 0,
        },
    }


@router.get("/benchmark", summary="Run pricing latency benchmark (200 trials)")
def run_benchmark():
    return _run_benchmark_once()


@router.get("/test-results", summary="Pytest results (cached from startup)")
def test_results():
    return _run_tests_once()
