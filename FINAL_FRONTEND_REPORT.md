# ADCS Frontend — Final Report

Frontend-only deliverable for the Adaptive Cyber Deception System. Backend
(FastAPI, `src/adcs/**`) was inspected but never modified — verified by hash
comparison before and after this work.

## 1. Architecture

```
frontend/
  src/
    api/          typed fetch client (client.ts), real endpoints (endpoints.ts),
                   auth endpoints against the proposed session contract (auth.ts)
    app/           AuthContext (SessionState resolution), route guards
    components/
      brand/       ShieldMark, ADCSBrand
      ui/          Button, Card, Badge, MetricCard, DataTable, SearchInput,
                   Pagination, FormField/Input/Select/PasswordField, MFAInput,
                   Modal/ConfirmDialog, PageHeader, StatusScreen, States
                   (Loading/Empty/Error)
    features/      one folder per domain: access-logs, alerts, risk, deception,
                   analytics, users, files, security, navigation — each holds
                   its query hooks + the view component(s) shared across roles
    layouts/       AppShell, Sidebar, Topbar, AuthLayout
    pages/         thin route components (auth/, user/, analyst/, admin/)
    routes/        AppRouter (lazy-loaded route tree)
    lib/           env, cn, apiError, format, download, useClientTable
    types/         api.ts (backend response shapes), auth.ts (session contract)
    test/          vitest setup
```

Design system: `src/styles/tokens.css` (CSS custom properties — the single
source of truth for color/radius/shadow) + `src/index.css` (Tailwind v4 import,
global resets, circuit-motif utility, focus/scrollbar/reduced-motion rules).

## 2. Route map

| Path | Access | Page |
|---|---|---|
| `/` | any | redirects by session state |
| `/login` | public | Login |
| `/mfa` | mid-login only | MFA verification |
| `/step-up` | authenticated | Admin step-up re-auth |
| `/session-expired`, `/unauthorized`, `/forbidden` | public | honest terminal states |
| `/user`, `/user/files`, `/user/access`, `/user/activity`, `/user/security` | role USER | User workspace |
| `/analyst`, `/analyst/access-logs`, `/analyst/risk`, `/analyst/alerts`, `/analyst/deception`, `/analyst/analytics`, `/analyst/security` | role ANALYST | Analyst workspace |
| `/admin`, `/admin/users`, `/admin/files`, `/admin/access-logs`, `/admin/risk`, `/admin/alerts`, `/admin/deception`, `/admin/audit`, `/admin/analytics`, `/admin/settings`, `/admin/security` | role ADMIN | Admin workspace |
| `*` | public | Not Found |

Guards (`RequireAuth`, `RequireRole`, `RequireMfaPending`, `RedirectIfAuthenticated`)
are UX convenience only — real authorization must happen server-side (see
BACKEND_REQUIREMENTS #7). Verified by test: unauthenticated → `/unauthorized`,
expired → `/session-expired`, wrong role → `/forbidden`.

## 3. Pages implemented (30)

Auth (7): Login, MFA, Step-Up, Session Expired, Unauthorized, Forbidden, Not Found.
User (5): Dashboard, My Files, File Access, My Activity, Security.
Analyst (7): Dashboard, Access Logs, Risk Monitoring, Alerts, Deception/Trace, Analytics, Security.
Admin (11): Dashboard, Users, Protected Files, Access Logs, Risk Monitoring, Alerts, Deception/Trace, Audit Log, Analytics, Settings, Security.

Analyst and Admin share the same underlying view components (`AccessLogsView`,
`RiskMonitoringView`, `AlertsView`, `DeceptionView`, `AnalyticsView`,
`AccountSecurityView`) rather than duplicating logic — the page files are thin
wrappers that add a `PageHeader` and role-specific props (e.g. `canTransition`
on Alerts).

## 4. Reusable component system

Brand: `ShieldMark`, `ADCSBrand`.
Primitives: `Button`, `Card`/`CardHeader`/`CardTitle`/`CardBody`, `Badge` family
(`RiskBadge`, `SeverityBadge`, `StatusBadge`, `Chip`), `MetricCard`,
`DataTable`, `SearchInput`, `Pagination`, `FormField`/`Input`/`Select`/
`PasswordField`, `MFAInput`, `Modal`/`ConfirmDialog`, `PageHeader`,
`StatusScreen`, `EmptyState`/`LoadingState`/`ErrorState`.
Layout: `AppShell`, `Sidebar`, `Topbar`, `AuthLayout`.
Shared logic: `useClientTable` (search+pagination), `derive.ts` (pure
aggregation of real access-event data for charts), `useAlerts`/`useAccessEvents`/
`useTrust`/`useUsers`/`useFiles` query hooks.

## 5. Backend endpoints actually consumed

| Endpoint | Used by |
|---|---|
| `GET /users`, `POST /users` | Admin Users |
| `GET /files`, `POST /files` | Admin Protected Files, User My Files |
| `GET /alerts` | Alerts, Deception/Trace, dashboards, Topbar badge |
| `GET /trust` | Risk Monitoring |
| `GET /access-events` | Access Logs, Risk Monitoring, Analytics, dashboards, My Activity — **currently 500s** (BACKEND_REQUIREMENTS #1) |
| `GET /stats` | wired in `statsApi` but not yet consumed by a page (broken the same way; not worth building on until fixed) |
| `POST /trace/check` | wired in `traceApi` but not yet consumed by a page (no current screen needs raw content scanning) |
| `POST /files/access` | User File Access / My Files (download only; risk/trust/decision headers are read but deliberately never rendered to the user) |

Endpoints called against the **proposed, not-yet-implemented** contract
(`api/auth.ts`): `POST /auth/login`, `POST /auth/mfa/verify`,
`POST /auth/step-up`, `GET /auth/me`, `POST /auth/logout`. These fail honestly
today (network/404) rather than faking success.
Also wired for future use once backend support lands: `PATCH /alerts/{id}`
(Alerts investigation actions).

## 6. Backend requirements for Antigravity

Full detail in `BACKEND_REQUIREMENTS_FOR_ANTIGRAVITY.md` (16 items). Summary:
authentication/session/MFA/step-up endpoints (#2–#6), server-side role
authorization on every route (#7), CORS (#8), fixing the broken
`get_all_events` bug (#1), persisting `response_mode` (#9), a trace-list
endpoint (#10), server-side pagination/filtering (#11), user edit/deactivate
(#12), file edit (#13), settings storage (#14), alert status transitions
(#15), and a system audit trail (#16).

## 7. Dependencies added

Runtime: `react-router-dom`, `@tanstack/react-query`, `lucide-react`, `recharts`
(all specified in the brief). Dev: `tailwindcss` + `@tailwindcss/postcss`
(design system), `vitest` + `@testing-library/react` + `@testing-library/jest-dom`
+ `jsdom` (testing). No animation libraries, no extra state libraries, no
duplicate chart/icon libraries. `autoprefixer` was removed after Phase 1 —
Tailwind v4's PostCSS plugin handles prefixing itself, so it was dead weight.

## 8. Testing performed

- **Automated (Vitest + Testing Library), 16 tests / 5 files, all passing:**
  - `derive.test.ts` — risk/response distribution and daily-trend aggregation
    from raw access events (pure functions, no mocking needed).
  - `useClientTable.test.ts` — search filtering and pagination behavior.
  - `Badge.test.tsx`, `States.test.tsx` — presentational component output.
  - `RouteGuards.test.tsx` — the security-relevant behavior: unauthenticated
    access redirects to `/unauthorized` (not the protected page), an expired
    session redirects to `/session-expired`, and a mismatched role is blocked
    by `RequireRole` even while authenticated.
- **Manual/static verification** (no headless browser available in this
  environment, stated honestly rather than claiming a screenshot pass):
  checked generated Tailwind CSS for stray purple/violet/indigo/fuchsia and
  for any non-token color utility (`bg-red-500` etc.) — none found; grepped
  the whole source for `Math.random`, hardcoded mockup numbers (99.9, 1248,
  18, 46...), and debug `console.log` calls — none found; confirmed every
  page and feature file is actually imported somewhere (no dead files);
  confirmed responsive classes (`sm:`/`lg:` breakpoints) are present on every
  grid/table/header; confirmed icon-only buttons carry `aria-label`.
- **Security critique performed:** traced what happens visiting `/admin`,
  `/admin/users`, `/analyst`, etc. while unauthenticated or with the wrong
  role — all resolve to `/unauthorized` or `/forbidden`, never to the
  protected content, and this is asserted by the automated guard tests above,
  not just eyeballed.

## 9. Build / lint / typecheck results

```
$ npx tsc -b        →  clean, 0 errors
$ npm run lint       →  oxlint: 0 errors, 3 warnings (react-refresh/ref-in-effect
                        style warnings in AuthContext.tsx and RouteGuards.tsx —
                        functionally correct, left as-is rather than splitting
                        files purely to silence a style linter)
$ npm run build      →  succeeds, per-route code splitting, largest chunk is
                        recharts (~91KB gzipped, lazy-loaded only on
                        Risk/Analytics pages)
$ npm run test       →  16/16 passing
```

## 10. Known limitations (by design, not oversight)

- **Nothing end-to-end runs yet.** Every auth-dependent screen (which is all
  of them) requires `POST /auth/login` / `GET /auth/me`, and the backend has
  no such routes. The UI is code-complete and honestly reports "can't reach
  ADCS" / "isn't available yet" rather than faking success. Once Antigravity
  implements items #2–#8, the whole app becomes reachable with no frontend
  changes needed.
- **`/access-events` and `/stats` are broken today** (#1), so Access Logs,
  Risk Monitoring, Analytics, My Activity, and both dashboards show a real,
  typed error state with retry instead of data, until that bug is fixed.
- **Deception/Trace Monitor** only shows alert-linked trace data (no
  `GET /traces` exists yet, #10) — structured so adding that endpoint doesn't
  require a redesign, just swapping the data source.
- **Audit Log and Settings are intentionally near-empty** — no backend
  storage exists for either (#14, #16), so no fabricated toggles or history
  are shown.
- **User/device identity on `/files/access`** is still client-supplied
  (matches the current backend contract) rather than derived from a real
  session, because the backend doesn't derive it yet either — this is
  flagged, not silently "fixed" on the frontend (#7).
- Two oxlint style warnings remain (noted above) — accepted as low-value to
  chase further given they don't affect correctness.
- No focus trap on the mobile slide-over sidebar (closes on backdrop click
  and route change, but doesn't cycle Tab within it) — a reasonable next
  accessibility improvement, not done here to keep scope bounded.

## 11. Run commands

```powershell
cd frontend
npm install
npm run dev        # http://localhost:5173, proxies /api → http://127.0.0.1:8000
npm run test       # vitest
npm run lint       # oxlint
npm run build      # tsc -b && vite build → dist/
```

## 12. What becomes functional once Antigravity ships backend work

- Items #2–#8 (auth, session, roles, CORS): unlocks the entire app end-to-end.
- Item #1 (`get_all_events` bug): unlocks Access Logs, Risk Monitoring,
  Analytics, My Activity, and the event counts on both dashboards.
- Item #9 (`response_mode` persistence): unlocks the "response distribution"
  chart on Analytics/Admin dashboard with real data instead of an
  all-"unrecorded" bucket.
- Item #10 (trace list): lets Deception/Trace Monitor show genuine trace
  inventory instead of only alert-linked traces.
- Items #12/#13 (edit/deactivate): unlocks the edit actions already
  referenced (but honestly disclaimed) on Users and Protected Files.
- Item #14 (settings storage): turns Settings from an honest empty state into
  real, working controls.
- Item #15 (alert transitions): makes the "mark as investigating/resolved"
  buttons on Alerts actually persist.
- Item #16 (audit trail): turns Audit Log from an honest empty state into a
  real history.

No backend functionality is claimed to work that doesn't. No backend file was
modified.
