"""Validated user configuration and analysis requests."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.modules.market_data.domain import SUPPORTED_TIMEFRAMES


class AnalysisConfigurationIn(BaseModel):
    swing_left_bars: int = Field(default=3, ge=1, le=20)
    swing_right_bars: int = Field(default=3, ge=1, le=20)
    equal_level_ticks: int = Field(default=2, ge=0, le=1000)
    minimum_fvg_ticks: int = Field(default=1, ge=1, le=1000)
    mss_atr_multiplier: Decimal = Field(default=Decimal("1.0"), ge=0, le=100)
    ema_periods: list[int] = Field(
        default_factory=lambda: [20, 50, 200], min_length=1, max_length=8
    )
    rsi_period: int = Field(default=14, ge=2, le=200)
    atr_period: int = Field(default=14, ge=1, le=200)

    @field_validator("ema_periods")
    @classmethod
    def validate_ema_periods(cls, value: list[int]) -> list[int]:
        if any(period < 1 or period > 2000 for period in value) or len(set(value)) != len(value):
            raise ValueError("EMA periods must be distinct values between 1 and 2000")
        return value

    @model_validator(mode="after")
    def validate_warmup(self):
        if self.swing_left_bars + self.swing_right_bars + 1 > 5000:
            raise ValueError("swing window exceeds the maximum dataset size")
        return self

    def to_storage(self) -> dict:
        result = self.model_dump(mode="json")
        result["mss_atr_multiplier"] = str(self.mss_atr_multiplier)
        return result


class AnalysisRunIn(BaseModel):
    connection_id: UUID
    symbol: str = Field(min_length=1, max_length=48)
    as_of: datetime | None = None
    timeframes: list[str] = Field(
        default_factory=lambda: ["H4", "H1", "M15"], min_length=1, max_length=7
    )
    lookback_bars: int = Field(default=1000, ge=1, le=5000)

    @field_validator("timeframes")
    @classmethod
    def validate_timeframes(cls, value: list[str]) -> list[str]:
        result = list(dict.fromkeys(item.upper() for item in value))
        if any(item not in SUPPORTED_TIMEFRAMES for item in result):
            raise ValueError("unsupported analysis timeframe")
        return result

    @field_validator("as_of")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("as_of must include a timezone")
        return value


class AnalysisConfigUpdateIn(BaseModel):
    connection_id: UUID
    configuration: AnalysisConfigurationIn


class AnalysisReadinessIn(BaseModel):
    connection_id: UUID
    symbol: str = Field(min_length=1, max_length=48)
    as_of: datetime | None = None
    timeframes: list[str] = Field(
        default_factory=lambda: ["H4", "H1", "M15"], min_length=1, max_length=7
    )

    @field_validator("timeframes")
    @classmethod
    def validate_timeframes(cls, value: list[str]) -> list[str]:
        result = list(dict.fromkeys(item.upper() for item in value))
        if any(item not in SUPPORTED_TIMEFRAMES for item in result):
            raise ValueError("unsupported analysis timeframe")
        return result

    @field_validator("as_of")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("as_of must include a timezone")
        return value
