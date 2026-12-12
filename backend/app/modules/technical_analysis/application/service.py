"""Shared persistence boundary for manual and event-triggered analysis."""

from dataclasses import asdict, is_dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.mt5.infrastructure.models import BrokerConnection, BrokerSymbol
from app.modules.technical_analysis.application.engine import (
    ALGORITHM_VERSION,
    analyze_multi_timeframe,
)
from app.modules.technical_analysis.domain.models import AnalysisConfig
from app.modules.technical_analysis.infrastructure.dataset import load_analysis_dataset
from app.modules.technical_analysis.infrastructure.models import AnalysisRun


def json_value(value: Any) -> Any:
    if is_dataclass(value):
        return json_value(asdict(value))
    if isinstance(value, dict):
        return {str(key): json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_value(item) for item in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    return value


async def run_and_persist_analysis(
    db: AsyncSession,
    *,
    connection: BrokerConnection,
    broker: BrokerSymbol,
    symbol: str,
    as_of: datetime,
    timeframes: tuple[str, ...],
    config: AnalysisConfig,
    configuration_version: int,
    lookback_bars: int,
    supersedes_run_id=None,
) -> tuple[AnalysisRun, dict]:
    datasets, digest = await load_analysis_dataset(
        db,
        connection_id=connection.id,
        broker_symbol=broker,
        as_of=as_of,
        timeframes=timeframes,
        lookback_bars=lookback_bars,
    )
    source = "mt5" if any(datasets.values()) else "unavailable"
    analysis = analyze_multi_timeframe(
        symbol,
        datasets,
        point_size=broker.point_size,
        as_of=as_of,
        timeframes=timeframes,
        config=config,
        source=source,
        minimum_bars=get_settings().market_analysis_min_closed_bars,
    )
    status = "COMPLETED" if analysis.alignment != "INSUFFICIENT_DATA" else "INSUFFICIENT_DATA"
    result = json_value(analysis)
    result.update(
        {
            "supersedes_analysis_id": str(supersedes_run_id) if supersedes_run_id else None,
            "historical_revision": supersedes_run_id is not None,
            "connection_id": str(connection.id),
            "broker_symbol": broker.broker_name,
            "dataset_version": digest,
            "analysis_status": status,
            "data_quality": "VALID"
            if all(item.data_quality == "VALID" for item in analysis.timeframes.values())
            else "INSUFFICIENT",
            "strategy_status": "NOT_IMPLEMENTED",
            "trade_execution_enabled": False,
        }
    )
    run = AnalysisRun(
        user_id=connection.user_id,
        connection_id=connection.id,
        broker_symbol_id=broker.id,
        symbol=symbol,
        analysis_timestamp=as_of,
        source=analysis.source,
        algorithm_version=analysis.algorithm_version or ALGORITHM_VERSION,
        configuration_version=configuration_version,
        dataset_digest=digest,
        alignment=analysis.alignment,
        analysis_status=status,
        result=result,
        supersedes_run_id=supersedes_run_id,
    )
    db.add(run)
    await db.flush()
    result["analysis_id"] = str(run.id)
    # Assign a fresh mapping so SQLAlchemy's JSON attribute instrumentation persists the id.
    run.result = {**result}
    return run, result
