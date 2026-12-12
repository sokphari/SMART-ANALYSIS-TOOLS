# Phase 2.0 — MT5 integration status

## Milestones and acceptance

| Milestone | Scope | Acceptance |
|---|---|---|
| 1. Ownership and credentials | Connection CRUD, one-time random keys, key hashing/rotation/revocation, request timestamp and per-key rate checks | An application user can access only owned connections; revoked/expired credentials fail closed |
| 2. Durable ingestion | Postgres migration, broker symbol/spec versions, candle upserts, event deduplication, optional account snapshots | Valid batches persist once; replay is idempotent; conflicting IDs fail |
| 3. Live delivery | Redis latest quote and heartbeat state; per-user WebSocket events; freshness status | The owner receives updates and other users cannot subscribe to them |
| 4. Terminal bridge | Read-only MQL5 EA, bounded timer work, quote/spec/candle/heartbeat collection, retries | MetaEditor compile and broker demo-terminal run |
| 5. User workflow | Connection management and one-time key display; live quote panel distinct from preview data | User can configure/revoke a connection and see actual feed freshness |
| 6. Release verification | Backend/frontend checks, migration, security review, terminal acceptance record | All checks pass and real-terminal limitations are documented |

## Implemented in this workspace

- Added owner-scoped connection management, credentials and bridge ingestion endpoints under `/api/v1`.
- Added migration `0003_mt5_bridge` and tables for connections, credentials, broker accounts, snapshots, symbols/spec versions, candles, checkpoints, heartbeats and idempotency records.
- Added Redis quote snapshots, rate limiting and per-user realtime events, plus market snapshot/candle/sync reads.
- Added the read-only EA source and supporting MQL5 includes.
- Added the MT5 connection settings page and a dashboard panel that consumes real broker snapshots while retaining the separate, explicitly simulated preview chart.
- Added CSRF protection to browser-side connection and credential mutations. Ingestion enforces HTTPS outside local development, uses per-key rate limits and request timestamps, and records quote freshness separately from heartbeat freshness.
- Candle batches are bounded to 500 records and report synchronization progress; broker times remain unverified until a timezone configuration can be trusted.

## Verification and remaining acceptance

- Alembic migration `0003_mt5_bridge` applied successfully to the local Postgres database.
- Backend: **16 passed** with Postgres and Redis integration checks enabled. Frontend: ESLint, TypeScript, Vitest (**2 passed**) and Next.js production build passed. The read-only EA source guard passed.
- MetaEditor compilation and demo-terminal acceptance remain pending because this environment has no MT5 terminal or MetaEditor. A real broker feed, production TLS termination and end-to-end reconnect behavior still need a terminal run. Collected trading sessions stay in broker server time; timezone/DST normalization remains unverified.
- EA candle history advances in bounded batches but keeps its offset only in process memory; terminal restarts begin with the newest batch again. Full history pagination beyond the configured target, server-side retention jobs, verified broker timezone/DST conversion, and operational monitoring remain acceptance work before production rollout.
- Scope intentionally stops at market data ingestion. There is no strategy analysis, position sizing, or order execution.
