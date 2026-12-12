# Phase 4.0 — Technical Analysis & Market Structure Engine

## Scope and current status

The complete supplied specification (sections 1–40) has now been reviewed. Phase 4 is **in progress, not complete**. This phase produces technical observations only: no confirmed BUY/SELL recommendations, executable trade signals, position sizing, or broker operations.

The recovered source is `/media/phari/DATA1/system-anlysis-tranding`; it has no Git metadata, so no branch or commit could be created. Phase 3 is still partial. The running MT5 bridge has not supplied verified UTC candles in this verification session.

## Milestones

| Milestone | Deliverables | Status |
|---|---|---|
| 1. Deterministic detectors | Swings, structure observations, BOS/CHoCH/MSS, FVG, zones, patterns and indicators | Core done; advanced lifecycle rules and reference validation remain |
| 2. Data/readiness gate | Bounded closed verified-UTC MT5 datasets and H4/H1/M15 readiness | Implemented for stored candles; stale/gap/session-aware quality remains incomplete |
| 3. Persistence and event processing | Config/run history, durable outbox, ARQ worker and checkpoints | Basic close/correction/history-sync/config triggers implemented; incremental replay and durable WebSocket delivery remain |
| 4. API and dashboard | Owner-scoped endpoints, analysis workspace and chart overlays | Basic UI and compatible REST routes implemented; full overlays and evidence UX remain |
| 5. Validation and release | Reference, replay, performance, security and real broker acceptance | Incomplete |

No new paid service, AI key, or runtime numerical library was added.

## Delivered implementation

- `backend/app/modules/technical_analysis/` contains the deterministic Decimal-based analysis engine, versioned configuration, strict candle adapter, persistence models, API routers and shared analysis service.
- The adapter accepts only completed `data_source=mt5` candles with `timestamp_quality=verified_utc`, and excludes candles not closed by the requested `as_of`. Input length is bounded and gaps are marked.
- PostgreSQL migrations `0005_technical_analysis` and `0006_analysis_event_outbox` provide versioned settings, saved runs, checkpoints, superseded-run references and transactional/idempotent analysis outbox rows. Database head is `0006_analysis_event_outbox`.
- ARQ consumes durable events for candle close/correction, first history synchronization completion and configuration changes. Per connection/symbol locking, retry limits, stale-claim recovery and checkpoint writes are implemented. Analysis currently replays the bounded dataset rather than incrementally calculating only affected ranges.
- Manual and event-triggered analysis share the same persistence service. Saved results retain dataset digests and version metadata; corrected runs link to the prior run.
- Authenticated WebSocket notifications currently include `analysis.started`, `analysis.completed` and `analysis.failed` for worker runs; manual runs publish completion. Fine-grained detector lifecycle topics and durable delivery are not implemented.
- Existing `/technical-analysis` endpoints are retained. `/api/v1/analysis` aliases expose latest/history/multi-timeframe/recalculate/configuration and filtered structure/event/zone/indicator views.
- `/technical-analysis`, `/market-analysis`, and `/settings/technical-analysis` expose the current workspace. `/live-market` displays active zone boundaries from the latest saved MT5 result.
- The event integration test exercises close, correction and history-sync outbox delivery through ARQ. Its unverified fixture candles result in `source=unavailable`, confirming the live-data gate is not bypassed.

## Implemented algorithm definitions

- **Swings:** configurable pivot left/right bars. A pivot is confirmed only when all right bars close. Equal plateaus choose the right-most qualifying pivot. Original and confirmation times are separate.
- **Structure:** successive confirmed highs/lows receive HH/LH/EQH and HL/LL/EQL labels. Trend requires agreeing latest high/low labels; otherwise the result is transitioning, ranging or unknown under the documented rules.
- **BOS/CHoCH:** completed candle close through a previously confirmed swing level; wick-only touches do not qualify. A reference level is emitted once within a calculation. CHoCH is a possible transition, not a reversal guarantee.
- **MSS:** separate event when a CHoCH break candle body meets the configured ATR multiple. A preceding sweep is not required by this initial rule.
- **FVG:** three complete candles, broker tick threshold, marked gap skip, later-candle mitigation only; current lifecycle is limited to OPEN/PARTIALLY_FILLED/FILLED.
- **Liquidity:** equal confirmed swings are inferred zones; sweeps use wick-through/close-back. No hidden order-book liquidity claim is made.
- **Support/resistance:** swing-price clustering; touch count is evidence, not a win probability.
- **Order blocks:** last opposing candle in a bounded ten-bar search before close-confirmed BOS; a heuristic, not evidence of institutional orders.
- **Candles:** deterministic engulfing, hammer, shooting-star, pin-bar, doji, inside/outside and momentum observations.
- **EMA/RSI/ATR:** Decimal calculations; EMA seeds from SMA, RSI and ATR use Wilder smoothing, with explicit warm-up nulls.
- **Multi-timeframe:** H4/H1/M15 default, with mixed or insufficient alignment preserved rather than forced direction.

## Verification performed

- Backend suite with PostgreSQL/Redis integration enabled: **27 passed**.
- Ruff: passed.
- Frontend TypeScript check: passed.
- Frontend ESLint: passed.
- Frontend unit suite: **2 passed**.
- Integration verification covers owner-scoped manual run/history, API aliases, event outbox delivery, correction history and unavailable-source labeling.
- Migration applied successfully through `0006_analysis_event_outbox`.
- API OpenAPI and analysis page returned HTTP 200 on the source-mounted stack.
- Real MT5, browser end-to-end, reference-library numerical validation, sequential replay comparison, load/performance benchmark and full security review were not performed.

## Acceptance checklist against sections 1–40

- [x] Deterministic pivot confirmation and tie-breaking.
- [x] Basic HH/HL/LH/LL structure classification and documented BOS/CHoCH/MSS rules.
- [x] Basic bullish/bearish FVG formation and later mitigation.
- [x] Basic inferred liquidity, sweep, S/R, order-block and candle-pattern observations.
- [x] EMA/RSI/ATR calculation and warm-up fixture tests.
- [x] H4/H1/M15 coordination and conflict/insufficient alignment.
- [x] Strict source/timestamp/completion/as-of filtering and minimum-bar readiness count.
- [x] Versioned configuration and result persistence, history and owner-scoped reads.
- [x] Durable database outbox for candle close/correction, sync-complete and configuration updates; ARQ processing tested.
- [x] Revisions preserve old runs and link a new run to the analysis it supersedes.
- [x] Basic Redis rate limit/latest cache and authenticated analysis notifications.
- [x] Basic frontend analysis, config, history and active zone boundary overlay.
- [x] No trade execution or BUY/SELL output.
- [ ] Protected/internal/external swing lifecycle, structure state machine/history, persistent broken-level tracking and duplicate prevention across runs.
- [ ] FVG TOUCHED/INVALIDATED/EXPIRED lifecycle and immutable zone-event records.
- [ ] Previous day/week/session liquidity, reliable session boundaries, configurable sweep age/rejection/follow-through and breakout distinction.
- [ ] S/R ATR clustering, breakout/retest/expiration; configurable order-block body/range, displacement and lifecycle.
- [ ] Configurable candle pattern thresholds and zero-range fixture coverage.
- [ ] Full data-quality gate statuses COMPLETED/PARTIAL/BLOCKED/FAILED/INSUFFICIENT_DATA, stale marking and critical-gap handling.
- [ ] Full REST query/date/status filters and all acceptance-focused endpoint behavior/security tests.
- [ ] Durable fine-grained WebSocket detector events, authorized subscriptions, deduplication and restart-safe event delivery.
- [ ] Incremental analysis, correction-range recomputation, superseded event identities, and sequential-vs-replay consistency test.
- [ ] Full dashboard overview, independent overlay toggles, swing/BOS/CHoCH/MSS markers, FVG rectangles, EMA series, RSI/ATR panels, evidence viewer and Khmer templates.
- [ ] Complete settings UI, all detector/timeframe preferences, all environment controls and startup validation for every setting.
- [ ] Reference-value, integration/restart, browser, responsiveness, load and security acceptance tests.
- [ ] Measured CPU/memory/runtime benchmarks.
- [ ] Real MT5/live market verification.

The full Phase 4 specification is present now; the remaining items above come from its explicit sections 7–40 and are not blocked by missing text. Phase 5 must not start until these acceptance gaps are addressed or explicitly descoped.

## Try the current implementation

Open `http://localhost:8080`, sign in, select **Live market → Technical analysis**, choose an MT5 connection and symbol, and check readiness. Analysis requires at least 200 verified closed candles for each selected timeframe. If readiness is not READY, verify EA history delivery and broker timestamp normalization first. Run analysis only after readiness is ready; then return to Live market for saved active zone boundaries. A ready dataset or detected observation is not a trade setup.
