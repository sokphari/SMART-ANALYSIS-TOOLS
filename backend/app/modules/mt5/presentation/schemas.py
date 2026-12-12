from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.mt5.domain.constants import SUPPORTED_TIMEFRAMES

PositivePrice = Annotated[Decimal, Field(gt=0, max_digits=24, decimal_places=10)]
NonNegativeDecimal = Annotated[Decimal, Field(ge=0, max_digits=24, decimal_places=10)]


class ConnectionCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    broker_server: str | None = Field(default=None, max_length=160)
    symbols: list[str] = Field(default_factory=list, max_length=50)
    timeframes: list[str] = Field(default_factory=lambda: ["M15", "H1", "H4"], min_length=1, max_length=7)
    history_bars: int = Field(default=1000, ge=1, le=5000)
    account_sync_enabled: bool = False

    @field_validator("symbols")
    @classmethod
    def normalize_symbols(cls, value: list[str]) -> list[str]:
        result = list(dict.fromkeys(symbol.strip() for symbol in value if symbol.strip()))
        if any(len(symbol) > 48 for symbol in result):
            raise ValueError("broker symbol is too long")
        return result

    @field_validator("timeframes")
    @classmethod
    def validate_timeframes(cls, value: list[str]) -> list[str]:
        result = list(dict.fromkeys(item.upper() for item in value))
        if not result or any(item not in SUPPORTED_TIMEFRAMES for item in result):
            raise ValueError("timeframes must be supported MT5 periods")
        return result


class ConnectionPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    broker_server: str | None = Field(default=None, max_length=160)
    symbols: list[str] | None = Field(default=None, max_length=50)
    timeframes: list[str] | None = Field(default=None, min_length=1, max_length=7)
    history_bars: int | None = Field(default=None, ge=1, le=5000)
    account_sync_enabled: bool | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_patch(self):
        if not self.model_fields_set:
            raise ValueError("at least one field is required")
        return self

    @field_validator("symbols")
    @classmethod
    def normalize_patch_symbols(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return value
        result = list(dict.fromkeys(symbol.strip() for symbol in value if symbol.strip()))
        if any(len(symbol) > 48 for symbol in result):
            raise ValueError("broker symbol is too long")
        return result

    @field_validator("timeframes")
    @classmethod
    def validate_patch_timeframes(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return value
        result = list(dict.fromkeys(item.upper() for item in value))
        if not result or any(item not in SUPPORTED_TIMEFRAMES for item in result):
            raise ValueError("timeframes must be supported MT5 periods")
        return result


class ConnectionOut(BaseModel):
    id: UUID
    name: str
    broker_server: str | None
    terminal_version: str | None
    bridge_version: str | None
    account_ref_masked: str | None
    account_type: str | None
    configured_symbols: list[str]
    configured_timeframes: list[str]
    history_bars: int
    account_sync_enabled: bool
    connection_status: str
    market_data_status: str
    last_heartbeat_at: datetime | None
    last_quote_at: datetime | None
    last_candle_sync_at: datetime | None
    last_error: str | None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CredentialOut(BaseModel):
    id: UUID
    api_key: str
    key_prefix: str
    expires_at: datetime | None
    permissions: list[str]


class BridgeContext(BaseModel):
    connection_id: UUID


class HandshakeIn(BaseModel):
    schema_version: Literal[1] = 1
    connection_id: UUID
    bridge_version: str = Field(min_length=1, max_length=40)
    terminal_version: str = Field(min_length=1, max_length=80)
    broker_server: str = Field(min_length=1, max_length=160)
    terminal_connected: bool


class SyncProgressIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=48)
    timeframe: str = Field(min_length=2, max_length=8)
    status: Literal["PENDING", "SYNCING", "COMPLETED", "PARTIAL", "FAILED"]
    available_count: int = Field(default=0, ge=0)
    synchronized_count: int = Field(default=0, ge=0)
    target_count: int | None = Field(default=None, ge=1, le=5000)

    @field_validator("timeframe")
    @classmethod
    def valid_timeframe(cls, value: str) -> str:
        value = value.upper()
        if value not in SUPPORTED_TIMEFRAMES:
            raise ValueError("unsupported timeframe")
        return value


class HeartbeatIn(BaseModel):
    schema_version: Literal[1] = 1
    connection_id: UUID
    event_id: str = Field(min_length=8, max_length=128)
    bridge_version: str = Field(min_length=1, max_length=40)
    terminal_connected: bool
    broker_connected: bool | None = None
    last_quote_at: datetime | None = None
    pending_retry_count: int = Field(default=0, ge=0, le=10000)
    last_error_code: str | None = Field(default=None, max_length=80)
    enabled_symbols: list[str] = Field(default_factory=list, max_length=50)
    enabled_timeframes: list[str] = Field(default_factory=list, max_length=7)
    sync_progress: list[SyncProgressIn] = Field(default_factory=list, max_length=350)


class SymbolSpecificationIn(BaseModel):
    broker_symbol: str = Field(min_length=1, max_length=48)
    canonical_symbol: str | None = Field(default=None, max_length=48)
    description: str | None = Field(default=None, max_length=160)
    base_currency: str | None = Field(default=None, max_length=12)
    profit_currency: str | None = Field(default=None, max_length=12)
    margin_currency: str | None = Field(default=None, max_length=12)
    digits: int = Field(ge=0, le=12)
    point_size: Annotated[Decimal, Field(gt=0, max_digits=24, decimal_places=12)]
    tick_size: Annotated[Decimal, Field(gt=0, max_digits=24, decimal_places=12)]
    tick_value: Decimal = Field(max_digits=24, decimal_places=12)
    tick_value_profit: Decimal = Field(max_digits=24, decimal_places=12)
    tick_value_loss: Decimal = Field(max_digits=24, decimal_places=12)
    contract_size: Annotated[Decimal, Field(gt=0, max_digits=24, decimal_places=8)]
    volume_min: Annotated[Decimal, Field(gt=0, max_digits=20, decimal_places=8)]
    volume_max: Annotated[Decimal, Field(gt=0, max_digits=20, decimal_places=8)]
    volume_step: Annotated[Decimal, Field(gt=0, max_digits=20, decimal_places=8)]
    volume_limit: Annotated[Decimal, Field(ge=0, max_digits=20, decimal_places=8)]
    stops_level: int = Field(ge=0)
    freeze_level: int = Field(ge=0)
    trade_mode: str = Field(min_length=1, max_length=40)
    calculation_mode: str = Field(min_length=1, max_length=40)
    sessions: list[dict] = Field(default_factory=list, max_length=64)

    @model_validator(mode="after")
    def valid_volume_range(self):
        if self.volume_max < self.volume_min:
            raise ValueError("volume_max must be at least volume_min")
        return self


class SymbolBatchIn(BaseModel):
    schema_version: Literal[1] = 1
    connection_id: UUID
    event_id: str = Field(min_length=8, max_length=128)
    observed_at: datetime
    symbols: list[SymbolSpecificationIn] = Field(min_length=1, max_length=100)


class QuoteIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=48)
    bid: PositivePrice
    ask: PositivePrice
    last: PositivePrice | None = None
    tick_time_epoch: int = Field(ge=0)
    tick_time_msc: int = Field(ge=0)
    tick_flags: int = Field(ge=0)
    volume: NonNegativeDecimal | None = None
    spread_price: NonNegativeDecimal
    spread_points: Annotated[Decimal, Field(ge=0, max_digits=24, decimal_places=8)]
    observed_at: datetime
    timestamp_quality: Literal["broker_time_unverified", "verified_utc"] = "broker_time_unverified"

    @model_validator(mode="after")
    def valid_quote(self):
        if self.ask < self.bid:
            raise ValueError("ask must be greater than or equal to bid")
        if self.ask - self.bid != self.spread_price:
            raise ValueError("spread_price must equal ask minus bid")
        if self.timestamp_quality == "verified_utc" and (
            self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None
        ):
            raise ValueError("verified UTC quote timestamps must include a timezone")
        return self


class QuoteBatchIn(BaseModel):
    schema_version: Literal[1] = 1
    connection_id: UUID
    event_id: str = Field(min_length=8, max_length=128)
    delivery_mode: Literal["snapshot"] = "snapshot"
    quotes: list[QuoteIn] = Field(min_length=1, max_length=100)


class CandleIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=48)
    timeframe: str = Field(min_length=2, max_length=8)
    broker_open_time: datetime
    normalized_open_time_utc: datetime | None = None
    broker_timezone: str | None = Field(default=None, max_length=80)
    timestamp_quality: Literal["broker_time_unverified", "verified_utc"] = "broker_time_unverified"
    open: PositivePrice
    high: PositivePrice
    low: PositivePrice
    close: PositivePrice
    tick_volume: int = Field(ge=0)
    real_volume: int = Field(default=0, ge=0)
    spread: int = Field(default=0, ge=0)
    is_complete: bool
    observed_at: datetime

    @field_validator("timeframe")
    @classmethod
    def valid_timeframe(cls, value: str) -> str:
        value = value.upper()
        if value not in SUPPORTED_TIMEFRAMES:
            raise ValueError("unsupported timeframe")
        return value

    @model_validator(mode="after")
    def valid_candle(self):
        if self.broker_open_time.tzinfo is not None:
            raise ValueError("broker_open_time must preserve the broker's original naive time")
        if self.high < max(self.open, self.close, self.low):
            raise ValueError("high must be at least open, close, and low")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError("low must be no greater than open, close, and high")
        if self.timestamp_quality == "verified_utc" and self.normalized_open_time_utc is None:
            raise ValueError("verified UTC timestamps require normalized_open_time_utc")
        return self


class CandleBatchIn(BaseModel):
    schema_version: Literal[1] = 1
    connection_id: UUID
    event_id: str = Field(min_length=8, max_length=128)
    candles: list[CandleIn] = Field(min_length=1, max_length=500)
    sync_progress: list[SyncProgressIn] = Field(default_factory=list, max_length=350)


class AccountIn(BaseModel):
    schema_version: Literal[1] = 1
    connection_id: UUID
    event_id: str = Field(min_length=8, max_length=128)
    account_ref_masked: str | None = Field(default=None, max_length=32)
    currency: str = Field(min_length=3, max_length=12)
    leverage: int | None = Field(default=None, ge=1, le=100000)
    trade_mode: str | None = Field(default=None, max_length=32)
    balance: Annotated[Decimal, Field(ge=0, max_digits=20, decimal_places=4)]
    equity: Annotated[Decimal, Field(ge=0, max_digits=20, decimal_places=4)]
    margin: Annotated[Decimal, Field(ge=0, max_digits=20, decimal_places=4)]
    free_margin: Annotated[Decimal, Field(ge=0, max_digits=20, decimal_places=4)]
    margin_level: Annotated[Decimal, Field(ge=0, max_digits=20, decimal_places=4)] | None = None
    observed_at: datetime

    @field_validator("account_ref_masked")
    @classmethod
    def account_reference_must_be_masked(cls, value: str | None) -> str | None:
        if value is not None and "*" not in value:
            raise ValueError("account reference must be masked")
        return value


class CandleOut(BaseModel):
    symbol: str
    timeframe: str
    broker_open_time: datetime
    normalized_open_time_utc: datetime | None
    timestamp_quality: str
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    tick_volume: int
    real_volume: int
    spread: int
    is_complete: bool
    observed_at: datetime


class SyncStatusOut(BaseModel):
    symbol: str
    timeframe: str
    status: str
    available_count: int
    synchronized_count: int
    target_count: int
    last_sync_at: datetime | None
    last_closed_broker_time: datetime | None
    last_error: str | None
