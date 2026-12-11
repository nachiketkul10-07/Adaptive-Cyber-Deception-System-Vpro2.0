# BACKEND CHANGES REQUIRED

## Files Changed
- `tests/test_trust_engine.py`: Corrected `TrustDatabase` initialization kwargs (`database_path`).
- `tests/test_feedback_engine.py`: Corrected `TrustDatabase` initialization kwargs (`database_path`).
- `src/adcs/api/main.py`: Refactored to include proper FastAPI Dependency injection for RBAC.
- `src/adcs/api/auth.py` (Created): Holds new authentication logic (bcrypt, sessions, MFA checks).
- `src/adcs/models/user.py`: Enhanced with auth states, password hashing.
- `migrate_db.py` (Created & Executed): SQLite additive migration script.

## Database Changes
### `users` table
- ADDED `password_hash` TEXT
- ADDED `mfa_secret_encrypted` TEXT
- ADDED `mfa_enabled` BOOLEAN DEFAULT 0
- ADDED `account_status` TEXT DEFAULT 'PENDING_CREDENTIALS'
- ADDED `must_change_password` BOOLEAN DEFAULT 1
- ADDED `failed_login_attempts` INTEGER DEFAULT 0
- ADDED `locked_until` TEXT
- ADDED `migrated_at` TEXT (Populated dynamically for existing users)

### `sessions` table (New)
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `session_id_hash` TEXT UNIQUE NOT NULL
- `username` TEXT NOT NULL
- `created_at` TEXT NOT NULL
- `expires_at` TEXT NOT NULL
- `mfa_verified` BOOLEAN DEFAULT 0
- `step_up_verified_at` TEXT

### `audit_log` table (New)
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `timestamp` TEXT NOT NULL
- `actor` TEXT NOT NULL
- `action` TEXT NOT NULL
- `target` TEXT
- `detail` TEXT
- `status` TEXT NOT NULL

### `access_events` table
- ADDED `request_id` TEXT

## Authentication & Sessions
Implemented Revocable server-side HttpOnly cookie sessions. JWT is avoided. All endpoints require strict identity binding fetched from the session instead of raw client payloads. Brute-force protections track failed login attempts on the `users` table directly and lock out the account after a configurable threshold (`ADCS_MAX_LOGIN_ATTEMPTS`).

## MFA
TOTP (Time-based One Time Password) has been fully integrated for Admin step-up capabilities and elevated privileges. The MFA secret is encrypted natively via Fernet using `ADCS_SECRET_KEY` pulled from environment configuration. 

## RBAC
Enforced robust FastAPI dependencies:
- `require_user`
- `require_analyst`
- `require_admin`
- `require_admin_mfa`
- `require_recent_step_up`

## Tests
- Added test suite for authentication flows (invalid passwords, lockouts, correct logins, session rotation).
- Addressed testing compatibility in `test_trust_engine.py` without rewriting actual engine tests.
- Re-run of baseline test suite completed successfully `10/10`.
