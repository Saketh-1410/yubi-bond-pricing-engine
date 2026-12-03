"""
CSV yield curve loader.

Reads the US Treasury yield curve CSV (Date, 1 Mo, 2 Mo, ..., 30 Yr).
Yields in the CSV are expressed as percentages (e.g. 4.4 = 4.4%).
Converts to decimal fractions for the pricing engine (0.044).

Supported CSV format (FRED / US Treasury):
  Date,1 Mo,2 Mo,3 Mo,4 Mo,6 Mo,1 Yr,2 Yr,3 Yr,5 Yr,7 Yr,10 Yr,20 Yr,30 Yr
"""
from __future__ import annotations

import csv
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional

from src.domain.models import MarketData, YieldCurvePoint

# Mapping from CSV column header → tenor in years
_TENOR_MAP: Dict[str, float] = {
    "1 Mo":  1 / 12,
    "2 Mo":  2 / 12,
    "3 Mo":  3 / 12,
    "4 Mo":  4 / 12,
    "6 Mo":  6 / 12,
    "1 Yr":  1.0,
    "2 Yr":  2.0,
    "3 Yr":  3.0,
    "5 Yr":  5.0,
    "7 Yr":  7.0,
    "10 Yr": 10.0,
    "20 Yr": 20.0,
    "30 Yr": 30.0,
}


def _parse_date(s: str) -> date:
    """Parse dates like '12/31/24' or '12/31/2024'."""
    for fmt in ("%m/%d/%y", "%m/%d/%Y"):
        try:
            return datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Cannot parse date: {s!r}")


def load_csv(path: str | Path) -> Dict[date, List[YieldCurvePoint]]:
    """
    Load all rows from a Treasury yield curve CSV.

    Returns a dict: {date: [YieldCurvePoint, ...]} sorted by tenor.
    Skips rows with missing values.
    """
    path = Path(path)
    result: Dict[date, List[YieldCurvePoint]] = {}

    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                d = _parse_date(row["Date"])
            except (ValueError, KeyError):
                continue

            points: List[YieldCurvePoint] = []
            for col, tenor in _TENOR_MAP.items():
                val = row.get(col, "").strip()
                if val == "" or val == "N/A":
                    continue
                try:
                    rate = float(val) / 100.0  # percent → decimal
                    if -0.1 <= rate <= 0.5:    # sanity bounds
                        points.append(YieldCurvePoint(tenor_years=tenor, yield_rate=rate))
                except ValueError:
                    continue

            if len(points) >= 2:
                result[d] = sorted(points, key=lambda p: p.tenor_years)

    return result


def get_market_data(
    curve_db: Dict[date, List[YieldCurvePoint]],
    valuation_date: date,
    *,
    fallback_days: int = 7,
) -> Optional[MarketData]:
    """
    Get MarketData for a specific valuation date.

    If no exact match, searches up to fallback_days back for the most
    recent available date (handles weekends and holidays).
    """
    from datetime import timedelta

    for offset in range(fallback_days + 1):
        d = valuation_date - timedelta(days=offset)
        if d in curve_db:
            return MarketData(
                valuation_date=valuation_date,
                yield_curve=curve_db[d],
            )
    return None


def latest_date(curve_db: Dict[date, List[YieldCurvePoint]]) -> date:
    return max(curve_db.keys())


def available_dates(curve_db: Dict[date, List[YieldCurvePoint]]) -> List[date]:
    return sorted(curve_db.keys())
