# Development setup

## Prerequisites

Docker Engine with Compose v2, Git, Python 3.12 and Node.js 22 for optional local commands. Dockerized development requires no external market provider, OpenAI key, broker or paid service.

## Configure and start

```bash
test -f .env || cp .env.example .env
./scripts/generate-secret.sh
# paste the generated value into JWT_SECRET_KEY in .env
# replace POSTGRES_PASSWORD with a local-only strong password and update DATABASE_URL to match
make up
```

`make up` builds the app and starts Compose with `compose.dev.yaml`; PostgreSQL and Redis remain internal. Nginx listens on port 8080 by default (`NGINX_HTTP_PORT` can change it). The init service runs `alembic upgrade head` then the idempotent roles/permissions seed before API and worker start. Visit `http://localhost:8080`; API docs are at `http://localhost:8080/api/v1/docs`.

Create the initial administrator through a terminal prompt:

```bash
docker compose -f compose.yaml -f compose.dev.yaml exec backend python -m scripts.create_admin
```

Public registration creates a TRADER account after role seed. No default admin credentials exist.

## Commands

`make up`, `make down`, `make build`, `make logs`, `make migrate`, `make seed`, `make test`, `make lint`, `make format`, `make health`, `make secret`.

Production-like local stack without source mounts: `docker compose up -d --build`. Use `docker compose down` to stop; it preserves volumes. Do not run `down -v` against data you need.

## Manual development

Backend: `cd backend && python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.lock && alembic upgrade head && python -m scripts.seed && uvicorn app.main:app --reload`.
Frontend: `cd frontend && npm ci && npm run dev`. For same-origin cookies and WebSockets, prefer Compose with Nginx rather than direct frontend/API ports.

## Test and service behavior

Readiness returns 503 until both PostgreSQL and Redis accept connections. Liveness only reports process status. `MT5_ENABLED=false`, `MARKET_DATA_MODE=simulated`, `AI_ANALYSIS_ENABLED=false`, and `TRADING_EXECUTION_ENABLED=false` are explicit phase boundaries. Simulated values shown in the UI do not represent broker data.

Queue smoke test: `docker compose -f compose.yaml -f compose.dev.yaml exec backend python -m scripts.enqueue_test_job`; observe worker output with `make logs`.
