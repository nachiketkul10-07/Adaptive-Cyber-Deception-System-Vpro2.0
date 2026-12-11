"""
ADCS Master Project Handbook - Chapters 06 to 10
Covers:
- Chapter 06: Threat Model & Security Posture (Diagram 16)
- Chapter 07: Risk Assessment Engine & Mathematical Foundations (Diagrams 05, 08)
- Chapter 08: Trust Calculation & Behavioural Feedback Loops (Diagram 09)
- Chapter 09: Three-Tier Deception Engine & File Mutation (Diagrams 04, 10, 11, 12)
- Chapter 10: Authentication, MFA & Session Lifecycle (Diagram 06)
"""

from docx.shared import Inches
from .styles import (
    add_heading_1, add_heading_2, add_heading_3,
    add_paragraph, add_bullet, add_callout,
    add_code_block, add_math_box, add_styled_table,
    add_figure
)


def build_chapter_06(doc):
    add_heading_1(doc, "Chapter 6: Threat Model & Security Posture")
    
    add_paragraph(
        doc,
        "A rigorous cybersecurity system must be engineered against a comprehensive threat model that anticipates "
        "adversarial tactics, techniques, and procedures (TTPs). ADCS incorporates the Microsoft STRIDE threat classification "
        "framework to identify, mitigate, and neutralize threats at every layer of the application architecture."
    )
    
    add_figure(
        doc,
        "diagram_16_threat_model.png",
        "Figure 6.1: STRIDE Threat Model, Attack Surfaces, and ADCS Defense-in-Depth Countermeasures"
    )
    
    add_heading_2(doc, "6.1 STRIDE Threat Analysis Matrix")
    add_paragraph(
        doc,
        "The following matrix maps each STRIDE category to the specific attack vectors considered in ADCS and the corresponding "
        "architectural defenses implemented in the codebase:"
    )
    
    stride_headers = ["Threat Category", "Adversary Attack Vector", "ADCS Architectural Countermeasure", "Implementation Details"]
    stride_rows = [
        ["Spoofing Identity", "Stolen session cookies, brute-forced user credentials, forged User-Agent headers", "Argon2id/bcrypt hashing, TOTP MFA requirement, server-side session token validation, device fingerprinting", "src/adcs/api/auth.py, src/adcs/core/risk_engine.py"],
        ["Tampering with Data", "Modifying local SQLite database records, altering audit logs to hide exfiltration footprints", "SHA-256 cryptographic hash-chained audit ledger, database WAL mode, read-only file permissions", "src/adcs/core/audit_chain.py, table 'audit_chain_state'"],
        ["Repudiation", "Malicious insider denying having downloaded sensitive confidential assets", "Every file access event cryptographically signed with timestamp, user ID, IP, and previous record hash", "table 'access_events', table 'audit_log'"],
        ["Information Disclosure", "Intercepting transit traffic, sniffing cleartext API tokens, viewing raw sensitive files", "HTTPS/TLS enforcement, bearer token authorization, dynamic data masking/watermarking, canary honey-files", "src/adcs/core/deception_engine.py"],
        ["Denial of Service", "High-frequency automated API hammering to exhaust server CPU or SQLite locks", "Sliding-window request rate tracking, IP burst throttling, factor-3 risk escalation", "src/adcs/core/risk_engine.py (_calc_frequency_factor)"],
        ["Elevation of Privilege", "Standard employee attempting to access administrative endpoints or settings APIs", "Strict Role-Based Access Control (RBAC) enforced via FastAPI dependency injection ('require_role')", "src/adcs/api/deps.py, src/adcs/api/settings.py"]
    ]
    add_styled_table(doc, stride_headers, stride_rows, [Inches(1.2), Inches(1.8), Inches(2.0), Inches(1.5)])
    
    add_heading_2(doc, "6.2 Anti-Fingerprinting Engineering")
    add_paragraph(
        doc,
        "The primary weakness of historical deception systems is attacker fingerprinting: if an attacker realizes they are interacting "
        "with a fake environment, they immediately alter their behavior. ADCS implements three vital anti-fingerprinting safeguards:"
    )
    add_bullet(doc, "All decoy files maintain identical MIME types, HTTP headers, content lengths, and structural formatting as original production files. For example, a decoy JSON file contains valid syntax, valid field names, and realistic synthetic values.", bold_prefix="Syntactic & Semantic Realism: ")
    add_bullet(doc, "ADCS never serves an explicit '403 Forbidden - Deception Active' error to anomalous users. Instead, it serves watermarked or decoy content under a normal HTTP 200 OK status code, preventing automated tools from distinguishing deception from legitimate responses.", bold_prefix="Status Code Indistinguishability: ")
    add_bullet(doc, "Deception files are generated in-memory with sub-millisecond overhead, preventing attackers from using timing side-channels to detect dynamic generation.", bold_prefix="Uniform Response Latency: ")


def build_chapter_07(doc):
    add_heading_1(doc, "Chapter 7: Risk Assessment Engine & Mathematical Foundations")
    
    add_paragraph(
        doc,
        "The ADCS Risk Assessment Engine is the intellectual core of the platform. Unlike static rules or black-box neural networks, "
        "it operates on an interpretable, mathematically rigorous 8-factor contextual evaluation algorithm. Every incoming file request "
        "is converted into an empirical risk vector and evaluated against deterministic thresholds."
    )
    
    add_figure(
        doc,
        "diagram_08_risk_engine_math.png",
        "Figure 7.1: Mathematical Architecture of the 8-Factor Risk Scoring Engine and Trust Modulation"
    )
    
    add_heading_2(doc, "7.1 Mathematical Formulation of Raw Risk")
    add_paragraph(
        doc,
        "The raw contextual risk score R_raw is calculated as a normalized linear weighted sum of eight discrete factor functions f_i(x), "
        "where each factor evaluates a specific contextual dimension of the access request:"
    )
    
    add_math_box(
        doc,
        "R_raw = SUM (w_i * f_i(x))   for i = 1 to 8,   where SUM (w_i) = 1.00",
        "Each factor function f_i(x) outputs a normalized scalar value between 0.0 (minimal risk) and 1.0 (extreme risk). "
        "The weights w_i sum exactly to 1.00, ensuring that R_raw is bounded within the closed interval [0.0, 1.0]."
    )
    
    add_heading_2(doc, "7.2 The 8 Contextual Factor Weights & Rationale")
    add_paragraph(
        doc,
        "The following table details the exact weight distribution, threshold parameters, and evaluation logic implemented in "
        "src/adcs/core/risk_engine.py:"
    )
    
    factors_headers = ["Factor", "Weight (w_i)", "Context Dimension", "Evaluation Mechanics & Thresholds", "Max Score Trigger"]
    factors_rows = [
        ["f_1: Time Anomaly", "0.15", "Temporal Context", "Compares request hour against typical business hours (08:00–18:00 local time).", "Requests between 01:00–04:00 AM receive 1.0; weekend requests receive 0.8."],
        ["f_2: Device/Client", "0.15", "Fingerprint Context", "Inspects HTTP User-Agent string, OS headers, and known client device tokens.", "Unrecognized User-Agent or headless automation tool (curl, python-requests) = 1.0."],
        ["f_3: Frequency Burst", "0.15", "Volumetric Context", "Measures request rate in a sliding 60-second window across the user's session.", "> 20 requests/minute = 1.0 (automated scraper); 10–20 = 0.5; < 10 = 0.1."],
        ["f_4: Resource Sensitivity", "0.20", "Data Criticality", "Evaluates file classification tier (Public, Internal, Confidential, Top Secret).", "Top Secret = 1.0; Confidential = 0.7; Internal = 0.3; Public = 0.0."],
        ["f_5: Historical Anomaly", "0.10", "Behavioral Context", "Checks whether user has previously accessed this specific resource or department.", "First time accessing resource outside user's department = 0.9; frequent access = 0.1."],
        ["f_6: First Access Penalty", "0.05", "Novelty Context", "Applies a baseline penalty to brand-new user sessions or newly enrolled accounts.", "New session within first 15 minutes of onboarding = 0.8; mature session = 0.1."],
        ["f_7: Geographic Anomaly", "0.15", "Spatial Context", "Evaluates client IP address against user's historical login subnets and country.", "IP subnet shift or foreign country IP = 1.0; known enterprise VPN subnet = 0.0."],
        ["f_8: Failed Retries", "0.05", "Authentication Context", "Counts recent failed login or MFA attempts associated with the user account.", "3+ recent failed authentication attempts = 1.0; 0 failures = 0.0."]
    ]
    add_styled_table(doc, factors_headers, factors_rows, [Inches(1.2), Inches(0.7), Inches(1.3), Inches(2.2), Inches(1.1)])
    
    add_heading_2(doc, "7.3 Modulating Risk via the Trust Discount Factor")
    add_paragraph(
        doc,
        "Raw contextual risk does not tell the full story: a trusted senior executive working late at night should not be treated "
        "identically to an unknown external attacker. To account for proven historical reliability, ADCS modulates R_raw by the "
        "user's dynamic trust score T ∈ [0.0, 1.0]:"
    )
    
    add_math_box(
        doc,
        "R_effective = R_raw * (1 - gamma * T),   where gamma = 0.30",
        "The parameter gamma is the Trust Discount Factor (configured to 0.30 in src/adcs/core/config.py). "
        "A user with perfect trust (T = 1.0) earns a maximum 30% reduction in their effective risk score. "
        "This ensures that trust can mitigate marginal anomalies but can never completely blind the system to extreme threats."
    )
    
    add_figure(
        doc,
        "diagram_05_decision_tree.png",
        "Figure 7.2: Risk-Based Decision Tree and Dynamic Escalation Boundaries"
    )
    
    add_heading_2(doc, "7.4 Decision Thresholds and Tier Routing")
    add_paragraph(
        doc,
        "The computed R_effective score is evaluated against two deterministic thresholds defined in the system settings:"
    )
    add_bullet(doc, "The request is classified as Low Risk. The original, authentic file is delivered directly.", bold_prefix="Tier 1 (Original): R_effective < 0.40 — ")
    add_bullet(doc, "The request is classified as Moderate Risk. The file is served with synthetic watermarks, obscured values, or injected honey-records.", bold_prefix="Tier 2 (Modified): 0.40 <= R_effective <= 0.70 — ")
    add_bullet(doc, "The request is classified as High Risk. A fully synthetic decoy file seeded with active canary tracking tokens is deployed.", bold_prefix="Tier 3 (Decoy): R_effective > 0.70 — ")
    
    add_heading_2(doc, "7.5 Concrete Numerical Walkthroughs")
    add_paragraph(
        doc,
        "To illustrate the mathematical determinism of the engine, consider three distinct real-world operational scenarios:"
    )
    
    add_callout(
        doc,
        "Scenario A: Senior Financial Analyst (Trusted, Standard Operations)",
        "User Profile: Alice, Finance Analyst, Trust T = 0.95.\n"
        "Context: Tuesday 10:30 AM (f1=0.10), Standard Laptop (f2=0.05), Normal Rate 2 req/min (f3=0.10), "
        "Quarterly_Payroll.json Confidential (f4=0.70), Frequent Historical Access (f5=0.10), Established Account (f6=0.00), "
        "Office Subnet (f7=0.00), Zero Failed Logins (f8=0.00).\n"
        "Calculation: R_raw = (0.15*0.10) + (0.15*0.05) + (0.15*0.10) + (0.20*0.70) + (0.10*0.10) + (0.05*0.00) + (0.15*0.00) + (0.05*0.00)\n"
        "R_raw = 0.0150 + 0.0075 + 0.0150 + 0.1400 + 0.0100 + 0 + 0 + 0 = 0.1875\n"
        "Trust Modulation: R_effective = 0.1875 * (1 - 0.30 * 0.95) = 0.1875 * (1 - 0.285) = 0.1875 * 0.715 = 0.1341\n"
        "Result: R_effective = 0.1341 < 0.40 -> TIER 1 (ORIGINAL FILE DELIVERED).",
        callout_type="tip"
    )
    
    add_callout(
        doc,
        "Scenario B: IT Contractor (After-Hours Access to Sensitive Engineering Blueprint)",
        "User Profile: Bob, External Contractor, Trust T = 0.50.\n"
        "Context: Sunday 11:45 PM (f1=0.85), Standard Chrome Browser (f2=0.10), Rate 8 req/min (f3=0.30), "
        "Server_Private_Key.pem Top Secret (f4=1.00), First Time Accessing Key (f5=0.90), Mature Account (f6=0.10), "
        "Home IP Subnet (f7=0.40), 1 Failed Login Attempt (f8=0.20).\n"
        "Calculation: R_raw = (0.15*0.85) + (0.15*0.10) + (0.15*0.30) + (0.20*1.00) + (0.10*0.90) + (0.05*0.10) + (0.15*0.40) + (0.05*0.20)\n"
        "R_raw = 0.1275 + 0.0150 + 0.0450 + 0.2000 + 0.0900 + 0.0050 + 0.0600 + 0.0100 = 0.5525\n"
        "Trust Modulation: R_effective = 0.5525 * (1 - 0.30 * 0.50) = 0.5525 * (0.85) = 0.4696\n"
        "Result: 0.40 <= R_effective = 0.4696 <= 0.70 -> TIER 2 (MODIFIED/OBFUSCATED FILE SERVED).",
        callout_type="warning"
    )
    
    add_callout(
        doc,
        "Scenario C: Compromised Account / Automated Credential Stuffer",
        "User Profile: Eve (Compromised Account), Trust T = 0.20.\n"
        "Context: 03:15 AM (f1=1.00), Python-Requests Headless Script (f2=1.00), Rapid Burst 45 req/min (f3=1.00), "
        "Executive_Payroll.json Confidential (f4=0.70), Unprecedented Access (f5=1.00), New Session Token (f6=0.80), "
        "Tor Exit Node IP (f7=1.00), 4 Recent Failed Logins (f8=1.00).\n"
        "Calculation: R_raw = (0.15*1.0) + (0.15*1.0) + (0.15*1.0) + (0.20*0.7) + (0.10*1.0) + (0.05*0.8) + (0.15*1.0) + (0.05*1.0)\n"
        "R_raw = 0.15 + 0.15 + 0.15 + 0.14 + 0.10 + 0.04 + 0.15 + 0.05 = 0.9300\n"
        "Trust Modulation: R_effective = 0.9300 * (1 - 0.30 * 0.20) = 0.9300 * (0.94) = 0.8742\n"
        "Result: R_effective = 0.8742 > 0.70 -> TIER 3 (SYNTHETIC DECOY DEPLOYED + CANARY DETONATION RECORDED).",
        callout_type="danger"
    )


def build_chapter_08(doc):
    add_heading_1(doc, "Chapter 8: Trust Calculation & Behavioural Feedback Loops")
    
    add_paragraph(
        doc,
        "In static security models, trust is binary: a user is either completely trusted or completely untrusted. "
        "ADCS models user trust as a continuous, dynamic state variable T ∈ [0.0, 1.0] that evolves over time in response "
        "to every user interaction, administrative review, and security anomaly."
    )
    
    add_figure(
        doc,
        "diagram_09_trust_feedback_loop.png",
        "Figure 8.1: Dynamic Trust Score Feedback Loop and Administrative Feedback Convergence"
    )
    
    add_heading_2(doc, "8.1 Exponentially Weighted Moving Average (EWMA) Trust Engine")
    add_paragraph(
        doc,
        "To ensure that trust cannot be instantly gamed by a single legitimate action, ADCS employs an Exponentially Weighted "
        "Moving Average (EWMA) update formula. When an access event concludes, the user's trust is adjusted according to:"
    )
    
    add_math_box(
        doc,
        "T_new = alpha * (1 - R_raw) + (1 - alpha) * T_old,   where alpha = 0.10",
        "The parameter alpha is the smoothing factor (configured to 0.10 in src/adcs/core/config.py). "
        "The term (1 - R_raw) represents the observed trustworthiness of the current event. "
        "Because alpha is 0.10, 90% of the user's trust is anchored in their historical performance, "
        "preventing sudden unearned spikes in trust while rewarding steady, consistent compliance."
    )
    
    add_heading_2(doc, "8.2 Asymmetric Penalty Mechanics")
    add_paragraph(
        doc,
        "While trust builds slowly through repeated low-risk interactions, defensive integrity requires that trust be lost rapidly "
        "when malicious activity is detected. ADCS implements an asymmetric trust penalty:"
    )
    add_bullet(doc, "If a user triggers a canary token (proving unauthorized opening of decoy files) or triggers a critical security alert, trust is immediately slashed by an administrative penalty: T_slashed = max(0.0, T_old - 0.50).", bold_prefix="Canary Tripwire Slashing: ")
    add_bullet(doc, "If an account experiences repeated failed MFA authentications, trust drops instantaneously to prevent lateral movement.", bold_prefix="MFA Failure Penalty: ")
    
    add_heading_2(doc, "8.3 Human-in-the-Loop Administrative Feedback")
    add_paragraph(
        doc,
        "ADCS includes an administrative feedback mechanism (exposed via POST /api/v1/feedback) allowing security analysts to classify "
        "flagged security events into three definitive categories:"
    )
    add_bullet(doc, "Validates that the high-risk alert was a genuine attack. User trust is forced to 0.0, account is suspended, and canary forensics are archived.", bold_prefix="1. CONFIRMED_MALICIOUS: ")
    add_bullet(doc, "Indicates the user had legitimate reasons for anomalous access (e.g., an approved emergency maintenance window). Trust is restored: T = min(1.0, T + 0.25).", bold_prefix="2. FALSE_POSITIVE: ")
    add_bullet(doc, "Indicates an unusual but non-malicious event. Trust remains unchanged, but behavioral baselines are adjusted.", bold_prefix="3. BENIGN_ANOMALY: ")

    add_heading_2(doc, "8.4 Controlled Sandbox Containment & Admin Unblock Safety Multiplier")
    add_paragraph(
        doc,
        "When an authenticated session triggers a DECOY response or critical Isolation Forest anomaly, ADCS silently transitions "
        "the user's session into a controlled SANDBOXED state managed by SandboxManager (src/adcs/deception/sandbox_manager.py). "
        "Inside the sandbox, subsequent requests receive synthetic trap lures and honeytoken files. Any interaction with a sandbox "
        "trap lure proves malicious intent, logs a forensic Trace ID to SIEM/Audit, revokes active sessions, and auto-blocks the account."
    )
    add_paragraph(
        doc,
        "To prevent premature trust restoration, administrators cannot blindly unblock a blocked user: they must submit a documented "
        "justification and unblock category (e.g., VERIFIED_FALSE_POSITIVE or PROVISIONAL_SUPERVISED_ACCESS). Based on the assigned "
        "safety_score in [0.0, 1.0], ADCS applies a persistent post-unblock risk multiplier on future requests:"
    )
    add_math_box(
        doc,
        "unblock_multiplier = 1.0 + (1.0 - safety_score) * 0.40",
        "Provisional unblock multiplier: a low-confidence safety_score (e.g., 0.35) yields a 1.26x future risk boost."
    )


def build_chapter_09(doc):
    add_heading_1(doc, "Chapter 9: Three-Tier Deception Engine & File Mutation")
    
    add_paragraph(
        doc,
        "The ADCS Deception Engine (implemented in src/adcs/core/deception_engine.py and canary_engine.py) is responsible "
        "for dynamically fabricating and mutating data assets in real time. Rather than relying on simple access denial, "
        "the engine transforms files into intelligence-gathering instruments."
    )
    
    add_figure(
        doc,
        "diagram_04_auth_vs_adaptive.png",
        "Figure 9.1: Traditional Binary Access Control vs. ADCS Context-Aware Adaptive Deception"
    )
    
    add_heading_2(doc, "9.1 The Tri-Modal Response Philosophy")
    add_paragraph(
        doc,
        "ADCS partitions all responses into three distinct operational tiers based on the calculated R_effective score:"
    )
    
    add_figure(
        doc,
        "diagram_10_original_path.png",
        "Figure 9.2: Deception Tier 1 — Original Content Path for Low-Risk Requests (R < 0.40)"
    )
    add_paragraph(
        doc,
        "Tier 1 delivers the unmodified, authentic file directly from storage. This guarantees zero business friction for legitimate, "
        "low-risk employees operating within normal parameters."
    )
    
    add_figure(
        doc,
        "diagram_11_modified_path.png",
        "Figure 9.3: Deception Tier 2 — Modified/Obfuscated Content Path for Moderate-Risk Requests (0.40 <= R <= 0.70)"
    )
    add_paragraph(
        doc,
        "Tier 2 mutates the file content to prevent intellectual property loss while avoiding alerting the adversary. Numerical figures "
        "in spreadsheets are perturbed by +/- 15%, sensitive PII strings are replaced with realistic synthetic replacements, and visible "
        "security warning watermarks are stamped onto document headers."
    )
    
    add_figure(
        doc,
        "diagram_12_decoy_path.png",
        "Figure 9.4: Deception Tier 3 — Synthetic Decoy and Canary Trap Path for High-Risk Requests (R > 0.70)"
    )
    add_paragraph(
        doc,
        "Tier 3 serves a completely synthetic decoy file. The file has identical naming conventions, headers, and file extensions as "
        "the original, but its entire body is composed of synthetic intelligence and embedded canary tracking tokens."
    )
    
    add_heading_2(doc, "9.2 Dynamic File Mutation by Content Type")
    add_paragraph(
        doc,
        "The Deception Engine dynamically adapts its mutation strategy based on the target resource MIME type:"
    )
    
    mut_headers = ["File Format", "Target Extensions", "Tier 2 Obfuscation Mechanics", "Tier 3 Decoy & Canary Mechanics"]
    mut_rows = [
        ["JSON / Data", ".json, .yaml", "Perturbs integer/float values by random delta; replaces emails with synthetic domain equivalents.", "Generates 100% fake schema with embedded canary callback URLs and fake API keys ('ak_live_fake...')."],
        ["Plaintext / Code", ".txt, .py, .env, .csv", "Injects canary comments, scrambles secret tokens, scrambles password hashes.", "Generates synthetic server configuration files with honey-credentials pointing to internal tripwires."],
        ["Document / PDF", ".pdf, .docx, .html", "Appends dynamic forensic watermark: 'CONFIDENTIAL - AUTHORIZED FOR AUDIT ONLY'.", "Embeds zero-pixel HTML tracking beacons (<img src='/canary/trigger?id=...'>) triggering alerts on view."]
    ]
    add_styled_table(doc, mut_headers, mut_rows, [Inches(1.2), Inches(1.3), Inches(2.0), Inches(2.0)])
    
    add_heading_2(doc, "9.3 Canary Token Generation and Tracking Mechanics")
    add_paragraph(
        doc,
        "Canary tokens are unique, cryptographically random tracking identifiers embedded inside decoy files. "
        "In ADCS, each canary token is structured with an internal tracking UUID stored in the database table 'trace_records'. "
        "When an attacker opens or executes the decoy file, the canary performs an HTTP callback to the ADCS gateway:"
    )
    
    add_code_block(
        doc,
        "GET /canary/trigger?canary_id=cnry_7b3a9e1f4d2c80b5&file=Payroll_2026.html\n"
        "Host: 127.0.0.1:8000\n"
        "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) ...",
        caption="Incoming HTTP Canary Trigger Request"
    )
    add_paragraph(
        doc,
        "Upon receipt of this request, the server executes three atomic actions: (1) updates the 'trace_records' table with the detonation "
        "timestamp and attacker IP, (2) generates a critical severity Security Alert on the dashboard, and (3) immediately slashes the "
        "associated user account's trust score."
    )

    add_heading_2(doc, "9.4 Watermark-Free Realistic Value Substitution, Invisible Trace IDs & Approval Timer")
    add_paragraph(
        doc,
        "In Vpro2.0, the Deception Engine eliminates obvious '[REDACTED]' strings and visible watermarks from MODIFIED and DECOY outputs. "
        "Across TXT, CSV, PDF, DOCX, and XLSX formats, sensitive salaries, tokens, and PII are replaced with realistic, structurally valid "
        "synthetic values (preserving column hierarchies and formatting) so an adversary cannot easily distinguish modified files from originals."
    )
    add_bullet(
        doc,
        "Every modified or decoy document carries an invisible, request-associated Trace ID (e.g., TRACE-...) embedded inside file metadata. "
        "Analysts and Admins can upload any suspected leaked document to the 'Inspect Leaked File (Metadata Trace)' tool to attribute the exact "
        "user, session, and timestamp of the leak.",
        bold_prefix="Invisible Metadata Trace ID: "
    )
    add_bullet(
        doc,
        "Cross-department file access requests first enter a configurable Admin Approval countdown timer. While running, ADCS evaluates trust and "
        "department scope. If the timer expires without admin approval, cross-department requests automatically escalate to high risk and the "
        "first two attempts deliver realistic MODIFIED files stamped with an invisible metadata Trace ID. Same-department requests are evaluated "
        "continuously on OpenStreetMap GPS drift, request burst frequency, off-hours local time, and new machine fingerprints.",
        bold_prefix="Cross-Department Approval Timer Workflow: "
    )


def build_chapter_10(doc):
    add_heading_1(doc, "Chapter 10: Authentication, MFA & Session Lifecycle")
    
    add_paragraph(
        doc,
        "Authentication is the initial gate of the ADCS architecture. The platform enforces modern, robust cryptographic standards "
        "to prevent credential harvesting, offline dictionary attacks, and session tampering."
    )
    
    add_figure(
        doc,
        "diagram_06_auth_mfa_flow.png",
        "Figure 10.1: Authentication, Multi-Factor Authentication (MFA), and Session Token Lifecycle Flow"
    )
    
    add_heading_2(doc, "10.1 Cryptographic Password Storage")
    add_paragraph(
        doc,
        "ADCS stores user passwords in the 'users' table using secure hashing algorithms (Argon2id and bcrypt) managed by Passlib. "
        "Every password is automatically salted with a unique 128-bit cryptographically secure salt, ensuring immunity against "
        "precomputed rainbow table attacks."
    )
    
    add_heading_2(doc, "10.2 Time-Based One-Time Password (TOTP) MFA Engine")
    add_paragraph(
        doc,
        "Multi-Factor Authentication in ADCS strictly adheres to RFC 6238 (TOTP). During onboarding, each user is provisioned with "
        "a unique 160-bit Base32 secret key. The TOTP engine calculates one-time codes using:"
    )
    
    add_math_box(
        doc,
        "TOTP = Truncate( HMAC-SHA1( SecretKey, floor( CurrentUnixTime / 30 ) ) )",
        "The time-step window is exactly 30 seconds. To accommodate minor clock skew between client mobile devices and the ADCS server, "
        "the verification algorithm in src/adcs/core/mfa.py permits a +/- 1 step tolerance window."
    )
    
    add_heading_2(doc, "10.3 Stateful Session Token Architecture")
    add_paragraph(
        doc,
        "While stateless JWTs are common in microservices, they present a dangerous vulnerability in cyber deception: once issued, "
        "a stateless token cannot be instantly revoked without maintaining a centralized denylist. ADCS implements a hybrid stateful "
        "session architecture:"
    )
    add_bullet(doc, "Upon successful MFA verification, the server generates a cryptographically random 256-bit token (using secrets.token_urlsafe(32)).", bold_prefix="Token Generation: ")
    add_bullet(doc, "The token is stored in the 'sessions' table along with user_id, ip_address, user_agent, created_at, and expires_at.", bold_prefix="Session Persistence: ")
    add_bullet(doc, "Every incoming API request validates the token against the active sessions table. If an administrator locks an account or revokes a session, the token is instantly deleted, immediately terminating the attacker's access.", bold_prefix="Instant Administrative Revocation: ")
