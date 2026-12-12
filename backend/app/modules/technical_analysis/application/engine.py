"""Versioned, closed-candle analysis coordinator (observation only)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.modules.technical_analysis.application.detectors import (
    classify_structure,
    detect_breaks,
    detect_candle_patterns,
    detect_fvgs,
    detect_liquidity_zones,
    detect_order_blocks,
    detect_support_resistance,
    detect_swings,
    detect_sweeps,
)
from app.modules.technical_analysis.application.indicators import atr, indicator_values
from app.modules.technical_analysis.domain.models import (
    AnalysisCandle,
    AnalysisConfig,
    MultiTimeframeAnalysis,
    TimeframeAnalysis,
)
from app.modules.market_data.domain import TIMEFRAME_SECONDS

ALGORITHM_VERSION = "0.1.0"
DEFAULT_TIMEFRAMES = ("H4", "H1", "M15")


def analyze_timeframe(
    timeframe: str,
    candles: list[AnalysisCandle],
    *,
    point_size: Decimal,
    config: AnalysisConfig | None = None,
    as_of: datetime | None = None,
    minimum_bars: int = 200,
) -> TimeframeAnalysis:
    config = config or AnalysisConfig()
    timeframe = timeframe.upper()
    if timeframe not in TIMEFRAME_SECONDS:
        raise ValueError("unsupported timeframe")
    if point_size <= 0 or minimum_bars < 1:
        raise ValueError("point size and minimum bars must be positive")
    if as_of is not None and as_of.tzinfo is None:
        raise ValueError("analysis cutoff must be timezone-aware")
    cutoff = as_of.astimezone(timezone.utc) if as_of is not None else None
    interval = TIMEFRAME_SECONDS[timeframe]
    eligible: list[AnalysisCandle] = []
    for candle in candles:
        if (
            not candle.complete
            or candle.timestamp_quality != "verified_utc"
            or candle.timestamp.tzinfo is None
        ):
            continue
        opened = candle.timestamp.astimezone(timezone.utc)
        if cutoff is not None and opened + timedelta(seconds=interval) > cutoff:
            continue
        eligible.append(candle)
    eligible.sort(key=lambda candle: candle.timestamp)
    if len(eligible) != len({candle.id for candle in eligible}):
        raise ValueError("duplicate candle IDs are not allowed")
    if any(
        eligible[index].timestamp >= eligible[index + 1].timestamp
        for index in range(len(eligible) - 1)
    ):
        raise ValueError("candle timestamps must be strictly increasing")
    quality = "VALID" if len(eligible) >= minimum_bars else "INSUFFICIENT"
    if len(eligible) < config.swing_left_bars + config.swing_right_bars + 1:
        return TimeframeAnalysis(
            timeframe, "UNKNOWN", (), (), (), (), (), "INSUFFICIENT_DATA", quality, len(eligible)
        )

    swings = detect_swings(eligible, config)
    structure, structure_points = classify_structure(swings, point_size * config.equal_level_ticks)
    atr_series = atr(eligible, config.atr_period)
    break_events = detect_breaks(eligible, swings, atr_series, config)
    fvg_zones = detect_fvgs(eligible, point_size, config)
    liquidity_zones = detect_liquidity_zones(swings, point_size * config.equal_level_ticks)
    sr_zones = detect_support_resistance(swings, point_size * config.equal_level_ticks)
    sweep_events = detect_sweeps(eligible, swings, point_size)
    pattern_events = detect_candle_patterns(eligible)
    order_blocks = detect_order_blocks(eligible, break_events)
    events = tuple(
        sorted(
            (*break_events, *sweep_events, *pattern_events),
            key=lambda event: (event.timestamp, event.kind, event.id),
        )
    )
    zones = tuple(
        sorted(
            (*fvg_zones, *liquidity_zones, *sr_zones, *order_blocks),
            key=lambda zone: (zone.created_at, zone.kind, zone.id),
        )
    )
    indicators = indicator_values(
        eligible, config.ema_periods, config.rsi_period, config.atr_period
    )
    status = "COMPLETED" if quality == "VALID" and len(swings) >= 4 else "INSUFFICIENT_DATA"
    if status != "COMPLETED" and quality == "VALID":
        quality = "DEGRADED"
    return TimeframeAnalysis(
        timeframe,
        structure,
        structure_points,
        swings,
        events,
        zones,
        indicators,
        status,
        quality,
        len(eligible),
    )


def analyze_multi_timeframe(
    symbol: str,
    datasets: dict[str, list[AnalysisCandle]],
    *,
    point_size: Decimal,
    as_of: datetime,
    timeframes: tuple[str, ...] = DEFAULT_TIMEFRAMES,
    config: AnalysisConfig | None = None,
    source: str,
    minimum_bars: int = 200,
) -> MultiTimeframeAnalysis:
    """Analyze only eligible closed UTC candles; no trading decisions are produced."""
    if as_of.tzinfo is None:
        raise ValueError("analysis timestamp must be timezone-aware")
    if source not in {"mt5", "simulated", "unavailable"}:
        raise ValueError("source must be explicitly labeled mt5, simulated, or unavailable")
    config = config or AnalysisConfig()
    results: dict[str, TimeframeAnalysis] = {}
    for timeframe in timeframes:
        results[timeframe] = analyze_timeframe(
            timeframe,
            datasets.get(timeframe, []),
            point_size=point_size,
            config=config,
            as_of=as_of,
            minimum_bars=minimum_bars,
        )
    states = [
        result.structure for result in results.values() if result.analysis_status == "COMPLETED"
    ]
    if len(states) != len(timeframes):
        alignment = "INSUFFICIENT_DATA"
    elif all(state == "BULLISH" for state in states):
        alignment = "BULLISH_ALIGNMENT"
    elif all(state == "BEARISH" for state in states):
        alignment = "BEARISH_ALIGNMENT"
    elif "TRANSITIONING" in states:
        alignment = "TRANSITIONING"
    else:
        alignment = "MIXED"
    limitations = (
        "No Phase 3 multi-timeframe database retrieval service is wired into this pure computation core.",
        "Only candles explicitly marked complete with verified UTC timestamps are eligible.",
        "All events and zones are deterministic price-pattern observations, not trade recommendations.",
        "Automatic trading and confirmed BUY/SELL outputs are disabled.",
    )
    return MultiTimeframeAnalysis(
        symbol, source, as_of, ALGORITHM_VERSION, config.version, alignment, results, limitations
    )
