"""Strongly typed data contracts for deterministic technical analysis."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Literal


SwingKind = Literal["HIGH", "LOW"]
Trend = Literal["BULLISH", "BEARISH", "RANGING", "TRANSITIONING", "UNKNOWN"]
EventKind = Literal["BOS", "CHOCH", "MSS", "FVG", "LIQUIDITY_SWEEP", "CANDLE_PATTERN"]


@dataclass(frozen=True, slots=True)
class AnalysisCandle:
    id: str
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    tick_volume: int = 0
    complete: bool = True
    timestamp_quality: str = "broker_time_unverified"
    gap_from_previous: bool = False

    def __post_init__(self) -> None:
        prices = (self.open, self.high, self.low, self.close)
        if any(not value.is_finite() or value <= 0 for value in prices):
            raise ValueError("candle prices must be finite positive decimals")
        if self.high < max(self.open, self.close, self.low) or self.low > min(
            self.open, self.close, self.high
        ):
            raise ValueError("invalid OHLC candle")
        if self.tick_volume < 0:
            raise ValueError("tick volume must be non-negative")


@dataclass(frozen=True, slots=True)
class AnalysisConfig:
    version: int = 1
    swing_left_bars: int = 3
    swing_right_bars: int = 3
    equal_level_ticks: int = 2
    minimum_fvg_ticks: int = 1
    mss_atr_multiplier: Decimal = Decimal("1.0")
    ema_periods: tuple[int, ...] = (20, 50, 200)
    rsi_period: int = 14
    atr_period: int = 14

    def __post_init__(self) -> None:
        if self.version < 1 or self.swing_left_bars < 1 or self.swing_right_bars < 1:
            raise ValueError("configuration version and swing windows must be positive")
        if self.equal_level_ticks < 0 or self.minimum_fvg_ticks < 1:
            raise ValueError("tick thresholds are invalid")
        if self.mss_atr_multiplier < 0 or self.rsi_period < 2 or self.atr_period < 1:
            raise ValueError("indicator/displacement configuration is invalid")
        if not self.ema_periods or any(period < 1 for period in self.ema_periods):
            raise ValueError("EMA periods must be positive")


@dataclass(frozen=True, slots=True)
class SwingPoint:
    id: str
    kind: SwingKind
    candle_id: str
    pivot_index: int
    pivot_timestamp: datetime
    price: Decimal
    confirmation_index: int
    confirmation_timestamp: datetime
    detector_version: str = "1.0.0"
    status: Literal["CONFIRMED"] = "CONFIRMED"


@dataclass(frozen=True, slots=True)
class StructurePoint:
    swing_id: str
    kind: SwingKind
    label: Literal["HH", "HL", "LH", "LL", "EQH", "EQL"]
    price: Decimal
    timestamp: datetime


@dataclass(frozen=True, slots=True)
class TechnicalEvent:
    id: str
    kind: EventKind
    direction: Literal["BULLISH", "BEARISH"]
    timestamp: datetime
    candle_id: str
    level: Decimal | None = None
    zone_lower: Decimal | None = None
    zone_upper: Decimal | None = None
    evidence: dict[str, str] = field(default_factory=dict)
    algorithm_version: str = "1.0.0"


@dataclass(frozen=True, slots=True)
class PriceZone:
    id: str
    kind: Literal[
        "FVG_BULLISH",
        "FVG_BEARISH",
        "SUPPORT",
        "RESISTANCE",
        "BUY_SIDE_LIQUIDITY",
        "SELL_SIDE_LIQUIDITY",
        "BULLISH_ORDER_BLOCK",
        "BEARISH_ORDER_BLOCK",
    ]
    lower: Decimal
    upper: Decimal
    created_at: datetime
    source_candle_ids: tuple[str, ...]
    status: str = "OPEN"
    evidence: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class IndicatorValue:
    name: str
    period: int
    value: Decimal | None
    status: Literal["READY", "INSUFFICIENT"]


@dataclass(frozen=True, slots=True)
class TimeframeAnalysis:
    timeframe: str
    structure: Trend
    structure_points: tuple[StructurePoint, ...]
    swings: tuple[SwingPoint, ...]
    events: tuple[TechnicalEvent, ...]
    zones: tuple[PriceZone, ...]
    indicators: tuple[IndicatorValue, ...]
    analysis_status: Literal["COMPLETED", "INSUFFICIENT_DATA"]
    data_quality: str
    candles_analyzed: int = 0


@dataclass(frozen=True, slots=True)
class MultiTimeframeAnalysis:
    symbol: str
    source: str
    analysis_timestamp: datetime
    algorithm_version: str
    configuration_version: int
    alignment: Literal[
        "BULLISH_ALIGNMENT", "BEARISH_ALIGNMENT", "MIXED", "TRANSITIONING", "INSUFFICIENT_DATA"
    ]
    timeframes: dict[str, TimeframeAnalysis]
    limitations: tuple[str, ...] = (
        "Analysis observations are not trade recommendations.",
        "Automatic trade execution is disabled.",
    )
