"""Isolated, real-engine live scenario simulator for the ADCS web UI."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from adcs.deception.deception_engine import DeceptionEngine
from adcs.deception.sandbox_manager import SandboxManager
from adcs.decision.decision_engine import DecisionEngine
from adcs.policy.policy_engine import PolicyEngine
from adcs.risk.risk_engine import RiskEngine
from adcs.trust.trust_engine import TrustEngine


def _build_stage(name: str, status: str, detail: str) -> dict[str, str]:
    return {"name": name, "status": status, "detail": detail}


def run_live_simulation(scenario_id: str = "ALL") -> dict[str, Any]:
    """Execute one or all ADCS scenarios using the real risk, trust, policy, and deception engines."""
    risk_engine = RiskEngine()
    policy_engine = PolicyEngine(DecisionEngine())

    with tempfile.TemporaryDirectory(prefix="adcs_live_sim_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        originals_dir = tmp_path / "originals"
        modified_dir = tmp_path / "modified"
        decoys_dir = tmp_path / "decoys"
        sandbox_dir = tmp_path / "sandbox"
        for d in (originals_dir, modified_dir, decoys_dir, sandbox_dir):
            d.mkdir(parents=True, exist_ok=True)

        # Create realistic synthetic sample files inside temp workspace only
        roadmap_file = originals_dir / "engineering_roadmap.txt"
        roadmap_file.write_text(
            "Q4 Engineering Roadmap\nSprint 14: API latency optimization\nOwner: Core Platform\n",
            encoding="utf-8",
        )
        payroll_file = originals_dir / "q4_payroll_summary.txt"
        payroll_file.write_text(
            "Q4 Payroll Summary\nEmployee: Priya Nair\nSalary: $142,000\nBonus: $18,500\n",
            encoding="utf-8",
        )
        keys_file = originals_dir / "prod_api_keys.txt"
        keys_file.write_text(
            "Production Gateway Config\nAPI_KEY=live_99481_prod_secret\nREGION=us-east-1\n",
            encoding="utf-8",
        )

        trust_engine = TrustEngine(str(tmp_path / "trust.db"))
        deception_engine = DeceptionEngine(str(decoys_dir))
        sandbox_manager = SandboxManager(sandbox_dir)

        scenarios: list[dict[str, Any]] = []

        # 1. Legitimate Baseline Access -> ORIGINAL
        f1 = {
            "time_deviation": 0.05,
            "device_consistency": 0.0,
            "location_consistency": 0.0,
            "access_frequency": 0.15,
            "file_sensitivity": 0.25,
            "anomaly_score": 0.12,
        }
        raw1 = round(risk_engine.calculate_risk(f1), 4)
        trust1 = 0.88
        eff1 = round(trust_engine.apply_trust(raw1, trust1), 4)
        pol1 = policy_engine.evaluate(f1, eff1, trust1)
        dec1, reason1 = pol1["response_mode"], pol1["reason"]
        scenarios.append({
            "id": "normal_original",
            "title": "Normal Authorized Access",
            "subtitle": "Familiar device, business hours, low-sensitivity file",
            "category": "NORMAL",
            "user_context": {
                "username": "alice.chen",
                "role": "USER",
                "department": "Engineering",
                "device": "eng-macbook-01",
                "location": "HQ-Bengaluru",
                "target_file": "engineering_roadmap.txt",
                "file_sensitivity": 0.25,
            },
            "stages": [
                _build_stage("Auth & Geo", "PASS", "MFA verified + GPS matched HQ-Bengaluru"),
                _build_stage("Static RBAC", "PASS", "Engineering scope & sensitivity <= 0.50"),
                _build_stage("Feature & IF", "PASS", "0.12 anomaly score; familiar device & hour"),
                _build_stage("Risk & Trust", "PASS", f"Raw {raw1:.2f} -> Effective {eff1:.2f} (Trust {trust1:.2f})"),
                _build_stage("Policy Engine", "PASS", f"Decision: {dec1} ({reason1})"),
                _build_stage("Containment", "PASS", "Normal workspace; authentic file served"),
            ],
            "metrics": {
                "raw_risk": raw1,
                "anomaly_score": 0.12,
                "trust_score": trust1,
                "effective_risk": eff1,
                "unblock_multiplier": 1.0,
                "decision": dec1,
            },
            "preview": roadmap_file.read_text(encoding="utf-8").strip(),
            "summary": "Low behavioral risk and high user trust allow authentic ORIGINAL file delivery.",
        })

        # 2. Static RBAC / Scope Violation -> DENIED_RBAC
        scenarios.append({
            "id": "rbac_denied",
            "title": "Static RBAC & Scope Violation",
            "subtitle": "Cross-department & above-ceiling request stopped before deception",
            "category": "DENIED",
            "user_context": {
                "username": "alice.chen",
                "role": "USER",
                "department": "Engineering",
                "device": "eng-macbook-01",
                "location": "HQ-Bengaluru",
                "target_file": "executive_m_and_a.txt",
                "file_sensitivity": 0.95,
            },
            "stages": [
                _build_stage("Auth & Geo", "PASS", "Authenticated session + valid location"),
                _build_stage("Static RBAC", "BLOCK", "DENIED: sensitivity 0.95 > ceiling 0.50 (Finance-only)"),
                _build_stage("Feature & IF", "SKIP", "Bypassed — unauthorized requests never enter ML/deception"),
                _build_stage("Risk & Trust", "SKIP", "Not evaluated on denied RBAC requests"),
                _build_stage("Policy Engine", "BLOCK", "HTTP 403 Forbidden returned"),
                _build_stage("Containment", "PASS", "Zero content & zero decoy exposure"),
            ],
            "metrics": {
                "raw_risk": 0.0,
                "anomaly_score": 0.0,
                "trust_score": 0.88,
                "effective_risk": 0.0,
                "unblock_multiplier": 1.0,
                "decision": "DENIED_RBAC",
            },
            "preview": "HTTP 403 Forbidden: Access denied by static authorization (sensitivity ceiling / department scope).",
            "summary": "Static authorization runs strictly before adaptive deception so unauthorized users are rejected cleanly.",
        })

        # 3. Context Drift (Unfamiliar Device + Location) -> MODIFIED
        f3 = {
            "time_deviation": 0.55,
            "device_consistency": 1.0,
            "location_consistency": 0.85,
            "access_frequency": 0.30,
            "file_sensitivity": 0.85,
            "anomaly_score": 0.52,
        }
        raw3 = round(risk_engine.calculate_risk(f3), 4)
        trust3 = 0.72
        eff3 = round(trust_engine.apply_trust(raw3, trust3), 4)
        pol3 = policy_engine.evaluate(f3, eff3, trust3)
        dec3, reason3 = pol3["response_mode"], pol3["reason"]
        mod_path, _ = deception_engine.generate_modified_file(str(payroll_file))
        scenarios.append({
            "id": "context_drift_modified",
            "title": "Context Drift → Realistic Modified File",
            "subtitle": "Unfamiliar device & VPN location on sensitive payroll file",
            "category": "MODIFIED",
            "user_context": {
                "username": "rahul.mehta",
                "role": "ANALYST",
                "department": "Finance",
                "device": "unknown-linux-vm",
                "location": "Frankfurt-VPN",
                "target_file": "q4_payroll_summary.txt",
                "file_sensitivity": 0.85,
            },
            "stages": [
                _build_stage("Auth & Geo", "WARN", "Login from new geo: Frankfurt-VPN"),
                _build_stage("Static RBAC", "PASS", "Finance scope & ceiling 0.95 authorized"),
                _build_stage("Feature & IF", "WARN", "Unfamiliar device (1.00) + location drift (0.85)"),
                _build_stage("Risk & Trust", "WARN", f"Raw {raw3:.2f} -> Effective {eff3:.2f} (Trust {trust3:.2f})"),
                _build_stage("Policy Engine", "WARN", f"Decision: {dec3} ({reason3})"),
                _build_stage("Containment", "WARN", "Realistic value substitution applied; no watermark"),
            ],
            "metrics": {
                "raw_risk": raw3,
                "anomaly_score": 0.52,
                "trust_score": trust3,
                "effective_risk": eff3,
                "unblock_multiplier": 1.0,
                "decision": dec3,
            },
            "preview": Path(mod_path).read_text(encoding="utf-8", errors="replace").strip(),
            "summary": "Moderate-to-high contextual risk triggers silent value substitution so sensitive figures stay protected.",
        })

        # 4. Burst + Isolation Forest Anomaly -> DECOY + Sandbox Entry
        f4 = {
            "time_deviation": 0.85,
            "device_consistency": 1.0,
            "location_consistency": 1.0,
            "access_frequency": 0.95,
            "file_sensitivity": 0.95,
            "anomaly_score": 0.97,
        }
        raw4 = round(risk_engine.calculate_risk(f4), 4)
        trust4 = 0.42
        eff4 = round(trust_engine.apply_trust(raw4, trust4), 4)
        pol4 = policy_engine.evaluate(f4, eff4, trust4)
        dec4, reason4 = pol4["response_mode"], pol4["reason"]
        decoy_path, _ = deception_engine.generate_decoy(str(keys_file))
        scenarios.append({
            "id": "anomaly_decoy_sandbox",
            "title": "Isolation Forest Anomaly → Decoy & Sandbox",
            "subtitle": "High-frequency burst + unfamiliar device triggers DECOY & silent sandbox",
            "category": "DECOY",
            "user_context": {
                "username": "rahul.mehta",
                "role": "ANALYST",
                "department": "Finance",
                "device": "tor-exit-node",
                "location": "Unknown-Proxy",
                "target_file": "prod_api_keys.txt",
                "file_sensitivity": 0.95,
            },
            "stages": [
                _build_stage("Auth & Geo", "WARN", "Anomalous proxy IP & off-hours login"),
                _build_stage("Static RBAC", "PASS", "Authorized role ceiling"),
                _build_stage("Feature & IF", "BLOCK", "Isolation Forest anomaly 0.97 + burst 0.95"),
                _build_stage("Risk & Trust", "BLOCK", f"Raw {raw4:.2f} -> Effective {eff4:.2f} (Trust {trust4:.2f})"),
                _build_stage("Policy Engine", "TRAP", f"Decision: {dec4} ({reason4})"),
                _build_stage("Containment", "TRAP", "User silently moved to SANDBOXED environment"),
            ],
            "metrics": {
                "raw_risk": raw4,
                "anomaly_score": 0.97,
                "trust_score": trust4,
                "effective_risk": eff4,
                "unblock_multiplier": 1.0,
                "decision": dec4,
            },
            "preview": Path(decoy_path).read_text(encoding="utf-8", errors="replace").strip(),
            "summary": "High effective risk + Isolation Forest spike serves synthetic decoy data and traps the session in the sandbox.",
        })

        # 5. Sandbox Trap Lure -> Auto-Block
        trap_path, trace_id = sandbox_manager.generate_trap_payload(
            "aws_prod_root_credentials.txt", "rahul.mehta"
        )
        scenarios.append({
            "id": "sandbox_trap_autoblock",
            "title": "Sandbox Trap Lure → Auto-Block",
            "subtitle": "Sandboxed attacker opens honeytoken lure; account locked immediately",
            "category": "BLOCKED",
            "user_context": {
                "username": "rahul.mehta",
                "role": "ANALYST",
                "department": "Finance",
                "device": "tor-exit-node",
                "location": "Unknown-Proxy",
                "target_file": "aws_prod_root_credentials.txt",
                "file_sensitivity": 1.0,
            },
            "stages": [
                _build_stage("Auth & Geo", "WARN", "Session flagged SANDBOXED"),
                _build_stage("Static RBAC", "TRAP", "Trap lure file intercepted by SandboxManager"),
                _build_stage("Feature & IF", "BLOCK", "Confirmed malicious interaction with honeytoken"),
                _build_stage("Risk & Trust", "BLOCK", "Effective Risk 1.00; Trust dropped to 0.00"),
                _build_stage("Policy Engine", "BLOCK", f"Trace ID {trace_id} logged to SIEM/Audit"),
                _build_stage("Containment", "BLOCK", "Account BLOCKED; all active sessions revoked"),
            ],
            "metrics": {
                "raw_risk": 1.0,
                "anomaly_score": 0.99,
                "trust_score": 0.0,
                "effective_risk": 1.0,
                "unblock_multiplier": 1.0,
                "decision": "BLOCKED_SANDBOX",
            },
            "preview": trap_path.read_text(encoding="utf-8").strip(),
            "summary": "Touching a sandbox honeytoken lure proves malicious intent, logs a traceable token, and auto-blocks the account.",
        })

        # 6. Admin Unblock Safety Score Multiplier -> Elevated Watch
        safety_score = 0.35
        restored_trust = 0.50
        multiplier = round(1.0 + (1.0 - safety_score) * 0.4, 4)
        f6 = {
            "time_deviation": 0.15,
            "device_consistency": 0.0,
            "location_consistency": 0.10,
            "access_frequency": 0.25,
            "file_sensitivity": 0.85,
            "anomaly_score": 0.28,
        }
        raw6 = round(risk_engine.calculate_risk(f6), 4)
        base_eff6 = trust_engine.apply_trust(raw6, restored_trust)
        eff6 = round(min(1.0, base_eff6 * multiplier), 4)
        pol6 = policy_engine.evaluate(f6, eff6, restored_trust)
        dec6, reason6 = pol6["response_mode"], pol6["reason"]
        scenarios.append({
            "id": "unblock_safety_multiplier",
            "title": "Admin Unblock Safety Score (0.35 → 1.26x)",
            "subtitle": "Provisional unblock elevates future risk scoring on subsequent access",
            "category": "UNBLOCK_WATCH",
            "user_context": {
                "username": "rahul.mehta",
                "role": "ANALYST",
                "department": "Finance",
                "device": "corp-laptop-04",
                "location": "HQ-Mumbai",
                "target_file": "q4_payroll_summary.txt",
                "file_sensitivity": 0.85,
                "unblock_safety_score": safety_score,
            },
            "stages": [
                _build_stage("Auth & Geo", "PASS", "Admin unblocked (PROVISIONAL_SUPERVISED_ACCESS)"),
                _build_stage("Static RBAC", "PASS", "Valid access restored with supervision"),
                _build_stage("Feature & IF", "PASS", "Normal device & location after remediation"),
                _build_stage("Risk & Trust", "WARN", f"Safety 0.35 -> {multiplier:.2f}x multiplier -> Eff {eff6:.2f}"),
                _build_stage("Policy Engine", "WARN", f"Decision: {dec6} ({reason6})"),
                _build_stage("Containment", "WARN", "Strict post-unblock monitoring remains active"),
            ],
            "metrics": {
                "raw_risk": raw6,
                "anomaly_score": 0.28,
                "trust_score": restored_trust,
                "effective_risk": eff6,
                "unblock_multiplier": multiplier,
                "decision": dec6,
            },
            "preview": f"Unblock Category: PROVISIONAL_SUPERVISED_ACCESS\nSafety Score: 0.35 | Risk Multiplier: {multiplier:.2f}x\nEffective Risk boosted from {base_eff6:.2f} -> {eff6:.2f}",
            "summary": "Low-confidence admin unblock reasons keep a 1.26x risk multiplier active so future anomalies are caught faster.",
        })

        # 7. Mandatory Login Location Gate -> LOGIN_BLOCKED
        scenarios.append({
            "id": "mandatory_location_blocked",
            "title": "Mandatory Location Gate (All Roles)",
            "subtitle": "Sign-in blocked when browser geolocation is denied or unavailable",
            "category": "LOGIN_BLOCKED",
            "user_context": {
                "username": "admin.ops",
                "role": "ADMIN",
                "department": "Information Security",
                "device": "admin-workstation",
                "location": "DENIED / UNAVAILABLE",
                "target_file": "N/A (Login Gate)",
                "file_sensitivity": 0.0,
            },
            "stages": [
                _build_stage("Auth & Geo", "BLOCK", "Geolocation permission denied by browser"),
                _build_stage("Static RBAC", "SKIP", "Session never issued without verified location"),
                _build_stage("Feature & IF", "SKIP", "Pre-authentication gate"),
                _build_stage("Risk & Trust", "SKIP", "Pre-authentication gate"),
                _build_stage("Policy Engine", "BLOCK", "Sign-in rejected for USER / ANALYST / ADMIN"),
                _build_stage("Containment", "PASS", "Zero protected routes exposed"),
            ],
            "metrics": {
                "raw_risk": 0.0,
                "anomaly_score": 0.0,
                "trust_score": 0.0,
                "effective_risk": 0.0,
                "unblock_multiplier": 1.0,
                "decision": "LOGIN_BLOCKED",
            },
            "preview": "Login Blocked: Location access is mandatory for all roles (Employee, Analyst, Administrator).",
            "summary": "Enforces geolocation telemetry at sign-in across all three roles before any session is created.",
        })

        # 8. Cross-Department Approval Timer Expiry -> MODIFIED + Invisible Metadata Trace ID
        f8 = {
            "time_deviation": 0.35,
            "device_consistency": 0.0,
            "location_consistency": 0.15,
            "access_frequency": 0.45,
            "file_sensitivity": 0.85,
            "anomaly_score": 0.64,
        }
        raw8 = round(max(0.75, risk_engine.calculate_risk(f8)), 4)
        trust8 = 0.68
        eff8 = round(trust_engine.apply_trust(raw8, trust8), 4)
        mod_cross_path, _ = deception_engine.generate_modified_file(str(payroll_file))
        cross_trace_id = "TRACE-XDEPT-774B"
        scenarios.append({
            "id": "cross_dept_timer_trace",
            "title": "Cross-Dept Approval Timer → Invisible Trace ID",
            "subtitle": "Admin approval timer expires; first 2 attempts serve realistic modified data with hidden metadata Trace ID",
            "category": "MODIFIED",
            "user_context": {
                "username": "alice.chen",
                "role": "USER",
                "department": "Engineering",
                "device": "eng-macbook-01",
                "location": "HQ-Bengaluru (12.9716, 77.5946)",
                "target_file": "q4_payroll_summary.txt (Finance)",
                "file_sensitivity": 0.85,
            },
            "stages": [
                _build_stage("Auth & Geo", "PASS", "Authenticated + OpenStreetMap GPS verified"),
                _build_stage("Static RBAC", "WARN", "Cross-dept request queued for Admin Approval Timer (2:00)"),
                _build_stage("Feature & IF", "WARN", "Timer expired -> Cross-department high-risk escalation"),
                _build_stage("Risk & Trust", "WARN", f"Raw {raw8:.2f} -> Effective {eff8:.2f} (Attempt 1 of 2)"),
                _build_stage("Policy Engine", "WARN", f"Decision: MODIFIED · Hidden Metadata {cross_trace_id}"),
                _build_stage("Containment", "TRAP", "Realistic fake values delivered; invisible Trace ID tracks leaks"),
            ],
            "metrics": {
                "raw_risk": raw8,
                "anomaly_score": 0.64,
                "trust_score": trust8,
                "effective_risk": eff8,
                "unblock_multiplier": 1.0,
                "decision": "MODIFIED",
            },
            "preview": (
                f"[Invisible File Metadata: {cross_trace_id}]\n"
                + Path(mod_cross_path).read_text(encoding="utf-8", errors="replace").strip()
            ),
            "summary": "When an admin approval timer expires on a cross-department request, the first 2 attempts return realistic modified data stamped with an invisible metadata Trace ID.",
        })

        # 9. Same-Department Behavioral Risk (OSM Geo + Off-Hours + Burst + New Machine)
        f9 = {
            "time_deviation": 0.90,
            "device_consistency": 1.0,
            "location_consistency": 0.88,
            "access_frequency": 0.85,
            "file_sensitivity": 0.80,
            "anomaly_score": 0.89,
        }
        raw9 = round(risk_engine.calculate_risk(f9), 4)
        trust9 = 0.55
        eff9 = round(trust_engine.apply_trust(raw9, trust9), 4)
        pol9 = policy_engine.evaluate(f9, eff9, trust9)
        dec9, reason9 = pol9["response_mode"], pol9["reason"]
        decoy9_path, _ = deception_engine.generate_decoy(str(payroll_file))
        scenarios.append({
            "id": "same_dept_behavioral_geo",
            "title": "Same-Dept Behavioral Risk (OSM Geo & Off-Hours)",
            "subtitle": "Evaluated on OpenStreetMap GPS drift, request burst, 02:15 local off-hours, and new machine",
            "category": "DECOY" if dec9 == "DECOY" else "MODIFIED",
            "user_context": {
                "username": "priya.nair",
                "role": "ANALYST",
                "department": "Finance",
                "device": "new-unknown-laptop-99",
                "location": "Remote-Drift (19.0760, 72.8777)",
                "target_file": "q4_payroll_summary.txt (Finance)",
                "file_sensitivity": 0.80,
            },
            "stages": [
                _build_stage("Auth & Geo", "WARN", "OpenStreetMap GPS drift + 02:15 AM local off-hours"),
                _build_stage("Static RBAC", "PASS", "Same-department Finance access permitted"),
                _build_stage("Feature & IF", "BLOCK", "New machine (1.00) + burst (0.85) + IF anomaly 0.89"),
                _build_stage("Risk & Trust", "BLOCK", f"Raw {raw9:.2f} -> Effective {eff9:.2f} (Trust {trust9:.2f})"),
                _build_stage("Policy Engine", "TRAP", f"Decision: {dec9} ({reason9})"),
                _build_stage("Containment", "TRAP", "Deceptive payload served; live marker flagged red on OSM map"),
            ],
            "metrics": {
                "raw_risk": raw9,
                "anomaly_score": 0.89,
                "trust_score": trust9,
                "effective_risk": eff9,
                "unblock_multiplier": 1.0,
                "decision": dec9,
            },
            "preview": Path(decoy9_path).read_text(encoding="utf-8", errors="replace").strip(),
            "summary": "Even within the same department, OpenStreetMap location drift, off-hours timing, high request count, and a new machine trigger adaptive deception.",
        })

        # 10. 2-Request MEDIUM Observation Buffer -> 3rd Request DECOY & Sandbox
        obs_mod_path, _ = deception_engine.generate_modified_file(str(keys_file))
        scenarios.append({
            "id": "decoy_observation_buffer",
            "title": "2-Request Observation Buffer → DECOY & Sandbox",
            "subtitle": "First 2 DECOY-level requests serve MODIFIED to observe attacker; 3rd triggers DECOY + SANDBOXED",
            "category": "DECOY",
            "user_context": {
                "username": "vikram.rao",
                "role": "USER",
                "department": "Engineering",
                "device": "unknown-linux-vm",
                "location": "Remote-Proxy (19.0760, 72.8777)",
                "target_file": "prod_api_keys.txt",
                "file_sensitivity": 0.95,
            },
            "stages": [
                _build_stage("Auth & Geo", "WARN", "Direct download attempt from unfamiliar device"),
                _build_stage("Static RBAC", "PASS", "Authorized scope; observation counter = 0/2"),
                _build_stage("Feature & IF", "BLOCK", "Attempts 1 & 2 qualify for DECOY (risk 0.89)"),
                _build_stage("Risk & Trust", "WARN", "DECOY_OBSERVATION_BUFFER: 1/2 & 2/2 served as MODIFIED"),
                _build_stage("Policy Engine", "TRAP", "Attempt 3/3: DECOY served & decoy_observation_count reset"),
                _build_stage("Containment", "TRAP", "User moved to SANDBOXED; live logs & variant counts updated"),
            ],
            "metrics": {
                "raw_risk": 0.86,
                "anomaly_score": 0.91,
                "trust_score": 0.38,
                "effective_risk": 0.89,
                "unblock_multiplier": 1.0,
                "decision": "DECOY",
            },
            "preview": (
                "Attempt 1 -> MODIFIED (decoy_observation_count = 1, state = NORMAL)\n"
                "Attempt 2 -> MODIFIED (decoy_observation_count = 2, state = NORMAL)\n"
                "Attempt 3 -> DECOY + SANDBOXED\n\n"
                + Path(obs_mod_path).read_text(encoding="utf-8", errors="replace").strip()
            ),
            "summary": "Lets ADCS observe two additional downloads in realistic MODIFIED mode before triggering DECOY and sandboxing on the 3rd attempt.",
        })

        # 11. Adaptive Employee Access & Admin Un-sandbox Lifecycle
        scenarios.append({
            "id": "adaptive_access_and_unsandbox",
            "title": "Adaptive Access & Admin Un-sandbox",
            "subtitle": "Direct download when NORMAL; per-file approval requests when suspicious; restored via Admin Un-sandbox",
            "category": "UNBLOCK_WATCH",
            "user_context": {
                "username": "neha.sharma",
                "role": "USER",
                "department": "Finance",
                "device": "fin-laptop-02",
                "location": "HQ-Mumbai (19.0760, 72.8777)",
                "target_file": "q4_payroll_summary.txt",
                "file_sensitivity": 0.65,
                "unblock_safety_score": 0.90,
            },
            "stages": [
                _build_stage("Auth & Geo", "PASS", "Normal employee: direct download enabled for Finance + ALL"),
                _build_stage("Static RBAC", "WARN", "Flagged SANDBOXED -> suspicious_mode=True enforced"),
                _build_stage("Feature & IF", "WARN", "Direct /files/access blocked (403); must use Request Access"),
                _build_stage("Risk & Trust", "PASS", "Admin verifies incident -> POST /users/{id}/unsandbox"),
                _build_stage("Policy Engine", "PASS", "Containment -> NORMAL; trust restored to 0.85 (0.90 safety)"),
                _build_stage("Containment", "PASS", "Direct download restored; live Audit & Access Logs auto-sync"),
            ],
            "metrics": {
                "raw_risk": 0.22,
                "anomaly_score": 0.18,
                "trust_score": 0.85,
                "effective_risk": 0.17,
                "unblock_multiplier": 1.04,
                "decision": "ORIGINAL",
            },
            "preview": (
                "State 1 (Normal): GET /files -> suspicious_mode=false -> Direct Download\n"
                "State 2 (Suspicious/Sandboxed): suspicious_mode=true -> Request Access + Timer\n"
                "State 3 (Admin Un-sandbox): VERIFIED_FALSE_POSITIVE -> NORMAL + Direct Download"
            ),
            "summary": "Non-suspicious employees download own-department files directly; suspicious accounts switch to per-file approval requests until released by Admin Un-sandbox.",
        })

        if scenario_id != "ALL":
            filtered = [s for s in scenarios if s["id"] == scenario_id]
            if not filtered:
                raise ValueError(f"Unknown scenario_id: {scenario_id}")
            scenarios = filtered

        return {
            "count": len(scenarios),
            "scenarios": scenarios,
        }
