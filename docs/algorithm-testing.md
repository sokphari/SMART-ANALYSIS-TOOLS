# Algorithm testing

Backend tests use deterministic synthetic candles for pivot timing/ties, structure labels, FVG mitigation and gap breaks, indicator warm-up/reference values, and data/as-of eligibility. The PostgreSQL/Redis integration test verifies MT5 candle close/correction/history-sync outbox delivery through ARQ and manual/alias APIs; intentionally unverified fixture timestamps must produce `source=unavailable`.

Latest verified command result: backend suite with service integration enabled, 27 passed; Ruff passed. Frontend typecheck/lint passed and Vitest reports 2 passed. Reference-library validation, replay consistency, browser E2E, load/performance and full security review are pending. Do not interpret synthetic fixtures as live-broker verification.
