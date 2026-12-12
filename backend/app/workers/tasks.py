"""ARQ tasks for durable analysis event processing."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.modules.mt5.infrastructure.models import BrokerConnection, BrokerSymbol, MarketCandle
from app.modules.realtime.router import publish_user_event
from app.modules.technical_analysis.application.configuration import load_config
from app.modules.technical_analysis.application.service import run_and_persist_analysis
from app.modules.technical_analysis.application.engine import ALGORITHM_VERSION
from app.modules.market_data.domain import TIMEFRAME_SECONDS
from app.modules.technical_analysis.infrastructure.models import (
    AnalysisCheckpoint,
    AnalysisEventOutbox,
    AnalysisRun,
)

logger = logging.getLogger("smarttrade.worker")
TIMEFRAMES = ("H4", "H1", "M15")


async def foundation_test_job(ctx: dict, value: str = "ok") -> dict:
    """Idempotent no-op job proving the queue can execute a task."""
    logger.info("worker.foundation_test_job", extra={"job_id": ctx.get("job_id")})
    return {"status": "complete", "value": value}


async def process_analysis_outbox(ctx: dict) -> dict:
    """Claim and process durable candle/configuration events; safe to retry after restart."""
    factory = get_session_factory()
    now = datetime.now(timezone.utc)
    claim_before = now - timedelta(minutes=5)
    async with factory() as db:
        rows = list(
            (
                await db.scalars(
                    select(AnalysisEventOutbox)
                    .where(
                        or_(
                            AnalysisEventOutbox.status == "PENDING",
                            (AnalysisEventOutbox.status == "PROCESSING")
                            & (AnalysisEventOutbox.claimed_at < claim_before),
                        )
                    )
                    .order_by(AnalysisEventOutbox.created_at)
                    .limit(10)
                    .with_for_update(skip_locked=True)
                )
            ).all()
        )
        for row in rows:
            row.status = "PROCESSING"
            row.claimed_at = now
            row.attempts += 1
        await db.commit()
    processed = 0
    for claimed in rows:
        lock_name = f"technical-analysis:lock:{claimed.connection_id}:{claimed.broker_symbol_id}"
        lock_token = str(claimed.id)
        redis = ctx["redis"]
        if not await redis.set(lock_name, lock_token, nx=True, ex=300):
            async with factory() as db:
                row = await db.get(AnalysisEventOutbox, claimed.id)
                if row and row.status == "PROCESSING":
                    row.status = "PENDING"
                    row.claimed_at = None
                    await db.commit()
            continue
        user_id = None
        run = None
        result = None
        try:
            async with factory() as db:
                outbox = await db.get(AnalysisEventOutbox, claimed.id)
                connection = await db.get(BrokerConnection, claimed.connection_id)
                broker = await db.get(BrokerSymbol, claimed.broker_symbol_id)
                if not outbox or not connection or not broker or not broker.is_enabled:
                    if outbox:
                        outbox.status = "FAILED"
                        outbox.last_error = "Connection or symbol is unavailable."
                        outbox.processed_at = datetime.now(timezone.utc)
                        await db.commit()
                    continue
                user_id = connection.user_id
                config, config_version, _ = await load_config(connection.id, connection.user_id, db)
                previous = await db.scalar(
                    select(AnalysisRun)
                    .where(
                        AnalysisRun.connection_id == connection.id,
                        AnalysisRun.broker_symbol_id == broker.id,
                    )
                    .order_by(AnalysisRun.analysis_timestamp.desc(), AnalysisRun.created_at.desc())
                    .limit(1)
                )
                cutoff = datetime.now(timezone.utc)
                await publish_user_event(
                    str(user_id),
                    "analysis.started",
                    {
                        "event_id": str(claimed.id),
                        "connection_id": str(connection.id),
                        "symbol": broker.broker_name,
                        "timeframe": claimed.timeframe,
                        "timestamp": cutoff.isoformat(),
                        "schema_version": 1,
                        "algorithm_version": ALGORITHM_VERSION,
                        "data_source": "mt5",
                    },
                )
                run, result = await run_and_persist_analysis(
                    db,
                    connection=connection,
                    broker=broker,
                    symbol=broker.broker_name,
                    as_of=cutoff,
                    timeframes=TIMEFRAMES,
                    config=config,
                    configuration_version=config_version,
                    lookback_bars=min(get_settings().market_history_max_limit, 2000),
                    supersedes_run_id=previous.id if previous else None,
                )
                candle = await db.scalar(
                    select(MarketCandle)
                    .where(
                        MarketCandle.connection_id == connection.id,
                        MarketCandle.symbol_id == broker.id,
                        MarketCandle.timeframe == outbox.timeframe,
                        MarketCandle.is_complete.is_(True),
                        MarketCandle.timestamp_quality == "verified_utc",
                        MarketCandle.normalized_open_time_utc.is_not(None),
                        MarketCandle.normalized_open_time_utc
                        <= datetime.now(timezone.utc)
                        - timedelta(seconds=TIMEFRAME_SECONDS[outbox.timeframe]),
                    )
                    .order_by(MarketCandle.normalized_open_time_utc.desc())
                    .limit(1)
                )
                checkpoint = await db.scalar(
                    select(AnalysisCheckpoint)
                    .where(
                        AnalysisCheckpoint.connection_id == connection.id,
                        AnalysisCheckpoint.broker_symbol_id == broker.id,
                        AnalysisCheckpoint.timeframe == outbox.timeframe,
                    )
                    .with_for_update()
                )
                if checkpoint is None:
                    checkpoint = AnalysisCheckpoint(
                        connection_id=connection.id,
                        broker_symbol_id=broker.id,
                        timeframe=outbox.timeframe,
                    )
                    db.add(checkpoint)
                if candle:
                    checkpoint.last_closed_candle_id = candle.id
                    checkpoint.last_closed_at_utc = candle.normalized_open_time_utc
                    checkpoint.last_revision_number = candle.revision_number
                outbox.status = "PROCESSED"
                outbox.processed_at = datetime.now(timezone.utc)
                outbox.last_error = None
                await db.commit()
            if user_id and run and result:
                await publish_user_event(
                    str(user_id),
                    "analysis.completed",
                    {
                        "event_id": str(run.id),
                        "connection_id": str(run.connection_id),
                        "symbol": run.symbol,
                        "timeframe": claimed.timeframe,
                        "timestamp": run.analysis_timestamp.isoformat(),
                        "schema_version": 1,
                        "algorithm_version": run.algorithm_version,
                        "data_source": run.source,
                        "analysis_id": str(run.id),
                        "analysis_status": run.analysis_status,
                        "alignment": run.alignment,
                        "trigger_event_id": str(claimed.id),
                    },
                )
                try:
                    await redis.set(
                        f"analysis:{run.connection_id}:{run.symbol}:latest",
                        json.dumps(result),
                        ex=get_settings().market_cache_ttl_seconds,
                    )
                except Exception:
                    logger.exception("worker.analysis_cache_failed")
            processed += 1
        except Exception as exc:
            logger.exception("worker.analysis_event_failed", extra={"outbox_id": str(claimed.id)})
            if user_id:
                try:
                    await publish_user_event(
                        str(user_id),
                        "analysis.failed",
                        {
                            "event_id": str(claimed.id),
                            "connection_id": str(claimed.connection_id),
                            "symbol": claimed.symbol,
                            "timeframe": claimed.timeframe,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "schema_version": 1,
                            "algorithm_version": ALGORITHM_VERSION,
                            "data_source": "mt5",
                            "status": "RETRYING" if claimed.attempts < 8 else "FAILED",
                            "error": type(exc).__name__,
                        },
                    )
                except Exception:
                    logger.exception("worker.analysis_failed_event_publish_failed")
            async with factory() as db:
                row = await db.get(AnalysisEventOutbox, claimed.id)
                if row:
                    row.status = "FAILED" if row.attempts >= 8 else "PENDING"
                    row.last_error = type(exc).__name__[:240]
                    row.claimed_at = None
                    if row.status == "FAILED":
                        row.processed_at = datetime.now(timezone.utc)
                    await db.commit()
        finally:
            await redis.eval(
                "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end",
                1,
                lock_name,
                lock_token,
            )
    return {"processed": processed, "claimed": len(rows)}
