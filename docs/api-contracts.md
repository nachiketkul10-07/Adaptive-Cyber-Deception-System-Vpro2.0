# ADCS API and persistence contracts

The versioned route and model snapshot is [`api/openapi.json`](api/openapi.json). The SQLite DDL snapshot is [`schema.sql`](schema.sql). Regenerate both from the current application with:

```powershell
python scripts/export_api_contract.py
```

The exporter imports the app only after setting `ADCS_DB_PATH` to a temporary database under ignored `.adcs-local`. It reads DDL from that fresh database and deletes the temporary database at exit. The SQL file is a reference snapshot, not a migration or a command to run against either preserved project database. Additive migration code remains the runtime source of schema evolution.

## Session and request rules

- Authentication uses the opaque, server-side `adcs_session` cookie. The browser must not send a user ID, username, role, MFA state, trust value, or risk score as proof of identity.
- `GET /auth/csrf` returns the current session's CSRF token. Mutating authenticated requests send that value in `X-ADCS-CSRF`; session creation, MFA enrollment/confirmation, step-up, logout, and password lifecycle follow the explicit state transitions exposed under `/auth`.
- An MFA-pending or otherwise incomplete session cannot call protected product routes. ADMIN mutations also require the role and recent step-up state enforced by the server.
- `POST /files/access` accepts the registered `filename`. Any `username` or `device` fields in the request body are ignored and replaced with server-derived account values. Static resource authorization runs before behavior scoring and deception; a denied request does not produce a successful access event or file response.
- Access-event, trust, trace, and decision-audit state commits atomically for a delivered request. Analyst/admin response headers may expose decision metadata; ordinary USER responses do not expose internal risk/trust scores.
- Unsupported or unsafe MODIFIED/DECOY transforms fail closed with a service error. Generated outputs are temporary response artifacts and are removed after send or on tested failure/interruption paths.
- `POST /auth/login` accepts location context only when the user explicitly sets `location_consent: true`. The context is optional; an unavailable or denied browser location does not prevent authentication. Accepted coordinates are encrypted, retained for 30 days, and labeled as client-reported/unverified.
- `GET /users/login-locations` is administrator-only and returns only each user's latest MFA-verified consented location. Analyst and ordinary-user sessions are denied. A rapid-jump heuristic creates a review-only `SUSPICIOUS_LOGIN_LOCATION` alert and a chained audit event; location never authenticates a user or automatically blocks login.

## Route ownership

| Route family | Access boundary | Purpose |
|---|---|---|
| `/auth/*` | State-specific authentication endpoints | Login, session identity, CSRF token, MFA enrollment/verification, password change, step-up, logout |
| `POST /files/access` | Authenticated USER/ANALYST/ADMIN plus resource ACL | Adaptive request evaluation and ORIGINAL/MODIFIED/DECOY file response |
| `/users/*` | ADMIN; sensitive mutations require recent step-up | Account provisioning, update, disable/enable, password reset, MFA reset |
| `GET /users/login-locations` | ADMIN | Latest consented, MFA-verified browser-reported locations for user management |
| `/files/*` | ADMIN; sensitive mutations require recent step-up | Protected-resource registration and policy metadata |
| `/access-events`, `/stats`, `/trust` | Session-derived role and owner scoping | User activity and analyst/admin monitoring views |
| `/traces`, `/trace/check`, `/alerts/*`, `/feedback` | Analyst/admin or event-owner policy as defined per route | Trace evidence, alert lifecycle (including review-only login-location alerts), and event-bound feedback |
| `/settings`, `/audit-log` | ADMIN with the enforced step-up boundary for mutations | Persistent policy configuration and integrity-checked audit review |
| `/health` | Public health-only response | Process availability; does not return account, file, risk, or audit data |

The OpenAPI snapshot describes route parameters and response schemas; it does not fully encode cookie state, MFA state, CSRF requirements, role authorization, or resource-level policy. The narrative rules above are part of the application contract and must remain covered by security tests.
