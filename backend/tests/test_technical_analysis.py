from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.modules.technical_analysis.application.detectors import (
    classify_structure,
    detect_fvgs,
    detect_swings,
)
from app.modules.technical_analysis.application.engine import analyze_timeframe
from app.modules.technical_analysis.application.indicators import atr, ema, rsi
from app.modules.technical_analysis.domain.models import AnalysisCandle, AnalysisConfig, SwingPoint


def candles(rows, *, start=None, quality="verified_utc"):
    start = start or datetime(2026, 1, 5, tzinfo=timezone.utc)
    result = []
    for index, (open_, high, low, close) in enumerate(rows):
        result.append(
            AnalysisCandle(
                str(index),
                start + timedelta(minutes=index),
                Decimal(str(open_)),
                Decimal(str(high)),
                Decimal(str(low)),
                Decimal(str(close)),
                timestamp_quality=quality,
            )
        )
    return result


def test_swing_confirmation_waits_for_right_bars_and_latest_equal_pivot_wins():
    data = candles([(2, 2, 1, 2), (2, 5, 2, 4), (4, 5, 3, 4), (3, 4, 2, 3)])
    config = AnalysisConfig(swing_left_bars=1, swing_right_bars=1)
    swings = detect_swings(data, config)
    highs = [point for point in swings if point.kind == "HIGH"]
    assert len(highs) == 1
    assert highs[0].pivot_index == 2
    assert highs[0].confirmation_index == 3
    assert highs[0].confirmation_timestamp == data[3].timestamp


def test_structure_classification_uses_confirmed_swing_sequences():
    t = datetime(2026, 1, 1, tzinfo=timezone.utc)
    swings = (
        SwingPoint("h1", "HIGH", "c1", 1, t, Decimal("10"), 2, t),
        SwingPoint("l1", "LOW", "c2", 2, t, Decimal("5"), 3, t),
        SwingPoint("h2", "HIGH", "c3", 3, t, Decimal("12"), 4, t),
        SwingPoint("l2", "LOW", "c4", 4, t, Decimal("7"), 5, t),
    )
    state, labels = classify_structure(swings)
    assert state == "BULLISH"
    assert [point.label for point in labels] == ["HH", "HL"]


def test_fvg_does_not_mitigate_on_creation_bar_but_tracks_later_fill():
    base = [(9, 10, 8, 9), (10, 10.5, 9, 10), (11, 12, 11, 11.5)]
    open_zone = detect_fvgs(candles(base), Decimal("0.1"), AnalysisConfig(minimum_fvg_ticks=1))
    assert len(open_zone) == 1 and open_zone[0].status == "OPEN"
    partial = detect_fvgs(
        candles(base + [(11.5, 11.8, 10.5, 11)]), Decimal("0.1"), AnalysisConfig()
    )
    assert partial[0].status == "PARTIALLY_FILLED"
    filled = detect_fvgs(candles(base + [(11.5, 11.8, 9.8, 10)]), Decimal("0.1"), AnalysisConfig())
    assert filled[0].status == "FILLED"


def test_fvg_does_not_span_marked_data_gap():
    data = candles([(9, 10, 8, 9), (10, 10.5, 9, 10), (11, 12, 11, 11.5)])
    data[2] = replace(data[2], gap_from_previous=True)
    assert detect_fvgs(data, Decimal("0.1"), AnalysisConfig()) == ()


def test_ema_rsi_and_atr_have_explicit_warmup_and_known_values():
    values = [Decimal("1"), Decimal("2"), Decimal("3")]
    assert ema(values, 2) == [None, Decimal("1.5"), Decimal("2.5")]
    assert rsi(values, 2)[-1] == Decimal("100")
    assert rsi([Decimal("3"), Decimal("2"), Decimal("1")], 2)[-1] == Decimal("0")
    assert rsi([Decimal("2"), Decimal("2"), Decimal("2")], 2)[-1] == Decimal("50")
    data = candles([(10, 12, 9, 11), (11, 13, 10, 12)])
    assert atr(data, 2)[-1] == Decimal("3")
    assert ema(values, 4) == [None, None, None]


def test_timeframe_analysis_excludes_unverified_and_not_yet_closed_candles():
    start = datetime(2026, 1, 5, 10, tzinfo=timezone.utc)
    data = candles([(10, 11, 9, 10), (10, 12, 9, 11), (11, 13, 10, 12)], start=start)
    unverified = AnalysisCandle(
        "unverified",
        start + timedelta(minutes=3),
        Decimal("12"),
        Decimal("13"),
        Decimal("11"),
        Decimal("12"),
        timestamp_quality="broker_time_unverified",
    )
    future = AnalysisCandle(
        "future",
        start + timedelta(minutes=4),
        Decimal("12"),
        Decimal("13"),
        Decimal("11"),
        Decimal("12"),
    )
    result = analyze_timeframe(
        "M1",
        data + [unverified, future],
        point_size=Decimal("0.01"),
        config=AnalysisConfig(
            swing_left_bars=1, swing_right_bars=1, ema_periods=(2,), rsi_period=2, atr_period=2
        ),
        as_of=start + timedelta(minutes=4),
        minimum_bars=1,
    )
    assert result.candles_analyzed == 3
    assert all(point.pivot_index < 3 for point in result.swings)
    assert result.analysis_status == "INSUFFICIENT_DATA"


def test_candle_and_config_reject_invalid_values():
    with pytest.raises(ValueError, match="invalid OHLC"):
        AnalysisCandle(
            "bad",
            datetime.now(timezone.utc),
            Decimal("10"),
            Decimal("9"),
            Decimal("8"),
            Decimal("11"),
        )
    with pytest.raises(ValueError, match="swing windows"):
        AnalysisConfig(swing_left_bars=0)
