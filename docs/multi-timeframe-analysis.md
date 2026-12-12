# Multi-timeframe analysis

Default frames are H4 (major structure), H1 (structure/breaks), M15 (local observations). Every frame uses the same complete/verified/as-of gate. Alignment is BULLISH_ALIGNMENT, BEARISH_ALIGNMENT, MIXED, TRANSITIONING or INSUFFICIENT_DATA; disagreement is not coerced to a direction.

The database adapter supplies bounded datasets; session-aware freshness and unresolved-gap blocking are incomplete. The coordinator currently recalculates bounded history for each event rather than updating only an affected range.
