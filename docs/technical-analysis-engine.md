# Technical analysis engine — Phase 4

## Status

Phase 4 is partially implemented. The full supplied sections 1–40 were reviewed. The current system has a deterministic analysis core, strict MT5/verified-UTC dataset adapter, versioned persistence, owner-scoped APIs, a transactional event outbox/ARQ worker, a basic analysis dashboard, and active-zone boundary lines on the live chart. It does not meet all Phase 4 acceptance criteria.

No BUY/SELL recommendation, order operation, stop/target, position sizing or strategy decision is produced. Analysis runs on complete candles and uses as-of filtering. Test fixtures with unverified time do not count as real MT5 data.

## Detector rules (algorithm `0.1.0`)

See [Phase 4 status and acceptance matrix](phases/phase-4-technical-analysis.md) for the implementation boundary. Operational rules include right-most plateau pivots, close-confirmed breaks, separate ATR-body MSS, three-candle FVG with later-only mitigation, inferred equal-swing liquidity, wick-and-close-back sweeps, swing clustering for S/R, and a last-opposing-candle-before-BOS order-block heuristic. EMA seeds from an initial SMA; RSI and ATR use Wilder smoothing.

SMC terms are not universally standardized. These initial rules are deterministic price-pattern definitions, not claims about hidden orders or future profitability.

## Data and event lifecycle

Only complete MT5 candles marked `verified_utc` and closed by `as_of` are included. The dataset has a bounded lookback, deterministic digest and gap markers. Readiness counts verified closed candles per requested timeframe. Session-aware gap resolution and stale-source quality states remain incomplete.

The ingestion transaction writes analysis outbox events for candle close/correction. First history-sync completion and configuration updates also queue events. ARQ runs the bounded analysis, writes a checkpoint, preserves prior results and links the replacement run. Recovery claims stale worker events after five minutes. This is restart-tolerant analysis delivery; fine-grained WebSocket delivery is still Redis Pub/Sub and is not durable.

## APIs

Primary existing endpoints:

- `/api/v1/technical-analysis/config` (GET/PUT)
- `/api/v1/technical-analysis/readiness` (POST)
- `/api/v1/technical-analysis/run` (POST)
- `/api/v1/technical-analysis/latest` and `/history` (GET)
- `/api/v1/technical-analysis/{analysis_id}` (GET)

Phase 4 aliases under `/api/v1/analysis` include latest, history, multi-timeframe, recalculate, configuration, structure, swings, BOS, CHoCH, MSS, FVG, liquidity/sweeps, S/R, order blocks, indicators and candle patterns. These aliases filter the latest saved result; they are not a separate normalized event store.

## UI

Analysis workspaces: `/technical-analysis`, `/market-analysis`, `/settings/technical-analysis`. Live market: `/live-market`. Current UI supports connection/symbol selection, verified-bar readiness, basic per-connection detector settings, manual analysis and history, and active zone-boundary lines. Other overlay layers/toggles, indicator subcharts and detailed evidence panels remain open.

## Persistence and safety

Migration `0005_technical_analysis` adds configurations, runs and checkpoints. Migration `0006_analysis_event_outbox` adds an idempotent outbox and `supersedes_run_id`. Both are applied; current database head is `0006_analysis_event_outbox`. PostgreSQL is the durable result source. Redis handles manual rate limits and latest-result cache.

No automated trading route exists. The result includes `strategy_status: NOT_IMPLEMENTED` and `trade_execution_enabled: false`. An empty verified dataset is labeled `unavailable`, not `mt5`.

## Verification

- Backend with service integration: 27 passed.
- Ruff: passed.
- Frontend typecheck and lint: passed.
- Frontend unit tests: 2 passed.
- Real MT5 verification, browser E2E, replay-consistency, reference numerical validation, load tests, security review and performance benchmarks: pending.

## Remaining Phase 4 scope

Implement the unchecked criteria in the Phase 4 acceptance matrix, especially advanced zone lifecycle/state persistence, session-aware data-quality gates, incremental correction replay, complete WebSocket event contracts, full chart overlays/configuration controls and the requested replay/reference/performance/security tests. See `docs/analysis-event-contract.md`, `docs/repainting-prevention.md` and `docs/algorithm-testing.md` for implementation contracts and validation limits.
