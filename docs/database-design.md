# Phase 1 database schema

PostgreSQL is authoritative. UUID primary keys identify users, roles, sessions and audit records. Timestamps use timezone-aware `TIMESTAMPTZ` with server UTC timestamps. No financial/trading tables are created in this phase.

## Implemented tables

- `users`: id, name, unique normalized email, Argon2id password hash, active/verified flags, last login, created/updated timestamps.
- `roles`: unique role name and description. Seeded roles are ADMIN, TRADER and VIEWER.
- `permissions`: unique permission key and description.
- `user_roles`: composite unique user/role association.
- `role_permissions`: composite role/permission association.
- `user_settings`: one-to-one per-user timezone, language (`en`/`km`), theme, default symbol and timeframe.
- `refresh_sessions`: user, family id, unique SHA-256 token digest, expiry, revoke time, replacement reference and creation time. Raw tokens are never stored.
- `audit_logs`: nullable user FK, action/resource identifiers, request ID, JSON metadata and timestamp. No raw auth materials are logged.

Foreign keys cascade user-owned settings/sessions and set audit actor null on user removal. Unique indexes cover normalized email, role/permission names and refresh hashes. Session-family and owner lookups are indexed.

## Migration and seed

`0001_foundation` is retained as the original empty baseline. `0002_identity_auth` adds the Phase 1 tables; initial seed is idempotent for roles and permissions. Compose runs migrations and seed before starting API/worker. The admin CLI prompts for a strong password and grants ADMIN; public registration only assigns TRADER. Do not run destructive downgrade against production.

## Retention

Audit and auth session retention periods require an operational policy before production. Expired/revoked refresh records are retained for reuse detection until cleanup policy is approved. Trading-domain tables, candle partitions and data retention are deferred to their owning phases.
