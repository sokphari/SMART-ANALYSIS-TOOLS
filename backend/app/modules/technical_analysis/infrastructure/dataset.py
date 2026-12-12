"""Connection-scoped, as-of verified candle retrieval for analysis."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.market_data.domain import TIMEFRAME_SECONDS
from app.modules.mt5.infrastructure.models import BrokerSymbol, MarketCandle
from app.modules.technical_analysis.domain.models import AnalysisCandle


async def load_analysis_dataset(
    db: AsyncSession,
    *,
    connection_id: UUID,
    broker_symbol: BrokerSymbol,
    as_of: datetime,
    timeframes: tuple[str, ...],
    lookback_bars: int = 1000,
) -> tuple[dict[str, list[AnalysisCandle]], str]:
    """Load bounded, verified UTC, completed candles and compute a stable source digest."""
    if as_of.tzinfo is None:
        raise ValueError("as_of must include a timezone")
    if lookback_bars < 1 or lookback_bars > 5000:
        raise ValueError("lookback bars must be between 1 and 5000")
    cutoff = as_of.astimezone(timezone.utc)
    datasets: dict[str, list[AnalysisCandle]] = {}
    digest_rows: list[str] = []
    for timeframe in timeframes:
        seconds = TIMEFRAME_SECONDS.get(timeframe)
        if seconds is None:
            raise ValueError(f"unsupported timeframe: {timeframe}")
        last_eligible_open = cutoff - timedelta(seconds=seconds)
        statement = (
            select(MarketCandle)
            .where(
                MarketCandle.connection_id == connection_id,
                MarketCandle.symbol_id == broker_symbol.id,
                MarketCandle.timeframe == timeframe,
                MarketCandle.data_source == "mt5",
                MarketCandle.is_complete.is_(True),
                MarketCandle.timestamp_quality == "verified_utc",
                MarketCandle.normalized_open_time_utc.is_not(None),
                MarketCandle.normalized_open_time_utc <= last_eligible_open,
            )
            .order_by(MarketCandle.normalized_open_time_utc.desc())
            .limit(lookback_bars)
        )
        rows = list((await db.scalars(statement)).all())
        rows.reverse()
        candles: list[AnalysisCandle] = []
        previous_open: datetime | None = None
        for row in rows:
            opened = row.normalized_open_time_utc
            if opened is None:
                continue
            opened = opened.astimezone(timezone.utc)
            gap = previous_open is not None and opened - previous_open > timedelta(seconds=seconds)
            candles.append(
                AnalysisCandle(
                    id=str(row.id),
                    timestamp=opened,
                    open=row.open,
                    high=row.high,
                    low=row.low,
                    close=row.close,
                    tick_volume=row.tick_volume,
                    complete=row.is_complete,
                    timestamp_quality=row.timestamp_quality,
                    gap_from_previous=gap,
                )
            )
            digest_rows.append(
                f"{row.id}:{row.revision_number}:{row.normalized_open_time_utc.isoformat()}"
            )
            previous_open = opened
        datasets[timeframe] = candles
    digest = hashlib.sha256("|".join(digest_rows).encode()).hexdigest()
    return datasets, digest
