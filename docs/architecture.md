# SmartTrade AI architecture

## Phase 1 boundary

Phase 1 establishes identity, configuration, persistence, real-time transport and UI foundations. It does not ingest broker data, analyze markets, recommend setups, use an AI service or execute trades. Displayed chart candles and price examples are deterministic UI fixtures labelled **SIMULATED** and never enter backend calculations. The dashboard states **MT5: NOT CONNECTED**, **Trading Analysis: NOT AVAILABLE**, and **Trading Execution: MANUAL ONLY**.

## Monorepo layout

- `backend/app/core`: validated configuration, async SQLAlchemy/Redis lifecycle, auth crypto, errors, logging and request middleware.
- `backend/app/modules`: auth, users, settings and realtime. HTTP routes call application/service functions and model/repository concerns remain in modules.
- `backend/app/workers`: ARQ worker settings and a no-op test job.
- `backend/migrations`: Alembic history; only identity and preference tables exist.
- `frontend/app`: Next App Router screens; `providers`, `hooks` and `lib` contain shared client behavior.
- `infrastructure/nginx`: single entry point for frontend, versioned REST and WebSocket traffic.
- `compose.yaml`: local stack; `compose.dev.yaml` enables source mounts and hot reload.

## Runtime flow

Nginx routes browser requests to Next.js, `/api/` to FastAPI and `/ws/` to FastAPI WebSockets. FastAPI uses async SQLAlchemy with PostgreSQL for durable identity/session/audit state, and async Redis for expiring login rate counters, cache foundation, worker queue and per-user WebSocket Pub/Sub. Worker jobs are independent of HTTP handlers. PostgreSQL and Redis are private to the Compose network.

## Authentication boundary

Passwords are Argon2id hashes. Access JWTs and opaque rotating refresh tokens are HttpOnly, SameSite=Strict cookies; raw refresh values are not stored. A separate CSRF cookie is echoed in `X-CSRF-Token` for state-changing cookie-authenticated routes. Refresh-token reuse revokes the token family. WebSocket authentication reads the access cookie and confirms the persisted session and active user. Backend authorization remains authoritative; browser route checks only improve navigation.

## Deferred

External identity/verification, production key rotation, formal permission policy, email delivery, broker secrets, market ingestion, data retention/partitioning, chart-backed broker candles and production TLS termination are not Phase 1 features. Auth uses simple service functions rather than empty Clean Architecture folders; market domain layers will be introduced with their business rules.
