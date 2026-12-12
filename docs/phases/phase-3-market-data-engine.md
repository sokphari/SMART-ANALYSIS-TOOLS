# Phase 3.0 — Real-Time Market Data Engine

## Milestones

| Milestone | Dependencies | Estimate | Deliverables | Acceptance |
|---|---|---:|---|---|
| 1. Quote and candle core | Phase 2 bridge, PostgreSQL, Redis | 3–5 days | Decimal quote normalization, latest-snapshot ordering, candle lifecycle and correction history | Invalid/older quotes rejected; closed candle protected; corrections auditable |
| 2. Owner-scoped read APIs and dashboard | Milestone 1, authenticated API and chart package | 3–5 days | Snapshot, history, coverage, quality, readiness APIs; single live chart | Owner isolation, bounded history, freshness and simulated/live distinction |
| 3. Synchronization and recovery | Bridge protocol change, broker sessions/timezone configuration | 5–8 days | Gap records, recovery task poll/ack/complete/fail, checkpoints and retries | Session-aware gaps and idempotent recovery verified against MT5 |
| 4. Durable events and workers | Existing ARQ and PostgreSQL | 4–7 days | Outbox, quality/gap jobs, retry and retention jobs | Restart-safe event delivery and observable failures |
| 5. Multi-timeframe chart and performance | Candle APIs and event replay | 4–7 days | Multi-chart layout, historical loading, realtime updates | Reconnect and chart behavior verified; benchmarks executed |
| 6. Release verification | All milestones and real MT5 terminal | 3–5 days | Security review, integration/load results, operational docs | Full acceptance checklist verified |

The estimates are planning ranges for one engineer and depend on broker timezone/session evidence. Current repository work completes portions of milestones 1 and 2 only.

## Scope, cost, and quality

The implementation reuses the modular FastAPI service, Postgres, Redis, ARQ, existing bridge authentication and Lightweight Charts. No provider or AI spend is needed. Quote history is disabled by default; candles are the durable history. Decimal prices, connection-scoped identity, bounded reads, freshness state, timestamp provenance and testable domain validation are quality gates. Storage sizing and performance remain unmeasured; no benchmark claims are made.

## Current implementation status

- Quote normalization and computed midpoint/spread use Decimal.
- Older/equal broker millisecond timestamps are prevented from replacing the cached latest snapshot.
- The sampled quote snapshot carries source, delivery mode, source timestamps and symbol precision.
- Candle lifecycle metadata, closed-bar protection, and a PostgreSQL correction history migration are implemented in source.
- Owner-scoped timeframe, latest quote, coverage, quality and readiness APIs are implemented.
- Historical queries are bounded and support broker-time cursor, closed-only, and verified-UTC `as_of` filtering.
- `/live-market` and `/settings/market-data` consume real API data. The dashboard overview remains explicitly simulated.
- Migrations and automated checks have not yet been run against the rebuilt stack in this milestone report.

## Acceptance status

- [x] Decimal-safe quote calculation primitives.
- [x] Quote spread consistency and stale ordering logic in ingestion.
- [x] Broker candle remains the authoritative OHLC source.
- [x] Late forming candle does not overwrite finalized bar.
- [x] Completed candle corrections are recorded.
- [x] Owner checks on new read APIs.
- [x] Bounded, closed-only, and verified-UTC as-of candle retrieval.
- [x] Simulated overview data remains labeled and separated from broker data.
- [ ] Migration execution and backend/frontend automated checks.
- [ ] Quote/candle integration tests against PostgreSQL, Redis and WebSocket.
- [ ] Gap detection aware of broker sessions, holidays and DST.
- [ ] Historical recovery task protocol and authorization.
- [ ] Durable transactional outbox and restart replay.
- [ ] WebSocket filtering, coalescing, sequence recovery and reconnect snapshot.
- [ ] Multi-timeframe chart layout and older-candle scroll loading.
- [ ] Retention jobs and dry-run behavior.
- [ ] Performance and load benchmarks.
- [ ] Real MT5 terminal/broker verification and synchronized timestamp acceptance.

Phase 3 remains **in progress**. No Phase 4 strategy or trading features are included.
