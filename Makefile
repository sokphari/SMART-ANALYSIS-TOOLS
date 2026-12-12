COMPOSE ?= docker compose
DEV_COMPOSE = $(COMPOSE) -f compose.yaml -f compose.dev.yaml

.PHONY: start up down build logs migrate seed test lint format health secret
up:
	$(DEV_COMPOSE) up -d --build

start:
	$(DEV_COMPOSE) up -d --wait

down:
	$(DEV_COMPOSE) down

build:
	$(COMPOSE) build

logs:
	$(DEV_COMPOSE) logs -f --tail=100

migrate:
	$(COMPOSE) run --rm init

seed:
	$(COMPOSE) run --rm backend python -m scripts.seed

test:
	$(COMPOSE) run --rm backend pytest
	cd frontend && npm test -- --run

lint:
	$(COMPOSE) run --rm backend ruff check --no-cache app migrations scripts tests
	cd frontend && npm run lint && npm run typecheck

format:
	$(COMPOSE) run --rm backend ruff format app migrations scripts tests
	cd frontend && npm run format

health:
	wget -qO- http://localhost:$${NGINX_HTTP_PORT:-8080}/api/v1/health
	wget -qO- http://localhost:$${NGINX_HTTP_PORT:-8080}/api/v1/ready

secret:
	./scripts/generate-secret.sh
