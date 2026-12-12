# Phase 6.0 — Risk Management and Trade Planning

## Status: initial calculator preview only

This is not Phase 6 acceptance. Phase 4 and Phase 5 remain incomplete. Their
open requirements affect setup validity, invalidation, expiry, and usable
analytical zones. The current MT5 bridge synchronizes read-only account and
symbol data, but it does not implement the Phase 6 hypothetical broker
calculation or open-position interfaces.

## Milestones

| Milestone | Dependency | Acceptance gate | State |
|---|---|---|---|
| 1. Verify account/spec/setup contracts | Existing Phase 2/5 modules | Identify verified fields, freshness and missing prerequisites | Inspected; required operational fields are absent |
| 2. Pure calculation preview | Milestone 1 | Decimal budget, price geometry, tick/volume grid, cost assumptions and fail-safe tests | Implemented as user-input simulation only |
| 3. Risk profile and account integration | Phase 5 lifecycle and verified Phase 2 account fields | Versioned profiles and fresh account/spec/quote binding | Not implemented |
| 4. Broker-native calculation bridge | Restricted read-only EA task protocol | Verified `OrderCalcProfit`/`OrderCalcMargin` responses | Not implemented |
| 5. Audited trade plans and validation | Milestones 3–4 | Persistent plans, all required risk checks and revalidation | Not implemented |
| 6. Dashboard and release verification | Milestone 5 | Profile UI, setup integration, chart overlays, integration/replay/security tests | Not implemented |

Complete Phase 6 was estimated as 2 weeks in the roadmap. The supplied Phase 6
specification's feature scope is broader than that estimate; the present slice
does not validate or revise the estimate. It adds no paid service, AI API, or
order-execution code.

## Verification

Synthetic unit cases cover BUY/SELL geometry, fixed RR, risk budget caps,
nonstandard volume-step rounding, minimum-lot blocking, spread failure, ATR,
zone midpoint, limit-price validation, missing costs, and the rule that preview
status never becomes `PASSED`. Backend integration, broker, frontend, and chart
acceptance remain pending; current results are recorded in the implementation
report, not inferred from these unit cases.
