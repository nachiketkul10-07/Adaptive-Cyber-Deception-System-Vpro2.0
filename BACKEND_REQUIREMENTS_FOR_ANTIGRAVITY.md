# Backend Requirements for Antigravity

This document lists backend capabilities the ADCS frontend needs that do not
exist in the current FastAPI backend (`src/adcs/api/main.py` and supporting
modules), plus one confirmed bug in an existing endpoint. It was produced by
reading the backend source directly — nothing here is speculative about what
already exists. The frontend team has not modified, and will not modify, any
backend file, database, or dependency.

Session/authentication implementation details (hashing, cookie signing,
storage) are entirely Antigravity's decision. Where a request/response shape
below is described, it is the *minimum contract* the frontend needs — the
frontend does not prescribe how the backend implements it internally.

---

## 1. Fix broken `GET /access-events` and `GET /stats`

**Requirement:** `main.py` calls `behavior_database.get_all_events()` for both
routes, but `BehaviorDatabase` only implements `save_event()` and
`get_user_events(username)`. Both routes currently raise `AttributeError` /
return HTTP 500.

- **Endpoint:** `GET /access-events`, `GET /stats`
- **Fix:** add `BehaviorDatabase.get_all_events()` (same query as
  `get_user_events`, without the `WHERE username = ?` clause)
- **Required role:** none currently enforced — see #7
- **Frontend screens:** User/Analyst/Admin dashboards, Access Logs, Analytics
- **Priority:** CRITICAL — these screens show "No data available" instead of
  real content until this is fixed
- **Notes:** bug exists in an already backend-owned file; flagged, not
  patched, per the frontend/backend scope boundary.

---

## 2. Login

- **Endpoint:** `POST /auth/login`
- **Request:** `{ "username": string, "password": string }`
- **Response (success, no MFA):** authenticated-session state (session
  established via HttpOnly/Secure/SameSite cookie) plus the identity needed
  for role-aware navigation: `{ "status": "authenticated", "user": { "id",
  "username", "role", "department", "mfaVerified" } }`
- **Response (MFA required):** `{ "status": "mfa-required" }`
- **Response (failure):** `401 { "detail": "Invalid credentials" }`
- **Required role:** public
- **Auth:** none (this endpoint creates the session)
- **Frontend screen:** Login
- **Priority:** CRITICAL
- **Notes:** the `users` table has no password column today — this needs a
  schema change, which is backend-owned. The frontend does not care whether
  the session is a signed cookie, a server-side store keyed by an opaque ID,
  or anything else — it only reacts to `status`.

## 3. Session check (restore session on app load)

- **Endpoint:** `GET /auth/me`
- **Response (valid session):** `{ "id", "username", "role", "department",
  "mfaVerified" }`
- **Response (no/expired session):** `401`
- **Required role:** any authenticated session
- **Frontend screens:** app load (session restoration), all role-guarded
  routes
- **Priority:** CRITICAL

## 4. Logout

- **Endpoint:** `POST /auth/logout`
- **Response:** `204`, session invalidated server-side
- **Frontend screens:** logout action (sidebar/topbar)
- **Priority:** HIGH

## 5. MFA verification

- **Endpoint:** `POST /auth/mfa/verify`
- **Request:** `{ "code": string }`
- **Response (success):** same authenticated-session shape as #2's success
  response
- **Response (failure):** `401`
- **Required role:** pre-MFA session (post-login, pre-verification)
- **Frontend screen:** MFA
- **Priority:** HIGH (blocks Admin flows if MFA is required for that role)

## 6. Admin step-up re-authentication

- **Endpoint:** `POST /auth/step-up`
- **Request:** `{ "password": string }` or `{ "code": string }` (Antigravity's
  choice)
- **Response:** `{ "verified": boolean }`
- **Required role:** ADMIN, existing authenticated session
- **Frontend screens:** destructive user/file management actions
- **Priority:** MEDIUM

## 7. Server-side role authorization on every route

- **Requirement:** every existing route (`POST /users`, `POST /files`,
  `GET /alerts`, `GET /trust`, `GET /access-events`, `GET /stats`,
  `POST /files/access`) currently has no role check at all — any caller can
  hit any route regardless of claimed identity. `POST /files/access` also
  accepts arbitrary `username`/`device` strings from the client instead of
  deriving identity from the session.
- **Response (role not permitted):** `403`
- **Frontend screens:** all role-guarded pages — frontend route guards are
  UX-only until this exists
- **Priority:** CRITICAL

## 8. CORS configuration

- **Requirement:** add `CORSMiddleware` allowing the frontend's origin, with
  credentials enabled (cookies must be sendable cross-origin in dev, where
  Vite runs on a different port than uvicorn)
- **Frontend screens:** everything — without this the browser blocks every
  request regardless of frontend correctness
- **Priority:** CRITICAL

## 9. Persist `response_mode` on access events

- **Requirement:** `decision_engine` already computes ORIGINAL / MODIFIED /
  DECOY per request inside `POST /files/access`, but this value is never
  written to the `access_events` table — only returned as a response header
  for that single request. There is no column to read it back later.
- **Frontend screens:** Analytics (response distribution chart), Admin
  dashboard
- **Priority:** HIGH

## 10. List traces endpoint

- **Requirement:** `TraceDatabase.find_trace(trace_id)` exists, but nothing
  exposes a way to list trace records. Only alert-linked traces are visible
  today, via `GET /alerts`.
- **Endpoint:** `GET /traces` (optionally filterable by `username`, `status`)
- **Response:** `{ "count", "traces": [{ "trace_id", "username",
  "original_filename", "generated_filename", "response_mode", "created_at",
  "status" }] }`
- **Required role:** ANALYST, ADMIN
- **Frontend screen:** Deception / Trace Monitor
- **Priority:** HIGH — until this exists, the Trace Monitor is built to only
  show alert-derived trace data, structured so it can consume this endpoint
  later without a redesign.

## 11. Pagination and filtering on list endpoints

- **Requirement:** `/access-events`, `/alerts`, `/users`, `/files`, `/trust`
  return every row unpaginated. Needs `limit`/`offset` and basic filters
  (`username`, date range, `risk_level`/`severity`, `status`).
- **Frontend screens:** Access Logs, Alerts, Users, Protected Files
- **Priority:** MEDIUM — at the current prototype's data scale, the frontend
  uses client-side filtering/pagination as an interim measure. This should
  move server-side as data volume grows.

## 12. User status, MFA-enrollment flag, edit/deactivate

- **Requirement:** `users` table has no `status` (active/inactive) or
  MFA-enrolled field, and `POST /users` is insert-or-replace only — no
  update/deactivate route exists.
- **Endpoint:** `PATCH /users/{id}`, and a deactivate action (`PATCH` status
  or `DELETE /users/{id}`, Antigravity's choice)
- **Frontend screen:** Users management (edit/deactivate actions)
- **Priority:** MEDIUM

## 13. Protected file edit endpoint

- **Requirement:** no `PATCH`/`DELETE` for `protected_files`; `POST` is
  insert-or-replace only.
- **Frontend screen:** Protected Files management
- **Priority:** LOW/MEDIUM

## 14. Settings storage

- **Requirement:** no settings table or endpoints exist at all. Nothing in
  the backend represents "require 2FA for admin," session timeout, audit
  logging on/off, etc.
- **Endpoint:** `GET /settings`, `PATCH /settings` (scoped by category, e.g.
  security / access-control / system)
- **Required role:** ADMIN
- **Frontend screen:** Settings
- **Priority:** MEDIUM — the frontend will only render controls for settings
  that are actually backed by this endpoint. It will not display decorative
  or permanently-disabled toggles to fill space.

## 15. Alert status transitions

- **Requirement:** alerts are created as `OPEN` but nothing updates status
  (investigating / resolved / dismissed).
- **Endpoint:** `PATCH /alerts/{id}`
- **Required role:** ANALYST, ADMIN
- **Frontend screens:** Alerts, Deception/Trace Monitor
- **Priority:** MEDIUM

## 16. System audit trail

- **Requirement:** there is no storage anywhere for administrative/system
  events (admin logins, user created/edited, file registered, settings
  changed, alert status changes). The frontend's Admin Audit Log page
  currently shows an honest empty state because no such data exists to read.
- **Endpoint:** `GET /audit-log` (paginated, filterable by actor/date/event type)
- **Required role:** ADMIN
- **Frontend screen:** Audit Log
- **Priority:** MEDIUM — this is distinct from `/alerts` (security detections)
  and from `/access-events` (file access); it would need its own write path
  from wherever these administrative actions happen in the backend.

---

## Also noted, not a request

- **Resolved in the current implementation:** the earlier note described an
  obsolete `.env.example` and hardcoded path. The active configuration uses
  `ADCS_DB_PATH` through `src/adcs/storage/db_config.py`; persistence is
  SQLite-only, with no `DATABASE_URL`/PostgreSQL runtime path. Unused
  SQLAlchemy, psycopg, pandas, pydantic-settings, PyJWT, and
  python-multipart declarations were removed from the root `pyproject.toml`
  after checking actual imports and routes. This historical note is retained
  here only to explain the earlier discrepancy.
