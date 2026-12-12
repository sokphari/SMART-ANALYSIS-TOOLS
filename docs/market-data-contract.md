# Market data API contract (Phase 3 MVP)

## Quote snapshot

Quote snapshots are scoped to an owned broker connection. Prices are serialized as decimal strings. `mid_price` is descriptive only and must not be used as an execution price. `source=mt5` and `delivery_mode=snapshot` identify sampled bridge data. The bridge timestamp (`tick_time_msc`), observed timestamp, and backend receive timestamp are distinct. A snapshot with an older tick timestamp cannot replace a newer Redis quote.

## Candle history

`GET /api/v1/market/candles` requires `connection_id`, broker `symbol`, and `timeframe`; `limit` is bounded (default 500, configured maximum 5000). `before` is a broker-open-time cursor for loading an older page. `closed_only=true` excludes forming candles. `as_of` must be timezone-aware and further restricts results to verified UTC bars whose timeframe interval has closed by the cutoff. The response remains an array for Phase 2 client compatibility. Each row carries source timestamp quality, lifecycle status, revision number, completion flag, and source.

Candle timestamps from MT5 remain broker wall-clock time unless the bridge has a configured, verified UTC normalization. Consumers must not infer UTC for unverified values.

## Data quality and readiness

Quality separates market availability from data quality. Freshness thresholds are configurable. Readiness reports verified closed candle counts per requested timeframe and compares them to `MARKET_ANALYSIS_MIN_CLOSED_BARS`; it never denotes a valid trade setup. Missing symbol specs or owned connections fail closed.

## WebSocket events

Quote updates continue through the authenticated per-user `market.tick` event. Closed and corrected bars emit `market.candle.closed` and `market.candle.corrected` after persistence. The current event transport is transient; consumers must reload the REST snapshot/history after reconnect. Durable replay is not promised until an outbox is added.
