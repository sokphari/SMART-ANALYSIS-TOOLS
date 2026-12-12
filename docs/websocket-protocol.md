# WebSocket protocol v1

Endpoint: `/ws/v1/realtime` through Nginx. Authentication uses the same short-lived HttpOnly access cookie as the API. `Origin` must match configured frontend origins. Unauthenticated sockets close with 4401; disallowed origins close with 4403. Client frames are limited to 16 KiB and validated before dispatch.

Envelope:

```json
{"event":"system.heartbeat","version":1,"timestamp":"2026-12-08T00:00:00+00:00","data":{"status":"connected"}}
```

Implemented client event: `system.ping` responds with `system.pong`. Server `system.heartbeat` frames are emitted after 25 seconds without client frames. The client reconnects with capped exponential backoff and jitter and closes stale connections. Per-user channels use `smarttrade:ws:user:{uuid}` in Redis; publishers must authorize the user before publishing. Redis Pub/Sub is ephemeral; it is not an event archive.

Reserved (not implemented): `system.status`, `market.tick`, `market.candle`, `market.structure`, `analysis.updated`, `setup.created`, `setup.updated`, `setup.invalidated`, `connection.status`, `notification.created`. There are no simulated or live market events emitted by the backend in Phase 1.
