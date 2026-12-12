# Phase 1 risk management

| Risk | Mitigation in this phase | Remaining action |
|---|---|---|
| Credential theft | Argon2id hashes, HttpOnly cookies, no browser token storage, refresh digests at rest | Production HTTPS, secret manager and penetration testing |
| CSRF | SameSite=Strict cookies plus CSRF cookie/header check on mutations | Review signed/synchronizer token options and deployment origin assumptions |
| Refresh replay | Rotate every use; retain revoked token digest; reuse revokes entire session family | Add integration tests against PostgreSQL and concurrent refresh race review |
| Brute force | Redis per-IP rate limits with TTL and generic auth errors | Configure thresholds/proxy IP trust and account-level throttling policy |
| Role escalation | Public registration only assigns TRADER; first ADMIN via interactive CLI | Review admin operational access, permissions and audit trail |
| Stale/forged browser events | Authenticated socket, origin validation, frame schema/size check and per-user Pub/Sub | Load-test multi-instance fan-out and revoked socket closure |
| Data loss | PostgreSQL named volume; Redis persistence for queue | Backup/restore drills and retention policy before deployment |
| Simulated/live confusion | UI labels simulated data, MT5 disconnected and analysis unavailable | Replace fixture only with validated broker data after later approval |
| Dependency/supply chain | Exact direct dependency pins, CI dependency install/audit hooks planned | Generate and commit npm/Python transitive locks; run scanners and patch review |
