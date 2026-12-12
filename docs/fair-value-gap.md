# Fair value gaps

For three consecutive complete candles, bullish gap boundaries are `[C1.high, C3.low]` when `C3.low > C1.high`; bearish boundaries are `[C3.high, C1.low]` when `C3.high < C1.low`. The midpoint is the arithmetic mean. Gaps below the configured tick minimum are ignored. A marked interval gap breaks the formation sequence. Mitigation is evaluated only on candles after formation.

Current lifecycle statuses are OPEN, PARTIALLY_FILLED and FILLED. TOUCHED, INVALIDATED, EXPIRED and immutable lifecycle event records are not implemented.
