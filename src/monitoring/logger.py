"""Structured logging configuration using structlog."""
from __future__ import annotations

import logging
import sys
import time
from typing import Any

import structlog


def configure_logging(log_level: str = "INFO") -> None:
    """Configure structlog for structured JSON output."""
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level.upper(), logging.INFO),
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.ExceptionRenderer(),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, log_level.upper(), logging.INFO)
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> Any:
    return structlog.get_logger(name)


class PricingMetrics:
    """Simple in-memory metrics collector for pricing operations."""

    def __init__(self) -> None:
        self._reset()

    def _reset(self) -> None:
        self.total_priced = 0
        self.total_errors = 0
        self.total_latency_ms: list[float] = []
        self._start = time.monotonic()

    def record_price(self, latency_ms: float) -> None:
        self.total_priced += 1
        self.total_latency_ms.append(latency_ms)

    def record_error(self) -> None:
        self.total_errors += 1

    @property
    def avg_latency_ms(self) -> float:
        if not self.total_latency_ms:
            return 0.0
        return sum(self.total_latency_ms) / len(self.total_latency_ms)

    @property
    def p95_latency_ms(self) -> float:
        import numpy as np
        if not self.total_latency_ms:
            return 0.0
        return float(np.percentile(self.total_latency_ms, 95))

    @property
    def p99_latency_ms(self) -> float:
        import numpy as np
        if not self.total_latency_ms:
            return 0.0
        return float(np.percentile(self.total_latency_ms, 99))

    def summary(self) -> dict:
        elapsed = time.monotonic() - self._start
        return {
            "total_priced": self.total_priced,
            "total_errors": self.total_errors,
            "avg_latency_ms": round(self.avg_latency_ms, 4),
            "p95_latency_ms": round(self.p95_latency_ms, 4),
            "p99_latency_ms": round(self.p99_latency_ms, 4),
            "throughput_per_sec": round(self.total_priced / elapsed, 1) if elapsed > 0 else 0,
        }
