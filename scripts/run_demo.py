"""
End-to-end demo script — prices all sample bonds from data/sample/
and prints a formatted results table.

Usage: python scripts/run_demo.py
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.domain.enums import BondType, CouponFrequency, DayCountConvention
from src.domain.models import BondTermSheet, MarketData, PriceRequest, YieldCurvePoint
from src.engine.pricer import BondPricer
from src.monitoring.logger import configure_logging

configure_logging("WARNING")  # suppress debug noise in demo


def load_sample_data():
    base = Path(__file__).parent.parent / "data" / "sample"
    bonds_raw = json.loads((base / "bonds.json").read_text())
    market_raw = json.loads((base / "market_data.json").read_text())
    return bonds_raw, market_raw


def build_bond(raw: dict) -> BondTermSheet:
    freq_map = {0: CouponFrequency.ZERO, 1: CouponFrequency.ANNUAL,
                2: CouponFrequency.SEMI_ANNUAL, 4: CouponFrequency.QUARTERLY,
                12: CouponFrequency.MONTHLY}
    return BondTermSheet(
        isin=raw["isin"],
        bond_type=BondType(raw["bond_type"]),
        face_value=raw["face_value"],
        coupon_rate=raw["coupon_rate"],
        issue_date=date.fromisoformat(raw["issue_date"]),
        maturity_date=date.fromisoformat(raw["maturity_date"]),
        coupon_frequency=freq_map[raw["coupon_frequency"]],
        day_count=DayCountConvention(raw["day_count"]),
        settlement_days=raw.get("settlement_days", 2),
    )


def build_market(raw: dict) -> MarketData:
    return MarketData(
        valuation_date=date.fromisoformat(raw["valuation_date"]),
        yield_curve=[
            YieldCurvePoint(tenor_years=p["tenor_years"], yield_rate=p["yield_rate"])
            for p in raw["yield_curve"]
        ],
        base_currency=raw.get("base_currency", "INR"),
    )


def main():
    print("\n" + "=" * 90)
    print("  High-Precision Bond Pricing Engine — Demo Run")
    print("=" * 90)

    bonds_raw, market_raw = load_sample_data()
    market = build_market(market_raw)
    pricer = BondPricer()

    print(f"\n  Valuation Date : {market.valuation_date}")
    print(f"  Bonds to price : {len(bonds_raw)}\n")

    header = f"{'ISIN':<14} {'Type':<12} {'Coupon':>8} {'Maturity':<12} {'Clean Px':>9} {'Dirty Px':>9} {'AI':>7} {'YTM':>7} {'ModDur':>8} {'DV01':>9} {'Convex':>8}"
    print("  " + header)
    print("  " + "-" * 95)

    for raw in bonds_raw:
        try:
            bond = build_bond(raw)
            req = PriceRequest(bond=bond, market_data=market)
            r = pricer.price(req)
            print(
                f"  {r.isin:<14} {bond.bond_type.value:<12} "
                f"{bond.coupon_rate*100:>7.3f}% "
                f"{str(bond.maturity_date):<12} "
                f"{r.clean_price:>9.4f} "
                f"{r.dirty_price:>9.4f} "
                f"{r.accrued_interest:>7.4f} "
                f"{r.yield_to_maturity*100:>6.3f}% "
                f"{r.modified_duration:>8.4f} "
                f"{r.dv01:>9.5f} "
                f"{r.convexity:>8.3f}"
            )
        except Exception as e:
            print(f"  {raw['isin']:<14} ERROR: {e}")

    print("\n  " + "=" * 90)
    print("\n  SYSTEM INVARIANT CHECKS:")
    errors = []
    for raw in bonds_raw:
        try:
            bond = build_bond(raw)
            req = PriceRequest(bond=bond, market_data=market)
            r = pricer.price(req)
            # Invariant 1: Dirty = Clean + AI
            diff = abs(r.dirty_price - r.clean_price - r.accrued_interest)
            if diff > 1e-6:
                errors.append(f"  {r.isin}: Dirty ≠ Clean+AI (diff={diff:.2e})")
            # Invariant 2: Price > 0
            if r.clean_price <= 0 or r.dirty_price <= 0:
                errors.append(f"  {r.isin}: Non-positive price")
            # Invariant 3: AI ≥ 0
            if r.accrued_interest < -1e-9:
                errors.append(f"  {r.isin}: Negative AI")
            # Invariant 4: ModDur < MacDur
            if r.modified_duration >= r.macaulay_duration:
                errors.append(f"  {r.isin}: ModDur >= MacDur")
        except Exception as e:
            errors.append(f"  {raw['isin']}: Exception: {e}")

    if errors:
        print("  FAILURES:")
        for e in errors:
            print(e)
    else:
        print("  All invariants PASSED [OK]")

    print("\n  Run 'make test' for the full test suite.")
    print("  Run 'python benchmarks/benchmark.py' for performance benchmarks.")
    print("  Run 'make api' to start the REST API server.")
    print()


if __name__ == "__main__":
    main()
