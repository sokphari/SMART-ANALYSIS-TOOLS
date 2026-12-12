# Phase 6 risk calculator — initial simulation slice

## Status

Phase 6 is **in progress and incomplete**. This release adds a deterministic
Decimal-based preview calculator and an authenticated browser page. It does not
create a live trade plan, use real account/specification records, persist risk
profiles, or approve financial risk. The result is always `PENDING` or
`BLOCKED`; it cannot be `PASSED`.

Phase 4 and Phase 5 prerequisites also remain partial. In particular, existing
Phase 5 snapshots do not provide complete setup expiration and protected
invalidation evidence, and the MT5 EA does not provide broker-native hypothetical
profit/margin calculation or open-position exposure.

## API and UI

- `POST /api/v1/risk/calculator/preview`
- Authenticated user session, CSRF protection, Redis rate limit (20 requests per
  minute per user).
- Browser page: `/risk-management/calculator`.

The endpoint accepts user-supplied account values, quote, symbol calculation
values, volume grid and cost assumptions. It labels the response
`user_supplied_simulation`, `verified=false`, and `MANUAL_ONLY`. It does not read
account snapshots, symbol specification rows, current quotes, strategy setup
records, or broker calculation responses. It does not persist results or emit
WebSocket events.

## Implemented formulas

For balance or equity basis `A`, percentage `p`, and optional fixed monetary
limit `M`:

```text
risk_budget = min(A × p / 100, M)  # when M is configured
```

Entry estimates use Ask for BUY market estimates and Bid for SELL market
estimates. Zone midpoint uses `(zone_lower + zone_upper) / 2`, rounded to the
nearest supplied tick. Custom prices must align to tick size. BUY limit prices
must be below Ask; SELL limit prices must be above Bid. Stop candidates use the
opposite relation to the current quote.

Structural/zone stop previews apply the provided reference and buffer. ATR stop
previews use `entry ± ATR × multiplier`. Direction is checked, and prices are
rounded outward to the supplied tick grid. Fixed-RR targets use
`entry ± stop_distance × target_RR`, rounded outward. The actual rounded target
is used for the reported gross ratio.

The size estimate uses the supplied per-tick loss value:

```text
gross_loss_per_lot = abs(entry - stop) / tick_size × tick_value_loss
slippage_estimate_per_lot = slippage_points × point_size / tick_size
                           × tick_value_loss × 2
size = floor_to_volume_grid(risk_budget /
                            (gross_loss_per_lot + commission + slippage))
```

Volume is rounded down on a grid anchored at the supplied broker minimum. It is
never rounded up to the minimum. If configured costs are absent, size and net
ratio remain null. A supplied commission/slippage value of zero is an explicit
simulation assumption, not verified evidence.

The preview checks a supplied spread cap and broker stops level. The preview
does not assert that tick values are in the account's denomination, does not
convert currency, and does not claim that these estimates equal MQL5
`OrderCalcProfit` or `OrderCalcMargin`.

## Fail-safe behavior

Known invalid prices, directions, limit/stop geometry, spread-cap failures, and
minimum-volume violations are rejected or marked `BLOCKED`. Missing broker
calculation, account freshness, margin, cost verification, daily/weekly loss,
drawdown, open exposure, technical setup validity, and expiration remain
`UNKNOWN`; therefore status remains `PENDING` even when the illustrative math
looks valid.

Account denomination is a label only in this preview. No `USC` conversion is
performed. A cent designation must not be inferred from a symbol name. The
values in the synthetic example button are test data and must not be mistaken
for market or broker values.

## Current limitations and next gates

Not implemented: versioned risk profile CRUD, actual setup-linked plan
generation, account snapshot freshness checks, cent-account conversion backed
by verified account metadata, broker-native MQL5 calculation tasks, verified
commission/swap, margin, positions/pending orders, daily and weekly realized
P&L, drawdown and cash-flow adjustment, exposure aggregation, durable plan
history/revisions, Redis caching, event-driven revalidation, risk WebSocket
events, chart overlays, English/Khmer risk translations, and full integration
or browser acceptance.

The bridge remains read-only. No order entry, modification, or cancellation
functions were added. Passing these software tests says nothing about
profitability or suitability.
