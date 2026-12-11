"""
ADCS Master Project Handbook - Chapters 11 to 15
Covers:
- Chapter 11: User Management, RBAC & First-Time Onboarding (Diagrams 07, 14)
- Chapter 12: Audit Logging, SHA-256 Hash Chaining & Forensics
- Chapter 13: Backend Architecture & FastAPI Deep Dive (Diagram 03)
- Chapter 14: Frontend Architecture & React/TypeScript Walkthrough
- Chapter 15: Database Design, Schemas & Persistence Mechanics (Diagram 13)
"""

from docx.shared import Inches
from .styles import (
    add_heading_1, add_heading_2, add_heading_3,
    add_paragraph, add_bullet, add_callout,
    add_code_block, add_math_box, add_styled_table,
    add_figure
)


def build_chapter_11(doc):
    add_heading_1(doc, "Chapter 11: User Management, RBAC & First-Time Onboarding")
    
    add_paragraph(
        doc,
        "Enterprise security mandates fine-grained Role-Based Access Control (RBAC) combined with strict identity lifecycle management. "
        "ADCS provides a deterministic role hierarchy and a secure onboarding pipeline to guarantee that unauthenticated or unverified "
        "actors cannot access operational endpoints."
    )
    
    add_figure(
        doc,
        "diagram_14_role_matrix.png",
        "Figure 11.1: Role-Based Access Control (RBAC) Permission Matrix across System Endpoints"
    )
    
    add_heading_2(doc, "11.1 Role-Based Access Control (RBAC) Hierarchy")
    add_paragraph(
        doc,
        "The ADCS system defines four discrete user roles stored in the 'users.role' database column:"
    )
    
    rbac_headers = ["Role Name", "Hierarchy Level", "Permitted System Operations", "Endpoint Access Scope"]
    rbac_rows = [
        ["ADMIN", "Level 4 (Superuser)", "Full system control: modify settings, manage users, tune risk weights, review forensics, trigger tests.", "All API routes (/api/v1/settings, /users, /audit, /files, /feedback)"],
        ["ANALYST", "Level 3 (Security Officer)", "Investigate security alerts, review audit chains, submit feedback classifications, inspect canary triggers.", "Alerts (/api/v1/alerts), Audit (/api/v1/audit), Feedback (/api/v1/feedback)"],
        ["OPERATOR", "Level 2 (File Custodian)", "Upload protected enterprise files, configure resource sensitivity, view non-sensitive telemetry.", "Files (/api/v1/files), Telemetry (/api/v1/telemetry)"],
        ["USER", "Level 1 (Standard Employee)", "Standard authenticated user: view assigned files, change password, manage personal profile.", "Self Profile (/api/v1/auth/me), Assigned Files (/api/v1/files/read)"]
    ]
    add_styled_table(doc, rbac_headers, rbac_rows, [Inches(1.1), Inches(1.3), Inches(2.3), Inches(1.8)])
    
    add_figure(
        doc,
        "diagram_07_user_onboarding.png",
        "Figure 11.2: First-Time User Onboarding, Password Rotation, and MFA Enrollment Lifecycle"
    )
    
    add_heading_2(doc, "11.2 First-Time User Onboarding Workflow")
    add_paragraph(
        doc,
        "To prevent default credential exploitation, ADCS enforces an automated onboarding pipeline:"
    )
    add_bullet(doc, "On fresh installation, the system bootstraps an initial administrative user (admin / admin123) with is_first_login = 1.", bold_prefix="1. Bootstrap Account: ")
    add_bullet(doc, "When the user first authenticates, the system blocks access to all normal endpoints and redirects them to the Onboarding Portal.", bold_prefix="2. Initial Redirect: ")
    add_bullet(doc, "The user is forced to submit a new strong password (minimum 8 characters with complexity requirements).", bold_prefix="3. Mandatory Rotation: ")
    add_bullet(doc, "The server generates a fresh Base32 TOTP secret, displays an authenticator QR code, and requires the user to input a valid 6-digit TOTP token to confirm enrollment.", bold_prefix="4. MFA Provisioning: ")
    add_bullet(doc, "The server generates 10 cryptographic backup codes for emergency recovery, clears the is_first_login flag, and issues a standard operational session token.", bold_prefix="5. Completion & Flag Clearing: ")


def build_chapter_12(doc):
    add_heading_1(doc, "Chapter 12: Audit Logging, SHA-256 Hash Chaining & Forensics")
    
    add_paragraph(
        doc,
        "In legal proceedings, regulatory inquiries, and post-breach incident response, standard text logs are inadequate because "
        "they can be trivially modified or truncated by an attacker with administrative privileges. ADCS implements a "
        "cryptographically chained audit ledger that provides mathematical non-repudiation."
    )
    
    add_heading_2(doc, "12.1 Cryptographic Hash Chaining Mechanism")
    add_paragraph(
        doc,
        "Every security event, administrative configuration update, and file access request produces an immutable entry in the "
        "'audit_log' table. Each entry's cryptographic signature is recursively linked to the preceding record:"
    )
    
    add_math_box(
        doc,
        "Hash_n = SHA-256 ( Hash_(n-1)  ||  Timestamp  ||  Actor_ID  ||  Action  ||  Resource_ID  ||  Payload_Digest )",
        "Where Hash_0 is the immutable genesis block hash hardcoded into the system state table 'audit_chain_state'. "
        "Because each hash encapsulates the hash of the preceding entry, altering or deleting any historical record "
        "inevitably invalidates all subsequent hashes throughout the entire chain."
    )
    
    add_heading_2(doc, "12.2 Broken Chain Verification Algorithm")
    add_paragraph(
        doc,
        "The ADCS audit subsystem includes an autonomous verification engine (exposed via GET /api/v1/audit/verify). "
        "The verification algorithm iterates sequentially from the genesis record to the latest entry, recalculating "
        "each SHA-256 digest in real time:"
    )
    
    add_code_block(
        doc,
        "def verify_audit_chain(db_session):\n"
        "    records = db_session.query(AuditLog).order_by(AuditLog.id.asc()).all()\n"
        "    expected_prev = GENESIS_HASH\n"
        "    for record in records:\n"
        "        payload_data = f\"{expected_prev}|{record.timestamp}|{record.actor}|{record.action}|{record.payload}\"\n"
        "        computed_hash = hashlib.sha256(payload_data.encode()).hexdigest()\n"
        "        if computed_hash != record.entry_hash:\n"
        "            return {\"status\": \"TAMPERED\", \"broken_record_id\": record.id, \"timestamp\": record.timestamp}\n"
        "        expected_prev = computed_hash\n"
        "    return {\"status\": \"VERIFIED_INTACT\", \"total_records\": len(records)}",
        caption="Cryptographic Audit Chain Verification Algorithm"
    )
    
    add_callout(
        doc,
        "Forensic Non-Repudiation Guarantee",
        "If a rogue administrator attempts to delete an access event or modify a risk score directly within SQLite, "
        "the audit verification endpoint immediately flags the exact record ID where the chain broke, isolating the point of compromise.",
        callout_type="tip"
    )


def build_chapter_13(doc):
    add_heading_1(doc, "Chapter 13: Backend Architecture & FastAPI Deep Dive")
    
    add_paragraph(
        doc,
        "The ADCS backend is built using Python 3.11+ and the FastAPI framework. FastAPI was selected for its native asynchronous "
        "support (async/await), exceptional performance, automatic OpenAPI schema documentation, and robust dependency injection system."
    )
    
    add_figure(
        doc,
        "diagram_03_request_sequence.png",
        "Figure 13.1: End-to-End Request/Response Sequence Flow Through FastAPI Middleware and Analytical Engines"
    )
    
    add_heading_2(doc, "13.1 Backend Directory & Package Structure")
    add_paragraph(
        doc,
        "The backend source code is organized within the 'src/adcs/' directory according to clean architectural principles:"
    )
    
    add_code_block(
        doc,
        "src/adcs/\n"
        "├── api/               # API routers and endpoints\n"
        "│   ├── main.py        # FastAPI app initialization, middleware, /canary routes\n"
        "│   ├── auth.py        # Login, MFA verification, onboarding, session logout\n"
        "│   ├── files.py       # File upload, download, risk-intercepted retrieval\n"
        "│   ├── alerts.py      # Security alert querying, filtering, resolution\n"
        "│   ├── feedback.py    # Administrative analyst feedback submission\n"
        "│   ├── audit.py       # Audit log querying and cryptographic chain verification\n"
        "│   ├── settings.py    # Runtime configuration and risk weight tuning\n"
        "│   └── users.py       # User management, role assignment, account lockout\n"
        "├── core/              # Analytical engines and domain logic\n"
        "│   ├── config.py      # Environment variables and default settings\n"
        "│   ├── database.py    # SQLAlchemy engine, session maker, WAL configuration\n"
        "│   ├── models.py      # SQLAlchemy ORM declarative table schemas\n"
        "│   ├── risk_engine.py # 8-factor risk evaluation and trust discount logic\n"
        "│   ├── trust_engine.py# EWMA trust scoring and update formulas\n"
        "│   ├── deception_engine.py # File mutation, watermarking, decoy generation\n"
        "│   ├── canary_engine.py    # Canary token creation, injection, tracking\n"
        "│   ├── audit_chain.py # SHA-256 cryptographic hash-chaining ledger\n"
        "│   └── mfa.py         # RFC 6238 TOTP validation and secret provisioning\n"
        "└── tests/             # Comprehensive pytest verification suite",
        caption="Backend Package Organization"
    )
    
    add_heading_2(doc, "13.2 Core API Endpoint Reference")
    add_paragraph(
        doc,
        "The following table summarizes the primary REST API endpoints exposed by the ADCS backend:"
    )
    
    api_headers = ["HTTP Method", "Path", "Required Role", "Purpose & Operational Mechanics"]
    api_rows = [
        ["POST", "/api/v1/auth/login", "Public", "Validates username/password; returns temporary MFA token or session token."],
        ["POST", "/api/v1/auth/mfa/verify", "Public (MFA Token)", "Verifies 6-digit TOTP code; issues 256-bit session token."],
        ["POST", "/api/v1/auth/onboarding/complete", "Authenticated", "Forces password change and confirms initial TOTP enrollment."],
        ["GET", "/api/v1/files", "User+", "Lists protected enterprise files accessible to current user's role."],
        ["GET", "/api/v1/files/{file_id}/download", "User+", "Intercepted download: evaluates risk, routes to Original/Modified/Decoy."],
        ["GET", "/canary/trigger", "Public (Decoy)", "Detonation endpoint: logs beacon opening, slashes trust, triggers critical alert."],
        ["GET", "/api/v1/alerts", "Analyst+", "Retrieves real-time security alerts with severity, risk score, and user context."],
        ["POST", "/api/v1/feedback", "Analyst+", "Submits admin feedback (CONFIRMED_MALICIOUS, FALSE_POSITIVE) to retune trust."],
        ["GET", "/api/v1/audit/verify", "Admin", "Sequentially re-computes SHA-256 chain to prove audit log integrity."],
        ["GET / PUT", "/api/v1/settings", "Admin", "Inspects and hot-reloads runtime risk weights and deception thresholds."]
    ]
    add_styled_table(doc, api_headers, api_rows, [Inches(1.1), Inches(1.8), Inches(1.3), Inches(2.3)])


def build_chapter_14(doc):
    add_heading_1(doc, "Chapter 14: Frontend Architecture & React/TypeScript Walkthrough")
    
    add_paragraph(
        doc,
        "The ADCS user interface is a single-page application (SPA) engineered with React 19, TypeScript, and Tailwind CSS. "
        "It provides security officers and system administrators with a unified, responsive Security Operations Center (SOC) "
        "dashboard with real-time visualization of risks, alerts, and deception events."
    )
    
    add_heading_2(doc, "14.1 Frontend Technical Stack")
    add_bullet(doc, "React 19 for declarative UI rendering and state management.", bold_prefix="Core Framework: ")
    add_bullet(doc, "TypeScript 5.x for static type safety, interface enforcement, and contract reliability.", bold_prefix="Language: ")
    add_bullet(doc, "Vite 6.x for instant hot-module replacement (HMR) and optimized production builds.", bold_prefix="Build Tooling: ")
    add_bullet(doc, "Tailwind CSS configured with custom cyber dark-mode palette (#0A192F navy, #00B4D8 cyan, #00C9A7 teal).", bold_prefix="Styling: ")
    add_bullet(doc, "Lucide-React for crisp, scalable cybersecurity and infrastructure iconography.", bold_prefix="Icons: ")
    add_bullet(doc, "Axios / Fetch with centralized Bearer token injection and automatic 401 session expiration handling.", bold_prefix="HTTP Client: ")
    
    add_heading_2(doc, "14.2 Key Frontend Views and Functional Modules")
    add_paragraph(
        doc,
        "The frontend application (located in frontend/src/) is structured into distinct, modular functional views:"
    )
    add_bullet(doc, "Presents high-level KPI cards (Total Active Sessions, Today's Risk Average, Active Decoys Deployed, Open Critical Alerts), recent threat telemetry graphs, and quick-action buttons.", bold_prefix="1. Security Command Dashboard (DashboardView.tsx): ")
    add_bullet(doc, "Displays live incoming alerts sorted by severity (Critical, High, Medium, Low), with deep-dive inspection modals showing user context, triggered factors, and administrative feedback submission controls.", bold_prefix="2. Real-Time Alerts Console (AlertsView.tsx): ")
    add_bullet(doc, "Allows operators to upload, inspect, and manage protected enterprise assets. Includes the interactive canary injection toggle and download test harness.", bold_prefix="3. Protected Files Explorer (FilesView.tsx): ")
    add_bullet(doc, "Provides administrator tools for user creation, role assignment, account lockout, and manual trust score adjustment.", bold_prefix="4. User Administration (UsersView.tsx): ")
    add_bullet(doc, "Enables real-time dynamic tuning of the 8 risk factor weights and deception boundaries without requiring server restarts.", bold_prefix="5. System Settings & Policy Editor (SettingsView.tsx): ")
    add_bullet(doc, "Displays the SHA-256 cryptographically chained audit trail, featuring a one-click 'Verify Chain Integrity' button that audits every historical record.", bold_prefix="6. Cryptographic Audit Viewer (AuditView.tsx): ")
    add_bullet(doc, "Computer-to-computer HTML5 Canvas simulator (LiveSimulatorView.tsx) executing 9 real-engine ADCS scenarios including cross-department approval timers, sandbox trap auto-blocks, and same-department geo/off-hours risk.", bold_prefix="7. Live Computer-to-Computer Simulator (LiveSimulatorView.tsx): ")

    add_heading_2(doc, "14.3 Vpro2.0 UI, Geolocation Mapping & Zero-Lag Performance")
    add_bullet(doc, "Unified 'Emerald Sentinel' cyber theme with instant Light/Dark mode toggling, collapsible desktop/mobile sidebar, and zero-render DOM-ref orbiting radar cursor (CyberCursorReticle.tsx).", bold_prefix="Emerald Sentinel Theme & Smooth Navigation: ")
    add_bullet(doc, "Interactive OpenStreetMap + Leaflet user locations map (UserLocationsMap.tsx) using direct Esri CDN dark/light map tiles, Fit All bounds, and true viewport Full Screen portal mode.", bold_prefix="OpenStreetMap Live User Locations: ")
    add_bullet(doc, "Eagerly bundled portal routes in AppRouter.tsx eliminate lazy-chunk loading stalls and spinner flashes when switching between menubar options.", bold_prefix="Instant Menubar Transitions: ")


def build_chapter_15(doc):
    add_heading_1(doc, "Chapter 15: Database Design, Schemas & Persistence Mechanics")
    
    add_paragraph(
        doc,
        "ADCS utilizes an ACID-compliant SQLite relational database located at data/adcs.db. SQLite was configured in "
        "Write-Ahead Logging (WAL) mode (PRAGMA journal_mode=WAL), providing high concurrency, instant reads during writes, "
        "and zero external database daemon dependencies."
    )
    
    add_figure(
        doc,
        "diagram_13_database_erd.png",
        "Figure 15.1: Database Entity-Relationship Diagram (ERD) Illustrating 13 Relational Tables"
    )
    
    add_heading_2(doc, "15.1 Complete Schema Specification (13 SQLite Tables)")
    add_paragraph(
        doc,
        "The ADCS relational schema comprises 13 distinct tables managing identity, sessions, files, telemetry, deception, and forensics:"
    )
    
    db_headers = ["Table Name", "Primary Key", "Core Foreign Keys", "Description & Cardinality"]
    db_rows = [
        ["users", "id (INTEGER)", "None", "User identities, Argon2id password hashes, roles, is_active, is_first_login."],
        ["sessions", "id (INTEGER)", "user_id -> users.id", "Active session tokens, IP address, user-agent, creation and expiry timestamps."],
        ["protected_files", "id (INTEGER)", "uploaded_by -> users.id", "Metadata of enterprise assets, file paths, sensitivity level, MIME type."],
        ["access_events", "id (INTEGER)", "user_id, file_id", "Raw telemetry of every file request: computed risk score, decision tier, timestamp."],
        ["trace_records", "id (INTEGER)", "file_id, user_id", "Canary token registry: canary_id UUID, file reference, detonation status, IP."],
        ["security_alerts", "id (INTEGER)", "user_id, file_id", "Alert records generated when risk >= 0.70 or canary triggered: severity, status."],
        ["user_trust", "id (INTEGER)", "user_id -> users.id", "Continuous trust score record T ∈ [0.0, 1.0], last updated timestamp, update count."],
        ["feedback_records", "id (INTEGER)", "alert_id, admin_id", "Human-in-the-loop analyst reviews: classification, notes, trust adjustment."],
        ["settings", "id (INTEGER)", "None", "Key-value persistent system settings: factor weights, thresholds, EWMA alpha."],
        ["audit_log", "id (INTEGER)", "actor_id -> users.id", "Append-only cryptographic ledger: entry_hash, prev_hash, action, payload."],
        ["audit_chain_state", "id (INTEGER)", "None", "Singleton table holding latest chain head hash and genesis block verification state."],
        ["login_location_events", "id (INTEGER)", "user_id -> users.id", "Historical IP and geographic coordinate logs for spatial anomaly factor f7."],
        ["sqlite_sequence", "name (TEXT)", "None", "Internal SQLite sequence table tracking autoincrement primary keys across tables."]
    ]
    add_styled_table(doc, db_headers, db_rows, [Inches(1.5), Inches(1.1), Inches(1.4), Inches(2.5)])
    
    add_callout(
        doc,
        "Database Hash Integrity Protection",
        "During all handbook generation and testing procedures, the protected production database (data/adcs.db) and its "
        "backup (data/adcs_backup.db) are strictly preserved with unchanged cryptographic SHA-256 hashes:\n"
        "- adcs.db: BDC3E4176B10038FABCC1CA72BD48917B3F8518C21BFCA4260E95A6AFE8C48F6\n"
        "- adcs_backup.db: 91B7B81FC1FFCE3F41113C2AA9F1FC8A9E2604AE7F4FB03623D10A7158FC5B66",
        callout_type="tip"
    )

    add_heading_2(doc, "15.2 Enterprise Database, SIEM & Distributed Storage Integrations")
    add_bullet(doc, "Supports seamless switching between SQLite WAL (local/single-node) and PostgreSQL (SQLAlchemy / psycopg / asyncpg) for multi-worker production deployments.", bold_prefix="PostgreSQL Production Driver: ")
    add_bullet(doc, "Automated external alert dispatching to Splunk HEC, Elasticsearch, and Slack/Discord/PagerDuty webhooks whenever high-risk or sandbox events occur.", bold_prefix="External SIEM & Webhooks: ")
    add_bullet(doc, "S3/GCS cloud storage adapter enables distributed application instances to share generated decoy and modified artifacts consistently.", bold_prefix="Distributed Decoy Storage: ")
