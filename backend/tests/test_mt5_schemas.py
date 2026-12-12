from datetime import datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.modules.mt5.presentation.schemas import CandleIn, QuoteIn


def test_quote_rejects_inconsistent_spread():
    with pytest.raises(ValidationError):
        QuoteIn(symbol="XAUUSDc", bid="10", ask="10.2", last=None, tick_time_epoch=1, tick_time_msc=1000, tick_flags=0, volume=None, spread_price="0.1", spread_points="1", observed_at=datetime(2026, 1, 1))


def test_verified_quote_rejects_naive_timestamp():
    with pytest.raises(ValidationError):
        QuoteIn(symbol="XAUUSDc", bid="10", ask="10.2", last=None, tick_time_epoch=1, tick_time_msc=1000, tick_flags=0, volume=None, spread_price="0.2", spread_points="1", observed_at=datetime(2026, 1, 1), timestamp_quality="verified_utc")


def test_candle_preserves_unverified_broker_time():
    candle = CandleIn(symbol="XAUUSDc", timeframe="M15", broker_open_time=datetime(2026, 1, 1), open=Decimal("10"), high=Decimal("11"), low=Decimal("9"), close=Decimal("10.5"), tick_volume=1, observed_at=datetime(2026, 1, 1), is_complete=True)
    assert candle.timestamp_quality == "broker_time_unverified"
    assert candle.normalized_open_time_utc is None


def test_candle_rejects_invalid_ohlc():
    with pytest.raises(ValidationError):
        CandleIn(symbol="XAUUSDc", timeframe="M15", broker_open_time=datetime(2026, 1, 1), open=Decimal("10"), high=Decimal("9"), low=Decimal("8"), close=Decimal("10"), tick_volume=1, observed_at=datetime(2026, 1, 1), is_complete=True)
