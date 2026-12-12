"""Authenticated simulation-only risk calculator endpoint."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.core.exceptions import AppError
from app.core.redis import get_redis
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import require_csrf
from app.modules.risk_management.calculations import CalculationError, calculate_preview
from app.modules.users.models import User

router = APIRouter(prefix="/risk/calculator", tags=["risk management"])


class PreviewIn(BaseModel):
    direction: Literal["BUY", "SELL"]
    account_currency: str = Field(min_length=3, max_length=12)
    account_denomination: Literal["STANDARD", "CENT", "UNKNOWN"] = "UNKNOWN"
    risk_basis: Literal["balance", "equity"] = "equity"
    balance: Decimal = Field(gt=0, allow_inf_nan=False)
    equity: Decimal = Field(gt=0, allow_inf_nan=False)
    risk_percent: Decimal = Field(gt=0, le=100, allow_inf_nan=False)
    max_money_risk: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False)

    bid: Decimal = Field(gt=0, allow_inf_nan=False)
    ask: Decimal = Field(gt=0, allow_inf_nan=False)
    point_size: Decimal = Field(gt=0, allow_inf_nan=False)
    tick_size: Decimal = Field(gt=0, allow_inf_nan=False)
    tick_value_loss: Decimal = Field(gt=0, allow_inf_nan=False)
    tick_value_profit: Decimal = Field(gt=0, allow_inf_nan=False)
    volume_min: Decimal = Field(gt=0, allow_inf_nan=False)
    volume_max: Decimal = Field(gt=0, allow_inf_nan=False)
    volume_step: Decimal = Field(gt=0, allow_inf_nan=False)
    maximum_volume: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False)
    stops_level_points: int | None = Field(default=None, ge=0)

    entry_method: Literal["MARKET_ESTIMATE", "LIMIT_CANDIDATE", "STOP_CANDIDATE", "ZONE_MIDPOINT", "CUSTOM"] = "MARKET_ESTIMATE"
    custom_entry: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False)
    zone_lower: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False)
    zone_upper: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False)
    stop_method: Literal["STRUCTURAL", "ATR", "ZONE_INVALIDATION", "CUSTOM"] = "CUSTOM"
    stop_reference: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False)
    stop_buffer: Decimal = Field(default=Decimal("0"), ge=0, allow_inf_nan=False)
    atr_value: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False)
    atr_multiplier: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False)
    target_method: Literal["FIXED_RR", "CUSTOM"] = "FIXED_RR"
    target_rr: Decimal | None = Field(default=Decimal("2"), gt=0, allow_inf_nan=False)
    custom_target: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False)

    maximum_spread_points: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False)
    commission_per_lot_round_turn: Decimal | None = Field(default=None, ge=0, allow_inf_nan=False)
    slippage_points: Decimal | None = Field(default=None, ge=0, allow_inf_nan=False)


@router.post("/preview")
async def preview(
    payload: PreviewIn,
    request: Request,
    user: User = Depends(get_current_user),
):
    require_csrf(request)
    try:
        redis = get_redis()
        minute = int(datetime.now(timezone.utc).timestamp()) // 60
        key = f"risk-preview:rate:{user.id}:{minute}"
        count = await redis.incr(key)
        if count == 1:
            await redis.expire(key, 120)
    except Exception:
        raise AppError(503, "RISK_CALCULATOR_UNAVAILABLE", "The calculator is temporarily unavailable.") from None
    if count > 20:
        raise AppError(429, "RISK_CALCULATOR_RATE_LIMITED", "Calculator request limit exceeded.")
    try:
        result = calculate_preview(payload.model_dump())
    except CalculationError as exc:
        raise AppError(422, "INVALID_RISK_INPUT", str(exc)) from None
    return result
