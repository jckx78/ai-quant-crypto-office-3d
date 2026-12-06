"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List, Union

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for AI Quant Crypto Office 3D backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Quant Crypto Office 3D"
    app_env: str = "development"
    log_level: str = "INFO"

    # Database
    database_url: str = "sqlite+aiosqlite:///./ai_quant_crypto.db"

    # Binance Public Market Data
    binance_rest_base_url: str = "https://data-api.binance.vision"
    binance_rest_fallback_url: str = "https://api.binance.com"
    binance_ws_base_url: str = "wss://data-stream.binance.vision"
    binance_ws_fallback_url: str = "wss://stream.binance.com:9443"
    binance_request_timeout_sec: float = 15.0
    binance_max_retries: int = 3
    binance_rate_limit_per_min: int = 1000

    # Universe & Scanner
    top_pairs_limit: int = Field(default=100, ge=1, le=500)
    min_quote_volume_24h_usdt: float = Field(default=1_000_000.0, ge=0.0)
    scan_interval_seconds: int = Field(default=300, ge=30)
    default_timeframes: str = "5m,15m,1h,4h,1d"

    # Risk Management Defaults
    default_account_equity_usdt: float = Field(default=10_000.0, gt=0.0)
    max_risk_per_trade_pct: float = Field(default=1.0, gt=0.0, le=5.0)
    max_capital_allocation_pct: float = Field(default=25.0, gt=0.0, le=100.0)
    min_risk_reward_ratio: float = Field(default=1.8, ge=1.0)
    max_simultaneous_trades: int = Field(default=5, ge=1, le=50)
    paper_fee_pct: float = Field(default=0.1, ge=0.0, le=2.0)
    paper_slippage_pct: float = Field(default=0.05, ge=0.0, le=2.0)

    # CORS (supports comma-separated string or JSON list via CORS_ORIGINS env var)
    cors_origins: Union[str, List[str]] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        if isinstance(v, str):
            if v.startswith("postgres://"):
                return v.replace("postgres://", "postgresql+asyncpg://", 1)
            if v.startswith("postgresql://") and "+asyncpg" not in v:
                return v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        return v

    @property
    def supported_timeframes(self) -> List[str]:
        return [tf.strip() for tf in self.default_timeframes.split(",") if tf.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
