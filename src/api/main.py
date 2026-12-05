"""FastAPI application entrypoint."""
from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from src.api.routes.health import router as health_router
from src.api.routes.pricing import router as pricing_router
from src.api.routes.market_data import router as market_data_router
from src.api.routes.analytics import router as analytics_router
from src.api.routes.elasticity import router as elasticity_router
from src.api.routes.system_info import router as system_router
from src.config.settings import get_settings
from src.monitoring.logger import configure_logging

settings = get_settings()
configure_logging(settings.log_level)

app = FastAPI(
    title="High-Precision Bond Pricing Engine",
    description=(
        "Production-grade bond pricing API supporting fixed-rate, zero-coupon, "
        "floating-rate, and amortizing bonds with multiple day-count conventions. "
        "Computes clean/dirty prices, YTM, Macaulay/modified duration, DV01, and convexity."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(pricing_router)
app.include_router(market_data_router)
app.include_router(analytics_router)
app.include_router(elasticity_router)
app.include_router(system_router)


@app.on_event("startup")
async def startup_event() -> None:
    logging.getLogger("uvicorn").info("Bond Pricing Engine started — all routes registered")
