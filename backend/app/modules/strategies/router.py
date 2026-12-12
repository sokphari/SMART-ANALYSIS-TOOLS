"""Authenticated owner-scoped strategy evaluation and setup history endpoints."""

import json
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.redis import get_redis
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import audit, require_csrf
from app.modules.mt5.infrastructure.models import BrokerConnection, BrokerSymbol
from app.modules.realtime.router import publish_user_event
from app.modules.strategies.engine import STRATEGIES, evaluate_strategy, list_strategies
from app.modules.strategies.models import StrategyEvaluationRecord, TradingSetup
from app.modules.technical_analysis.infrastructure.models import AnalysisRun
from app.modules.users.models import User

strategy_router = APIRouter(prefix="/strategies", tags=["strategies"])
setup_router = APIRouter(prefix="/setups", tags=["trading setups"])


class EvaluateIn(BaseModel):
    connection_id: UUID
    symbol: str = Field(min_length=1, max_length=48)
    strategy_code: str = Field(default="BOS_FVG_RETEST", min_length=1, max_length=48)


async def _owned_connection(connection_id: UUID, user: User, db: AsyncSession) -> BrokerConnection:
    connection = await db.scalar(select(BrokerConnection).where(
        BrokerConnection.id == connection_id,
        BrokerConnection.user_id == user.id,
        BrokerConnection.is_active.is_(True),
    ))
    if connection is None:
        raise AppError(404, "NOT_FOUND", "Connection was not found.")
    return connection


@strategy_router.get("")
async def strategies(user: User = Depends(get_current_user)):
    del user
    return {"items": list_strategies(), "execution_enabled": False}


@strategy_router.post("/evaluate")
async def evaluate(
    payload: EvaluateIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    require_csrf(request)
    if payload.strategy_code not in {item.code for item in STRATEGIES}:
        raise AppError(422, "UNKNOWN_STRATEGY", "The requested strategy is not registered.")
    connection = await _owned_connection(payload.connection_id, user, db)
    try:
        get_redis()
        minute = int(datetime.now(timezone.utc).timestamp()) // 60
        rate_key = f"strategy:rate:{user.id}:{minute}"
        count = await get_redis().incr(rate_key)
        if count == 1:
            await get_redis().expire(rate_key, 120)
    except Exception:
        raise AppError(503, "STRATEGY_TEMPORARILY_UNAVAILABLE", "Strategy evaluation is temporarily unavailable.") from None
    if count > 10:
        raise AppError(429, "STRATEGY_RATE_LIMITED", "Strategy evaluation limit exceeded.")

    broker = await db.scalar(select(BrokerSymbol).where(
        BrokerSymbol.connection_id == payload.connection_id,
        BrokerSymbol.broker_name == payload.symbol,
        BrokerSymbol.is_enabled.is_(True),
    ))
    if broker is None:
        raise AppError(404, "NOT_FOUND", "Symbol was not found.")
    run = await db.scalar(
        select(AnalysisRun)
        .where(
            AnalysisRun.user_id == user.id,
            AnalysisRun.connection_id == payload.connection_id,
            AnalysisRun.broker_symbol_id == broker.id,
        )
        .order_by(AnalysisRun.analysis_timestamp.desc(), AnalysisRun.created_at.desc())
        .limit(1)
    )
    if run is None:
        raise AppError(409, "ANALYSIS_REQUIRED", "Run technical analysis before evaluating a strategy.")
    # The Phase 3 quote cache is keyed by connection and broker symbol. Require
    # its verified broker timestamp and fresh server receipt before a candidate
    # can be emitted; heartbeat-only/connection-wide age is insufficient.
    market_freshness = "UNKNOWN"
    try:
        raw_quote = await get_redis().get(f"market:{connection.id}:{payload.symbol}:quote")
        quote = json.loads(raw_quote) if raw_quote else None
        if quote and quote.get("source") == "mt5" and quote.get("timestamp_quality") == "verified_utc":
            received_at = datetime.fromisoformat(quote["received_at"].replace("Z", "+00:00"))
            observed_at = datetime.fromisoformat(quote["observed_at"].replace("Z", "+00:00"))
            if received_at.tzinfo is None or received_at.utcoffset() is None or observed_at.tzinfo is None or observed_at.utcoffset() is None:
                raise ValueError("quote timestamps must include timezone information")
            now = datetime.now(timezone.utc)
            receipt_age = (now - received_at.astimezone(timezone.utc)).total_seconds()
            market_age = (now - observed_at.astimezone(timezone.utc)).total_seconds()
            max_age = get_settings().market_quote_stale_seconds
            if -5 <= receipt_age <= max_age and -5 <= market_age <= max_age:
                market_freshness = "FRESH"
            else:
                market_freshness = "STALE"
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        market_freshness = "UNKNOWN"
    analysis_freshness = "UNKNOWN"
    analysis_timestamp = run.analysis_timestamp
    if analysis_timestamp.tzinfo is not None:
        analysis_age = (datetime.now(timezone.utc) - analysis_timestamp.astimezone(timezone.utc)).total_seconds()
        if -5 <= analysis_age <= get_settings().strategy_analysis_max_age_seconds:
            analysis_freshness = "FRESH"
        else:
            analysis_freshness = "STALE"
    evaluation_input = {
        **run.result,
        "market_data_freshness": market_freshness,
        "market_analysis_freshness": analysis_freshness,
    }
    evaluation = evaluate_strategy(payload.strategy_code, evaluation_input, analysis_id=str(run.id)).to_dict()
    row = await db.scalar(select(StrategyEvaluationRecord).where(
        StrategyEvaluationRecord.analysis_run_id == run.id,
        StrategyEvaluationRecord.strategy_code == payload.strategy_code,
        StrategyEvaluationRecord.strategy_version == evaluation["strategy"]["version"],
        StrategyEvaluationRecord.user_id == user.id,
    ))
    if row is None:
        row = StrategyEvaluationRecord(
            user_id=user.id,
            connection_id=payload.connection_id,
            broker_symbol_id=broker.id,
            analysis_run_id=run.id,
            strategy_code=payload.strategy_code,
            strategy_version=evaluation["strategy"]["version"],
            result=evaluation,
        )
        db.add(row)
        await db.flush()
    else:
        row.result = evaluation
    setup = await db.scalar(select(TradingSetup).where(TradingSetup.evaluation_id == row.id))
    if evaluation["decision"] in {"BUY_CANDIDATE", "SELL_CANDIDATE"}:
        if setup is None:
            setup = TradingSetup(
                evaluation_id=row.id,
                user_id=user.id,
                connection_id=payload.connection_id,
                broker_symbol_id=broker.id,
                analysis_run_id=run.id,
                symbol=payload.symbol,
                strategy_code=payload.strategy_code,
                strategy_version=evaluation["strategy"]["version"],
                direction=evaluation["direction"],
                status=evaluation["setup_status"],
                decision=evaluation["decision"],
                source=evaluation["source"],
                snapshot=evaluation,
            )
            db.add(setup)
        else:
            setup.snapshot = evaluation
            setup.status = evaluation["setup_status"]
            setup.direction = evaluation["direction"]
            setup.decision = evaluation["decision"]
    log = audit(request, user, "strategy.evaluation", "strategy_evaluation", str(row.id))
    log.metadata_json = {"strategy": payload.strategy_code, "analysis_id": str(run.id), "decision": evaluation["decision"]}
    db.add(log)
    await db.commit()
    await publish_user_event(str(user.id), "strategy.evaluation.completed", {
        "event_id": str(row.id),
        "connection_id": str(payload.connection_id),
        "symbol": payload.symbol,
        "strategy_id": payload.strategy_code,
        "strategy_version": evaluation["strategy"]["version"],
        "analysis_id": str(run.id),
        "source": evaluation["source"],
        "decision": evaluation["decision"],
        "setup_id": str(setup.id) if setup else None,
    })
    return {"evaluation_id": str(row.id), "setup_id": str(setup.id) if setup else None, **evaluation}


@strategy_router.get("/{strategy_code}/evaluations")
async def strategy_history(
    strategy_code: str,
    connection_id: UUID,
    limit: int = Query(default=25, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _owned_connection(connection_id, user, db)
    rows = (await db.scalars(
        select(StrategyEvaluationRecord)
        .where(StrategyEvaluationRecord.user_id == user.id,
               StrategyEvaluationRecord.connection_id == connection_id,
               StrategyEvaluationRecord.strategy_code == strategy_code)
        .order_by(StrategyEvaluationRecord.evaluated_at.desc())
        .limit(limit)
    )).all()
    return {"items": [{"id": str(row.id), "result": row.result, "evaluated_at": row.evaluated_at.isoformat()} for row in rows]}


@setup_router.get("")
async def setup_history(
    connection_id: UUID,
    symbol: str | None = None,
    status: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _owned_connection(connection_id, user, db)
    query = select(TradingSetup).where(TradingSetup.user_id == user.id, TradingSetup.connection_id == connection_id)
    if symbol:
        query = query.where(TradingSetup.symbol == symbol)
    if status:
        query = query.where(TradingSetup.status == status.upper())
    rows = (await db.scalars(query.order_by(TradingSetup.created_at.desc()).offset(offset).limit(limit))).all()
    return {"items": [{"id": str(row.id), "symbol": row.symbol, "strategy": row.strategy_code, "version": row.strategy_version, "direction": row.direction, "status": row.status, "decision": row.decision, "source": row.source, "created_at": row.created_at.isoformat(), "snapshot": row.snapshot} for row in rows], "limit": limit, "offset": offset}


@setup_router.get("/{setup_id}")
async def get_setup(
    setup_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = await db.scalar(select(TradingSetup).where(TradingSetup.id == setup_id, TradingSetup.user_id == user.id))
    if row is None:
        raise AppError(404, "NOT_FOUND", "Setup was not found.")
    return {"id": str(row.id), "symbol": row.symbol, "strategy": row.strategy_code, "version": row.strategy_version, "direction": row.direction, "status": row.status, "decision": row.decision, "source": row.source, "created_at": row.created_at.isoformat(), "snapshot": row.snapshot}
