from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.modules.market_data.domain import candle_is_closed, normalize_quote, validate_candle


def test_quote_uses_decimal_mid_and_spread_points():
    quote = normalize_quote(bid=Decimal("3750.17"), ask=Decimal("3750.42"), point_size=Decimal("0.01"), claimed_spread=Decimal("0.25"), claimed_points=Decimal("25"))
    assert quote.mid_price == Decimal("3750.295")
    assert quote.spread_points == Decimal("25")


def test_quote_rejects_inconsistent_or_negative_spread():
    with pytest.raises(ValueError, match="ask must not be below bid"):
        normalize_quote(bid=Decimal("1.1"), ask=Decimal("1.0"), point_size=Decimal("0.01"))
    with pytest.raises(ValueError, match="spread price"):
        normalize_quote(bid=Decimal("1.0"), ask=Decimal("1.1"), point_size=Decimal("0.01"), claimed_spread=Decimal("0.2"))


def test_candle_ohlc_and_volume_validation():
    validate_candle(open_price=Decimal("10"), high=Decimal("12"), low=Decimal("9"), close=Decimal("11"), tick_volume=0)
    with pytest.raises(ValueError, match="invalid OHLC"):
        validate_candle(open_price=Decimal("10"), high=Decimal("9"), low=Decimal("8"), close=Decimal("11"), tick_volume=1)
    with pytest.raises(ValueError, match="non-negative"):
        validate_candle(open_price=Decimal("10"), high=Decimal("12"), low=Decimal("9"), close=Decimal("11"), tick_volume=-1)


def test_as_of_excludes_incomplete_and_future_candles():
    opened = datetime(2026, 12, 8, 8, tzinfo=timezone.utc)
    assert not candle_is_closed(is_complete=True, timestamp_quality="verified_utc", normalized_open_time_utc=opened, timeframe="H4", as_of=datetime(2026, 12, 8, 10, 30, tzinfo=timezone.utc))
    assert candle_is_closed(is_complete=True, timestamp_quality="verified_utc", normalized_open_time_utc=opened, timeframe="H1", as_of=datetime(2026, 12, 8, 10, 30, tzinfo=timezone.utc))
    assert not candle_is_closed(is_complete=False, timestamp_quality="verified_utc", normalized_open_time_utc=opened, timeframe="H1", as_of=datetime(2026, 12, 8, 10, 30, tzinfo=timezone.utc))
    assert not candle_is_closed(is_complete=True, timestamp_quality="broker_time_unverified", normalized_open_time_utc=opened, timeframe="H1", as_of=datetime(2026, 12, 8, 10, 30, tzinfo=timezone.utc))
