# SmartTrade MT5 bridge (Phase 2.0)

The Expert Advisor sends read-only quote snapshots, broker symbol specifications, candle history and optional account snapshots to SmartTrade AI. It does not place or modify orders. `OnTick` is intentionally empty; bounded HTTP work runs from a 250 ms timer callback. Since MT5 timer callbacks are serialized and `WebRequest` blocks, the configured quote interval is a sampling target, not a latency guarantee.

## Setup

1. Create an MT5 connection in **Settings → MT5 connections**. Copy its connection ID and the one-time `stb_...` key.
2. Copy `Experts/SmartTradeBridge.mq5` and `Include/SmartTrade/*.mqh` into the terminal's `MQL5/Experts` and `MQL5/Include/SmartTrade` directories, then compile in MetaEditor.
3. In MT5, allow the backend origin under **Tools → Options → Expert Advisors → Allow WebRequest for listed URL**. For local development use the origin reachable by the Windows terminal, for example `http://localhost:8080`. Production must use HTTPS.
4. Set `BackendBaseUrl` to the API root ending in `/api/v1`, plus `ConnectionId` and `BridgeApiKey`. Set broker-specific `Symbols` exactly as shown in Market Watch and select desired supported `Timeframes`.
5. Attach the EA to any chart, enable Algo Trading only if the terminal requires it for Experts to run, and inspect the Experts log. The bridge itself exposes no trade operations.

Keys are shown once, stored server-side only as SHA-256 hashes, and can be rotated or revoked from the connection page. Never place keys in source control or screenshots. Revoke a key immediately if exposed.

## Collection and limitations

- Snapshot mode samples the latest available `SymbolInfoTick` values. It does not capture every tick.
- `CopyRates` returns broker server times. The bridge preserves these as naive broker timestamps and labels them unverified; no UTC conversion is guessed. Symbol session windows are collected in broker server time and are not converted to the user's timezone.
- History is sent in batches no larger than 500 candles; server ingestion is idempotent by connection, broker symbol, timeframe and broker open time.
- Retries use bounded exponential delay and jitter. Invalid authentication or payload responses stop that request path until configuration is corrected. The EA does not hold credentials beyond its input value and never logs them.
- Account snapshots are disabled by default and can be enabled per connection and in the EA. Account IDs are masked before sending.
- Do not install the terminal bridge in the Linux backend container. MT5 runs independently on a desktop or optional Windows VPS. Windows VPS costs depend on provider and region; local development needs no paid market data provider.
- MetaEditor is required to compile the EA. Automated source/schema checks do not replace compiling and exercising it against a demo terminal and broker.

## API contract

`POST /api/v1/mt5/handshake`, `/heartbeat`, `/symbols`, `/quotes`, `/candles`, and `/account` use `Authorization: Bearer <key>`, `X-Bridge-Timestamp` (Unix seconds), and a unique `X-Request-ID`. Keys have ingestion-only permission. All connection and market-data reads are scoped to the authenticated application user.
