# Project plan: scope, schedule, cost, quality

## Scope

The 13-phase product scope is detailed in [roadmap](roadmap.md). Phase 0.0 and Phase 1.0 establish architecture, project controls, containerized local services, backend and frontend foundations, configuration, health/readiness, migration and test scaffolding. No trade execution is in scope now or in the product brief. MT5 and all market-specific capabilities are future phases.

## Schedule assumptions

Planning estimates assume one experienced full-stack engineer, part-time product review, a Windows machine/VPS running MT5 for later bridge work, and no vendor procurement delay. Calendar duration includes integration and review; phases are sequential and acceptance-gated. See the roadmap for estimates and dependencies. Re-estimate after Phase 2 data-path proof.

## Cost controls

- Local Docker Compose is the default development environment; PostgreSQL, Redis, Python and frontend dependencies are open source.
- Do not call an LLM per tick. In future phases, deterministic event-driven analysis gates explanations; cache by material setup/structure change and support AI-disabled operation.
- MT5 requires a broker account/platform and an always-on compatible host; a Windows VPS may incur monthly hosting fees.
- Production hosting cost depends on region, uptime, data retention, throughput and backup requirements; obtain quotes after load targets are agreed.
- Calendar data may have free tiers or paid commercial terms; validate redistribution rights before selecting a provider.
- OpenAI costs depend on model, token volume and explanation frequency; enforce budgets and log usage before enabling.
- Telegram bot delivery is typically free at low volume but depends on Telegram availability and rate limits.

## Quality constraints

- No invented/live-looking market data. UI examples remain explicitly SIMULATED.
- Decimal-safe money and actual broker specifications before risk outputs.
- Closed-candle confirmation and as-of data boundaries before structural claims.
- Health and readiness are distinct; readiness checks dependencies. Neither means MT5 connected.
- Validate all bridge/API payloads, UTC timestamps, replay IDs, freshness and ordering before consuming data.
- Use structured logs without secrets/account credentials.
- Require reviewable migrations, deterministic fixtures and tests for financial rules before those phases pass acceptance.

## Phase 1 acceptance

See [roadmap](roadmap.md). Local UI and backend are independent and Docker-ready. PostgreSQL/Redis health checks, API health/readiness endpoints, WebSocket ping route, Alembic baseline, env template and basic backend tests are included. Authentication endpoints and full RBAC are not yet delivered; current auth module is only security primitives.
