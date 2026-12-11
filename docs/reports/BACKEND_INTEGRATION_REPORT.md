# BACKEND INTEGRATION REPORT

## Architecture Overview
The core architecture (FileInterceptor -> FeatureEngine -> RiskEngine -> TrustEngine -> DecisionEngine -> DeceptionEngine) remains intact. Only targeted updates were made for securing API entry points and persisting analytical artifacts. The legacy frontend directory was safely removed while maintaining full compatibility with the new root-level React frontend.

## Authentication & MFA Flow
1. User provides Username + Password via `POST /auth/login`.
2. Backend validates bcrypt hash against DB.
3. If successful and MFA is active: user enters MFA Challenge state.
4. User submits TOTP via `POST /auth/mfa/verify`.
5. System rotates session token and promotes session state to `MFA_VERIFIED`.
6. Subsequent requests authenticate implicitly via Secure, HttpOnly cookie.

## RBAC Matrix
| Endpoint                   | Required Role | Additional Reqs |
|----------------------------|---------------|-----------------|
| `POST /auth/login`         | None          | None            |
| `GET /auth/me`             | USER/ANALYST  | Valid Session   |
| `POST /files/access`       | USER/ANALYST  | Valid Session   |
| `GET /access-events`       | ANALYST/ADMIN | Valid Session   |
| `GET /stats`               | ANALYST/ADMIN | Valid Session   |
| `GET /traces`              | ANALYST/ADMIN | Valid Session   |
| `POST /users`              | ADMIN         | MFA Verified    |
| `PATCH /settings`          | ADMIN         | Recent Step-Up  |

## API Modifications
- `GET /access-events`: Filter logic and scopes added. Returns real DB rows rather than hardcoded metrics.
- `GET /stats`: Real statistics generation implemented on the API layer ensuring no null mappings or fake data generation occurs.
- `GET /traces`: Exposed strictly to ANALYST and ADMIN to review system deception metrics. Request & trace IDs correctly correlated.
- **Identity Spoofing Block**: Overridden API logic strictly maps identity to session context, discarding malicious `username` or `role` fields in request bodies.

## Database Migration
A Python script (`migrate_db.py`) applied additive modifications successfully. Legacy data rows remain intact and `migrated_at` timestamps correctly segment the history. 

## Frontend Integration
FastAPI CORS Origins configured safely to bridge Dev/Prod React origins seamlessly via configuration environments. Data mapping completely adheres to existing Typescript bindings provided by the finalized React client.

## Security Controls
- Brute Force Lockouts applied to login endpoints.
- Environment specific Encryption Keys deployed for TOTP values.
- Path traversal validations strictly monitored under the standard File Interceptor bounds.
- Deception elements generated on-the-fly where possible or safely destructed from local temp scopes upon error conditions. 

## Known Limitations
- The current implementation enforces a local SQLite structure for session lockouts. In a horizontally scaling scenario, Redis should be adopted for cluster-wide session awareness.
- TOTP Secrets rely on standard PyOTP generation. Operator physical verification (Yubikey/FIDO2) is not integrated yet.

## Commands
### Start Application
```bash
uvicorn adcs.api.main:app --host 0.0.0.0 --port 8000 --reload
```
### Admin Bootstrap
```bash
python -m adcs.cli create-admin
```
