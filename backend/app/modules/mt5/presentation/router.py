"""Owner-scoped MT5 bridge and market data APIs."""

import hashlib
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.redis import get_redis
from app.core.security import token_digest
from app.modules.auth.dependencies import bearer, get_current_user
from app.modules.auth.service import require_csrf
from app.modules.realtime.router import publish_user_event
from app.modules.technical_analysis.infrastructure.models import AnalysisEventOutbox
from app.modules.users.models import User
from app.modules.mt5.infrastructure.models import (
    AccountSnapshot,
    BrokerAccount,
    BrokerConnection,
    BrokerSymbol,
    BridgeCredential,
    BridgeHeartbeat,
    IngestionEvent,
    MarketCandle,
    MarketCandleRevision,
    Symbol,
    SymbolSpecification,
    SynchronizationCheckpoint,
)
from app.modules.mt5.presentation.schemas import (
    AccountIn,
    BridgeContext,
    CandleBatchIn,
    ConnectionCreate,
    ConnectionOut,
    ConnectionPatch,
    CredentialOut,
    HandshakeIn,
    HeartbeatIn,
    QuoteBatchIn,
    SymbolBatchIn,
)

router = APIRouter(tags=["MT5 bridge"])
ingest_router = APIRouter(prefix="/mt5", tags=["MT5 ingestion"])
market_router = APIRouter(prefix="/market", tags=["Market data"])


def _not_found():
    raise AppError(404, "NOT_FOUND", "Connection was not found.")


async def _owned(connection_id: uuid.UUID, user: User, db: AsyncSession) -> BrokerConnection:
    connection = await db.scalar(
        select(BrokerConnection).where(
            BrokerConnection.id == connection_id, BrokerConnection.user_id == user.id
        )
    )
    if not connection:
        _not_found()
    return connection


async def _issue_credential(connection: BrokerConnection, db: AsyncSession) -> CredentialOut:
    raw = "stb_" + secrets.token_urlsafe(40)
    credential = BridgeCredential(
        connection_id=connection.id,
        key_hash=token_digest(raw),
        key_prefix=raw[:12],
        permissions=["ingest"],
        expires_at=datetime.now(timezone.utc) + timedelta(days=365),
    )
    db.add(credential)
    await db.flush()
    return CredentialOut(
        id=credential.id,
        api_key=raw,
        key_prefix=credential.key_prefix,
        expires_at=credential.expires_at,
        permissions=credential.permissions,
    )


async def bridge_auth(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: AsyncSession = Depends(get_db),
) -> BridgeContext:
    if (
        not credentials
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials.startswith("stb_")
    ):
        raise AppError(401, "BRIDGE_UNAUTHORIZED", "Bridge authentication failed.")
    key_hash = token_digest(credentials.credentials)
    credential = await db.scalar(
        select(BridgeCredential).where(BridgeCredential.key_hash == key_hash)
    )
    now = datetime.now(timezone.utc)
    if (
        not credential
        or credential.revoked_at
        or (credential.expires_at and credential.expires_at <= now)
        or "ingest" not in credential.permissions
    ):
        raise AppError(401, "BRIDGE_UNAUTHORIZED", "Bridge authentication failed.")
    settings = get_settings()
    forwarded_scheme = (
        request.headers.get("x-forwarded-proto", request.url.scheme).split(",", 1)[0].strip()
    )
    hostname = (request.url.hostname or "").lower()
    local_host = hostname in {"localhost", "127.0.0.1", "::1"}
    if forwarded_scheme != "https" and (
        settings.app_env == "production" or not (settings.mt5_allow_insecure_http and local_host)
    ):
        raise AppError(
            426,
            "HTTPS_REQUIRED",
            "Bridge ingestion requires HTTPS outside explicitly enabled local development.",
        )
    timestamp = request.headers.get("x-bridge-timestamp")
    request_id = request.headers.get("x-request-id")
    try:
        valid_timestamp = timestamp is not None and abs(now.timestamp() - int(timestamp)) <= 300
    except ValueError:
        valid_timestamp = False
    if not valid_timestamp or not request_id or len(request_id) < 8 or len(request_id) > 128:
        raise AppError(
            400,
            "INVALID_BRIDGE_REQUEST",
            "A current X-Bridge-Timestamp and X-Request-ID are required.",
        )
    try:
        count = await get_redis().incr(f"mt5:rate:{credential.id}:{int(now.timestamp()) // 60}")
        if count == 1:
            await get_redis().expire(f"mt5:rate:{credential.id}:{int(now.timestamp()) // 60}", 120)
    except Exception:
        raise AppError(
            503, "BRIDGE_RATE_LIMIT_UNAVAILABLE", "Bridge ingestion is temporarily unavailable."
        ) from None
    if count > 180:
        raise AppError(429, "BRIDGE_RATE_LIMITED", "Bridge request limit exceeded.")
    connection = await db.get(BrokerConnection, credential.connection_id)
    if not connection or not connection.is_active:
        raise AppError(401, "BRIDGE_UNAUTHORIZED", "Bridge authentication failed.")
    credential.last_used_at = now
    request.state.bridge_request_id = request_id
    request.state.bridge_credential_id = str(credential.id)
    return BridgeContext(connection_id=connection.id)


async def _event(
    db: AsyncSession,
    context: BridgeContext,
    request: Request,
    event_id: str,
    kind: str,
    payload: dict,
) -> bool:
    request_id = request.state.bridge_request_id
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str, separators=(",", ":")).encode()
    ).hexdigest()
    prior_request = await db.scalar(
        select(IngestionEvent).where(
            IngestionEvent.connection_id == context.connection_id,
            IngestionEvent.request_id == request_id,
        )
    )
    if prior_request and prior_request.event_id != event_id:
        raise AppError(409, "REQUEST_REPLAYED", "Request ID has already been used.")
    inserted = await db.execute(
        pg_insert(IngestionEvent)
        .values(
            connection_id=context.connection_id,
            event_id=event_id,
            request_id=request_id,
            event_type=kind,
            payload_digest=digest,
        )
        .on_conflict_do_nothing(index_elements=["connection_id", "event_id"])
        .returning(IngestionEvent.id)
    )
    if inserted.scalar_one_or_none() is None:
        existing = await db.scalar(
            select(IngestionEvent).where(
                IngestionEvent.connection_id == context.connection_id,
                IngestionEvent.event_id == event_id,
            )
        )
        if existing:
            if existing.payload_digest != digest:
                raise AppError(
                    409,
                    "IDEMPOTENCY_CONFLICT",
                    "Event ID was already used for a different payload.",
                )
            return True
        raise AppError(409, "REQUEST_REPLAYED", "Request ID has already been used.")
    return False


@router.get("/mt5/connections", response_model=list[ConnectionOut])
async def list_connections(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    return list(
        (
            await db.scalars(
                select(BrokerConnection)
                .where(BrokerConnection.user_id == user.id, BrokerConnection.is_active.is_(True))
                .order_by(BrokerConnection.created_at.desc())
            )
        ).all()
    )


@router.post("/mt5/connections", response_model=ConnectionOut, status_code=201)
async def create_connection(
    payload: ConnectionCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_csrf(request)
    connection = BrokerConnection(
        user_id=user.id,
        name=payload.name,
        broker_server=payload.broker_server,
        configured_symbols=payload.symbols,
        configured_timeframes=payload.timeframes,
        history_bars=payload.history_bars,
        account_sync_enabled=payload.account_sync_enabled,
    )
    db.add(connection)
    await db.commit()
    await db.refresh(connection)
    return connection


@router.get("/mt5/connections/{connection_id}", response_model=ConnectionOut)
async def get_connection(
    connection_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _owned(connection_id, user, db)


@router.patch("/mt5/connections/{connection_id}", response_model=ConnectionOut)
async def patch_connection(
    connection_id: uuid.UUID,
    payload: ConnectionPatch,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_csrf(request)
    connection = await _owned(connection_id, user, db)
    fields = payload.model_dump(exclude_unset=True)
    if "symbols" in fields:
        fields["configured_symbols"] = fields.pop("symbols")
    if "timeframes" in fields:
        fields["configured_timeframes"] = fields.pop("timeframes")
    if "is_active" in fields and not fields.pop("is_active"):
        connection.is_active = False
        connection.connection_status = "DISCONNECTED"
        await db.execute(
            update(BridgeCredential)
            .where(
                BridgeCredential.connection_id == connection.id,
                BridgeCredential.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(timezone.utc))
        )
    for key, value in fields.items():
        setattr(connection, key, value)
    await db.commit()
    await db.refresh(connection)
    return connection


@router.delete("/mt5/connections/{connection_id}", status_code=204)
async def delete_connection(
    connection_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_csrf(request)
    connection = await _owned(connection_id, user, db)
    connection.is_active = False
    connection.connection_status = "DISCONNECTED"
    await db.execute(
        update(BridgeCredential)
        .where(
            BridgeCredential.connection_id == connection.id, BridgeCredential.revoked_at.is_(None)
        )
        .values(revoked_at=datetime.now(timezone.utc))
    )
    await db.commit()


@router.post(
    "/mt5/connections/{connection_id}/credentials", response_model=CredentialOut, status_code=201
)
@router.post(
    "/mt5/connections/{connection_id}/credentials/rotate",
    response_model=CredentialOut,
    status_code=201,
)
async def rotate_credential(
    connection_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_csrf(request)
    connection = await _owned(connection_id, user, db)
    await db.execute(
        update(BridgeCredential)
        .where(
            BridgeCredential.connection_id == connection.id, BridgeCredential.revoked_at.is_(None)
        )
        .values(revoked_at=datetime.now(timezone.utc))
    )
    result = await _issue_credential(connection, db)
    await db.commit()
    return result


@router.delete("/mt5/connections/{connection_id}/credentials", status_code=204)
async def revoke_credentials(
    connection_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_csrf(request)
    connection = await _owned(connection_id, user, db)
    await db.execute(
        update(BridgeCredential)
        .where(
            BridgeCredential.connection_id == connection.id, BridgeCredential.revoked_at.is_(None)
        )
        .values(revoked_at=datetime.now(timezone.utc))
    )
    connection.connection_status = "DISCONNECTED"
    await db.commit()


@ingest_router.post("/handshake")
async def handshake(
    payload: HandshakeIn,
    request: Request,
    context: BridgeContext = Depends(bridge_auth),
    db: AsyncSession = Depends(get_db),
):
    if payload.connection_id != context.connection_id:
        raise AppError(403, "CONNECTION_MISMATCH", "Connection does not match bridge credential.")
    connection = await db.get(BrokerConnection, context.connection_id)
    duplicate = await _event(
        db,
        context,
        request,
        "handshake:" + request.state.bridge_request_id,
        "handshake",
        payload.model_dump(mode="json"),
    )
    connection.bridge_version = payload.bridge_version
    connection.terminal_version = payload.terminal_version
    connection.broker_server = payload.broker_server
    connection.connection_status = "CONNECTED" if payload.terminal_connected else "DEGRADED"
    connection.market_data_status = "SYNCING"
    connection.last_heartbeat_at = datetime.now(timezone.utc)
    await db.commit()
    await publish_user_event(
        str(connection.user_id),
        "mt5.connection.updated",
        {
            "connection_id": str(connection.id),
            "connection_status": connection.connection_status,
            "market_data_status": connection.market_data_status,
        },
    )
    return {"accepted": True, "duplicate": duplicate, "connection_id": str(connection.id)}


@ingest_router.post("/heartbeat")
async def heartbeat(
    payload: HeartbeatIn,
    request: Request,
    context: BridgeContext = Depends(bridge_auth),
    db: AsyncSession = Depends(get_db),
):
    if payload.connection_id != context.connection_id:
        raise AppError(403, "CONNECTION_MISMATCH", "Connection does not match bridge credential.")
    connection = await db.get(BrokerConnection, context.connection_id)
    duplicate = await _event(
        db, context, request, payload.event_id, "heartbeat", payload.model_dump(mode="json")
    )
    now = datetime.now(timezone.utc)
    if not duplicate:
        connection.last_heartbeat_at = now
        connection.connection_status = (
            "CONNECTED"
            if payload.terminal_connected and payload.broker_connected is not False
            else "DEGRADED"
        )
        if payload.last_quote_at:
            connection.last_quote_at = payload.last_quote_at
        db.add(
            BridgeHeartbeat(
                connection_id=connection.id,
                bridge_version=payload.bridge_version,
                terminal_connected=payload.terminal_connected,
                broker_connected=payload.broker_connected,
                last_quote_at=payload.last_quote_at,
                pending_retry_count=payload.pending_retry_count,
                last_error_code=payload.last_error_code,
                sync_progress=[x.model_dump(mode="json") for x in payload.sync_progress],
            )
        )
        try:
            await get_redis().set(
                f"mt5:connection:{connection.id}:heartbeat", now.isoformat(), ex=60
            )
        except Exception:
            raise AppError(
                503, "REALTIME_STORE_UNAVAILABLE", "Heartbeat could not be stored."
            ) from None
    await db.commit()
    await publish_user_event(
        str(connection.user_id),
        "mt5.heartbeat.received",
        {
            "connection_id": str(connection.id),
            "received_at": now.isoformat(),
            "duplicate": duplicate,
        },
    )
    return {"accepted": True, "duplicate": duplicate}


@ingest_router.post("/symbols")
async def symbols(
    payload: SymbolBatchIn,
    request: Request,
    context: BridgeContext = Depends(bridge_auth),
    db: AsyncSession = Depends(get_db),
):
    if payload.connection_id != context.connection_id:
        raise AppError(403, "CONNECTION_MISMATCH", "Connection does not match bridge credential.")
    duplicate = await _event(
        db, context, request, payload.event_id, "symbols", payload.model_dump(mode="json")
    )
    if not duplicate:
        for spec in payload.symbols:
            canonical = (spec.canonical_symbol or spec.broker_symbol).upper()
            symbol = await db.scalar(select(Symbol).where(Symbol.canonical_name == canonical))
            if symbol is None:
                symbol = Symbol(canonical_name=canonical)
                db.add(symbol)
                await db.flush()
            broker = await db.scalar(
                select(BrokerSymbol).where(
                    BrokerSymbol.connection_id == context.connection_id,
                    BrokerSymbol.broker_name == spec.broker_symbol,
                )
            )
            if broker is None:
                broker = BrokerSymbol(
                    connection_id=context.connection_id,
                    symbol_id=symbol.id,
                    broker_name=spec.broker_symbol,
                    description=spec.description,
                    base_currency=spec.base_currency,
                    profit_currency=spec.profit_currency,
                    margin_currency=spec.margin_currency,
                    point_size=spec.point_size,
                    digits=spec.digits,
                    trade_mode=spec.trade_mode,
                    calculation_mode=spec.calculation_mode,
                )
                db.add(broker)
                await db.flush()
            fingerprint = hashlib.sha256(
                json.dumps(spec.model_dump(mode="json"), sort_keys=True).encode()
            ).hexdigest()
            version = await db.scalar(
                select(SymbolSpecification).where(
                    SymbolSpecification.broker_symbol_id == broker.id,
                    SymbolSpecification.fingerprint == fingerprint,
                )
            )
            if version is None:
                count = len(
                    (
                        await db.scalars(
                            select(SymbolSpecification.id).where(
                                SymbolSpecification.broker_symbol_id == broker.id
                            )
                        )
                    ).all()
                )
                version = SymbolSpecification(
                    broker_symbol_id=broker.id,
                    fingerprint=fingerprint,
                    spec_version=count + 1,
                    tick_size=spec.tick_size,
                    tick_value=spec.tick_value,
                    tick_value_profit=spec.tick_value_profit,
                    tick_value_loss=spec.tick_value_loss,
                    contract_size=spec.contract_size,
                    volume_min=spec.volume_min,
                    volume_max=spec.volume_max,
                    volume_step=spec.volume_step,
                    volume_limit=spec.volume_limit,
                    stops_level=spec.stops_level,
                    freeze_level=spec.freeze_level,
                    sessions=spec.sessions,
                )
                db.add(version)
                await db.flush()
            broker.current_specification_id = version.id
            broker.symbol_id = symbol.id
            broker.point_size = spec.point_size
            broker.digits = spec.digits
            broker.description = spec.description
            broker.base_currency = spec.base_currency
            broker.profit_currency = spec.profit_currency
            broker.margin_currency = spec.margin_currency
            broker.trade_mode = spec.trade_mode
            broker.calculation_mode = spec.calculation_mode
    await db.commit()
    return {"accepted": True, "duplicate": duplicate, "count": len(payload.symbols)}


@ingest_router.post("/quotes")
async def quotes(
    payload: QuoteBatchIn,
    request: Request,
    context: BridgeContext = Depends(bridge_auth),
    db: AsyncSession = Depends(get_db),
):
    if payload.connection_id != context.connection_id:
        raise AppError(403, "CONNECTION_MISMATCH", "Connection does not match bridge credential.")
    connection = await db.get(BrokerConnection, context.connection_id)
    duplicate = await _event(
        db, context, request, payload.event_id, "quotes", payload.model_dump(mode="json")
    )
    now = datetime.now(timezone.utc)
    latest: list[tuple[str, dict]] = []
    seen_msc: dict[str, int] = {}
    stale_count = 0
    cache = get_redis()
    if not duplicate:
        from app.modules.market_data.domain import normalize_quote

        for quote in payload.quotes:
            broker = await db.scalar(
                select(BrokerSymbol).where(
                    BrokerSymbol.connection_id == connection.id,
                    BrokerSymbol.broker_name == quote.symbol,
                    BrokerSymbol.is_enabled.is_(True),
                )
            )
            if not broker:
                raise AppError(
                    422, "UNKNOWN_SYMBOL", "Quote contains an unsynchronized broker symbol."
                )
            try:
                normalized = normalize_quote(
                    bid=quote.bid,
                    ask=quote.ask,
                    point_size=broker.point_size,
                    claimed_spread=quote.spread_price,
                    claimed_points=quote.spread_points,
                )
            except ValueError as exc:
                raise AppError(422, "INVALID_QUOTE", str(exc)) from None
            prior_msc = seen_msc.get(quote.symbol)
            if prior_msc is None:
                prior = await cache.get(f"market:{connection.id}:{quote.symbol}:quote")
                if prior:
                    try:
                        prior_msc = int(json.loads(prior).get("tick_time_msc", -1))
                    except (ValueError, TypeError, json.JSONDecodeError):
                        prior_msc = None
            if prior_msc is not None and quote.tick_time_msc <= prior_msc:
                stale_count += 1
                continue
            seen_msc[quote.symbol] = quote.tick_time_msc
            record = {
                "schema_version": 1,
                "connection_id": str(connection.id),
                "symbol": quote.symbol,
                "bid": str(normalized.bid),
                "ask": str(normalized.ask),
                "mid_price": str(normalized.mid_price),
                "last": str(quote.last) if quote.last is not None else None,
                "spread_price": str(normalized.spread_price),
                "spread_points": str(normalized.spread_points),
                "point_size": str(broker.point_size),
                "digits": broker.digits,
                "tick_time_epoch": quote.tick_time_epoch,
                "tick_time_msc": quote.tick_time_msc,
                "tick_flags": quote.tick_flags,
                "volume": str(quote.volume) if quote.volume is not None else None,
                "observed_at": quote.observed_at.isoformat(),
                "received_at": now.isoformat(),
                "timestamp_quality": quote.timestamp_quality,
                "source": "mt5",
                "delivery_mode": payload.delivery_mode,
            }
            latest.append((quote.symbol, record))
    await db.commit()
    try:
        for symbol, record in latest:
            await cache.set(
                f"market:{connection.id}:{symbol}:quote",
                json.dumps(record),
                ex=get_settings().market_cache_ttl_seconds,
            )
        if latest:
            connection.last_quote_at = now
            connection.market_data_status = "LIVE"
            await cache.set(
                f"mt5:connection:{connection.id}:status",
                json.dumps(
                    {
                        "connection_status": connection.connection_status,
                        "market_data_status": "LIVE",
                        "updated_at": now.isoformat(),
                    }
                ),
                ex=120,
            )
            await db.commit()
    except Exception:
        raise AppError(
            503,
            "REALTIME_STORE_UNAVAILABLE",
            "Quotes were not acknowledged because Redis is unavailable.",
        ) from None
    if latest:
        await publish_user_event(
            str(connection.user_id),
            "market.tick",
            {"connection_id": str(connection.id), "quotes": [record for _, record in latest]},
        )
    return {
        "accepted": True,
        "duplicate": duplicate,
        "count": len(latest),
        "stale_count": stale_count,
        "delivery_mode": payload.delivery_mode,
        "received_at": now.isoformat(),
    }


@ingest_router.post("/candles")
async def candles(
    payload: CandleBatchIn,
    request: Request,
    context: BridgeContext = Depends(bridge_auth),
    db: AsyncSession = Depends(get_db),
):
    if payload.connection_id != context.connection_id:
        raise AppError(403, "CONNECTION_MISMATCH", "Connection does not match bridge credential.")
    connection = await db.get(BrokerConnection, context.connection_id)
    duplicate = await _event(
        db, context, request, payload.event_id, "candles", payload.model_dump(mode="json")
    )
    started: list[dict] = []
    sync_updates: list[dict] = []
    lifecycle_events: list[tuple[str, dict]] = []
    accepted_count = 0
    if not duplicate:
        progress_by_key = {(item.symbol, item.timeframe): item for item in payload.sync_progress}
        touched = set()
        for candle in payload.candles:
            broker = await db.scalar(
                select(BrokerSymbol).where(
                    BrokerSymbol.connection_id == context.connection_id,
                    BrokerSymbol.broker_name == candle.symbol,
                    BrokerSymbol.is_enabled.is_(True),
                )
            )
            if not broker:
                raise AppError(
                    422, "UNKNOWN_SYMBOL", "Candle contains an unsynchronized broker symbol."
                )
            existing = await db.scalar(
                select(MarketCandle)
                .where(
                    MarketCandle.connection_id == context.connection_id,
                    MarketCandle.symbol_id == broker.id,
                    MarketCandle.timeframe == candle.timeframe,
                    MarketCandle.broker_open_time == candle.broker_open_time,
                )
                .with_for_update()
            )
            values = candle.model_dump()
            values.pop("symbol")
            values.pop("timeframe")
            incoming = {
                "connection_id": context.connection_id,
                "symbol_id": broker.id,
                "timeframe": candle.timeframe,
                **values,
            }
            if existing is None:
                incoming["lifecycle_status"] = "CLOSED" if candle.is_complete else "FORMING"
                incoming["revision_number"] = 0
                incoming["data_source"] = "mt5"
                db.add(MarketCandle(**incoming))
                accepted_count += 1
                if candle.is_complete:
                    lifecycle_events.append(
                        (
                            "market.candle.closed",
                            {
                                "symbol": candle.symbol,
                                "timeframe": candle.timeframe,
                                "broker_open_time": candle.broker_open_time.isoformat(),
                                "revision": 0,
                                "source": "mt5",
                            },
                        )
                    )
            elif existing.is_complete and not candle.is_complete:
                # A late forming update must never reopen or overwrite a finalized candle.
                continue
            else:
                was_complete = existing.is_complete
                compared = ("open", "high", "low", "close", "tick_volume", "real_volume", "spread")
                changed = any(getattr(existing, key) != getattr(candle, key) for key in compared)
                if existing.is_complete and candle.is_complete and changed:
                    prior = {key: str(getattr(existing, key)) for key in compared}
                    corrected = {key: str(getattr(candle, key)) for key in compared}
                    existing.revision_number += 1
                    db.add(
                        MarketCandleRevision(
                            candle_id=existing.id,
                            revision_number=existing.revision_number,
                            prior_payload=prior,
                            corrected_payload=corrected,
                            source_event_id=payload.event_id,
                        )
                    )
                    lifecycle_events.append(
                        (
                            "market.candle.corrected",
                            {
                                "symbol": candle.symbol,
                                "timeframe": candle.timeframe,
                                "broker_open_time": candle.broker_open_time.isoformat(),
                                "revision": existing.revision_number,
                                "source": "mt5",
                            },
                        )
                    )
                elif existing.is_complete and candle.is_complete and not changed:
                    continue
                for key, value in values.items():
                    setattr(existing, key, value)
                existing.lifecycle_status = (
                    "CORRECTED"
                    if was_complete and candle.is_complete and changed
                    else ("CLOSED" if candle.is_complete else "FORMING")
                )
                existing.data_source = "mt5"
                accepted_count += 1
                if not was_complete and candle.is_complete:
                    lifecycle_events.append(
                        (
                            "market.candle.closed",
                            {
                                "symbol": candle.symbol,
                                "timeframe": candle.timeframe,
                                "broker_open_time": candle.broker_open_time.isoformat(),
                                "revision": existing.revision_number,
                                "source": "mt5",
                            },
                        )
                    )
            touched.add((broker.id, candle.timeframe))
        for symbol_id, timeframe in touched:
            broker_symbol = await db.get(BrokerSymbol, symbol_id)
            checkpoint = await db.scalar(
                select(SynchronizationCheckpoint)
                .where(
                    SynchronizationCheckpoint.connection_id == context.connection_id,
                    SynchronizationCheckpoint.symbol_id == symbol_id,
                    SynchronizationCheckpoint.timeframe == timeframe,
                )
                .with_for_update()
            )
            if checkpoint is None:
                checkpoint = SynchronizationCheckpoint(
                    connection_id=context.connection_id,
                    symbol_id=symbol_id,
                    timeframe=timeframe,
                    target_count=connection.history_bars,
                    status="SYNCING",
                )
                db.add(checkpoint)
                started.append({"symbol_id": str(symbol_id), "timeframe": timeframe})
            actual_count = (
                await db.scalar(
                    select(func.count(MarketCandle.id)).where(
                        MarketCandle.connection_id == context.connection_id,
                        MarketCandle.symbol_id == symbol_id,
                        MarketCandle.timeframe == timeframe,
                    )
                )
                or 0
            )
            previous_sync_status = checkpoint.status
            progress = progress_by_key.get((broker_symbol.broker_name, timeframe))
            checkpoint.available_count = (
                progress.available_count
                if progress
                else max(checkpoint.available_count, actual_count)
            )
            checkpoint.synchronized_count = (
                min(actual_count, progress.synchronized_count) if progress else actual_count
            )
            checkpoint.target_count = (
                progress.target_count
                if progress and progress.target_count
                else connection.history_bars
            )
            checkpoint.last_sync_at = datetime.now(timezone.utc)
            checkpoint.status = (
                progress.status
                if progress
                else ("COMPLETED" if actual_count >= checkpoint.target_count else "SYNCING")
            )
            checkpoint.last_closed_broker_time = await db.scalar(
                select(func.max(MarketCandle.broker_open_time)).where(
                    MarketCandle.connection_id == context.connection_id,
                    MarketCandle.symbol_id == symbol_id,
                    MarketCandle.timeframe == timeframe,
                    MarketCandle.is_complete.is_(True),
                )
            )
            sync_updates.append(
                {
                    "symbol_id": str(symbol_id),
                    "timeframe": timeframe,
                    "status": checkpoint.status,
                    "synchronized_count": actual_count,
                    "target_count": checkpoint.target_count,
                    "became_completed": previous_sync_status != "COMPLETED"
                    and checkpoint.status == "COMPLETED",
                }
            )
    if not duplicate:
        for event_type, event_data in lifecycle_events:
            broker = await db.scalar(
                select(BrokerSymbol).where(
                    BrokerSymbol.connection_id == context.connection_id,
                    BrokerSymbol.broker_name == event_data["symbol"],
                    BrokerSymbol.is_enabled.is_(True),
                )
            )
            if broker and event_type in {"market.candle.closed", "market.candle.corrected"}:
                identity = ":".join(
                    (
                        str(context.connection_id),
                        str(payload.event_id),
                        event_type,
                        event_data["symbol"],
                        event_data["timeframe"],
                        event_data["broker_open_time"],
                        str(event_data["revision"]),
                    )
                )
                db.add(
                    AnalysisEventOutbox(
                        event_key=hashlib.sha256(identity.encode()).hexdigest(),
                        connection_id=context.connection_id,
                        broker_symbol_id=broker.id,
                        source_event_id=str(payload.event_id),
                        event_type=event_type,
                        symbol=event_data["symbol"],
                        timeframe=event_data["timeframe"],
                        candle_open_time=datetime.fromisoformat(event_data["broker_open_time"]),
                        candle_revision=event_data["revision"],
                    )
                )
        for update_event in sync_updates:
            if update_event["became_completed"]:
                broker = await db.get(BrokerSymbol, uuid.UUID(update_event["symbol_id"]))
                if broker:
                    identity = f"{context.connection_id}:{payload.event_id}:market.history.synced:{broker.id}:{update_event['timeframe']}"
                    db.add(
                        AnalysisEventOutbox(
                            event_key=hashlib.sha256(identity.encode()).hexdigest(),
                            connection_id=context.connection_id,
                            broker_symbol_id=broker.id,
                            source_event_id=str(payload.event_id),
                            event_type="market.history.synced",
                            symbol=broker.broker_name,
                            timeframe=update_event["timeframe"],
                        )
                    )
    await db.commit()
    if not duplicate and payload.candles:
        connection.last_candle_sync_at = datetime.now(timezone.utc)
        await db.commit()
    for item in started:
        await publish_user_event(
            str(connection.user_id),
            "mt5.sync.started",
            {"connection_id": str(connection.id), **item},
        )
    if not duplicate:
        await publish_user_event(
            str(connection.user_id),
            "mt5.sync.progress",
            {"connection_id": str(connection.id), "count": accepted_count, "duplicate": False},
        )
        if sync_updates and all(item["status"] == "COMPLETED" for item in sync_updates):
            await publish_user_event(
                str(connection.user_id),
                "mt5.sync.completed",
                {"connection_id": str(connection.id), "timeframes": sync_updates},
            )
        for event_type, event_data in lifecycle_events:
            await publish_user_event(
                str(connection.user_id),
                event_type,
                {"connection_id": str(connection.id), **event_data},
            )
        if accepted_count:
            await publish_user_event(
                str(connection.user_id),
                "market.candle.updated",
                {"connection_id": str(connection.id), "count": accepted_count},
            )
    return {
        "accepted": True,
        "duplicate": duplicate,
        "count": accepted_count,
        "corrections": sum(1 for kind, _ in lifecycle_events if kind == "market.candle.corrected"),
    }


@ingest_router.post("/account")
async def account(
    payload: AccountIn,
    request: Request,
    context: BridgeContext = Depends(bridge_auth),
    db: AsyncSession = Depends(get_db),
):
    if payload.connection_id != context.connection_id:
        raise AppError(403, "CONNECTION_MISMATCH", "Connection does not match bridge credential.")
    connection = await db.get(BrokerConnection, context.connection_id)
    if not connection.account_sync_enabled:
        raise AppError(
            403, "ACCOUNT_SYNC_DISABLED", "Account synchronization is disabled for this connection."
        )
    duplicate = await _event(
        db, context, request, payload.event_id, "account", payload.model_dump(mode="json")
    )
    if not duplicate:
        broker_account = await db.scalar(
            select(BrokerAccount).where(BrokerAccount.connection_id == connection.id)
        )
        if broker_account is None:
            broker_account = BrokerAccount(connection_id=connection.id, currency=payload.currency)
            db.add(broker_account)
        broker_account.account_ref_masked = payload.account_ref_masked
        broker_account.currency = payload.currency
        broker_account.leverage = payload.leverage
        broker_account.trade_mode = payload.trade_mode
        db.add(
            AccountSnapshot(
                connection_id=connection.id,
                currency=payload.currency,
                balance=payload.balance,
                equity=payload.equity,
                margin=payload.margin,
                free_margin=payload.free_margin,
                margin_level=payload.margin_level,
                observed_at=payload.observed_at,
            )
        )
    await db.commit()
    await publish_user_event(
        str(connection.user_id),
        "mt5.account.updated",
        {
            "connection_id": str(connection.id),
            "enabled": True,
            "observed_at": payload.observed_at.isoformat(),
        },
    )
    return {"accepted": True, "duplicate": duplicate}


@router.get("/market/snapshot")
async def market_snapshot(
    connection_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    connection = await _owned(connection_id, user, db)
    now = datetime.now(timezone.utc)
    settings = get_settings()
    heartbeat_fresh = bool(
        connection.last_heartbeat_at and (now - connection.last_heartbeat_at).total_seconds() <= 30
    )
    quote_fresh = bool(
        connection.last_quote_at
        and (now - connection.last_quote_at).total_seconds() <= settings.market_quote_stale_seconds
    )
    symbols = (
        await db.scalars(
            select(BrokerSymbol).where(
                BrokerSymbol.connection_id == connection.id, BrokerSymbol.is_enabled.is_(True)
            )
        )
    ).all()
    result = []
    for item in symbols:
        raw = await get_redis().get(f"market:{connection.id}:{item.broker_name}:quote")
        if raw:
            quote = json.loads(raw)
            quote["mid_price"] = quote.get("mid_price") or str(
                (Decimal(quote["bid"]) + Decimal(quote["ask"])) / 2
            )
            quote["spread_price"] = quote.get("spread_price") or str(
                Decimal(quote["ask"]) - Decimal(quote["bid"])
            )
            quote["spread_points"] = quote.get("spread_points") or str(
                Decimal(quote["spread_price"]) / item.point_size
            )
            quote["point_size"] = str(item.point_size)
            quote["digits"] = item.digits
            result.append(quote)
    verified = bool(result) and all(
        item.get("timestamp_quality") == "verified_utc" for item in result
    )
    return {
        "connection_id": str(connection.id),
        "connection_status": connection.connection_status if heartbeat_fresh else "DISCONNECTED",
        "market_data_status": connection.market_data_status
        if quote_fresh
        else ("STALE" if connection.last_quote_at else "UNAVAILABLE"),
        "data_quality": "VALID" if quote_fresh and heartbeat_fresh and verified else "DEGRADED",
        "source": "mt5_snapshot",
        "delivery_mode": "snapshot",
        "quotes": result,
    }


@router.get("/market/symbols")
async def market_symbols(
    connection_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _owned(connection_id, user, db)
    rows = (
        await db.scalars(
            select(BrokerSymbol).where(
                BrokerSymbol.connection_id == connection_id, BrokerSymbol.is_enabled.is_(True)
            )
        )
    ).all()
    return [
        {
            "broker_symbol": row.broker_name,
            "description": row.description,
            "digits": row.digits,
            "point_size": str(row.point_size),
            "trade_mode": row.trade_mode,
        }
        for row in rows
    ]


@router.get("/market/candles")
async def market_candles(
    connection_id: uuid.UUID,
    symbol: str,
    timeframe: str,
    limit: int = Query(500, ge=1, le=5000),
    before: datetime | None = None,
    closed_only: bool = False,
    as_of: datetime | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _owned(connection_id, user, db)
    limit = min(limit, get_settings().market_history_max_limit)
    timeframe = timeframe.upper()
    from app.modules.market_data.domain import TIMEFRAME_SECONDS

    if timeframe not in TIMEFRAME_SECONDS:
        raise AppError(422, "INVALID_TIMEFRAME", "Unsupported timeframe.")
    if as_of is not None and as_of.tzinfo is None:
        raise AppError(422, "INVALID_AS_OF", "as_of must include a timezone.")
    broker = await db.scalar(
        select(BrokerSymbol).where(
            BrokerSymbol.connection_id == connection_id,
            BrokerSymbol.broker_name == symbol,
            BrokerSymbol.is_enabled.is_(True),
        )
    )
    if not broker:
        raise AppError(404, "NOT_FOUND", "Symbol was not found.")
    query = select(MarketCandle).where(
        MarketCandle.connection_id == connection_id,
        MarketCandle.symbol_id == broker.id,
        MarketCandle.timeframe == timeframe,
    )
    if before:
        query = query.where(MarketCandle.broker_open_time < before.replace(tzinfo=None))
    if closed_only:
        query = query.where(MarketCandle.is_complete.is_(True))
    if as_of is not None:
        query = query.where(
            MarketCandle.timestamp_quality == "verified_utc",
            MarketCandle.normalized_open_time_utc.is_not(None),
            MarketCandle.normalized_open_time_utc
            <= as_of - timedelta(seconds=TIMEFRAME_SECONDS[timeframe]),
        )
    rows = (
        await db.scalars(query.order_by(MarketCandle.broker_open_time.desc()).limit(limit))
    ).all()
    items = [
        {
            "symbol": symbol,
            "timeframe": row.timeframe,
            "broker_open_time": row.broker_open_time.isoformat(),
            "normalized_open_time_utc": row.normalized_open_time_utc.isoformat()
            if row.normalized_open_time_utc
            else None,
            "timestamp_quality": row.timestamp_quality,
            "open": str(row.open),
            "high": str(row.high),
            "low": str(row.low),
            "close": str(row.close),
            "tick_volume": row.tick_volume,
            "real_volume": row.real_volume,
            "spread": row.spread,
            "is_complete": row.is_complete,
            "lifecycle_status": row.lifecycle_status,
            "revision_number": row.revision_number,
            "source": row.data_source,
            "observed_at": row.observed_at.isoformat(),
        }
        for row in reversed(rows)
    ]
    # Keep the Phase 2 list response contract. `before` is a bounded cursor for older pages.
    return items


@router.get("/mt5/status")
async def connection_status(
    connection_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    connection = await _owned(connection_id, user, db)
    now = datetime.now(timezone.utc)
    if (
        not connection.last_heartbeat_at
        or (now - connection.last_heartbeat_at).total_seconds() > 30
    ):
        connection.connection_status = "DISCONNECTED"
    if (
        not connection.last_quote_at
        or (now - connection.last_quote_at).total_seconds()
        > get_settings().market_quote_stale_seconds
    ):
        connection.market_data_status = "STALE" if connection.last_quote_at else "UNAVAILABLE"
    await db.commit()
    return {
        "connection_id": str(connection.id),
        "connection_status": connection.connection_status,
        "market_data_status": connection.market_data_status,
        "last_heartbeat_at": connection.last_heartbeat_at,
        "last_quote_at": connection.last_quote_at,
        "last_candle_sync_at": connection.last_candle_sync_at,
        "last_error": connection.last_error,
    }


@router.get("/market/sync-status")
async def sync_status(
    connection_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _owned(connection_id, user, db)
    rows = (
        await db.execute(
            select(SynchronizationCheckpoint, BrokerSymbol)
            .join(BrokerSymbol, SynchronizationCheckpoint.symbol_id == BrokerSymbol.id)
            .where(SynchronizationCheckpoint.connection_id == connection_id)
        )
    ).all()
    return [
        {
            "symbol": symbol.broker_name,
            "timeframe": cp.timeframe,
            "status": cp.status,
            "available_count": cp.available_count,
            "synchronized_count": cp.synchronized_count,
            "target_count": cp.target_count,
            "last_sync_at": cp.last_sync_at,
            "last_closed_broker_time": cp.last_closed_broker_time,
            "last_error": cp.last_error,
        }
        for cp, symbol in rows
    ]


@router.get("/market/timeframes")
async def market_timeframes():
    from app.modules.market_data.domain import SUPPORTED_TIMEFRAMES

    return {
        "timeframes": list(SUPPORTED_TIMEFRAMES),
        "default_analysis_timeframes": ["H4", "H1", "M15"],
    }


@router.get("/market/quotes/latest")
async def latest_quotes(
    connection_id: uuid.UUID,
    symbol: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    connection = await _owned(connection_id, user, db)
    query = select(BrokerSymbol).where(
        BrokerSymbol.connection_id == connection.id, BrokerSymbol.is_enabled.is_(True)
    )
    if symbol:
        query = query.where(BrokerSymbol.broker_name == symbol)
    symbols = (await db.scalars(query.order_by(BrokerSymbol.broker_name))).all()
    quotes_by_symbol = []
    for item in symbols:
        raw = await get_redis().get(f"market:{connection.id}:{item.broker_name}:quote")
        if raw:
            quotes_by_symbol.append(json.loads(raw))
    return {
        "connection_id": str(connection.id),
        "delivery_mode": "snapshot",
        "quotes": quotes_by_symbol,
    }


@router.get("/market/coverage")
async def market_coverage(
    connection_id: uuid.UUID,
    symbol: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _owned(connection_id, user, db)
    query = (
        select(SynchronizationCheckpoint, BrokerSymbol)
        .join(BrokerSymbol, SynchronizationCheckpoint.symbol_id == BrokerSymbol.id)
        .where(SynchronizationCheckpoint.connection_id == connection_id)
    )
    if symbol:
        query = query.where(BrokerSymbol.broker_name == symbol)
    rows = (
        await db.execute(
            query.order_by(BrokerSymbol.broker_name, SynchronizationCheckpoint.timeframe)
        )
    ).all()
    return {
        "connection_id": str(connection_id),
        "items": [
            {
                "symbol": item.broker_name,
                "timeframe": checkpoint.timeframe,
                "available_count": checkpoint.available_count,
                "synchronized_count": checkpoint.synchronized_count,
                "target_count": checkpoint.target_count,
                "status": checkpoint.status,
                "last_sync_at": checkpoint.last_sync_at,
                "last_closed_broker_time": checkpoint.last_closed_broker_time,
                "timestamp_quality": "broker_time_unverified",
            }
            for checkpoint, item in rows
        ],
    }


@router.get("/market/quality")
async def market_quality(
    connection_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    connection = await _owned(connection_id, user, db)
    now = datetime.now(timezone.utc)
    heartbeat_age = (
        (now - connection.last_heartbeat_at).total_seconds()
        if connection.last_heartbeat_at
        else None
    )
    quote_age = (
        (now - connection.last_quote_at).total_seconds() if connection.last_quote_at else None
    )
    heartbeat_fresh = heartbeat_age is not None and heartbeat_age <= 30
    quote_fresh = quote_age is not None and quote_age <= 15
    if not heartbeat_fresh:
        availability = "DISCONNECTED"
    elif quote_fresh:
        availability = "LIVE"
    elif quote_age is not None:
        availability = "STALE"
    else:
        availability = "UNAVAILABLE"
    symbols = (
        await db.scalars(
            select(BrokerSymbol).where(
                BrokerSymbol.connection_id == connection.id, BrokerSymbol.is_enabled.is_(True)
            )
        )
    ).all()
    timestamps_verified = bool(symbols)
    for item in symbols:
        raw = await get_redis().get(f"market:{connection.id}:{item.broker_name}:quote")
        if not raw or json.loads(raw).get("timestamp_quality") != "verified_utc":
            timestamps_verified = False
            break
    quality = (
        "VALID"
        if heartbeat_fresh and quote_fresh and timestamps_verified
        else ("DEGRADED" if heartbeat_fresh or quote_age is not None else "INSUFFICIENT")
    )
    return {
        "connection_id": str(connection.id),
        "availability": availability,
        "quality": quality,
        "heartbeat_age_seconds": heartbeat_age,
        "quote_age_seconds": quote_age,
        "source": "mt5_snapshot",
        "delivery_mode": "snapshot",
        "timestamp_quality": "verified_utc" if timestamps_verified else "broker_time_unverified",
    }


@router.get("/market/readiness")
async def market_readiness(
    connection_id: uuid.UUID,
    symbol: str,
    timeframes: list[str] = Query(default=["H4", "H1", "M15"]),
    min_closed_bars: int | None = Query(default=None, ge=1, le=5000),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _owned(connection_id, user, db)
    min_closed_bars = min_closed_bars or get_settings().market_analysis_min_closed_bars
    broker = await db.scalar(
        select(BrokerSymbol).where(
            BrokerSymbol.connection_id == connection_id,
            BrokerSymbol.broker_name == symbol,
            BrokerSymbol.is_enabled.is_(True),
        )
    )
    if not broker:
        raise AppError(404, "NOT_FOUND", "Symbol was not found.")
    from app.modules.market_data.domain import SUPPORTED_TIMEFRAMES

    requested = list(dict.fromkeys(value.upper() for value in timeframes))
    if not requested or any(value not in SUPPORTED_TIMEFRAMES for value in requested):
        raise AppError(422, "INVALID_TIMEFRAME", "Unsupported timeframe.")
    states = {}
    reasons = []
    for timeframe in requested:
        count = (
            await db.scalar(
                select(func.count(MarketCandle.id)).where(
                    MarketCandle.connection_id == connection_id,
                    MarketCandle.symbol_id == broker.id,
                    MarketCandle.timeframe == timeframe,
                    MarketCandle.is_complete.is_(True),
                    MarketCandle.timestamp_quality == "verified_utc",
                    MarketCandle.normalized_open_time_utc.is_not(None),
                )
            )
            or 0
        )
        state = "READY" if count >= min_closed_bars else "INSUFFICIENT"
        states[timeframe] = {
            "status": state,
            "verified_closed_bars": count,
            "required_closed_bars": min_closed_bars,
        }
        if state != "READY":
            reasons.append(f"{timeframe} verified closed-candle coverage is insufficient")
    overall = "READY" if not reasons else "NOT_READY"
    return {
        "connection_id": str(connection_id),
        "symbol": symbol,
        "status": overall,
        "timeframes": states,
        "reasons": reasons,
        "purpose": "market_data_readiness_only",
    }


router.include_router(ingest_router)
router.include_router(market_router)
