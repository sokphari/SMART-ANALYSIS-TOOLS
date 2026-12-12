"""Decimal-safe market data validation and normalization primitives."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import StrEnum


class DataQuality(StrEnum):
    VALID = "VALID"
    DEGRADED = "DEGRADED"
    INVALID = "INVALID"
    INSUFFICIENT = "INSUFFICIENT"
    UNKNOWN = "UNKNOWN"


class MarketAvailability(StrEnum):
    LIVE = "LIVE"
    SYNCING = "SYNCING"
    DELAYED = "DELAYED"
    STALE = "STALE"
    DISCONNECTED = "DISCONNECTED"
    MARKET_CLOSED = "MARKET_CLOSED"
    UNAVAILABLE = "UNAVAILABLE"
    SIMULATED = "SIMULATED"


SUPPORTED_TIMEFRAMES = ("M1", "M5", "M15", "M30", "H1", "H4", "D1")
TIMEFRAME_SECONDS = {"M1": 60, "M5": 300, "M15": 900, "M30": 1800, "H1": 3600, "H4": 14400, "D1": 86400}


@dataclass(frozen=True, slots=True)
class NormalizedQuote:
    bid: Decimal
    ask: Decimal
    mid_price: Decimal
    spread_price: Decimal
    spread_points: Decimal


def normalize_quote(*, bid: Decimal, ask: Decimal, point_size: Decimal, claimed_spread: Decimal | None = None, claimed_points: Decimal | None = None) -> NormalizedQuote:
    """Validate prices and calculate quote fields without binary floats."""
    try:
        bid, ask, point_size = Decimal(bid), Decimal(ask), Decimal(point_size)
        if not bid.is_finite() or not ask.is_finite() or not point_size.is_finite():
            raise ValueError("quote values must be finite")
        if bid <= 0 or ask <= 0 or point_size <= 0:
            raise ValueError("bid, ask and point size must be positive")
        if ask < bid:
            raise ValueError("ask must not be below bid")
        spread = ask - bid
        points = spread / point_size
        if claimed_spread is not None and Decimal(claimed_spread) != spread:
            raise ValueError("spread price does not equal ask minus bid")
        if claimed_points is not None and abs(Decimal(claimed_points) - points) > Decimal("0.0000001"):
            raise ValueError("spread points do not match the synchronized point size")
        return NormalizedQuote(bid=bid, ask=ask, mid_price=(bid + ask) / 2, spread_price=spread, spread_points=points)
    except (InvalidOperation, TypeError) as exc:
        raise ValueError("quote values must be valid decimals") from exc


def validate_candle(*, open_price: Decimal, high: Decimal, low: Decimal, close: Decimal, tick_volume: int, real_volume: int = 0) -> None:
    values = tuple(Decimal(value) for value in (open_price, high, low, close))
    if any(not value.is_finite() or value <= 0 for value in values):
        raise ValueError("OHLC prices must be finite and positive")
    opened, highest, lowest, closed = values
    if highest < max(opened, closed, lowest) or lowest > min(opened, closed, highest):
        raise ValueError("invalid OHLC range")
    if tick_volume < 0 or real_volume < 0:
        raise ValueError("volume must be non-negative")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def candle_is_closed(*, is_complete: bool, timestamp_quality: str, normalized_open_time_utc: datetime | None, timeframe: str, as_of: datetime) -> bool:
    """Determine eligibility without using unverified broker-local timestamps."""
    if not is_complete or timestamp_quality != "verified_utc" or normalized_open_time_utc is None:
        return False
    interval = TIMEFRAME_SECONDS.get(timeframe)
    if interval is None:
        return False
    opened = normalized_open_time_utc
    if opened.tzinfo is None:
        return False
    cutoff = as_of if as_of.tzinfo else as_of.replace(tzinfo=timezone.utc)
    return opened.timestamp() + interval <= cutoff.timestamp()
