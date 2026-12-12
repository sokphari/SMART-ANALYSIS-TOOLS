# Phase 1 project management

## Scope

Included: async FastAPI foundation, validated configuration, async PostgreSQL/Redis connectivity, identity and preferences schema, cookie/JWT authentication and session rotation, role/permission seed, administrator CLI, audit records, health/readiness, request IDs and structured logs, authenticated WebSocket heartbeat/Pub/Sub foundation, Redis ARQ test worker, Nginx routing, responsive dashboard, login/register/profile/security pages, language/theme preferences, Docker development setup, CI and tests.

Excluded: broker integration, trading logic, live market data, real economic calendar, AI API key, backtesting, real setups, Telegram, order placement and production deployment.

## Milestones and dependencies

1. Repository and config audit — preserve prior scaffold, ignore `.env`, identify Git state. Acceptance: no source or credential discarded; blockers documented.
2. Backend runtime and data model — async DB/Redis lifecycle, migration, seed and health. Acceptance: migrations apply and services report readiness.
3. Auth and authorization — registration, login, rotation, logout, password change, roles, audit and secure admin initializer. Acceptance: tests cover invalid input, generic auth errors, rotation/revocation and CSRF.
4. Realtime and worker — cookie-auth WebSocket, heartbeat, per-user Redis Pub/Sub, ARQ no-op job. Acceptance: unauthorized connection denied, ping responds, worker executes an idempotent fixture.
5. Frontend and edge — auth/settings screens, protected data routes, responsive dashboard, locale/theme, Nginx. Acceptance: same-origin cookie auth and accessible UI smoke checks.
6. Integration/CI/docs — Compose migrations/readiness, lint/type/build/test and setup. Acceptance: `docker compose up -d --build` healthy and all CI checks pass.

## Schedule

Planning estimate: 2–3 weeks for one experienced engineer, including auth threat review and integration fixes. Milestones 2–5 can proceed serially after repository audit; integration/CI gates the phase. The phase remains open until its acceptance checklist is verified.

## Cost

PostgreSQL, Redis, FastAPI, Next.js, ARQ, Nginx, Docker and GitHub Actions are open source/free at this scale. Local Docker needs no paid cloud service or OpenAI key. Future spend can include a Windows MT5 host/VPS, production compute/storage/backups, market/calendar vendor, and optional AI calls; Phase 1 makes no external API requests.

## Quality

Strict TypeScript, Pydantic request validation, async DB/network APIs, transaction boundaries, generic auth responses, Argon2id, refresh hash storage, CSRF checks, rate limiting, request correlation, sanitized structured logs, migration discipline, dependency pins, lint/type/unit/e2e/infrastructure checks. Never mark a test or acceptance item passed unless executed.

## Git status

The workspace has an empty, unusable `.git` directory and no readable branch metadata, so no feature branch or commit was created. Existing files were preserved. `.env` was not inspected or modified; `.gitignore` excludes it.


## Phase 3 roadmap status

Phase 3.0 is in progress. The current source milestone provides Decimal quote normalization, out-of-order snapshot protection, candle lifecycle/correction tracking, owner-scoped market quality and readiness reads, and single-timeframe live-data pages. Gap recovery, durable outbox, session-aware synchronization, multi-chart history loading, performance benchmarks, and real MT5 verification remain open. See [Phase 3 market data engine](phases/phase-3-market-data-engine.md).


## Phase 4 roadmap status

Phase 4.0 is partially implemented: deterministic analysis, strict MT5/verified-UTC dataset retrieval, readiness/configuration/run/history APIs, PostgreSQL persistence, a transactional ARQ outbox and basic frontend overlays are present. Incremental correction replay, several advanced detector lifecycles, complete overlays/WebSocket contracts, and reference/replay/browser/performance/security acceptance remain open. Real MT5 timestamps are not verified. The complete sections 1–40 are available and their unchecked acceptance items are tracked in the Phase 4 report. See [Phase 4 technical analysis](phases/phase-4-technical-analysis.md).
