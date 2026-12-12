# Security foundation and assumptions

- Set a unique `JWT_SECRET_KEY` using `./scripts/generate-secret.sh`. Never commit `.env`; example values are local-only placeholders.
- Use `APP_ENV=production`, `APP_DEBUG=false`, `COOKIE_SECURE=true`, HTTPS termination and a strong PostgreSQL password before any external deployment.
- Passwords use `pwdlib`'s Argon2id recommended hasher. Auth failures use generic responses. Registration and login are Redis rate-limited.
- Access JWT: 15-minute default, HttpOnly SameSite=Strict cookie. Refresh value: random opaque token in HttpOnly cookie; only SHA-256 digest is stored, rotated on refresh, with family-wide revocation on reuse. Logout and password change revoke stored sessions.
- Mutations authenticated by browser cookies require a CSRF cookie/header match. Frontend never stores auth tokens in localStorage. CORS credentials only allow configured origins.
- ADMIN cannot be assigned through public registration; only `python -m scripts.create_admin` creates the first administrator. The script prompts without echoing passwords.
- WebSocket validates Origin and access cookie/session, limits frames and scopes Redis Pub/Sub by user.
- Request IDs and JSON logs omit passwords and tokens. Do not log raw request bodies, cookies or broker account data.
- PostgreSQL/Redis have no host port mapping; Nginx is the only published service. Trust forwarded metadata only at the configured proxy boundary.

## Remaining before production

Add HTTPS certificate termination and HSTS, secret manager integration and rotation, user enumeration review, account lockout policy review, CSRF signed-token or synchronizer design review, permission matrix and tenant tests, trusted-host policy, dependency/SBOM scanning, backup/restore exercise, audit retention policy, log redaction review and penetration testing. Current Nginx serves HTTP for local development only.
