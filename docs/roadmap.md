# Development roadmap

Estimates are sequential elapsed weeks for a small team; dependencies are explicit and acceptance criteria are gates. Do not start a later phase until the prior gate is reviewed. Phase 2.0 needs explicit approval.

| Phase | Est. | Dependencies | Milestone and acceptance criteria |
|---|---:|---|---|
| 0.0 Planning and architecture | 1 week | None | Scope, architecture, risk, schema/API contracts, cost and schedule documented and reviewed. |
| 1.0 Initialization and core infrastructure | 1–2 weeks | 0.0 | Frontend/backend run locally; Compose starts Postgres/Redis; migrations execute; health/readiness work; test and lint/build baseline pass; simulated UI visibly labeled. |
| 2.0 MT5 integration bridge | 2–3 weeks | 1.0; broker/Windows host available | Read-only EA, authenticated heartbeat and batched tick/candle payloads, UTC/spec metadata; retry/replay and no order functions verified on demo account. |
| 3.0 Real-time market data engine | 2–3 weeks | 2.0 | Validated ingest, history and Redis snapshots, WebSocket delivery, stale/gap/out-of-order recovery verified with fixtures. |
| 4.0 Technical analysis and structure | 3–4 weeks | 3.0; algorithms approved | Independent closed-candle detectors with fixture tests, IDs, evidence and invalidation; no look-ahead in replay. |
| 5.0 Strategy and setup validation | 2–3 weeks | 4.0 | Versioned configurable rules emit WAIT/monitor/confirmed/blocked with evidence, freshness/spread/session/news gates. |
| 6.0 Risk management | 2 weeks | 1.0, 5.0; broker specs | Decimal-safe sizing and costs match broker contract fixtures; rejects over-budget minimum lot; documented loss caveats. |
| 7.0 AI market analysis | 1–2 weeks | 5.0, 6.0 | Schema-validated explanations from deterministic results; cache/budget/disable path tested; no trading authority. |
| 8.0 Professional live dashboard | 3–4 weeks | 3.0, 5.0, 6.0 | Chart overlays and panels consume actual API data; responsive/accessibility states and live/disconnected distinctions verified. |
| 9.0 Sessions and economic news | 2–3 weeks | 1.0, 5.0 | DST-aware sessions; provider freshness and unknown-risk behavior; exclusion rules fixture-tested. |
| 10.0 Journal and paper trading | 2–3 weeks | 5.0, 6.0, 8.0 | Manual trades separate from setups; replay paper fills reflect costs and preserve provenance. |
| 11.0 Backtesting and reports | 3–4 weeks | 4.0–6.0, 10.0 | No future candle access, costs/versioning, out-of-sample split; metrics reproducible and caveated. |
| 12.0 Telegram notifications | 1–2 weeks | 5.0, 9.0 | Deduplicated status/news/system alerts with versions and timestamps; no execution actions. |
| 13.0 Security, QA, production | 3–5 weeks | 1.0–12.0 | Threat review, auth/RBAC/rate limits, backups/restore, observability, load/recovery/security checks and deployment runbook pass. |

The original user brief orders some items differently; execution should follow technical dependencies, with independent Phase 9 work able to begin after Phase 1 if explicitly scheduled. Total is an estimate, not a commitment; vendor approvals, broker quirks, data quality and deployment targets can change it.
