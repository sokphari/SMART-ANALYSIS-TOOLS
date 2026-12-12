# Market data engine (Phase 3 MVP)

## Implemented processing path

The existing authenticated MT5 bridge remains the ingestion boundary. Broker snapshots are checked against the connection-owned symbol specification, normalized with `Decimal`, labeled as `snapshot`, written to an isolated Redis key per connection and symbol, and sent over the existing authenticated per-user realtime channel. The quote record keeps broker tick milliseconds and the bridge observation time separately. Repeated and older tick timestamps do not replace a newer quote snapshot. This is sampled snapshot delivery; it is not complete tick capture.

Broker OHLC candles remain authoritative. The candle identity remains `(connection_id, symbol_id, timeframe, broker_open_time)`. The new migration adds lifecycle status, revision number, source, and an audit table for material corrections. A forming update cannot reopen a closed candle. A changed completed candle stores its previous and corrected OHLCV values before updating the current row. Close and correction notifications are published only after the database commit through transient Redis Pub/Sub.

Historical reads retain the Phase 2 JSON array contract, enforce owner checks, are bounded, and accept a `before` cursor. `closed_only` filters forming bars. `as_of` requires a timezone-aware cutoff and only returns verified UTC candle timestamps that have closed by that cutoff. Unverified broker-local timestamps are excluded from that mode to avoid look-ahead claims.

## API additions

- `GET /api/v1/market/timeframes`
- `GET /api/v1/market/quotes/latest?connection_id=...&symbol=...`
- `GET /api/v1/market/coverage?connection_id=...&symbol=...`
- `GET /api/v1/market/quality?connection_id=...`
- `GET /api/v1/market/readiness?connection_id=...&symbol=...&timeframes=H4&timeframes=H1&timeframes=M15`
- Existing snapshot and candle routes now include normalized quote and candle lifecycle metadata.

Readiness indicates only whether verified candle coverage meets the configured bar threshold. It is not a strategy signal.

## Frontend

`/live-market` displays real broker quotes and candles from the selected connection using Lightweight Charts, and states when broker timestamps are unverified. It polls candle history and quote quality because the current Phase 2 candle WebSocket notification carries a count rather than candle payloads. `/settings/market-data` shows connection freshness, quality, coverage checkpoints, and verified closed-bar readiness. The overview’s illustrative chart and quote strip remain visibly simulated.

## Storage, retention, and cost

Sampled quote history remains disabled; only the latest quote snapshot is cached with the configured TTL. Historical candles remain in PostgreSQL and use the existing connection-scoped composite index. Revision rows are written only when completed candle values materially change. No external market-data provider or AI API is required. Storage growth depends primarily on the number of enabled symbols, timeframes, candle history depth, and corrections; no benchmark or fixed growth estimate has been measured yet. Retention jobs, dry-run deletion, and workload benchmarks remain open work.

## Known limitations

- Real MetaTrader terminal and broker data have not been verified in this development environment. Synthetic dashboard fixtures remain separate and labeled.
- Broker timestamps stay unverified unless the bridge provides trusted UTC normalization. Broker session and daylight-saving calendars are not inferred.
- Candle correction history is durable in PostgreSQL, but notifications use transient Pub/Sub; a transactional outbox is not implemented yet.
- Missing-interval detection, broker-session-aware gap classification, recovery task polling, historical backfill coordination, durable event outbox, worker quality jobs, and cache warming are not implemented in this milestone.
- WebSocket clients receive quote updates through the existing authenticated user channel. Symbol/timeframe subscription filters, snapshot-version replay, and backpressure coalescing are open work.
- The chart currently supports a single selected timeframe and bounded initial history. Multi-chart layouts, scroll-triggered older-page loading, fullscreen, and history correction replay remain open work.
- No technical analysis, strategy, risk calculation, recommendations, AI analysis, or trading execution is implemented.

## Verification

See `phases/phase-3-market-data-engine.md` for the acceptance status. Do not treat the phase as complete until its remaining integration, recovery, performance, security, and external MT5 checks are recorded.
