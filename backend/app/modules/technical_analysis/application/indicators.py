"""Dependency-free Decimal indicators with explicit warm-up behavior."""

from decimal import Decimal

from app.modules.technical_analysis.domain.models import AnalysisCandle, IndicatorValue


def ema(values: list[Decimal], period: int) -> list[Decimal | None]:
    if period < 1:
        raise ValueError("EMA period must be positive")
    result: list[Decimal | None] = [None] * len(values)
    if len(values) < period:
        return result
    seed = sum(values[:period], Decimal(0)) / period
    result[period - 1] = seed
    alpha = Decimal(2) / Decimal(period + 1)
    current = seed
    for index in range(period, len(values)):
        current = values[index] * alpha + current * (Decimal(1) - alpha)
        result[index] = current
    return result


def rsi(closes: list[Decimal], period: int = 14) -> list[Decimal | None]:
    if period < 2:
        raise ValueError("RSI period must be at least two")
    result: list[Decimal | None] = [None] * len(closes)
    if len(closes) <= period:
        return result
    changes = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [max(value, Decimal(0)) for value in changes]
    losses = [max(-value, Decimal(0)) for value in changes]
    avg_gain = sum(gains[:period], Decimal(0)) / period
    avg_loss = sum(losses[:period], Decimal(0)) / period

    def value(gain: Decimal, loss: Decimal) -> Decimal:
        if gain == 0 and loss == 0:
            return Decimal(50)
        if loss == 0:
            return Decimal(100)
        if gain == 0:
            return Decimal(0)
        relative = gain / loss
        return Decimal(100) - Decimal(100) / (Decimal(1) + relative)

    result[period] = value(avg_gain, avg_loss)
    for index in range(period + 1, len(closes)):
        change_index = index - 1
        avg_gain = (avg_gain * (period - 1) + gains[change_index]) / period
        avg_loss = (avg_loss * (period - 1) + losses[change_index]) / period
        result[index] = value(avg_gain, avg_loss)
    return result


def atr(candles: list[AnalysisCandle], period: int = 14) -> list[Decimal | None]:
    if period < 1:
        raise ValueError("ATR period must be positive")
    result: list[Decimal | None] = [None] * len(candles)
    if len(candles) < period:
        return result
    ranges: list[Decimal] = []
    previous_close: Decimal | None = None
    for candle in candles:
        tr = candle.high - candle.low
        if previous_close is not None:
            tr = max(tr, abs(candle.high - previous_close), abs(candle.low - previous_close))
        ranges.append(tr)
        previous_close = candle.close
    current = sum(ranges[:period], Decimal(0)) / period
    result[period - 1] = current
    for index in range(period, len(candles)):
        current = (current * (period - 1) + ranges[index]) / period
        result[index] = current
    return result


def indicator_values(
    candles: list[AnalysisCandle], ema_periods: tuple[int, ...], rsi_period: int, atr_period: int
) -> tuple[IndicatorValue, ...]:
    closes = [candle.close for candle in candles]
    output: list[IndicatorValue] = []
    for period in ema_periods:
        values = ema(closes, period)
        current = values[-1] if values else None
        output.append(
            IndicatorValue(
                f"EMA_{period}", period, current, "READY" if current is not None else "INSUFFICIENT"
            )
        )
    rsi_values = rsi(closes, rsi_period)
    rsi_current = rsi_values[-1] if rsi_values else None
    output.append(
        IndicatorValue(
            "RSI", rsi_period, rsi_current, "READY" if rsi_current is not None else "INSUFFICIENT"
        )
    )
    atr_values = atr(candles, atr_period)
    atr_current = atr_values[-1] if atr_values else None
    output.append(
        IndicatorValue(
            "ATR", atr_period, atr_current, "READY" if atr_current is not None else "INSUFFICIENT"
        )
    )
    return tuple(output)
