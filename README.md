# SmartTrade AI

Read-only trading analysis workspace. Phase 1 creates secure identity, settings, infrastructure and UI foundations. It does not connect to MT5, generate trading analysis or execute orders. UI candle fixtures are labelled **SIMULATED**; status shows MT5 disconnected, analysis unavailable and manual-only execution.

## Start locally

1. If `.env` does not exist, create it with `cp .env.example .env`; if it already exists, preserve it and merge only the required keys.
2. Generate a secret with `./scripts/generate-secret.sh` and set `JWT_SECRET_KEY` in `.env`.
3. Change the local `POSTGRES_PASSWORD` and keep `DATABASE_URL` in sync.
4. `make up` (Compose dev overlay, Nginx at `http://localhost:8080`).
5. Create the initial admin interactively: `docker compose -f compose.yaml -f compose.dev.yaml exec backend python -m scripts.create_admin`.

The one-shot init container migrates the database and idempotently seeds roles/permissions. API docs: `http://localhost:8080/api/v1/docs`; readiness: `http://localhost:8080/api/v1/ready`.

## Developer commands

`make up`, `make down`, `make build`, `make logs`, `make migrate`, `make seed`, `make test`, `make lint`, `make format`, `make health`, `make secret`. Equivalent app commands and local Python/Node workflows are in [development setup](docs/development-setup.md).

## Authentication

Registration creates TRADER users. No default password or public ADMIN role exists. Cookies are HttpOnly and refresh tokens are rotated; mutations require CSRF header verification. Auth/session state is persisted in PostgreSQL. Access requires a configured secret. Never commit `.env`.

## Services and data

Compose provides Nginx, Next.js, FastAPI, PostgreSQL, Redis and an ARQ worker. The API uses async SQLAlchemy/asyncpg and async Redis. Liveness indicates process health; readiness checks PostgreSQL and Redis. No OpenAI key or paid API is needed. Development costs are limited to local compute/storage; future host, market/calendar and optional AI costs are described in [project management](docs/project-management.md).

## Verification

- Backend: `cd backend && pytest`
- Frontend: `cd frontend && npm ci && npm run lint && npm run typecheck && npm test && npm run build`
- Browser UI: start frontend, then `cd frontend && npx playwright install chromium && npm run test:e2e`
- Compose: `cp .env.example .env && docker compose config --quiet`

Tests must be run before claiming Phase 1 complete. Check [Phase 1 acceptance record](docs/phases/phase-1-core-infrastructure.md) for current verified status. Python transitive dependencies are pinned in `backend/requirements.lock`; frontend dependencies are installed from `frontend/package-lock.json` with `npm ci`.

## Architecture and limits

Read [architecture](docs/architecture.md), [API contract](docs/api-design.md), [WebSocket protocol](docs/websocket-protocol.md), [security](docs/security.md), [database design](docs/database-design.md), [risk management](docs/risk-management.md) and [roadmap](docs/development-roadmap.md). Phase 2.0 requires explicit approval.
