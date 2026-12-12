# Phase 1.0 acceptance record

Status: **implemented; acceptance remains open for browser and operator checks**.

## Verified

- Lockfile-based backend, worker and frontend images built successfully.
- `docker compose up -d` started PostgreSQL, Redis, API, worker, Next.js and Nginx. All six services reported running; the health checks for PostgreSQL, Redis, API and Nginx were healthy.
- Alembic reached `0002_identity_auth (head)`. The idempotent role/permission seed completed.
- Readiness through Nginx returned `ready`, with PostgreSQL and Redis both healthy. Nginx returned HTTP 200 for the frontend root and readiness route.
- Backend suite: **12 passed**, including live PostgreSQL/Redis readiness, PostgreSQL registration/session/refresh/logout/login, authenticated WebSocket heartbeat and ping/pong. One upstream Starlette/httpx deprecation warning remains.
- Ruff: passed.
- Frontend ESLint, TypeScript, Vitest (**2 passed**) and Next production build: passed.
- ARQ no-op smoke job completed with status `complete`.
- Dashboard data remains labelled simulated; MT5 is disconnected, trading analysis unavailable and execution manual-only.

## Still open

- Playwright browser tests have not been run; a browser binary is not installed in this environment.
- The interactive first-admin CLI has not been exercised, to avoid creating an administrator account without operator-provided identity and credentials.
- `pip-audit`, `npm audit`, GitHub Actions and a secret scan have not been run here.
- The host shell could not connect directly to the published container port from this sandbox. Docker reports Nginx published on port 8080, and routing was verified from inside the Nginx container.
- Git branch and commit workflow could not be used because the supplied `.git` directory is not a valid repository.

## Operational notes

- Host port 80 was already occupied, so Nginx defaults to port 8080 (`NGINX_HTTP_PORT` can override it). PostgreSQL and Redis have no host port mappings.
- The existing `.env` was left untouched. CORS parsing accepts either a JSON array or a comma-separated list.
- Docker builds exhausted the host root filesystem temporarily. Unused build cache was pruned; images, containers and volumes were preserved. The workspace itself resides on a separate data volume.
- No market analysis, MT5, AI or order execution has been implemented in this phase.

Phase 1.0 should only be marked complete after the browser tests, operator admin setup and dependency/secret scans have been completed in the target environment.
