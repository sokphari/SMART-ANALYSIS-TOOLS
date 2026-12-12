import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class BrokerConnection(Base):
    __tablename__ = "broker_connections"
    __table_args__ = (Index("ix_broker_connections_owner_status", "user_id", "connection_status"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    broker_server: Mapped[str | None] = mapped_column(String(160))
    terminal_version: Mapped[str | None] = mapped_column(String(80))
    bridge_version: Mapped[str | None] = mapped_column(String(40))
    account_ref_masked: Mapped[str | None] = mapped_column(String(32))
    account_type: Mapped[str | None] = mapped_column(String(32))
    configured_symbols: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    configured_timeframes: Mapped[list] = mapped_column(JSON, default=lambda: ["M15", "H1", "H4"], nullable=False)
    history_bars: Mapped[int] = mapped_column(Integer, default=1000, nullable=False)
    account_sync_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    connection_status: Mapped[str] = mapped_column(String(32), default="DISCONNECTED", nullable=False, index=True)
    market_data_status: Mapped[str] = mapped_column(String(32), default="UNAVAILABLE", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_quote_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_tick_time_msc: Mapped[int | None] = mapped_column(nullable=True)
    last_candle_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class BridgeCredential(Base):
    __tablename__ = "bridge_credentials"
    __table_args__ = (UniqueConstraint("key_hash", name="uq_bridge_credentials_key_hash"), Index("ix_bridge_credentials_connection_active", "connection_id", "revoked_at"))

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    connection_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("broker_connections.id", ondelete="CASCADE"), nullable=False, index=True)
    key_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(12), nullable=False)
    permissions: Mapped[list] = mapped_column(JSON, default=lambda: ["ingest"], nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class BrokerAccount(Base):
    __tablename__ = "broker_accounts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    connection_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("broker_connections.id", ondelete="CASCADE"), unique=True, nullable=False)
    account_ref_masked: Mapped[str | None] = mapped_column(String(32))
    currency: Mapped[str] = mapped_column(String(12), nullable=False)
    leverage: Mapped[int | None] = mapped_column(Integer)
    trade_mode: Mapped[str | None] = mapped_column(String(32))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class AccountSnapshot(Base):
    __tablename__ = "account_snapshots"
    __table_args__ = (Index("ix_account_snapshots_connection_time", "connection_id", "observed_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    connection_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("broker_connections.id", ondelete="CASCADE"), nullable=False)
    currency: Mapped[str] = mapped_column(String(12), nullable=False)
    balance: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    equity: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    margin: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    free_margin: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    margin_level: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Symbol(Base):
    __tablename__ = "symbols"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    canonical_name: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class BrokerSymbol(Base):
    __tablename__ = "broker_symbols"
    __table_args__ = (UniqueConstraint("connection_id", "broker_name", name="uq_broker_symbols_connection_name"), Index("ix_broker_symbols_symbol", "symbol_id"))

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    connection_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("broker_connections.id", ondelete="CASCADE"), nullable=False)
    symbol_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("symbols.id", ondelete="RESTRICT"), nullable=False)
    broker_name: Mapped[str] = mapped_column(String(48), nullable=False)
    description: Mapped[str | None] = mapped_column(String(160))
    base_currency: Mapped[str | None] = mapped_column(String(12))
    profit_currency: Mapped[str | None] = mapped_column(String(12))
    margin_currency: Mapped[str | None] = mapped_column(String(12))
    point_size: Mapped[Decimal] = mapped_column(Numeric(24, 12), nullable=False)
    digits: Mapped[int] = mapped_column(Integer, nullable=False)
    trade_mode: Mapped[str] = mapped_column(String(40), nullable=False)
    calculation_mode: Mapped[str] = mapped_column(String(40), nullable=False)
    current_specification_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class SymbolSpecification(Base):
    __tablename__ = "symbol_specifications"
    __table_args__ = (UniqueConstraint("broker_symbol_id", "fingerprint", name="uq_symbol_specification_version"), Index("ix_symbol_specifications_symbol_created", "broker_symbol_id", "created_at"))

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    broker_symbol_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("broker_symbols.id", ondelete="CASCADE"), nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    spec_version: Mapped[int] = mapped_column(Integer, nullable=False)
    tick_size: Mapped[Decimal] = mapped_column(Numeric(24, 12), nullable=False)
    tick_value: Mapped[Decimal] = mapped_column(Numeric(24, 12), nullable=False)
    tick_value_profit: Mapped[Decimal] = mapped_column(Numeric(24, 12), nullable=False)
    tick_value_loss: Mapped[Decimal] = mapped_column(Numeric(24, 12), nullable=False)
    contract_size: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    volume_min: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    volume_max: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    volume_step: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    volume_limit: Mapped[Decimal] = mapped_column(Numeric(20, 8), nullable=False)
    stops_level: Mapped[int] = mapped_column(Integer, nullable=False)
    freeze_level: Mapped[int] = mapped_column(Integer, nullable=False)
    sessions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class MarketCandle(Base):
    __tablename__ = "market_candles"
    __table_args__ = (
        UniqueConstraint("connection_id", "symbol_id", "timeframe", "broker_open_time", name="uq_market_candle_identity"),
        CheckConstraint("high >= low", name="ck_market_candle_range"),
        CheckConstraint("high >= open AND high >= close", name="ck_market_candle_high"),
        CheckConstraint("low <= open AND low <= close", name="ck_market_candle_low"),
        CheckConstraint("tick_volume >= 0 AND real_volume >= 0", name="ck_market_candle_volume"),
        Index("ix_market_candles_query", "connection_id", "symbol_id", "timeframe", "broker_open_time"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    connection_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("broker_connections.id", ondelete="CASCADE"), nullable=False)
    symbol_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("broker_symbols.id", ondelete="CASCADE"), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False)
    broker_open_time: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    normalized_open_time_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    broker_timezone: Mapped[str | None] = mapped_column(String(80))
    timestamp_quality: Mapped[str] = mapped_column(String(32), default="broker_time_unverified", nullable=False)
    open: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    tick_volume: Mapped[int] = mapped_column(nullable=False)
    real_volume: Mapped[int] = mapped_column(nullable=False, default=0)
    spread: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_complete: Mapped[bool] = mapped_column(Boolean, nullable=False)
    lifecycle_status: Mapped[str] = mapped_column(String(16), nullable=False, default="FORMING")
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    data_source: Mapped[str] = mapped_column(String(16), nullable=False, default="mt5")
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class MarketCandleRevision(Base):
    __tablename__ = "market_candle_revisions"
    __table_args__ = (UniqueConstraint("candle_id", "revision_number", name="uq_market_candle_revision_number"), Index("ix_market_candle_revisions_candle_time", "candle_id", "corrected_at"))

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candle_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("market_candles.id", ondelete="CASCADE"), nullable=False)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    prior_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    corrected_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    source_event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    corrected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class SynchronizationCheckpoint(Base):
    __tablename__ = "synchronization_checkpoints"
    __table_args__ = (UniqueConstraint("connection_id", "symbol_id", "timeframe", name="uq_sync_checkpoint_identity"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    connection_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("broker_connections.id", ondelete="CASCADE"), nullable=False)
    symbol_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("broker_symbols.id", ondelete="CASCADE"), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="PENDING", nullable=False)
    available_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    synchronized_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    target_count: Mapped[int] = mapped_column(Integer, nullable=False)
    last_closed_broker_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=False))
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(255))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class BridgeHeartbeat(Base):
    __tablename__ = "bridge_heartbeats"
    __table_args__ = (Index("ix_bridge_heartbeats_connection_time", "connection_id", "received_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    connection_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("broker_connections.id", ondelete="CASCADE"), nullable=False)
    bridge_version: Mapped[str] = mapped_column(String(40), nullable=False)
    terminal_connected: Mapped[bool] = mapped_column(Boolean, nullable=False)
    broker_connected: Mapped[bool | None] = mapped_column(Boolean)
    last_quote_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pending_retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error_code: Mapped[str | None] = mapped_column(String(80))
    sync_progress: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class IngestionEvent(Base):
    __tablename__ = "ingestion_events"
    __table_args__ = (
        UniqueConstraint("connection_id", "event_id", name="uq_ingestion_event_id"),
        UniqueConstraint("connection_id", "request_id", name="uq_ingestion_request_id"),
        Index("ix_ingestion_events_created", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    connection_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("broker_connections.id", ondelete="CASCADE"), nullable=False)
    event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    request_id: Mapped[str] = mapped_column(String(128), nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    payload_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
