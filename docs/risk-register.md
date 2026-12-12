# Risk register

| Risk | Impact | Control / owner gate |
|---|---|---|
| Broker symbol/spec differences (including cent accounts) | Incorrect sizing or rejected data | Ingest per-symbol tick/contract/volume fields; validate demo fixtures per broker before risk phase. Never infer contract size from XAUUSD name. |
| Stale, missing, duplicate or out-of-order market events | False setup or chart state | UTC source timestamps, idempotency keys, sequence/time ordering, stale thresholds, gap recovery; block confirmation on poor quality. |
| Look-ahead or repainting in detectors/backtests | Misleading historical results | Closed candles for structural events; as-of replay API; test future-candle isolation and deterministic fixtures. |
| Credential leakage | Account compromise | No broker password collection; secret manager/env only; redact logs; restrict AI payload; rotate credentials after exposure. |
| AI fabricated or overriding claims | User harm / false confidence | Strict structured inputs/outputs, validate prices against source payload, model has explanation-only role, deterministic fallback and cache. |
| Provider/calendar outage | Unpriced event risk | Show NEWS STATUS UNKNOWN; configurable fail-closed strategy restriction; freshness monitoring. |
| Network disconnects or MT5 host unavailable | Data gaps | Heartbeats, reconnect/backoff, recovery requests and visible connection state; never relabel old data live. |
| Financial calculations exceed configured risk | Unexpected loss | Decimal-safe calculations, actual specs, round down, reject minimum-lot overflow; slippage/gap caveat; test each account denomination. |
| Strategy overfitting / false confidence | Poor decisions | Version rules, out-of-sample replay, fees/slippage, report limitations, no arbitrary win accuracy. |
| Data retention and storage growth | Availability/cost | Define per-table retention and archival before production; partition time-series tables based on measured volume. |
| Unauthorized access / cross-user leakage | Privacy and account exposure | Auth, RBAC, tenant-scoped repository queries, WebSocket authorization, rate limits and audit before production. |
| Dependency/supply-chain compromise | Build or runtime compromise | Pin and review dependencies, lock transitive versions, scan CI artifacts and update deliberately. |
