# Nginx entry point

Local HTTP entry point listens on port 80. `/api/` proxies to FastAPI, `/ws/` proxies WebSocket upgrades with long read timeouts, and `/` proxies to Next.js. PostgreSQL and Redis have no host port mappings. The config sets request size, basic security headers, forwarded fields and access/error logs.

This is not production HTTPS configuration. Put a trusted TLS terminator in front or configure certificates and HSTS before external exposure. Only trust proxy headers from the controlled proxy network. `compose.dev.yaml` enables frontend/backend hot reload; `compose.yaml` is the production-like local stack.
