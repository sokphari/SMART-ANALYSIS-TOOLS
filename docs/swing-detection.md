# Swing detection

The initial detector uses `left_bars` preceding and `right_bars` following complete candles. A high candidate is at least as high as every left high and strictly higher than every right high; lows use the mirrored comparison. This selects the right-most point on a flat equal-price plateau. The candidate becomes confirmed only after every right-side candle closes. Pivot and confirmation timestamps are retained separately.

The current implementation does not yet distinguish internal/external pivots, enforce minimum distance, ATR filtering, symbol/timeframe metadata on each domain point, or persist swing rows independently.
