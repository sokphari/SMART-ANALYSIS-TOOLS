# Versioned REST API

FastAPI OpenAPI docs: `/api/v1/docs`; schema `/api/v1/openapi.json`. Errors use `{ "error": { "code": "...", "message": "...", "request_id": "...", "details": [] } }`. Request validation returns 422 with field path and message. Unexpected errors return a generic 500 and server-side structured log. Request IDs are echoed as `X-Request-ID`.

| Method | Route | Access / behavior |
|---|---|---|
| GET | `/api/v1/health` | Liveness only |
| GET | `/api/v1/ready` | PostgreSQL + Redis; 503 if either is unavailable |
| POST | `/api/v1/auth/register` | Validated registration; TRADER role only; sets auth cookies |
| POST | `/api/v1/auth/login` | Generic invalid credential error; rate limited; sets cookies |
| POST | `/api/v1/auth/refresh` | CSRF header required; rotates opaque refresh token; detects reuse |
| POST | `/api/v1/auth/logout` | CSRF header required; revokes refresh family and clears cookies |
| GET | `/api/v1/auth/me`, `/api/v1/users/me` | Authenticated profile |
| PATCH | `/api/v1/users/me` | Authenticated + CSRF; update name |
| POST | `/api/v1/auth/change-password` | Authenticated + CSRF; revokes all refresh sessions |
| GET | `/api/v1/auth/sessions` | Authenticated active session metadata |
| DELETE | `/api/v1/auth/sessions/{id}` | Authenticated + CSRF; revoke owned session |
| GET | `/api/v1/settings` | Authenticated preferences |
| PATCH | `/api/v1/settings` | Authenticated + CSRF; validated locale/theme/timezone/preferences |

Browser auth uses secure HttpOnly access/refresh cookies in production and an `X-CSRF-Token` header on unsafe cookie-authenticated methods. No access or refresh tokens are returned in JSON. Registration is disabled until role seed runs. Authorization remains enforced by FastAPI dependencies, independent of frontend route guards.

Not implemented: trading data, analysis, news, risk, AI, journal, backtest and Telegram endpoints. The API does not execute trades.
