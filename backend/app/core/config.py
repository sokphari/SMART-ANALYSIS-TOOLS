import json
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SmartTrade AI"
    app_env: str = "development"
    app_debug: bool = False
    app_timezone: str = "Asia/Phnom_Penh"
    api_v1_prefix: str = "/api/v1"
    secret_key: str = Field(validation_alias=AliasChoices("JWT_SECRET_KEY", "SECRET_KEY"), min_length=32)
    jwt_access_token_minutes: int = Field(default=15, ge=1, le=60)
    jwt_refresh_token_days: int = Field(default=7, ge=1, le=60)
    database_url: str
    redis_url: str = "redis://redis:6379/0"
    frontend_origin: str = "http://localhost"
    cookie_secure: bool = False
    access_cookie_name: str = "smarttrade_access"
    refresh_cookie_name: str = "smarttrade_refresh"
    csrf_cookie_name: str = "smarttrade_csrf"
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000", "http://localhost"]
    rate_limit_auth_per_minute: int = Field(default=10, ge=1)
    mt5_allow_insecure_http: bool = True
    market_data_mode: Literal["simulated", "mt5"] = "simulated"
    market_default_symbol: str = "XAUUSDc"
    market_default_timeframes: str = "M15,H1,H4"
    market_quote_stale_seconds: int = Field(default=15, ge=1, le=3600)
    market_history_default_limit: int = Field(default=500, ge=1, le=5000)
    market_history_max_limit: int = Field(default=5000, ge=1, le=20000)
    market_cache_ttl_seconds: int = Field(default=60, ge=1, le=86400)
    market_history_cache_ttl_seconds: int = Field(default=300, ge=1, le=86400)
    market_gap_check_interval_seconds: int = Field(default=60, ge=5, le=86400)
    market_quality_check_interval_seconds: int = Field(default=15, ge=1, le=3600)
    market_recovery_enabled: bool = True
    market_recovery_max_attempts: int = Field(default=5, ge=1, le=20)
    market_recovery_batch_size: int = Field(default=500, ge=1, le=5000)
    market_store_quote_history: bool = False
    market_analysis_min_closed_bars: int = Field(default=200, ge=1, le=5000)
    strategy_analysis_max_age_seconds: int = Field(default=900, ge=60, le=86400)
    ws_market_update_interval_ms: int = Field(default=1000, ge=100, le=60000)
    ai_analysis_enabled: bool = False
    trading_execution_enabled: bool = False
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore", case_sensitive=False, populate_by_name=True, enable_decoding=False)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_origins(cls, value):
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
                if isinstance(parsed, list):
                    return parsed
            except json.JSONDecodeError:
                pass
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def include_frontend_origin(self):
        if self.frontend_origin not in self.cors_origins:
            self.cors_origins.append(self.frontend_origin)
        if self.app_env != "production":
            for origin in ("http://localhost:8080", "http://127.0.0.1:8080"):
                if origin not in self.cors_origins:
                    self.cors_origins.append(origin)
        return self

    @field_validator("database_url")
    @classmethod
    def require_async_postgres(cls, value: str) -> str:
        if value.startswith("postgresql+psycopg://"):
            return value.replace("postgresql+psycopg://", "postgresql+asyncpg://", 1)
        if value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+asyncpg://", 1)
        return value

    @model_validator(mode="after")
    def secure_production_config(self):
        if self.app_env == "production":
            if len(self.secret_key) < 32 or any(marker in self.secret_key.lower() for marker in ("development-only", "replace-with", "change-me")):
                raise ValueError("JWT_SECRET_KEY must be a strong secret in production")
            if any(marker in self.database_url.lower() for marker in ("local-only", "change-me", "replace-with")):
                raise ValueError("DATABASE_URL must not contain a placeholder password in production")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be enabled in production")
            if self.app_debug:
                raise ValueError("APP_DEBUG must be disabled in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
