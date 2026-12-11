"""
ADCS Master Project Handbook - Chapters 16 to 20
Covers:
- Chapter 16: System Configuration & Runtime Tuning (Diagram 15)
- Chapter 17: Installation, Deployment & Setup Guide (Diagram 18)
- Chapter 18: Verification, Testing & Evaluation Framework (Diagram 17)
- Chapter 19: Interactive Demonstration & Canary Vault Guide
- Chapter 20: Viva Voce & Presentation Defense Guide
"""

from docx.shared import Inches
from .styles import (
    add_heading_1, add_heading_2, add_heading_3,
    add_paragraph, add_bullet, add_callout,
    add_code_block, add_math_box, add_styled_table,
    add_figure
)


def build_chapter_16(doc):
    add_heading_1(doc, "Chapter 16: System Configuration & Runtime Tuning")
    
    add_paragraph(
        doc,
        "A rigid security system that requires source code modifications or server reboots to adjust risk policies "
        "is impractical in enterprise environments. ADCS features a dynamic runtime configuration subsystem that allows "
        "authorized administrators to adjust scoring weights and deception boundaries on-the-fly."
    )
    
    add_figure(
        doc,
        "diagram_15_settings_persistence.png",
        "Figure 16.1: Dynamic System Configuration Engine and Database Hot-Reload Pipeline"
    )
    
    add_heading_2(doc, "16.1 Configurable Parameters and Default Baselines")
    add_paragraph(
        doc,
        "The following parameters are stored in the 'settings' table and can be inspected or modified via PUT /api/v1/settings:"
    )
    
    cfg_headers = ["Setting Key", "Type", "Default Value", "Operational Impact & Tuning Guidance"]
    cfg_rows = [
        ["threshold_low_risk", "float", "0.40", "Upper bound for Tier 1 (Original). Requests with R < 0.40 receive unmodified files."],
        ["threshold_high_risk", "float", "0.70", "Lower bound for Tier 3 (Decoy). Requests with R > 0.70 receive synthetic canaries."],
        ["trust_discount_gamma", "float", "0.30", "Trust discount factor γ. Controls maximum risk reduction granted by user trust."],
        ["ewma_alpha", "float", "0.10", "Trust smoothing factor α. Governs weighting of new access events vs historical trust."],
        ["weight_time_anomaly", "float", "0.15", "Weight w1 assigned to after-hours and weekend access anomalies."],
        ["weight_device_fingerprint", "float", "0.15", "Weight w2 assigned to unrecognized User-Agents or headless tools."],
        ["weight_request_frequency", "float", "0.15", "Weight w3 assigned to high-rate burst scraping (> 20 requests/minute)."],
        ["weight_resource_sensitivity", "float", "0.20", "Weight w4 assigned to confidential or top-secret asset access."],
        ["session_timeout_minutes", "integer", "60", "Duration of inactivity before an active session token is invalidated."]
    ]
    add_styled_table(doc, cfg_headers, cfg_rows, [Inches(1.8), Inches(0.7), Inches(0.9), Inches(3.1)])
    
    add_heading_2(doc, "16.2 Recommended Deployment Tuning Profiles")
    add_bullet(doc, "threshold_low_risk = 0.25, threshold_high_risk = 0.50, gamma = 0.15. Deception triggers aggressively at minimal anomalies. Recommended for air-gapped financial or defense repositories.", bold_prefix="High-Security / Air-Gapped Mode: ")
    add_bullet(doc, "threshold_low_risk = 0.40, threshold_high_risk = 0.70, gamma = 0.30 (Default). Balanced posture providing zero friction for trusted employees while trapping anomalous actors.", bold_prefix="Standard Enterprise Mode: ")
    add_bullet(doc, "threshold_low_risk = 0.30, threshold_high_risk = 0.60, gamma = 0.20. Calibrated for live college project evaluations, allowing examiners to easily observe transitions between tiers.", bold_prefix="Academic Evaluation Mode: ")


def build_chapter_17(doc):
    add_heading_1(doc, "Chapter 17: Installation, Deployment & Setup Guide")
    
    add_paragraph(
        doc,
        "ADCS is engineered for self-contained, turnkey execution on modern Windows and Linux workstations. "
        "All services can be launched via an automated single-command orchestration script."
    )
    
    add_figure(
        doc,
        "diagram_18_deployment_topology.png",
        "Figure 17.1: Local Host Deployment Topology, Process Boundaries, and Network Ports"
    )
    
    add_heading_2(doc, "17.1 Environment Prerequisites")
    add_bullet(doc, "Windows 10/11 64-bit (or modern Linux / macOS).", bold_prefix="Operating System: ")
    add_bullet(doc, "Python 3.10+ (Recommended: Python 3.11+). Virtual environment located at .venv-adcs-audit/.", bold_prefix="Python Runtime: ")
    add_bullet(doc, "Node.js v18.0.0+ and npm v9.0.0+ for frontend compilation.", bold_prefix="Node Runtime: ")
    add_bullet(doc, "Microsoft PowerShell 5.1+ or PowerShell 7+ for automated startup scripts.", bold_prefix="Shell: ")
    
    add_heading_2(doc, "17.2 The Single-Command Startup Script (run-all.ps1)")
    add_paragraph(
        doc,
        "To eliminate manual configuration errors, the repository provides the automated PowerShell orchestrator 'run-all.ps1'. "
        "The script performs virtual environment validation, database migration checks, automated test suites, and launches both "
        "the FastAPI backend (port 8000) and the Vite frontend (port 5173):"
    )
    
    add_code_block(
        doc,
        "# Execute from repository root:\n"
        "powershell -ExecutionPolicy Bypass -File .\\run-all.ps1",
        caption="Single Command to Launch ADCS"
    )
    
    add_paragraph(
        doc,
        "Once executed, the services become accessible at:"
    )
    add_bullet(doc, "http://localhost:5173 (React Single-Page Application)", bold_prefix="Frontend Command Center: ")
    add_bullet(doc, "http://localhost:8000/docs (Interactive Swagger OpenAPI Documentation)", bold_prefix="Backend API Gateway: ")
    add_bullet(doc, "http://localhost:8000/health (Real-time database and service health check)", bold_prefix="Health Endpoint: ")

    add_heading_2(doc, "17.3 Cloud Production Deployment (Railway) & NGINX Sidecar")
    add_bullet(doc, "Containerized via Dockerfile and auto-deployed from GitHub main to Railway (https://adcs-app-production.up.railway.app), serving the compiled React SPA and FastAPI backend over HTTPS with /health monitoring.", bold_prefix="Railway Cloud Deployment: ")
    add_bullet(doc, "Includes deployment/nginx-sidecar.conf and compose.yaml to demonstrate inline HTTP/SMB reverse-proxy interception in front of protected file services.", bold_prefix="NGINX Reverse-Proxy Sidecar: ")


def build_chapter_18(doc):
    add_heading_1(doc, "Chapter 18: Verification, Testing & Evaluation Framework")
    
    add_paragraph(
        doc,
        "Academic and engineering credibility requires exhaustive verification. ADCS incorporates a comprehensive multi-tiered "
        "testing framework that validates backend unit logic, API integration routes, cryptographic immutability, frontend type "
        "safety, and end-to-end attack scenarios."
    )
    
    add_figure(
        doc,
        "diagram_17_evaluation_workflow.png",
        "Figure 18.1: Multi-Tiered Verification, Static Analysis, and Evaluation Workflow"
    )
    
    add_heading_2(doc, "18.1 Test Suite Metrics & Verification Status")
    add_paragraph(
        doc,
        "The current codebase has been strictly audited and verified across all technical tiers:"
    )
    
    test_headers = ["Testing Tier", "Test Runner / Tool", "Total Tests / Files", "Result & Status", "Scope of Coverage"]
    test_rows = [
        ["Backend Unit & API", "pytest 9.x", "238 Tests Collected", "Core, Sandbox, Simulator, Auth, RBAC", "Risk math, Isolation Forest, EWMA trust, sandbox containment, 9-scenario simulator, MFA, HMAC audit."],
        ["Frontend Unit Tests", "vitest 5.x", "55 Tests (17 Files)", "55 Passed (0 Failures)", "Components, auth/MFA, users/OSM map, alerts, settings, 9-scenario live simulator, topbar."],
        ["Type Safety Audit", "tsc -b (TypeScript)", "Entire frontend codebase", "0 Compilation Errors", "Strict type safety, interface conformance across API response models."],
        ["Production Build", "vite build", "Full SPA Bundle", "Build Success (dist/)", "Zero bundle errors, optimized asset compression, tree-shaking verified."],
        ["Research Evaluation", "experiments/adcs_research_evaluation/", "1,200 Synthetic + 1,200 CERT", "15 Figures & 3-Way Audit", "Fixed Baseline vs. ADCS-no-IF vs. Full ADCS, McNemar's test, paired bootstrap CIs, latency & containment."]
    ]
    add_styled_table(doc, test_headers, test_rows, [Inches(1.2), Inches(1.3), Inches(1.1), Inches(1.4), Inches(1.5)])
    
    add_heading_2(doc, "18.2 Roadmap 7 Attack / Test Scenarios")
    add_paragraph(
        doc,
        "The project roadmap specifies seven distinct evaluation scenarios to demonstrate resilience against adversarial TTPs:"
    )
    add_bullet(doc, "Alice accesses standard payroll file during normal hours. Risk = 0.13 < 0.40. Genuine unmodified file delivered.", bold_prefix="Scenario 1 (Normal Operations): ")
    add_bullet(doc, "Bob accesses sensitive engineering specs at midnight on Sunday. Risk = 0.47. Modified file with watermarks and obfuscation delivered.", bold_prefix="Scenario 2 (After-Hours Anomaly): ")
    add_bullet(doc, "Attacker uses automated curl script to burst 50 requests/min. Risk = 0.87 > 0.70. Synthetic decoy file deployed.", bold_prefix="Scenario 3 (Brute Force Scraper): ")
    add_bullet(doc, "Adversary opens the downloaded decoy file in external browser. Canary web beacon detonates, generating critical alert and slashing trust.", bold_prefix="Scenario 4 (Canary Detonation): ")
    add_bullet(doc, "Session token used from an anomalous external IP subnet. Geo-anomaly factor triggers, requiring step-up MFA.", bold_prefix="Scenario 5 (Session Hijack Attempt): ")
    add_bullet(doc, "Manual modification of SQLite audit log simulated. Chain verification tool detects broken hash at exact record ID.", bold_prefix="Scenario 6 (Audit Ledger Tampering): ")
    add_bullet(doc, "Administrator lowers high-risk threshold from 0.70 to 0.50 via Settings API. Next request immediately routes to Decoy without server reboot.", bold_prefix="Scenario 7 (Dynamic Policy Tuning): ")


def build_chapter_19(doc):
    add_heading_1(doc, "Chapter 19: Interactive Demonstration & Canary Vault Guide")
    
    add_paragraph(
        doc,
        "For viva presentations, examiners, and peer evaluators, ADCS offers two distinct, high-impact demonstration workflows: "
        "an in-browser interactive walkthrough and a physical Windows File Explorer canary tripwire."
    )
    
    add_heading_2(doc, "19.1 Method A: The 9-Scenario Computer-to-Computer Live Simulator")
    add_paragraph(
        doc,
        "Analysts and Administrators can open the 'Live Simulator' tab (LiveSimulatorView.tsx) to execute 9 real-engine scenarios "
        "powered by POST /api/v1/simulation/run (src/adcs/api/live_simulator.py). An HTML5 Canvas visualizes packet flow between "
        "the outside User Computer and the internal ADCS Server across every pipeline stage:"
    )
    add_bullet(doc, "1. Normal Access (ORIGINAL) & 2. RBAC Violation (HTTP 403 DENIED_RBAC before deception).", bold_prefix="Baseline & Static Gate: ")
    add_bullet(doc, "3. Context Drift (watermark-free MODIFIED) & 4. Isolation Forest Anomaly (DECOY + silent SANDBOXED trap).", bold_prefix="Adaptive Deception: ")
    add_bullet(doc, "5. Sandbox Trap Lure (auto-block & session revocation) & 6. Admin Unblock Safety Score (0.35 -> 1.26x risk multiplier).", bold_prefix="Containment & Recovery: ")
    add_bullet(doc, "7. Mandatory Location Gate (all 3 roles), 8. Cross-Dept Approval Timer -> Invisible Metadata Trace ID, & 9. Same-Dept Geo/Off-Hours.", bold_prefix="Geo & Timer Workflows: ")
    
    add_heading_2(doc, "19.2 Method B: Physical File Explorer Canary Tripwire (Decoy_Canary_Vault/)")
    add_paragraph(
        doc,
        "To prove that ADCS protects against real-world data exfiltration where an attacker steals a file and opens it "
        "offline, the project includes the dedicated folder 'Decoy_Canary_Vault/' at the project root:"
    )
    
    add_callout(
        doc,
        "Physical File Explorer Demonstration Steps",
        "1. Open Windows File Explorer and navigate to Decoy_Canary_Vault/.\n"
        "2. Double-click on 'Confidential_Executive_Payroll_2026.html' (or execute 'Open_Decoy_Credentials.cmd').\n"
        "3. The decoy file opens in default browser, displaying convincing synthetic executive compensation figures.\n"
        "4. Simultaneously, the embedded zero-pixel canary beacon pings http://localhost:8000/canary/trigger.\n"
        "5. Instantly switch to the ADCS frontend Alerts page: a CRITICAL severity alert flashes on screen: 'CANARY TOKEN DETONATED — Decoy Payroll Opened Offline'.\n"
        "6. Check the User Trust score: it has been automatically slashed by 0.50 points.",
        callout_type="danger"
    )
    
    add_heading_2(doc, "19.3 PowerShell Folder Watcher Script")
    add_paragraph(
        doc,
        "For automated file-system monitoring demonstrations, run 'scripts/watch-canary-folder.ps1'. This script hooks into "
        "the Windows .NET FileSystemWatcher class, monitoring file access and read events in real time and automatically "
        "notifying the ADCS API gateway whenever an external actor touches any file in the vault directory."
    )


def build_chapter_20(doc):
    add_heading_1(doc, "Chapter 20: Viva Voce & Presentation Defense Guide")
    
    add_paragraph(
        doc,
        "This chapter equips project team members with authoritative, technically bulletproof responses to the most critical "
        "viva voce questions anticipated during academic reviews, external engineering panels, and technical examinations."
    )
    
    add_heading_2(doc, "20.1 Anticipated Viva Questions & Model Answers")
    
    add_callout(
        doc,
        "Q1: How does ADCS differ fundamentally from traditional Honeypots or SIEM solutions?",
        "Model Answer: Traditional honeypots are static, isolated servers deployed in separate subnets. If an attacker never scans "
        "that subnet, the honeypot provides zero value. Furthermore, attackers easily fingerprint static honeypots by checking default banners. "
        "SIEM solutions merely collect and alert on logs after the fact. ADCS is an INLINE, ADAPTIVE deception system that protects "
        "REAL production files. It calculates contextual risk on every request and dynamically mutates the real asset or serves a synthetic decoy. "
        "Deception happens in-band, meaning the attacker cannot evade it without avoiding enterprise files entirely.",
        callout_type="info"
    )
    
    add_callout(
        doc,
        "Q2: Why did you choose an 8-factor weighted algorithmic model instead of a Machine Learning neural network?",
        "Model Answer: In cybersecurity defense, determinism, explainability, and sub-millisecond execution are paramount. "
        "Deep learning black-box models suffer from three fatal flaws in access control: (1) high computational inference latency, "
        "(2) susceptibility to adversarial evasion attacks, and (3) lack of explainability under legal and forensic scrutiny. "
        "Our 8-factor model is fully interpretable: every single point of risk can be mathematically audited, traced to a specific context "
        "dimension (time, IP, frequency, sensitivity), and hot-tuned by security officers via the Settings API without retraining models.",
        callout_type="info"
    )
    
    add_callout(
        doc,
        "Q3: Explain the mathematical intuition behind the Exponentially Weighted Moving Average (EWMA) trust discount.",
        "Model Answer: Trust must be difficult to gain but easy to lose. In our formula T_new = 0.10 * (1 - R_raw) + 0.90 * T_old, "
        "90% of trust is anchored in historical baseline. An attacker who performs one legitimate action cannot suddenly elevate their trust. "
        "Furthermore, our Trust Discount formula R_effective = R_raw * (1 - 0.30 * T) uses a maximum discount gamma of 0.30. This ensures "
        "that even a user with 100% trust (T=1.0) can only reduce their risk by 30%. Therefore, if a trusted user attempts an extreme "
        "anomaly (R_raw = 1.0), their effective risk remains 0.70, which still trips the High Risk threshold and deploys a decoy.",
        callout_type="info"
    )
    
    add_callout(
        doc,
        "Q4: What prevents an attacker who gains root access to the server from tampering with the SQLite audit logs?",
        "Model Answer: While root compromise allows altering database files on disk, it CANNOT allow undetectable alterations. "
        "Every audit record is cryptographically signed using SHA-256 hash chaining: Hash_n = SHA-256(Hash_(n-1) || Timestamp || Payload). "
        "If an attacker alters or deletes record #42, the cryptographic signature of record #43 will not match. Our verification engine "
        "(GET /api/v1/audit/verify) will immediately report 'TAMPERED AT RECORD 42'. In an enterprise production deployment, the genesis "
        "and latest head hashes are forwarded to a remote immutable WORM (Write Once, Read Many) syslog repository or hardware security module (HSM).",
        callout_type="info"
    )
    
    add_callout(
        doc,
        "Q5: How does the canary token trigger when a decoy file is opened outside the browser in Windows File Explorer?",
        "Model Answer: When an attacker exfiltrates or downloads a decoy file (such as our HTML payroll document) and double-clicks it "
        "in Windows File Explorer, the file opens in the default OS browser. Decoy files contain an embedded zero-pixel tracking beacon "
        "(<img src='http://127.0.0.1:8000/canary/trigger?id=...'>). The browser automatically executes an HTTP GET request to fetch the image. "
        "The ADCS backend intercepts this request, identifies the unique canary UUID, logs the attacker's IP and detonation time, "
        "triggers a CRITICAL dashboard alert, and slashes user trust.",
        callout_type="info"
    )
    
    add_callout(
        doc,
        "Q6: What are the current architectural limitations and future research scope?",
        "Model Answer: ADCS is currently a single-node academic prototype utilizing SQLite WAL mode. While SQLite WAL easily supports "
        "hundreds of concurrent requests with sub-millisecond latency, enterprise global deployment across 100,000+ endpoints would require "
        "migrating to PostgreSQL with read replicas. Future scope includes extending canary injection into compiled executables (.exe/.dll) "
        "via binary honey-patching, and integrating WebAuthn FIDO2 biometric authentication.",
        callout_type="info"
    )
    
    add_heading_2(doc, "20.2 10-Minute Presentation Slide Deck Outline")
    add_bullet(doc, "Title, Group SY_G7, Problem Statement: The Death of Perimeter Defense.", bold_prefix="Slide 1 (0:00 - 1:00): ")
    add_bullet(doc, "Patent SY_G7_Adaptive_Deception_System.pdf & Core Innovation: Inline Adaptive Tri-Modal Deception.", bold_prefix="Slide 2 (1:00 - 2:30): ")
    add_bullet(doc, "System Architecture: FastAPI, React 19, SQLite WAL, and Subsystem Decoupling.", bold_prefix="Slide 3 (2:30 - 4:00): ")
    add_bullet(doc, "Mathematical Foundations: 8-Factor Risk Scoring, EWMA Trust, and Discount Modulation.", bold_prefix="Slide 4 (4:00 - 5:30): ")
    add_bullet(doc, "Live Demonstration: Physical File Explorer Canary Tripwire detonation & instant alert surfacing.", bold_prefix="Slide 5 (5:30 - 7:30): ")
    add_bullet(doc, "Verification Metrics: 238 backend pytest cases, 55 frontend Vitest tests, 1,200-request 3-way research evaluation, HMAC audit chaining.", bold_prefix="Slide 6 (7:30 - 9:00): ")
    add_bullet(doc, "Conclusion, Academic Contributions, and Q&A Defense.", bold_prefix="Slide 7 (9:00 - 10:00): ")
