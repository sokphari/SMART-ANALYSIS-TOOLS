"""Owner-scoped technical-analysis configuration, readiness, runs and history."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.redis import get_redis
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import audit, require_csrf
from app.modules.mt5.infrastructure.models import BrokerConnection, BrokerSymbol
from app.modules.realtime.router import publish_user_event
from app.modules.technical_analysis.application.engine import ALGORITHM_VERSION
from app.modules.technical_analysis.application.configuration import load_config as _load_config
from app.modules.technical_analysis.application.service import run_and_persist_analysis
from app.modules.technical_analysis.infrastructure.dataset import load_analysis_dataset
from app.modules.technical_analysis.infrastructure.models import (
    AnalysisConfiguration,
    AnalysisEventOutbox,
    AnalysisRun,
)
from app.modules.technical_analysis.presentation.schemas import (
    AnalysisConfigUpdateIn,
    AnalysisReadinessIn,
    AnalysisRunIn,
)
from app.modules.users.models import User

router = APIRouter(prefix="/technical-analysis", tags=["technical analysis"])


async def _owned(connection_id: uuid.UUID, user: User, db: AsyncSession) -> BrokerConnection:
    row = await db.scalar(
        select(BrokerConnection).where(
            BrokerConnection.id == connection_id,
            BrokerConnection.user_id == user.id,
            BrokerConnection.is_active.is_(True),
        )
    )
    if row is None:
        raise AppError(404, "NOT_FOUND", "Connection was not found.")
    return row


async def _symbol(connection_id: uuid.UUID, name: str, db: AsyncSession) -> BrokerSymbol:
    row = await db.scalar(
        select(BrokerSymbol).where(
            BrokerSymbol.connection_id == connection_id,
            BrokerSymbol.broker_name == name,
            BrokerSymbol.is_enabled.is_(True),
        )
    )
    if row is None:
        raise AppError(404, "NOT_FOUND", "Symbol was not found.")
    return row


async def _rate_limit(user_id: uuid.UUID) -> None:
    minute = int(datetime.now(timezone.utc).timestamp()) // 60
    key = f"technical-analysis:rate:{user_id}:{minute}"
    try:
        redis = get_redis()
        count = await redis.incr(key)
        if count == 1:
            await redis.expire(key, 120)
    except Exception:
        raise AppError(
            503, "ANALYSIS_TEMPORARILY_UNAVAILABLE", "Analysis is temporarily unavailable."
        ) from None
    if count > 10:
        raise AppError(429, "ANALYSIS_RATE_LIMITED", "Analysis request limit exceeded.")


@router.get("/config")
async def get_configuration(
    connection_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _owned(connection_id, user, db)
    _, version, configuration = await _load_config(connection_id, user.id, db)
    return {
        "connection_id": str(connection_id),
        "version": version,
        "configuration": configuration,
        "algorithm_version": ALGORITHM_VERSION,
    }


@router.put("/config")
async def update_configuration(
    payload: AnalysisConfigUpdateIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_csrf(request)
    await _owned(payload.connection_id, user, db)
    version = (
        await db.scalar(
            select(func.max(AnalysisConfiguration.version)).where(
                AnalysisConfiguration.connection_id == payload.connection_id,
                AnalysisConfiguration.user_id == user.id,
            )
        )
        or 0
    )
    await db.execute(
        update(AnalysisConfiguration)
        .where(
            AnalysisConfiguration.connection_id == payload.connection_id,
            AnalysisConfiguration.user_id == user.id,
            AnalysisConfiguration.is_active.is_(True),
        )
        .values(is_active=False)
    )
    row = AnalysisConfiguration(
        user_id=user.id,
        connection_id=payload.connection_id,
        version=version + 1,
        configuration=payload.configuration.to_storage(),
        is_active=True,
    )
    db.add(row)
    log = audit(
        request,
        user,
        "technical_analysis.configuration_updated",
        "analysis_configuration",
        str(row.id),
    )
    log.metadata_json = {"version": version + 1}
    db.add(log)
    broker_symbols = list(
        (
            await db.scalars(
                select(BrokerSymbol).where(
                    BrokerSymbol.connection_id == payload.connection_id,
                    BrokerSymbol.is_enabled.is_(True),
                )
            )
        ).all()
    )
    for broker_symbol in broker_symbols:
        for timeframe in ("H4",):
            key = hashlib.sha256(
                f"configuration:{row.id}:{broker_symbol.id}:{timeframe}".encode()
            ).hexdigest()
            db.add(
                AnalysisEventOutbox(
                    event_key=key,
                    connection_id=payload.connection_id,
                    broker_symbol_id=broker_symbol.id,
                    source_event_id=str(row.id),
                    event_type="analysis.configuration.updated",
                    symbol=broker_symbol.broker_name,
                    timeframe=timeframe,
                )
            )
    await db.commit()
    return {
        "connection_id": str(payload.connection_id),
        "version": row.version,
        "configuration": row.configuration,
        "algorithm_version": ALGORITHM_VERSION,
    }


@router.post("/readiness")
async def analysis_readiness(
    payload: AnalysisReadinessIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _owned(payload.connection_id, user, db)
    broker = await _symbol(payload.connection_id, payload.symbol, db)
    as_of = (payload.as_of or datetime.now(timezone.utc)).astimezone(timezone.utc)
    datasets, _ = await load_analysis_dataset(
        db,
        connection_id=payload.connection_id,
        broker_symbol=broker,
        as_of=as_of,
        timeframes=tuple(payload.timeframes),
        lookback_bars=get_settings().market_history_max_limit,
    )
    required = get_settings().market_analysis_min_closed_bars
    states = {
        timeframe: {
            "status": "READY" if len(datasets[timeframe]) >= required else "INSUFFICIENT",
            "verified_closed_bars": len(datasets[timeframe]),
            "required_closed_bars": required,
        }
        for timeframe in payload.timeframes
    }
    missing = [timeframe for timeframe, state in states.items() if state["status"] != "READY"]
    return {
        "connection_id": str(payload.connection_id),
        "symbol": payload.symbol,
        "as_of": as_of.isoformat(),
        "status": "READY" if not missing else "NOT_READY",
        "timeframes": states,
        "reasons": [f"{tf} lacks sufficient verified closed candles" for tf in missing],
        "trade_signal": None,
    }


@router.post("/run")
async def run_analysis(
    payload: AnalysisRunIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _rate_limit(user.id)
    connection = await _owned(payload.connection_id, user, db)
    broker = await _symbol(payload.connection_id, payload.symbol, db)
    as_of = (payload.as_of or datetime.now(timezone.utc)).astimezone(timezone.utc)
    config, config_version, _ = await _load_config(payload.connection_id, user.id, db)
    run, result_json = await run_and_persist_analysis(
        db,
        connection=connection,
        broker=broker,
        symbol=payload.symbol,
        as_of=as_of,
        timeframes=tuple(payload.timeframes),
        config=config,
        configuration_version=config_version,
        lookback_bars=payload.lookback_bars,
    )
    status = run.analysis_status
    log = audit(request, user, "technical_analysis.run", "analysis_run", str(run.id))
    log.metadata_json = {
        "symbol": payload.symbol,
        "status": status,
        "algorithm_version": run.algorithm_version,
        "configuration_version": config_version,
    }
    db.add(log)
    await db.commit()
    await publish_user_event(
        str(user.id),
        "analysis.completed",
        {
            "analysis_id": str(run.id),
            "connection_id": str(payload.connection_id),
            "symbol": payload.symbol,
            "status": status,
            "alignment": run.alignment,
            "analysis_timestamp": as_of.isoformat(),
        },
    )
    try:
        await get_redis().set(
            f"analysis:{payload.connection_id}:{payload.symbol}:latest",
            json.dumps(result_json),
            ex=get_settings().market_cache_ttl_seconds,
        )
    except Exception:
        pass
    return result_json


@router.get("/latest")
async def latest_analysis(
    connection_id: uuid.UUID,
    symbol: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _owned(connection_id, user, db)
    row = await db.scalar(
        select(AnalysisRun)
        .where(
            AnalysisRun.connection_id == connection_id,
            AnalysisRun.symbol == symbol,
            AnalysisRun.user_id == user.id,
        )
        .order_by(AnalysisRun.analysis_timestamp.desc(), AnalysisRun.created_at.desc())
    )
    if row is None:
        raise AppError(404, "ANALYSIS_NOT_FOUND", "No analysis is available for this symbol.")
    result = dict(row.result)
    result.setdefault("analysis_id", str(row.id))
    result.setdefault("connection_id", str(row.connection_id))
    return result


@router.get("/history")
async def analysis_history(
    connection_id: uuid.UUID,
    symbol: str,
    limit: int = Query(default=25, ge=1, le=100),
    before: datetime | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _owned(connection_id, user, db)
    statement = select(AnalysisRun).where(
        AnalysisRun.connection_id == connection_id,
        AnalysisRun.symbol == symbol,
        AnalysisRun.user_id == user.id,
    )
    if before is not None:
        if before.tzinfo is None:
            raise AppError(422, "INVALID_CURSOR", "before must include a timezone.")
        statement = statement.where(AnalysisRun.analysis_timestamp < before)
    rows = (
        await db.scalars(statement.order_by(AnalysisRun.analysis_timestamp.desc()).limit(limit))
    ).all()
    return {
        "items": [
            {
                "analysis_id": str(row.id),
                "symbol": row.symbol,
                "analysis_timestamp": row.analysis_timestamp,
                "source": row.source,
                "analysis_status": row.analysis_status,
                "alignment": row.alignment,
                "algorithm_version": row.algorithm_version,
                "configuration_version": row.configuration_version,
            }
            for row in rows
        ],
        "limit": limit,
        "has_more": len(rows) == limit,
    }


@router.get("/{analysis_id}")
async def get_analysis(
    analysis_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = await db.scalar(
        select(AnalysisRun).where(AnalysisRun.id == analysis_id, AnalysisRun.user_id == user.id)
    )
    if row is None:
        raise AppError(404, "ANALYSIS_NOT_FOUND", "Analysis run was not found.")
    return row.result
