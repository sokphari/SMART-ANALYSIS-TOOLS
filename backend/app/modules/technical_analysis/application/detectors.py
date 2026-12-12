"""Deterministic market-structure and price-action detectors."""

from __future__ import annotations

from decimal import Decimal

from app.modules.technical_analysis.domain.models import (
    AnalysisCandle,
    AnalysisConfig,
    PriceZone,
    StructurePoint,
    SwingPoint,
    TechnicalEvent,
)


def detect_swings(candles: list[AnalysisCandle], config: AnalysisConfig) -> tuple[SwingPoint, ...]:
    """Confirm pivots only after right bars close; equal plateaus select the latest bar."""
    left, right = config.swing_left_bars, config.swing_right_bars
    points: list[SwingPoint] = []
    for pivot in range(left, len(candles) - right):
        window = candles[pivot - left : pivot + right + 1]
        confirmation = pivot + right
        if any(not item.complete for item in window):
            continue
        if any(item.gap_from_previous for item in window[1:]):
            continue
        before_highs = [item.high for item in candles[pivot - left : pivot]]
        after_highs = [item.high for item in candles[pivot + 1 : confirmation + 1]]
        before_lows = [item.low for item in candles[pivot - left : pivot]]
        after_lows = [item.low for item in candles[pivot + 1 : confirmation + 1]]
        # >= left and > right picks the right-most member of equal-high/low plateaus.
        if all(candles[pivot].high >= price for price in before_highs) and all(
            candles[pivot].high > price for price in after_highs
        ):
            points.append(
                SwingPoint(
                    f"swing-high-{candles[pivot].id}",
                    "HIGH",
                    candles[pivot].id,
                    pivot,
                    candles[pivot].timestamp,
                    candles[pivot].high,
                    confirmation,
                    candles[confirmation].timestamp,
                )
            )
        if all(candles[pivot].low <= price for price in before_lows) and all(
            candles[pivot].low < price for price in after_lows
        ):
            points.append(
                SwingPoint(
                    f"swing-low-{candles[pivot].id}",
                    "LOW",
                    candles[pivot].id,
                    pivot,
                    candles[pivot].timestamp,
                    candles[pivot].low,
                    confirmation,
                    candles[confirmation].timestamp,
                )
            )
    return tuple(sorted(points, key=lambda point: (point.pivot_index, point.kind)))


def classify_structure(
    swings: tuple[SwingPoint, ...], tolerance: Decimal = Decimal(0)
) -> tuple[str, tuple[StructurePoint, ...]]:
    labels: list[StructurePoint] = []
    previous: dict[str, SwingPoint] = {}
    for swing in swings:
        prior = previous.get(swing.kind)
        if prior is None:
            previous[swing.kind] = swing
            continue
        delta = swing.price - prior.price
        if abs(delta) <= tolerance:
            label = "EQH" if swing.kind == "HIGH" else "EQL"
        elif swing.kind == "HIGH":
            label = "HH" if delta > 0 else "LH"
        else:
            label = "HL" if delta > 0 else "LL"
        labels.append(
            StructurePoint(swing.id, swing.kind, label, swing.price, swing.pivot_timestamp)
        )
        previous[swing.kind] = swing
    highs = [point.label for point in labels if point.kind == "HIGH"]
    lows = [point.label for point in labels if point.kind == "LOW"]
    if len(highs) < 1 or len(lows) < 1:
        return "UNKNOWN", tuple(labels)
    if highs[-1] == "HH" and lows[-1] == "HL":
        return "BULLISH", tuple(labels)
    if highs[-1] == "LH" and lows[-1] == "LL":
        return "BEARISH", tuple(labels)
    if (
        highs[-1] in {"EQH", "LH"}
        and lows[-1] in {"EQL", "HL"}
        or highs[-1] in {"EQH", "HH"}
        and lows[-1] in {"EQL", "LL"}
    ):
        return "RANGING", tuple(labels)
    return "TRANSITIONING", tuple(labels)


def detect_breaks(
    candles: list[AnalysisCandle],
    swings: tuple[SwingPoint, ...],
    atr_values: list[Decimal | None],
    config: AnalysisConfig,
) -> tuple[TechnicalEvent, ...]:
    events: list[TechnicalEvent] = []
    broken: set[str] = set()
    for index, candle in enumerate(candles):
        if not candle.complete:
            continue
        eligible = [point for point in swings if point.confirmation_index < index]
        highs = [point for point in eligible if point.kind == "HIGH"]
        lows = [point for point in eligible if point.kind == "LOW"]
        if not highs or not lows:
            continue
        trend, _ = classify_structure(tuple(eligible))
        high, low = highs[-1], lows[-1]
        direction: str | None = None
        kind: str | None = None
        level_point: SwingPoint | None = None
        if trend == "BULLISH":
            if candle.close > high.price and high.id not in broken:
                direction, kind, level_point = "BULLISH", "BOS", high
            elif candle.close < low.price and low.id not in broken:
                direction, kind, level_point = "BEARISH", "CHOCH", low
        elif trend == "BEARISH":
            if candle.close < low.price and low.id not in broken:
                direction, kind, level_point = "BEARISH", "BOS", low
            elif candle.close > high.price and high.id not in broken:
                direction, kind, level_point = "BULLISH", "CHOCH", high
        if not direction or not kind or not level_point:
            continue
        broken.add(level_point.id)
        distance = abs(candle.close - level_point.price)
        evidence = {
            "confirmation": "closed_candle_close",
            "structure_before_break": trend,
            "reference_swing_id": level_point.id,
            "break_distance": str(distance),
        }
        events.append(
            TechnicalEvent(
                f"{kind.lower()}-{level_point.id}-{candle.id}",
                kind,
                direction,
                candle.timestamp,
                candle.id,
                level=level_point.price,
                evidence=evidence,
            )
        )
        body = abs(candle.close - candle.open)
        atr_value = atr_values[index] if index < len(atr_values) else None
        if (
            kind == "CHOCH"
            and atr_value is not None
            and atr_value > 0
            and body >= atr_value * config.mss_atr_multiplier
            and config.mss_atr_multiplier > 0
        ):
            events.append(
                TechnicalEvent(
                    f"mss-{level_point.id}-{candle.id}",
                    "MSS",
                    direction,
                    candle.timestamp,
                    candle.id,
                    level=level_point.price,
                    evidence={
                        **evidence,
                        "body": str(body),
                        "atr": str(atr_value),
                        "minimum_body_atr": str(config.mss_atr_multiplier),
                    },
                )
            )
    return tuple(events)


def detect_fvgs(
    candles: list[AnalysisCandle], point_size: Decimal, config: AnalysisConfig
) -> tuple[PriceZone, ...]:
    if point_size <= 0:
        raise ValueError("point size must be positive")
    zones: list[PriceZone] = []
    minimum = point_size * config.minimum_fvg_ticks
    for index in range(2, len(candles)):
        first, middle, third = candles[index - 2 : index + 1]
        if (
            not all(item.complete for item in (first, middle, third))
            or middle.gap_from_previous
            or third.gap_from_previous
        ):
            continue
        if third.low - first.high >= minimum:
            kind, lower, upper, direction = "FVG_BULLISH", first.high, third.low, "BULLISH"
        elif first.low - third.high >= minimum:
            kind, lower, upper, direction = "FVG_BEARISH", third.high, first.low, "BEARISH"
        else:
            continue
        status = "OPEN"
        # Only candles after the formation candle can mitigate a new zone.
        for later in candles[index + 1 :]:
            if not later.complete:
                continue
            if direction == "BULLISH" and later.low <= upper and later.high >= lower:
                status = "FILLED" if later.low <= lower else "PARTIALLY_FILLED"
                break
            if direction == "BEARISH" and later.high >= lower and later.low <= upper:
                status = "FILLED" if later.high >= upper else "PARTIALLY_FILLED"
                break
        zones.append(
            PriceZone(
                f"fvg-{direction.lower()}-{middle.id}",
                kind,
                lower,
                upper,
                third.timestamp,
                (first.id, middle.id, third.id),
                status,
                {
                    "formation": "three_closed_candles",
                    "midpoint": str((upper + lower) / 2),
                    "minimum_gap": str(minimum),
                },
            )
        )
    return tuple(zones)


def detect_liquidity_zones(
    swings: tuple[SwingPoint, ...], tolerance: Decimal
) -> tuple[PriceZone, ...]:
    zones: list[PriceZone] = []
    for kind in ("HIGH", "LOW"):
        points = [point for point in swings if point.kind == kind]
        used: set[str] = set()
        for index, first in enumerate(points):
            group = [first]
            for other in points[index + 1 :]:
                if other.id not in used and abs(other.price - first.price) <= tolerance:
                    group.append(other)
            if len(group) < 2:
                continue
            used.update(item.id for item in group)
            lower = min(item.price for item in group)
            upper = max(item.price for item in group)
            buy_side = kind == "HIGH"
            zones.append(
                PriceZone(
                    f"liquidity-{kind.lower()}-{group[0].id}",
                    "BUY_SIDE_LIQUIDITY" if buy_side else "SELL_SIDE_LIQUIDITY",
                    lower,
                    upper,
                    group[-1].pivot_timestamp,
                    tuple(item.candle_id for item in group),
                    "OPEN",
                    {
                        "inference": "near-equal-confirmed-swings",
                        "touches": str(len(group)),
                        "not_order_book_data": "true",
                    },
                )
            )
    return tuple(zones)


def detect_sweeps(
    candles: list[AnalysisCandle],
    swings: tuple[SwingPoint, ...],
    minimum_distance: Decimal = Decimal(0),
) -> tuple[TechnicalEvent, ...]:
    events: list[TechnicalEvent] = []
    seen: set[tuple[str, str]] = set()
    for index, candle in enumerate(candles):
        if not candle.complete:
            continue
        for swing in swings:
            if swing.confirmation_index >= index:
                continue
            if swing.kind == "HIGH" and candle.high > swing.price and candle.close < swing.price:
                direction = "BEARISH"
                distance = candle.high - swing.price
            elif swing.kind == "LOW" and candle.low < swing.price and candle.close > swing.price:
                direction = "BULLISH"
                distance = swing.price - candle.low
            else:
                continue
            if distance < minimum_distance or (swing.id, candle.id) in seen:
                continue
            seen.add((swing.id, candle.id))
            events.append(
                TechnicalEvent(
                    f"sweep-{swing.id}-{candle.id}",
                    "LIQUIDITY_SWEEP",
                    direction,
                    candle.timestamp,
                    candle.id,
                    level=swing.price,
                    evidence={
                        "classification": "closed-candle wick-through and close-back",
                        "reference_swing_id": swing.id,
                        "sweep_distance": str(distance),
                        "manipulation_claim": "none",
                    },
                )
            )
    return tuple(events)


def detect_candle_patterns(candles: list[AnalysisCandle]) -> tuple[TechnicalEvent, ...]:
    events: list[TechnicalEvent] = []
    for index, candle in enumerate(candles):
        if not candle.complete:
            continue
        body = abs(candle.close - candle.open)
        span = candle.high - candle.low
        if span == 0:
            continue
        upper = candle.high - max(candle.open, candle.close)
        lower = min(candle.open, candle.close) - candle.low
        names: list[str] = []
        if index > 0 and candles[index - 1].complete:
            previous = candles[index - 1]
            previous_bearish = previous.close < previous.open
            previous_bullish = previous.close > previous.open
            if (
                previous_bearish
                and candle.close > candle.open
                and candle.open <= previous.close
                and candle.close >= previous.open
            ):
                names.append("BULLISH_ENGULFING")
            if (
                previous_bullish
                and candle.close < candle.open
                and candle.open >= previous.close
                and candle.close <= previous.open
            ):
                names.append("BEARISH_ENGULFING")
            if candle.high < previous.high and candle.low > previous.low:
                names.append("INSIDE_BAR")
            if candle.high > previous.high and candle.low < previous.low:
                names.append("OUTSIDE_BAR")
        if body / span <= Decimal("0.1"):
            names.append("DOJI")
        if lower >= body * 2 and upper <= body and candle.close >= candle.open:
            names.extend(("HAMMER", "BULLISH_PIN_BAR"))
        if upper >= body * 2 and lower <= body and candle.close <= candle.open:
            names.extend(("SHOOTING_STAR", "BEARISH_PIN_BAR"))
        if body / span >= Decimal("0.7"):
            names.append("MOMENTUM_CANDLE")
        if not names:
            continue
        for name in dict.fromkeys(names):
            direction = (
                "BULLISH"
                if name.startswith("BULLISH") or name == "HAMMER"
                else "BEARISH"
                if name.startswith("BEARISH") or name == "SHOOTING_STAR"
                else "BULLISH"
                if candle.close >= candle.open
                else "BEARISH"
            )
            events.append(
                TechnicalEvent(
                    f"pattern-{name.lower()}-{candle.id}",
                    "CANDLE_PATTERN",
                    direction,
                    candle.timestamp,
                    candle.id,
                    evidence={
                        "pattern": name,
                        "body": str(body),
                        "range": str(span),
                        "upper_wick": str(upper),
                        "lower_wick": str(lower),
                        "is_trade_setup": "false",
                    },
                )
            )
    return tuple(events)


def detect_order_blocks(
    candles: list[AnalysisCandle], events: tuple[TechnicalEvent, ...], lookback: int = 10
) -> tuple[PriceZone, ...]:
    zones: list[PriceZone] = []
    for event in events:
        if event.kind != "BOS":
            continue
        index = next((i for i, candle in enumerate(candles) if candle.id == event.candle_id), None)
        if index is None:
            continue
        prior = candles[max(0, index - lookback) : index]
        opposing = [
            candle
            for candle in prior
            if (
                candle.close < candle.open
                if event.direction == "BULLISH"
                else candle.close > candle.open
            )
        ]
        if not opposing:
            continue
        origin = opposing[-1]
        zones.append(
            PriceZone(
                f"ob-{event.direction.lower()}-{origin.id}-{event.id}",
                "BULLISH_ORDER_BLOCK" if event.direction == "BULLISH" else "BEARISH_ORDER_BLOCK",
                origin.low,
                origin.high,
                event.timestamp,
                (origin.id, event.candle_id),
                "OPEN",
                {
                    "operational_definition": "last opposing candle before confirmed close-based BOS",
                    "origin_timestamp": origin.timestamp.isoformat(),
                    "detection_timestamp": event.timestamp.isoformat(),
                    "institutional_order_claim": "none",
                },
            )
        )
    return tuple(zones)


def detect_support_resistance(
    swings: tuple[SwingPoint, ...], tolerance: Decimal
) -> tuple[PriceZone, ...]:
    """Cluster confirmed swing prices; touch count is evidence, not a probability."""
    if tolerance < 0:
        raise ValueError("support/resistance tolerance must be non-negative")
    zones: list[PriceZone] = []
    for kind in ("LOW", "HIGH"):
        candidates = [point for point in swings if point.kind == kind]
        consumed: set[str] = set()
        for index, first in enumerate(candidates):
            if first.id in consumed:
                continue
            group = [first]
            for other in candidates[index + 1 :]:
                if other.id not in consumed and abs(other.price - first.price) <= tolerance:
                    group.append(other)
            if len(group) < 2:
                continue
            consumed.update(point.id for point in group)
            lower = min(point.price for point in group)
            upper = max(point.price for point in group)
            zones.append(
                PriceZone(
                    f"sr-{kind.lower()}-{group[0].id}",
                    "SUPPORT" if kind == "LOW" else "RESISTANCE",
                    lower,
                    upper,
                    group[0].pivot_timestamp,
                    tuple(point.candle_id for point in group),
                    "OPEN",
                    {
                        "touches": str(len(group)),
                        "tolerance": str(tolerance),
                        "strength_is_probability": "false",
                    },
                )
            )
    return tuple(zones)
