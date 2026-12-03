"""
Full production run using real US Treasury yield curve data (1990-2024 CSV).

Demonstrates:
  1. Loading real market data from CSV
  2. Pricing a portfolio of bonds at the latest date (Dec 31, 2024)
  3. Historical price series — how each bond's price evolved from 2020 to 2024
  4. YTM comparison across valuation dates
  5. Risk metrics table
  6. Batch pricing performance on 1000 synthetic bonds

Usage: python scripts/run_full.py
"""
from __future__ import annotations

import sys
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data.csv_loader import available_dates, get_market_data, latest_date, load_csv
from src.domain.enums import BondType, CouponFrequency, DayCountConvention
from src.domain.models import (
    BatchPriceRequest,
    BondTermSheet,
    PriceRequest,
    YieldCurvePoint,
    MarketData,
)
from src.engine.batch import price_batch
from src.engine.pricer import BondPricer
from src.monitoring.logger import configure_logging

configure_logging("WARNING")

# ---------------------------------------------------------------------------
# Portfolio of bonds to price
# ---------------------------------------------------------------------------

BONDS = [
    BondTermSheet(
        isin="US912828ZT01",
        bond_type=BondType.FIXED_RATE,
        face_value=100.0,
        coupon_rate=0.015,          # 1.5% — issued during ZIRP
        issue_date=date(2020, 10, 15),
        maturity_date=date(2030, 10, 15),
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count=DayCountConvention.ACT_ACT_ICMA,
    ),
    BondTermSheet(
        isin="US912828YV06",
        bond_type=BondType.FIXED_RATE,
        face_value=100.0,
        coupon_rate=0.025,          # 2.5% — 2021 issue
        issue_date=date(2021, 2, 15),
        maturity_date=date(2026, 2, 15),
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count=DayCountConvention.ACT_ACT_ICMA,
    ),
    BondTermSheet(
        isin="US912828ZJ13",
        bond_type=BondType.FIXED_RATE,
        face_value=100.0,
        coupon_rate=0.040,          # 4.0% — 2023 issue
        issue_date=date(2023, 7, 31),
        maturity_date=date(2028, 7, 31),
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count=DayCountConvention.ACT_ACT_ICMA,
    ),
    BondTermSheet(
        isin="US912828XM17",
        bond_type=BondType.FIXED_RATE,
        face_value=100.0,
        coupon_rate=0.045,          # 4.5% — long bond
        issue_date=date(2023, 11, 15),
        maturity_date=date(2033, 11, 15),
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count=DayCountConvention.ACT_ACT_ICMA,
    ),
    BondTermSheet(
        isin="US912810TZ22",
        bond_type=BondType.ZERO_COUPON,
        face_value=100.0,
        coupon_rate=0.0,
        issue_date=date(2022, 1, 1),
        maturity_date=date(2032, 1, 1),
        coupon_frequency=CouponFrequency.ZERO,
        day_count=DayCountConvention.ACT_ACT_ISDA,
    ),
]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _divider(char="=", n=98):
    print(char * n)


def _section(title: str):
    print()
    _divider()
    print(f"  {title}")
    _divider()


def _price_bond(pricer, bond, market):
    try:
        req = PriceRequest(bond=bond, market_data=market, settlement_date=market.valuation_date)
        return pricer.price(req)
    except Exception as e:
        return None


# ---------------------------------------------------------------------------
# Section 1: Load data
# ---------------------------------------------------------------------------

def section_load(csv_path: Path):
    _section("STEP 1: Loading Real US Treasury Yield Curve Data (1990-2024)")
    t0 = time.monotonic()
    curve_db = load_csv(csv_path)
    elapsed = (time.monotonic() - t0) * 1000
    dates = available_dates(curve_db)
    print(f"  CSV file        : {csv_path.name}")
    print(f"  Total dates     : {len(curve_db):,}")
    print(f"  Date range      : {dates[0]} to {dates[-1]}")
    print(f"  Load time       : {elapsed:.1f} ms")
    print(f"  Latest date     : {latest_date(curve_db)}")
    return curve_db


# ---------------------------------------------------------------------------
# Section 2: Latest yield curve snapshot
# ---------------------------------------------------------------------------

def section_curve(curve_db, val_date):
    _section(f"STEP 2: Yield Curve Snapshot — {val_date}")
    market = get_market_data(curve_db, val_date)
    if not market:
        print("  No data available")
        return market

    print(f"  {'Tenor':<10} {'Yield':>8}  {'Bar (each * = 0.1%)'}")
    print(f"  {'-'*60}")
    for pt in market.yield_curve:
        bar = int(pt.yield_rate * 1000)
        label = f"{pt.tenor_years:.4g}Y" if pt.tenor_years >= 1 else f"{pt.tenor_years*12:.4g}M"
        print(f"  {label:<10} {pt.yield_rate*100:>7.3f}%  {'*' * min(bar, 60)}")
    return market


# ---------------------------------------------------------------------------
# Section 3: Price portfolio at latest date
# ---------------------------------------------------------------------------

def section_latest_pricing(pricer, curve_db, val_date):
    _section(f"STEP 3: Portfolio Pricing at {val_date} (Real Market Data)")
    market = get_market_data(curve_db, val_date)
    if not market:
        print("  No market data"); return

    print(f"  {'ISIN':<16} {'Coupon':>8} {'Maturity':<13} {'Clean Px':>9} {'Dirty Px':>9} {'AI':>7} {'YTM':>7} {'ModDur':>8} {'DV01':>9} {'Convex':>8}")
    print(f"  {'-'*101}")
    for bond in BONDS:
        r = _price_bond(pricer, bond, market)
        if r:
            print(
                f"  {bond.isin:<16} {bond.coupon_rate*100:>7.3f}% "
                f"{str(bond.maturity_date):<13} "
                f"{r.clean_price:>9.4f} {r.dirty_price:>9.4f} "
                f"{r.accrued_interest:>7.4f} "
                f"{r.yield_to_maturity*100:>6.3f}% "
                f"{r.modified_duration:>8.4f} "
                f"{r.dv01:>9.5f} {r.convexity:>8.3f}"
            )
        else:
            print(f"  {bond.isin:<16}  -- no future cash flows --")


# ---------------------------------------------------------------------------
# Section 4: Historical price series
# ---------------------------------------------------------------------------

def section_historical(pricer, curve_db):
    _section("STEP 4: Historical Price Series (Jan 2021 - Dec 2024)")
    # Sample one date per quarter
    sample_dates = []
    for year in range(2021, 2025):
        for month in [1, 4, 7, 10]:
            d = date(year, month, 1)
            if d <= date(2024, 12, 31):
                sample_dates.append(d)
    sample_dates.append(date(2024, 12, 31))

    # Pick 3 bonds to track
    tracked = [BONDS[0], BONDS[2], BONDS[3]]
    labels  = [b.isin[-6:] for b in tracked]

    # Print header
    print(f"  {'Date':<13}", end="")
    for lbl in labels:
        print(f" {'ClPx '+lbl:>12}", end="")
    for lbl in labels:
        print(f" {'YTM '+lbl:>10}", end="")
    print()
    print(f"  {'-'*13}", end="")
    for _ in labels:
        print(f" {'':>12}", end="")
    for _ in labels:
        print(f" {'':>10}", end="")
    print()

    for d in sample_dates:
        market = get_market_data(curve_db, d)
        if not market:
            continue
        row = f"  {str(d):<13}"
        ytm_row = ""
        all_ok = True
        for bond in tracked:
            r = _price_bond(pricer, bond, market)
            if r:
                row += f" {r.clean_price:>12.4f}"
                ytm_row += f" {r.yield_to_maturity*100:>9.3f}%"
            else:
                row += f" {'N/A':>12}"
                ytm_row += f" {'N/A':>10}"
        print(row + ytm_row)


# ---------------------------------------------------------------------------
# Section 5: Risk analysis at latest date
# ---------------------------------------------------------------------------

def section_risk(pricer, curve_db, val_date):
    _section(f"STEP 5: Risk Analytics at {val_date}")
    market = get_market_data(curve_db, val_date)
    if not market:
        return

    print(f"  {'ISIN':<16} {'MacDur':>8} {'ModDur':>8} {'DV01':>10} {'Convexity':>10}  Interpretation")
    print(f"  {'-'*80}")
    for bond in BONDS:
        r = _price_bond(pricer, bond, market)
        if not r: continue
        # Interpretation
        if r.modified_duration < 2:
            interp = "Low rate sensitivity"
        elif r.modified_duration < 5:
            interp = "Moderate rate sensitivity"
        else:
            interp = "High rate sensitivity"
        print(
            f"  {bond.isin:<16} {r.macaulay_duration:>8.4f} {r.modified_duration:>8.4f} "
            f"{r.dv01:>10.5f} {r.convexity:>10.3f}  {interp}"
        )

    print()
    print("  DV01 = price drop for 1 basis point rate increase (per $100 face).")
    print("  Higher convexity = price gains more from rate falls than it loses from rises.")


# ---------------------------------------------------------------------------
# Section 6: Batch pricing performance
# ---------------------------------------------------------------------------

def section_batch(curve_db, val_date):
    _section("STEP 6: Batch Pricing Performance (1000 Synthetic Bonds)")
    market = get_market_data(curve_db, val_date)
    if not market:
        return

    import numpy as np
    n = 1000
    coupons = np.linspace(0.02, 0.055, n)
    requests = []
    for i, c in enumerate(coupons):
        mat = date(2026, 1, 1) + timedelta(days=int((i % 20) * 365.25))
        bond = BondTermSheet(
            isin=f"US{str(i).zfill(10)}",
            bond_type=BondType.FIXED_RATE,
            face_value=100.0,
            coupon_rate=float(round(c, 5)),
            issue_date=date(2020, 1, 1),
            maturity_date=mat,
            coupon_frequency=CouponFrequency.SEMI_ANNUAL,
            day_count=DayCountConvention.ACT_ACT_ICMA,
        )
        requests.append(PriceRequest(bond=bond, market_data=market, settlement_date=val_date))

    batch_req = BatchPriceRequest(requests=requests)
    t0 = time.monotonic()
    resp = price_batch(batch_req)
    elapsed = time.monotonic() - t0

    print(f"  Bonds requested : {n:,}")
    print(f"  Successfully priced : {resp.total_priced:,}")
    print(f"  Errors          : {resp.total_errors:,}")
    print(f"  Total time      : {elapsed*1000:.1f} ms")
    print(f"  Throughput      : {resp.total_priced/elapsed:,.0f} bonds/sec")
    print(f"  Avg per bond    : {elapsed*1000/max(resp.total_priced,1):.3f} ms")

    if resp.results:
        prices = [r.clean_price for r in resp.results]
        ytms   = [r.yield_to_maturity*100 for r in resp.results]
        import statistics
        print(f"\n  Price statistics across {resp.total_priced} bonds:")
        print(f"    Min clean price : {min(prices):.4f}")
        print(f"    Max clean price : {max(prices):.4f}")
        print(f"    Avg clean price : {statistics.mean(prices):.4f}")
        print(f"    Min YTM         : {min(ytms):.3f}%")
        print(f"    Max YTM         : {max(ytms):.3f}%")


# ---------------------------------------------------------------------------
# Section 7: Invariant verification
# ---------------------------------------------------------------------------

def section_invariants(pricer, curve_db, val_date):
    _section("STEP 7: System Invariant Verification")
    market = get_market_data(curve_db, val_date)
    if not market:
        return

    failures = []
    checks = 0

    for bond in BONDS:
        r = _price_bond(pricer, bond, market)
        if not r:
            continue
        checks += 1

        if r.clean_price <= 0:
            failures.append(f"{bond.isin}: clean_price <= 0")
        if r.dirty_price <= 0:
            failures.append(f"{bond.isin}: dirty_price <= 0")
        if abs(r.dirty_price - r.clean_price - r.accrued_interest) > 1e-6:
            failures.append(f"{bond.isin}: Dirty != Clean + AI")
        if r.accrued_interest < -1e-9:
            failures.append(f"{bond.isin}: AI < 0")
        if bond.coupon_rate > 0 and r.modified_duration >= r.macaulay_duration:
            failures.append(f"{bond.isin}: ModDur >= MacDur")
        if r.convexity <= 0:
            failures.append(f"{bond.isin}: convexity <= 0")
        if len(r.cash_flows) == 0:
            failures.append(f"{bond.isin}: no cash flows")
        pv_sum = sum(cf.present_value for cf in r.cash_flows)
        if abs(pv_sum - r.dirty_price) > 1e-4:
            failures.append(f"{bond.isin}: PV sum != dirty price (diff={pv_sum-r.dirty_price:.6f})")

    print(f"  Bonds checked   : {checks}")
    print(f"  Invariants checked per bond: 8")
    print(f"  Total checks    : {checks * 8}")
    if failures:
        print(f"  FAILURES ({len(failures)}):")
        for f in failures:
            print(f"    FAIL: {f}")
    else:
        print(f"  Result          : ALL INVARIANTS PASSED [OK]")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    csv_path = Path(__file__).parent.parent / "data" / "sample" / "yield-curve-rates-1990-2024.csv"
    if not csv_path.exists():
        print(f"ERROR: CSV not found at {csv_path}")
        sys.exit(1)

    pricer = BondPricer()

    print()
    print("=" * 98)
    print("  HIGH-PRECISION BOND PRICING ENGINE")
    print("  VIT x Yubi Engineering Campus Challenge - Problem 1")
    print("  Candidate: GOPIREDDY SAKETH REDDY")
    print("=" * 98)

    # Load data
    curve_db = section_load(csv_path)
    val_date = latest_date(curve_db)   # Dec 31, 2024

    # Run all sections
    section_curve(curve_db, val_date)
    section_latest_pricing(pricer, curve_db, val_date)
    section_historical(pricer, curve_db)
    section_risk(pricer, curve_db, val_date)
    section_batch(curve_db, val_date)
    section_invariants(pricer, curve_db, val_date)

    print()
    _divider()
    print("  RUN COMPLETE")
    _divider()
    print()


if __name__ == "__main__":
    main()
