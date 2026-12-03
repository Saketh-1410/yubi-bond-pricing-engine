"""Application configuration via environment variables and defaults."""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Runtime configuration — read from environment / .env file."""

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 1
    api_reload: bool = False
    log_level: str = "INFO"

    # Pricing engine
    default_curve_model: Literal["linear", "cubic", "nelson_siegel"] = "cubic"
    batch_max_size: int = 10_000
    ytm_solver_tolerance: float = 1e-10
    ytm_solver_max_iter: int = 100
    cache_enabled: bool = True
    cache_ttl_seconds: int = 60

    # Settlement
    default_settlement_days: int = 2

    # Performance
    enable_vectorized_batch: bool = True

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
