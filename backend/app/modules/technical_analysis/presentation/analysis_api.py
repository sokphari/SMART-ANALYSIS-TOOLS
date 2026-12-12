"""Compatibility REST surface for the Phase 4 `/analysis` API contract."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.technical_analysis.presentation.router import (
    analysis_history,
    get_analysis,
    get_configuration,
    latest_analysis,
    run_analysis,
    update_configuration,
)
from app.modules.technical_analysis.presentation.schemas import (
    AnalysisConfigUpdateIn,
    AnalysisRunIn,
)
from app.modules.users.models import User

router = APIRouter(prefix="/analysis", tags=["technical analysis"])


@router.get("/latest")
async def latest(
    connection_id: UUID,
    symbol: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await latest_analysis(connection_id, symbol, user, db)


@router.get("/history")
async def history(
    connection_id: UUID,
    symbol: str,
    limit: int = Query(default=25, ge=1, le=100),
    before: datetime | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await analysis_history(connection_id, symbol, limit, before, user, db)


@router.get("/multi-timeframe")
async def multi_timeframe(
    connection_id: UUID,
    symbol: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await latest_analysis(connection_id, symbol, user, db)


@router.post("/recalculate")
async def recalculate(
    payload: AnalysisRunIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await run_analysis(payload, request, user, db)


@router.get("/configuration")
async def configuration(
    connection_id: UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    return await get_configuration(connection_id, user, db)


@router.patch("/configuration")
async def patch_configuration(
    payload: AnalysisConfigUpdateIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await update_configuration(payload, request, user, db)


async def _section(
    section: str,
    *,
    connection_id: UUID,
    symbol: str,
    timeframe: str | None,
    since: datetime | None,
    until: datetime | None,
    event_type: str | None,
    status: str | None,
    limit: int,
    offset: int,
    user: User,
    db: AsyncSession,
):
    result = await latest_analysis(connection_id, symbol, user, db)
    items = []
    for frame, analysis in result.get("timeframes", {}).items():
        if timeframe and frame != timeframe.upper():
            continue
        if section == "structure":
            values = [
                {
                    "structure": analysis.get("structure"),
                    "points": analysis.get("structure_points", []),
                    "swings": analysis.get("swings", []),
                }
            ]
        elif section == "swings":
            values = analysis.get("swings", [])
        elif section == "indicators":
            values = analysis.get("indicators", [])
        elif section == "zones":
            values = analysis.get("zones", [])
        else:
            values = analysis.get("events", [])
        for item in values:
            kind = item.get("kind", item.get("type", ""))
            include = {
                "structure": True,
                "swings": True,
                "bos": kind == "BOS",
                "choch": kind == "CHOCH",
                "mss": kind == "MSS",
                "fvg": kind.startswith("FVG"),
                "liquidity": "LIQUIDITY" in kind,
                "liquidity-sweeps": kind == "LIQUIDITY_SWEEP",
                "support-resistance": kind in {"SUPPORT", "RESISTANCE"},
                "order-blocks": "ORDER_BLOCK" in kind,
                "indicators": True,
                "candle-patterns": kind == "CANDLE_PATTERN",
            }.get(section, False)
            if not include:
                continue
            if event_type and kind != event_type:
                continue
            if status and item.get("status") != status:
                continue
            timestamp = (
                item.get("timestamp") or item.get("created_at") or item.get("pivot_timestamp")
            )
            if timestamp:
                moment = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                if since and moment < since:
                    continue
                if until and moment > until:
                    continue
            items.append({"timeframe": frame, **item})
    return {
        "analysis_id": result.get("analysis_id"),
        "connection_id": str(connection_id),
        "symbol": symbol,
        "source": result.get("source"),
        "analysis_timestamp": result.get("analysis_timestamp"),
        "algorithm_version": result.get("algorithm_version"),
        "configuration_version": result.get("configuration_version"),
        "items": items[offset : offset + limit],
        "limit": limit,
        "offset": offset,
        "total": len(items),
    }


def _section_route(section: str):
    async def endpoint(
        connection_id: UUID,
        symbol: str,
        timeframe: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        event_type: str | None = None,
        status: str | None = None,
        limit: int = Query(default=100, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ):
        return await _section(
            section,
            connection_id=connection_id,
            symbol=symbol,
            timeframe=timeframe,
            since=since,
            until=until,
            event_type=event_type,
            status=status,
            limit=limit,
            offset=offset,
            user=user,
            db=db,
        )

    endpoint.__name__ = f"analysis_{section.replace('-', '_')}"
    return endpoint


for path, section in (
    ("/structure", "structure"),
    ("/swings", "swings"),
    ("/bos", "bos"),
    ("/choch", "choch"),
    ("/mss", "mss"),
    ("/fvg", "fvg"),
    ("/liquidity", "liquidity"),
    ("/liquidity-sweeps", "liquidity-sweeps"),
    ("/support-resistance", "support-resistance"),
    ("/order-blocks", "order-blocks"),
    ("/indicators", "indicators"),
    ("/candle-patterns", "candle-patterns"),
):
    router.add_api_route(path, _section_route(section), methods=["GET"], name=f"analysis_{section}")


@router.get("/{analysis_id}")
async def by_id(
    analysis_id: UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    return await get_analysis(analysis_id, user, db)
