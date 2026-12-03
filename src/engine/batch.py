"""
Batch pricing engine — prices multiple bonds efficiently.

Implements:
  - Parallel pricing via ThreadPoolExecutor
  - Per-bond error isolation (one failure does not stop the batch)
  - Structured error reporting
  - Latency collection
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Tuple

from src.domain.models import BatchPriceRequest, BatchPriceResponse, PriceResult
from src.engine.pricer import BondPricer
from src.monitoring.logger import PricingMetrics, get_logger

logger = get_logger(__name__)

_pricer = BondPricer()


def price_batch(request: BatchPriceRequest, max_workers: int = 8) -> BatchPriceResponse:
    """
    Price all bonds in the batch request.

    Uses thread-based parallelism (NumPy releases GIL during computation).
    Per-bond errors are captured and do not abort the batch.
    """
    t_batch_start = time.monotonic()
    metrics = PricingMetrics()

    results: List[PriceResult] = []
    errors: Dict[str, str] = {}

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_idx = {
            executor.submit(_price_one, req, i): i
            for i, req in enumerate(request.requests)
        }

        for future in as_completed(future_to_idx):
            idx = future_to_idx[future]
            req = request.requests[idx]
            isin = req.bond.isin
            try:
                result, latency_ms = future.result()
                results.append(result)
                metrics.record_price(latency_ms)
            except Exception as exc:
                errors[isin] = str(exc)
                metrics.record_error()
                logger.warning("pricing_error", isin=isin, error=str(exc))

    # Sort by original order (ISINs)
    isin_order = {req.bond.isin: i for i, req in enumerate(request.requests)}
    results.sort(key=lambda r: isin_order.get(r.isin, 0))

    elapsed_ms = (time.monotonic() - t_batch_start) * 1000

    logger.info(
        "batch_complete",
        elapsed_ms=round(elapsed_ms, 1),
        **metrics.summary(),
    )

    return BatchPriceResponse(
        results=results,
        errors=errors,
        total_priced=len(results),
        total_errors=len(errors),
        elapsed_ms=round(elapsed_ms, 2),
    )


def _price_one(req, idx: int) -> Tuple[PriceResult, float]:
    t0 = time.monotonic()
    result = _pricer.price(req)
    return result, (time.monotonic() - t0) * 1000
