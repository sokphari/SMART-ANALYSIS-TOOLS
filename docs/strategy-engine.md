# Phase 5 strategy evaluation (initial integration)

## Status

This is a first, incomplete Phase 5 integration. It provides pure deterministic
evaluation over saved Phase 4 analysis, an authenticated manual evaluation API,
and durable evaluation/candidate snapshots. It does not satisfy the full Phase 5
acceptance list. Phase 4 itself remains incomplete; this module consumes the
available results and refuses to infer evidence the analysis result does not
preserve.

Only `source=mt5`, run-level `analysis_status=COMPLETED` and
`data_quality=VALID`, completed/valid H4, H1 and M15 datasets, and a fresh
symbol-specific cached quote with `timestamp_quality=verified_utc` pass the
candidate generation gate. The API checks both broker `observed_at` and server
`received_at` against `MARKET_QUOTE_STALE_SECONDS`. Simulated, unavailable,
incomplete, degraded, unverified-time or stale quote data returns `UNAVAILABLE`
and `BLOCKED`. The persisted analysis run must also be no more than
`STRATEGY_ANALYSIS_MAX_AGE_SECONDS` old (development default: 900 seconds);
missing or stale analysis timestamps are blocked.

## Rule outcomes and decisions

Rules are `PASS`, `FAIL`, `PENDING`, `UNKNOWN` or `NOT_APPLICABLE`. Missing data
never passes. A required rule failure cannot be overridden by a completion
score. The score in an evaluation is passed required rules divided by required
rules; it is explicitly not a probability of profit, win rate or accuracy.

An incomplete directional evaluation returns `WAIT`. `NO_SETUP` is reserved for
evaluations where both directions have hard required failures. Only all required
rules passing can produce a directional candidate. Even then, risk validation
remains `PENDING`, execution readiness is `NOT_READY`, all financial-level
fields are null and execution is disabled.

## Registered strategies and current rule coverage

All five Phase 5 strategy codes are registered at version 1. BOS + FVG is the
only strategy marked enabled by default in the registry; the current API does
not yet persist per-connection enablement/configuration versions.

| Strategy | Rules currently evaluated | Evidence gap that prevents unsafe confirmation |
|---|---|---|
| BOS + FVG Retest | H4 direction, H1 directional BOS, open directional FVG, later M15 candle pattern | Phase 4 does not link an FVG to its BOS displacement and does not emit a retest interaction event. Link and retest remain UNKNOWN/PENDING. |
| CHoCH Reversal | Prior opposing H4 structure, H1 CHoCH, later H1 BOS/MSS, M15 pattern | Explicit pullback/retest and protected-level lifecycle are not available; pullback remains PENDING. |
| Liquidity Sweep + MSS | H1 sweep direction, pre-existing liquidity zone timestamp, MSS chronology, M15 pattern | Requires a retracement event after MSS, which Phase 4 does not emit; retracement remains PENDING. |
| Trend Continuation | H4/H1 directional structure, M15 BOS/MSS, later directional candle-pattern event | The initial implementation does not model protected HL/LH or optional EMA/ATR/spread filters. |
| Support/Resistance Rejection | H4 direction, active H1 support/resistance zone, directional closed M15 pattern | The analysis does not link a candle interaction/rejection to a particular zone; interaction remains UNKNOWN. |

Phase 4 pattern and structure events are generated from eligible closed candles.
For the trend rule, the M15 candle-pattern timestamp must be later than the M15
structure event. The evaluator uses only the immutable saved analysis run and
its analysis timestamp; no current or future quote is joined to historical
evidence.

The current direction selector evaluates bullish and bearish rules
independently. If both directions satisfy every rule, it returns a neutral WAIT
with both rule sets rather than selecting one. No profitability, hidden liquidity
or institutional intent is inferred.

## API

- `GET /api/v1/strategies` — list registered version-1 strategies and defaults.
- `POST /api/v1/strategies/evaluate` — evaluate the latest saved analysis for an
  owned connection and symbol; body: `connection_id`, `symbol`, `strategy_code`.
- `GET /api/v1/strategies/{strategy_code}/evaluations?connection_id=...` —
  owner-scoped evaluation history.
- `GET /api/v1/setups?connection_id=...` — owner-scoped confirmed candidate
  history, with optional symbol/status filters and pagination.
- `GET /api/v1/setups/{id}` — owner-scoped candidate snapshot.

The POST requires the application's CSRF protection and is rate-limited through
Redis. A run and a verified fresh quote must exist for the selected connection
and symbol first. Evaluation
history is idempotent per analysis run, strategy code and strategy version.
`strategy.evaluation.completed` is published through the existing authenticated
user WebSocket channel after persistence. Event delivery is currently ephemeral,
not a durable strategy outbox. Candidate snapshots are created only for
`BUY_CANDIDATE` or `SELL_CANDIDATE` outcomes.

## Persistence and migration

Migration `0007_strategy_evaluations` adds `strategy_evaluations` and
`trading_setups`, both scoped to user, connection, symbol and source analysis.
Uniqueness constraints prevent duplicate evaluation/setup rows for one immutable
analysis version. This initial schema does not yet persist rule rows separately,
configuration versions, conflicts, lifecycle events, invalidation or expiration
transitions.

## Local verification and operation

Run the API against an owned connection/symbol with a saved analysis. With the
current quality gate, simulated data should return `UNAVAILABLE`; this is
expected and does not demonstrate live MT5 connectivity. To evaluate:

```bash
curl -X POST http://localhost:8080/api/v1/strategies/evaluate \
  -H 'Content-Type: application/json' \
  -H 'X-CSRF-Token: <csrf-token>' \
  --cookie 'smarttrade_access=<session-cookie>; smarttrade_csrf=<csrf-cookie>' \
  -d '{"connection_id":"<owned-connection-uuid>","symbol":"XAUUSDc","strategy_code":"BOS_FVG_RETEST"}'
```

The browser session is recommended so the existing authentication and CSRF
cookies are handled correctly. There are no order-placement routes.

## Remaining Phase 5 work

Configuration/version CRUD and per-connection enablement; separate strategy and
setup lifecycle event/rule/evidence tables; event-driven durable evaluation and
quote freshness monitoring; invalidation, expiration, conflict detection,
recovery and replay; Redis caching; richer WebSocket state events and recovery;
strategy/setup frontend pages and Khmer resources; complete integration,
security, replay, load and browser tests; and verified live MT5 acceptance are
not implemented. Phase 6 risk work must wait until these gates and Phase 4's
prerequisites have been reviewed.
