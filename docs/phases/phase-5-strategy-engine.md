# Phase 5.0 — Strategy and Trading Setup Validation

## Status: in progress, initial integration only

No prior phase is represented as complete by this status. Phase 4's detector
core and persistence exist, but its own acceptance checklist remains partial,
and no verified live MT5 session has been established here.

## Milestones and dependencies

| Milestone | Dependency | Acceptance gate | State |
|---|---|---|---|
| 1. Inspect prerequisites and rule contract | Phase 4 interfaces | Preserve source, closed-candle timestamps, analysis run/version references, data-quality blocking | Completed for inspected interfaces; Phase 4 gaps remain |
| 2. Pure strategy evaluators | Milestone 1 | Five deterministic registered strategies; PASS/FAIL/PENDING/UNKNOWN; chronology and safety tests | Initial rule coverage implemented; four strategies retain explicit evidence gaps |
| 3. Durable API and candidate snapshots | Milestone 2 | Auth, CSRF, ownership, rate limit, idempotent results, additive migration | Initial manual-evaluation endpoints and snapshot tables implemented |
| 4. Full configuration and lifecycle | Milestone 3 | Immutable configuration versions, rule/evidence/event audit, invalidation, expiry, recovery, conflicts | Not implemented |
| 5. Event processing, cache and real-time UI | Milestone 4 | Durable deduplicated event flow, freshness handling, reconnect state, accessible dashboard | Not implemented |
| 6. Replay, security and live verification | Milestones 1–5 | Chronological replay, adversarial ownership/data tests, measured workload, actual MT5 acceptance | Not implemented |

## Scope, schedule and cost

The supplied estimate is 2–3 weeks for the complete phase, excluding prerequisite
Phase 4 completion and broker verification. This first code slice does not
change that estimate or claim completion. It reuses PostgreSQL, Redis, FastAPI,
the existing analysis result and authenticated WebSocket infrastructure; no
external services, paid APIs, AI explanations or broker execution code are
introduced.

## Quality and safety

The engine is a pure function over a saved analysis result. It gates all
candidate decisions on valid completed MT5 H4/H1/M15 analysis. Missing or
unlinked evidence is UNKNOWN/PENDING; technical confirmation keeps risk
validation pending and execution not ready. Entry, stop, target, position size
and order execution are absent. Rule completion is not profitability evidence.

## Test status

See [strategy-engine.md](../strategy-engine.md) for exact implemented rules and
gaps. Tests in `backend/tests/test_strategy_engine.py` exercise registration,
source gating, missing retest association, event chronology, and bullish/bearish
trend candidates. Full integration and replay acceptance remain pending.
