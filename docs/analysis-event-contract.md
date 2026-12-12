# Analysis event contract

Market candle close/correction and initial synchronization completion are written to `analysis_event_outbox` in the same transaction as candle/checkpoint writes. Configuration updates enqueue a per-symbol trigger. A unique SHA-256 event key prevents duplicate source events. The ARQ worker claims pending rows with `FOR UPDATE SKIP LOCKED`, uses a Redis connection/symbol lock, retries with bounded attempts, reclaims processing claims older than five minutes, persists the result/checkpoint and emits started/completed/failed user events.

Worker result events carry event/connection/symbol/timeframe/timestamp/schema/algorithm/source fields. Fine-grained structure/FVG/zone events, durable WebSocket delivery, event-level outbox for notifications, and all history/gap/readiness triggers remain incomplete. Redis Pub/Sub can lose notifications while disconnected; PostgreSQL run history remains durable.
