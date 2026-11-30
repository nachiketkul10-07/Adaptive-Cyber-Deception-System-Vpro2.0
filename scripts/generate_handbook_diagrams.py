"""
ADCS Master Handbook Diagram Generator
Generates all 18 colorful, publication-grade architectural and algorithmic diagrams
in docs/ADCS_Handbook_Assets/ with matching Mermaid source files.
"""

import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from pathlib import Path

OUT_DIR = Path("docs/ADCS_Handbook_Assets")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Visual Identity Palette
BG_COLOR = "#0A192F"       # Deep midnight navy
CARD_BG = "#112240"        # Card background
CARD_BORDER = "#233554"    # Subtle border
TEAL = "#00C9A7"           # Primary highlight / verified / core
CYAN = "#00B4D8"           # Secondary highlight / data / network
AMBER = "#FFB703"          # Warning / moderate risk / context
RED = "#E63946"            # High risk / threat / decoy / block
WHITE = "#F8FAFC"          # Primary text
GRAY = "#94A3B8"           # Secondary / muted text
GRAY_DARK = "#64748B"      # Subdued notes

def setup_canvas(width=10, height=6, title="", subtitle=""):
    fig, ax = plt.subplots(figsize=(width, height), dpi=200)
    fig.patch.set_facecolor(BG_COLOR)
    ax.set_facecolor(BG_COLOR)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis('off')
    
    if title:
        ax.text(4, 94, title, fontsize=14, fontweight='bold', color=WHITE, fontfamily='sans-serif')
    if subtitle:
        ax.text(4, 89, subtitle, fontsize=9, color=CYAN, fontfamily='sans-serif')
        
    return fig, ax

def draw_card(ax, x, y, w, h, title, subtitle="", badge="", badge_color=TEAL, border_color=CARD_BORDER, bg_color=CARD_BG):
    rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=1.2",
                                  facecolor=bg_color, edgecolor=border_color, linewidth=1.5)
    ax.add_patch(rect)
    if badge:
        ax.text(x + w - 2, y + h - 3, badge, fontsize=7, fontweight='bold', color=badge_color,
                ha='right', va='top', fontfamily='monospace',
                bbox=dict(boxstyle="round,pad=0.3", facecolor=BG_COLOR, edgecolor=badge_color, linewidth=0.8))
    ax.text(x + 2, y + h - 4, title, fontsize=9, fontweight='bold', color=WHITE, va='top', fontfamily='sans-serif')
    if subtitle:
        ax.text(x + 2, y + 2, subtitle, fontsize=7.5, color=GRAY, va='bottom', fontfamily='sans-serif', wrap=True)

def draw_arrow(ax, x1, y1, x2, y2, color=CYAN, text="", text_offset=(0, 2), style="->", lw=1.5):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle=style, color=color, lw=lw, shrinkA=3, shrinkB=3))
    if text:
        mid_x = (x1 + x2) / 2 + text_offset[0]
        mid_y = (y1 + y2) / 2 + text_offset[1]
        ax.text(mid_x, mid_y, text, fontsize=7.5, fontweight='bold', color=color,
                ha='center', va='center', fontfamily='sans-serif',
                bbox=dict(boxstyle="round,pad=0.2", facecolor=BG_COLOR, edgecolor="none", alpha=0.9))

# ==============================================================================
# 1. ADCS OVERVIEW
# ==============================================================================
def gen_d01():
    fig, ax = setup_canvas(11, 5.5, "DIAGRAM 1: ADCS CONCEPTUAL ARCHITECTURE & HIGH-LEVEL PIPELINE",
                           "Adaptive cyber deception mediating protected-file access with dynamic response modes")
    
    stages = [
        ("1. Identity & Context", "User, Session, Device, Time\nZero-Trust Identity Extraction", TEAL, 4),
        ("2. Static Authorization", "Role, Scope, Status, Sensitivity Ceiling\nFail-Closed ACL Verification", CYAN, 23.5),
        ("3. Behavioral Risk", "Time, Device match, Access Frequency\nPer-User Isolation Forest Model", AMBER, 43),
        ("4. Trust Modulation", "Continuous Verification, EWMA Trust\nEffective Risk = Raw Risk * (1 - 0.3*T)", TEAL, 62.5),
        ("5. Dynamic Decision", "Original (Low) | Modified (First)\nDecoy (High Threat / Repeated)", RED, 82),
    ]
    
    for title, desc, color, x in stages:
        draw_card(ax, x, 40, 14, 38, title, desc, border_color=color)
        
    for i in range(len(stages) - 1):
        x1 = stages[i][3] + 14
        x2 = stages[i+1][3]
        draw_arrow(ax, x1, 59, x2, 59, color=CYAN)
        
    # Bottom responses
    draw_card(ax, 10, 10, 24, 18, "ORIGINAL MODE", "Low Risk (< 0.40)\nAuthentic file, exact byte hash", badge="PASS", badge_color=TEAL, border_color=TEAL)
    draw_card(ax, 38, 10, 24, 18, "MODIFIED MODE", "First Access / Moderate Risk\nMasked sensitive fields + HMAC Trace", badge="REDACTED", badge_color=AMBER, border_color=AMBER)
    draw_card(ax, 66, 10, 24, 18, "DECOY MODE", "High Risk / Repeated Burst (> 0.70)\nSynthetic honeytoken traps attacker", badge="DECEPTION", badge_color=RED, border_color=RED)
    
    draw_arrow(ax, 89, 40, 22, 28, color=TEAL, text="Low Risk", text_offset=(-5, 0))
    draw_arrow(ax, 89, 40, 50, 28, color=AMBER, text="First Sens", text_offset=(0, 2))
    draw_arrow(ax, 89, 40, 78, 28, color=RED, text="Threat / Decoy", text_offset=(5, 0))
    
    fig.savefig(OUT_DIR / "diagram_01_adcs_overview.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 2. FULL SYSTEM ARCHITECTURE
# ==============================================================================
def gen_d02():
    fig, ax = setup_canvas(12, 7, "DIAGRAM 2: ADCS COMPREHENSIVE MULTI-LAYER SYSTEM ARCHITECTURE",
                           "End-to-end component topology from client presentation to cryptographic storage")
    
    # Layer 1: Client
    draw_card(ax, 4, 68, 20, 18, "Client Presentation", "React 19 + TypeScript + Vite\nTailwind CSS, Client Table\nSPA Role Routing & MFA Views", badge="UI LAYER", badge_color=CYAN)
    
    # Layer 2: API Gateway
    draw_card(ax, 28, 68, 20, 18, "FastAPI Gateway", "Session Auth & MFA Verification\nStep-Up Gate (15m window)\nCORS, CSRF Token, Secure Cookies", badge="API LAYER", badge_color=TEAL)
    
    # Layer 3: Mediation & Interceptor
    draw_card(ax, 52, 68, 20, 18, "File Interceptor", "Path Traversal Containment\nProtected Storage Validation\nRegistration & Scope Resolution", badge="MEDIATOR", badge_color=TEAL)
    
    # Layer 4: Intelligence Engines
    draw_card(ax, 76, 68, 20, 18, "Behavior & Features", "Timezone & Local Hour Provider\nDevice Familiarity & History Count\nPost-Deception Retry Derivation", badge="ENGINE", badge_color=AMBER)
    
    # Mid Layer: Risk & Trust & Policy
    draw_card(ax, 4, 38, 28, 22, "Risk & Anomaly Engine", "8-Feature Weighted Normalization\nIsolation Forest Unsupervised Baseline\nEmpirical Upper-Tail Percentile Score", badge="RISK SCORING", badge_color=AMBER)
    
    draw_card(ax, 36, 38, 28, 22, "Trust & Continuous Verif", "EWMA Prior Trust Modulation\nLight/Standard/High Cadence Tiers\nFeedback-Driven Model Refresh", badge="TRUST ENGINE", badge_color=TEAL)
    
    draw_card(ax, 68, 38, 28, 22, "Policy Decision Engine", "Deterministic Thresholds (0.40/0.70)\nSensitive First/Repeated Access Rules\nBounded Moderate Randomization (20%)", badge="DECISION", badge_color=RED)
    
    # Bottom Layer: Deception & Storage
    draw_card(ax, 4, 8, 44, 22, "Dynamic Deception Engine", "TXT, CSV, PDF, DOCX, XLSX Format Handlers\nPyMuPDF Layout Redaction, Cell-Level Masking\nCryptographic HMAC Watermark & Trace Injection", badge="DECEPTION", badge_color=RED)
    
    draw_card(ax, 52, 8, 44, 22, "Data & Audit Storage", "SQLite Relational Stores (13 Tables)\nKeyed HMAC Tamper-Evident Audit Chain\nTrace Correlation & Incident Alerts Engine", badge="STORAGE", badge_color=CYAN)
    
    # Connectors
    draw_arrow(ax, 24, 77, 28, 77, color=CYAN, text="HTTP/Cookie")
    draw_arrow(ax, 48, 77, 52, 77, color=TEAL, text="Validated")
    draw_arrow(ax, 72, 77, 76, 77, color=TEAL, text="Resolve")
    draw_arrow(ax, 86, 68, 20, 60, color=AMBER, text="Features")
    draw_arrow(ax, 32, 49, 36, 49, color=TEAL, text="Raw Risk")
    draw_arrow(ax, 64, 49, 68, 49, color=AMBER, text="Eff. Risk")
    draw_arrow(ax, 82, 38, 30, 30, color=RED, text="Policy Mode")
    draw_arrow(ax, 48, 19, 52, 19, color=CYAN, text="Audit / Trace")
    
    fig.savefig(OUT_DIR / "diagram_02_system_architecture.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 3. DETAILED REQUEST SEQUENCE
# ==============================================================================
def gen_d03():
    fig, ax = setup_canvas(11, 7, "DIAGRAM 3: END-TO-END ACCESS REQUEST PROCESSING SEQUENCE",
                           "Chronological lifecycle of a file access request through all verification gates")
    
    cols = [("User / Browser", 10), ("FastAPI Auth", 28), ("Interceptor", 46),
            ("Risk & Trust", 64), ("Policy & Deception", 82), ("Audit & DB", 95)]
    
    for label, x in cols:
        ax.text(x, 85, label, fontsize=8.5, fontweight='bold', color=CYAN, ha='center', fontfamily='sans-serif')
        ax.plot([x, x], [10, 83], color=CARD_BORDER, linestyle='--', lw=1)
        
    steps = [
        (10, 28, 78, "1. POST /files/access {filename}", CYAN),
        (28, 28, 72, "2. Resolve session, verify MFA & Role", TEAL),
        (28, 46, 66, "3. Check file registration & ACL scope", TEAL),
        (46, 64, 60, "4. Extract 8 features & calculate Risk/Trust", AMBER),
        (64, 82, 54, "5. Evaluate Policy Engine -> ORIGINAL/MOD/DECOY", AMBER),
        (82, 82, 48, "6. Format deception transform & trace insertion", RED),
        (82, 95, 42, "7. Commit access event & HMAC audit row", CYAN),
        (82, 10, 36, "8. Stream response file with private headers", TEAL),
        (10, 95, 26, "9. (Optional) Trace watermark detected -> Alert", RED),
    ]
    
    for x1, x2, y, txt, col in steps:
        if x1 == x2:
            ax.annotate("", xy=(x1+3, y-2), xytext=(x1, y+2),
                        arrowprops=dict(arrowstyle="->", color=col, lw=1.2, connectionstyle="arc3,rad=-0.5"))
            ax.text(x1 + 4, y, txt, fontsize=7, color=col, va='center', fontfamily='sans-serif')
        else:
            draw_arrow(ax, x1, y, x2, y, color=col, text=txt, text_offset=(0, 2))
            
    fig.savefig(OUT_DIR / "diagram_03_request_sequence.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 4. AUTHORIZATION VS ADAPTIVE DECISION
# ==============================================================================
def gen_d04():
    fig, ax = setup_canvas(10, 5.5, "DIAGRAM 4: STATIC AUTHORIZATION VS. ADAPTIVE DECEPTION DECISION",
                           "Separation of concerns: Permission verification strictly precedes deception logic")
    
    # Left: Static Authorization
    draw_card(ax, 4, 15, 42, 70, "TIER 1: STATIC AUTHORIZATION",
              "Enforces Zero-Trust Access Boundary:\n"
              "• Is the user session valid & MFA-verified?\n"
              "• Is the account ACTIVE (not locked/disabled)?\n"
              "• Is the file registered and ENABLED in storage?\n"
              "• Does user clearance >= file sensitivity ceiling?\n"
              "• Does user match access scope (ALL/DEPT/ROLE/USER)?\n\n"
              "CRITICAL SECURITY RULE:\n"
              "Unauthorized requests receive immediate HTTP 404.\n"
              "Deception is NEVER used to bypass permission denial.",
              badge="MANDATORY GATE", badge_color=CYAN, border_color=CYAN)
    
    # Right: Adaptive Decision
    draw_card(ax, 54, 15, 42, 70, "TIER 2: ADAPTIVE DECEPTION DECISION",
              "Executes ONLY on Authorized Requests:\n"
              "• Behavioral Context: Normal vs Off-hours local time?\n"
              "• Hardware Context: Stored device vs Unknown hardware?\n"
              "• Frequency Anomaly: Normal access vs Rapid burst?\n"
              "• Anomaly Detector: IsolationForest upper-tail score?\n"
              "• Trust Modulation: Prior EWMA trust discount?\n"
              "• Policy Rules: First access or repeated harvesting?\n\n"
              "DYNAMIC RESPONSE MODES:\n"
              "• Low Risk -> ORIGINAL authentic file\n"
              "• Moderate Risk / First Access -> MODIFIED redacted\n"
              "• High Threat / Anomaly -> DECOY honeytoken trap",
              badge="DYNAMIC POLICY", badge_color=AMBER, border_color=AMBER)
    
    draw_arrow(ax, 46, 50, 54, 50, color=TEAL, text="Authorized Only", text_offset=(0, 3), lw=2)
    
    fig.savefig(OUT_DIR / "diagram_04_auth_vs_adaptive.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 5. DECISION TREE
# ==============================================================================
def gen_d05():
    fig, ax = setup_canvas(11, 6, "DIAGRAM 5: ADCS POLICY ENGINE DECISION LOGIC TREE",
                           "Deterministic thresholding, special sensitive policies, and bounded randomization")
    
    draw_card(ax, 38, 76, 24, 12, "Authorized Request", "Effective Risk & Sensitivity evaluated", border_color=CYAN)
    
    draw_card(ax, 6, 52, 26, 15, "Special Policy 1: Repeated", "Sens >= 0.8 & User requested\n5+ times within short window", badge="RULE TRIGGER", badge_color=RED, border_color=RED)
    draw_card(ax, 37, 52, 26, 15, "Special Policy 2: First Access", "Sens >= 0.8 & User history\nhas zero prior access to file", badge="RULE TRIGGER", badge_color=AMBER, border_color=AMBER)
    draw_card(ax, 68, 52, 26, 15, "Threshold Evaluation", "Evaluate against persisted\nModerate (0.40) & High (0.70)", badge="BAND EVAL", badge_color=CYAN, border_color=CYAN)
    
    draw_arrow(ax, 42, 76, 19, 67, color=RED, text="Repeated Burst", text_offset=(-6, 0))
    draw_arrow(ax, 50, 76, 50, 67, color=AMBER, text="First Access", text_offset=(0, 2))
    draw_arrow(ax, 58, 76, 81, 67, color=CYAN, text="Normal Flow", text_offset=(6, 0))
    
    # Outcomes
    draw_card(ax, 6, 15, 26, 22, "DECOY RESPONSE", "Response Mode: DECOY\nManufacture synthetic honeytokens\nEmbed distinct HMAC watermark\nRecord DECOY in access_events", badge="DECEPTION", badge_color=RED, border_color=RED)
    draw_card(ax, 37, 15, 26, 22, "MODIFIED RESPONSE", "Response Mode: MODIFIED\nMask sensitive fields (Salary/SSN)\nEmbed per-response trace marker\nRecord MODIFIED in access_events", badge="REDACTED", badge_color=AMBER, border_color=AMBER)
    draw_card(ax, 68, 15, 26, 22, "ORIGINAL RESPONSE", "Response Mode: ORIGINAL\nStream authentic source bytes\nZero modification or trace marker\nRecord ORIGINAL in access_events", badge="GENUINE", badge_color=TEAL, border_color=TEAL)
    
    draw_arrow(ax, 19, 52, 19, 37, color=RED)
    draw_arrow(ax, 50, 52, 50, 37, color=AMBER)
    draw_arrow(ax, 75, 52, 81, 37, color=TEAL, text="Risk < 0.40")
    draw_arrow(ax, 75, 52, 55, 37, color=AMBER, text="0.40 <= Risk < 0.70")
    draw_arrow(ax, 75, 52, 25, 37, color=RED, text="Risk >= 0.70")
    
    fig.savefig(OUT_DIR / "diagram_05_decision_tree.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 6. AUTHENTICATION AND MFA STATE MACHINE
# ==============================================================================
def gen_d06():
    fig, ax = setup_canvas(10, 6, "DIAGRAM 6: ZERO-TRUST AUTHENTICATION & MFA STATE TRANSITIONS",
                           "Secure session progression with password hashing, TOTP step-up, and revocation")
    
    states = [
        ("UNAUTHENTICATED", "Anonymous visitor\nAccess limited to /auth/login", RED, 6, 60),
        ("PENDING_MFA", "Password valid; session locked\nAccess to protected routes BLOCKED", AMBER, 38, 60),
        ("AUTHENTICATED", "Active user session cookie\nRole-governed API access allowed", TEAL, 70, 60),
        ("STEP_UP_VERIFIED", "Recent password confirmation\n15-min administrative action window", CYAN, 70, 18),
        ("SESSION_REVOKED", "Logout, password change, lockout\nor role modification -> Destroyed", GRAY_DARK, 6, 18),
    ]
    
    for title, desc, color, x, y in states:
        draw_card(ax, x, y, 24, 20, title, desc, border_color=color)
        
    draw_arrow(ax, 30, 70, 38, 70, color=CYAN, text="Verify Password")
    draw_arrow(ax, 62, 70, 70, 70, color=TEAL, text="Verify TOTP Code")
    draw_arrow(ax, 82, 60, 82, 38, color=CYAN, text="Admin Action / Step-Up")
    draw_arrow(ax, 70, 28, 30, 28, color=RED, text="Password Change / Revoke")
    draw_arrow(ax, 82, 18, 18, 60, color=GRAY, text="Session Expiry")
    draw_arrow(ax, 18, 38, 18, 60, color=RED, text="Logout")
    
    fig.savefig(OUT_DIR / "diagram_06_auth_mfa_flow.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 7. USER ONBOARDING WORKFLOW
# ==============================================================================
def gen_d07():
    fig, ax = setup_canvas(11, 5, "DIAGRAM 7: ZERO-TRUST USER ONBOARDING & PROVISIONING LIFECYCLE",
                           "Administrative creation, temporary credential issuance, forced rotation, and MFA")
    
    steps = [
        ("Step 1: Admin Create", "Admin completes Step-Up\nInputs identity, scope, ceiling\nBackend generates UUID", CYAN, 4),
        ("Step 2: Temp Credential", "System hashes one-time pass\nReturns credential ONCE in modal\nMust_change_password=True", AMBER, 28),
        ("Step 3: Initial Login", "User visits /auth/login\nSubmits temporary pass\nRedirected to /change-password", TEAL, 52),
        ("Step 4: Active Account", "Sets permanent password\nEnrolls TOTP factor (if required)\nSession routed to Dashboard", TEAL, 76),
    ]
    
    for title, desc, color, x in steps:
        draw_card(ax, x, 30, 20, 35, title, desc, border_color=color)
        
    for i in range(len(steps) - 1):
        x1 = steps[i][3] + 20
        x2 = steps[i+1][3]
        draw_arrow(ax, x1, 47, x2, 47, color=CYAN)
        
    fig.savefig(OUT_DIR / "diagram_07_user_onboarding.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 8. RISK ENGINE & MATHEMATICS
# ==============================================================================
def gen_d08():
    fig, ax = setup_canvas(11, 6.5, "DIAGRAM 8: MULTI-FACTOR RISK ENGINE & MATHEMATICAL FORMULATION",
                           "Contextual sub-score normalization, IsolationForest anomaly detection, and trust discounting")
    
    draw_card(ax, 4, 52, 44, 35, "1. Feature Extraction & Normalization",
              "• Time Deviation (S_time): |hour - baseline_mean| / 12\n"
              "• Device Familiarity (S_dev): 0.0 (Known) or 1.0 (New)\n"
              "• Hourly Frequency (S_freq): min(requests_last_hour / 20, 1.0)\n"
              "• Resource Sensitivity (S_sens): Stored file rating (0.0 - 1.0)\n"
              "• User History Count (S_hist): 1.0 - min(total_events / 50, 1.0)\n"
              "• First Access (S_first): 1.0 (First time) or 0.0 (Prior access)\n"
              "• Anomaly Score (S_anom): IsolationForest upper-tail rank\n"
              "• Post-Deception Retry (S_retry): Prior MOD/DECOY burst score",
              badge="SUB-SCORES", badge_color=CYAN, border_color=CYAN)
    
    draw_card(ax, 52, 52, 44, 35, "2. Weighted Raw Risk Formula",
              "R_raw = Sum(w_i * S_i) where Sum(w_i) = 1.0\n\n"
              "Default Weights (Sum = 1.00):\n"
              "• Time Deviation: 0.15      • Device Familiarity: 0.15\n"
              "• Access Frequency: 0.15    • File Sensitivity: 0.20\n"
              "• History Depth: 0.10       • First Access: 0.05\n"
              "• Anomaly Score: 0.15       • Post-Deception Retry: 0.05\n\n"
              "Boundaries: R_raw in [0.00, 1.00]",
              badge="FORMULA", badge_color=AMBER, border_color=AMBER)
    
    draw_card(ax, 4, 10, 92, 32, "3. Continuous Trust Modulation & Effective Risk",
              "Trust Discount Formula:\n"
              "    R_effective = R_raw * (1.0 - 0.30 * Trust)\n\n"
              "Where Trust in [0.00, 1.00] represents accumulated behavioral history.\n"
              "• High Trust (T = 1.00): Reduces risk by 30% (R_effective = 0.70 * R_raw)\n"
              "• Zero Trust (T = 0.00): No discount applied (R_effective = R_raw)\n\n"
              "Decision Thresholds applied against R_effective:\n"
              "    [0.00, 0.40) -> ORIGINAL  |  [0.40, 0.70) -> MODIFIED (or 20% random DECOY)  |  [0.70, 1.00] -> DECOY",
              badge="EFFECTIVE RISK", badge_color=TEAL, border_color=TEAL)
    
    fig.savefig(OUT_DIR / "diagram_08_risk_engine_math.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 9. TRUST AND FEEDBACK LOOP
# ==============================================================================
def gen_d09():
    fig, ax = setup_canvas(10, 5.5, "DIAGRAM 9: CONTINUOUS VERIFICATION & TRUST FEEDBACK CYCLE",
                           "Exponentially weighted trust updates, analyst assessments, and model refresh cadence")
    
    draw_card(ax, 4, 45, 26, 32, "Current Access Request", "Computes R_raw and applies\nprior trust to get R_effective.\nServes response mode.", border_color=CYAN)
    draw_card(ax, 37, 45, 26, 32, "EWMA Trust Update", "T_new = alpha * (1 - R_raw)\n      + (1 - alpha) * T_old\n\nDefault alpha = 0.10.\nCommitted with access event.", border_color=TEAL)
    draw_card(ax, 70, 45, 26, 32, "Monitoring Cadence", "Selects model refresh rate:\n• High Trust: 10 events\n• Std Trust:  5 events\n• Low Trust:  1 event", border_color=AMBER)
    
    draw_card(ax, 20, 10, 60, 22, "External Analyst & Trace Feedback",
              "• Analyst flags event as MANUAL_SUSPICIOUS -> Trust penalty + Model purge\n"
              "• Analyst flags event as MANUAL_NORMAL -> Trust boost + Baseline admission\n"
              "• Trace Monitor detects leaked watermark -> CRITICAL alert + Trust revocation",
              badge="SOC INCIDENT", badge_color=RED, border_color=RED)
    
    draw_arrow(ax, 30, 61, 37, 61, color=CYAN, text="R_raw")
    draw_arrow(ax, 63, 61, 70, 61, color=TEAL, text="T_new")
    draw_arrow(ax, 70, 45, 50, 32, color=AMBER, text="Cadence")
    draw_arrow(ax, 20, 21, 17, 45, color=RED, text="Adjust Future")
    
    fig.savefig(OUT_DIR / "diagram_09_trust_feedback_loop.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 10. ORIGINAL PATH
# ==============================================================================
def gen_d10():
    fig, ax = setup_canvas(10, 5, "DIAGRAM 10: ORIGINAL RESPONSE PIPELINE & CONTENT INTEGRITY",
                           "Legitimate access: unhampered delivery, zero watermarking, byte-level hash preservation")
    
    steps = [
        ("1. ACL & Low Risk", "Static check PASS\nR_effective < 0.40\nUser trusted", TEAL, 4),
        ("2. Source Read", "Open file from vault\n(data/originals/)\nPath constrained", CYAN, 28),
        ("3. Hash Validation", "SHA-256 computed\nNo transforms applied\nZero latency impact", TEAL, 52),
        ("4. Delivery & Audit", "Streamed as attachment\nEvent logged (ORIGINAL)\nHMAC audit append", TEAL, 76),
    ]
    for title, desc, color, x in steps:
        draw_card(ax, x, 25, 20, 40, title, desc, border_color=color)
    for i in range(len(steps)-1):
        draw_arrow(ax, steps[i][3]+20, 45, steps[i+1][3], 45, color=TEAL)
        
    fig.savefig(OUT_DIR / "diagram_10_original_path.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 11. MODIFIED PATH
# ==============================================================================
def gen_d11():
    fig, ax = setup_canvas(10, 5, "DIAGRAM 11: MODIFIED CONTENT TRANSFORMATION & REDACTION PIPELINE",
                           "First-time sensitive access: selective field masking and cryptographic trace embedding")
    
    steps = [
        ("1. Policy Trigger", "SENSITIVE_FIRST_ACCESS\nor 0.40 <= Risk < 0.70\nHigh sensitivity file", AMBER, 4),
        ("2. Schema Masking", "Detect sensitive fields\n(Salary, SSN, Budget)\nReplace with [REDACTED]", AMBER, 28),
        ("3. Trace Embedding", "Generate 16-byte HMAC ID\nEmbed [ADCS-TRACE-XXXX]\nPreserve file geometry", CYAN, 52),
        ("4. Ephemeral Stream", "Stream from OS temp\nCleanup upon send\nPersist trace record", TEAL, 76),
    ]
    for title, desc, color, x in steps:
        draw_card(ax, x, 25, 20, 40, title, desc, border_color=color)
    for i in range(len(steps)-1):
        draw_arrow(ax, steps[i][3]+20, 45, steps[i+1][3], 45, color=AMBER)
        
    fig.savefig(OUT_DIR / "diagram_11_modified_path.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 12. DECOY PATH
# ==============================================================================
def gen_d12():
    fig, ax = setup_canvas(10, 5, "DIAGRAM 12: DECOY HONEYTOKEN GENERATION & TRACEABILITY PIPELINE",
                           "High-risk anomaly / harvesting burst: realistic synthetic deception and breadcrumbs")
    
    steps = [
        ("1. Threat Trigger", "Risk >= 0.70 or\nSENSITIVE_REPEATED\nRapid access burst", RED, 4),
        ("2. Decoy Manufacture", "Generate synthetic data\nRealistic employee names,\nsalaries, account numbers", RED, 28),
        ("3. Watermark Binding", "Embed distinct trace token\nCorrelate with Request ID\nFail-closed on macros", CYAN, 52),
        ("4. Threat Trap", "Attacker traps in decoy\nReal data protected\nLeak triggers SOC alert", RED, 76),
    ]
    for title, desc, color, x in steps:
        draw_card(ax, x, 25, 20, 40, title, desc, border_color=color)
    for i in range(len(steps)-1):
        draw_arrow(ax, steps[i][3]+20, 45, steps[i+1][3], 45, color=RED)
        
    fig.savefig(OUT_DIR / "diagram_12_decoy_path.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 13. DATABASE ERD
# ==============================================================================
def gen_d13():
    fig, ax = setup_canvas(12, 7, "DIAGRAM 13: RELATIONAL SCHEMA & ENTITY RELATIONSHIP DIAGRAM (ERD)",
                           "13 persistent SQLite tables with cryptographic audit chain and trace correlation")
    
    tables = [
        ("users", "id, user_id, username, role,\ndepartment, password_hash,\nmfa_enabled, sensitivity_ceiling", 4, 60),
        ("sessions", "session_id_hash, user_id,\nusername, role, mfa_verified,\nstep_up_verified_at, expires_at", 36, 60),
        ("protected_files", "id, filename, owner_department,\nsensitivity, file_type,\naccess_scope, status", 68, 60),
        ("access_events", "id, request_id, username,\nresource, risk_score, trust,\nresponse_mode, trace_id, timestamp", 4, 20),
        ("trace_records", "id, trace_id, request_id,\nusername, status (ACTIVE/DETECTED),\ngenerated_filename, created_at", 36, 20),
        ("security_alerts", "id, alert_type, trace_id,\nusername, original_filename,\nseverity, status (OPEN/RESOLVED)", 68, 20),
        ("audit_log", "id, sequence_number, actor, action,\ntarget, status, timestamp, hmac_hash,\nprevious_hash (Tamper-Evident)", 4, 2),
    ]
    
    for name, fields, x, y in tables:
        draw_card(ax, x, y, 28, 16, name.upper(), fields, badge="TABLE", badge_color=CYAN)
        
    draw_arrow(ax, 32, 68, 36, 68, color=CYAN, text="1:N")
    draw_arrow(ax, 18, 60, 18, 36, color=CYAN, text="1:N")
    draw_arrow(ax, 32, 28, 36, 28, color=TEAL, text="1:1 Trace")
    draw_arrow(ax, 64, 28, 68, 28, color=RED, text="1:1 Alert")
    draw_arrow(ax, 18, 20, 18, 18, color=AMBER, text="HMAC Audit")
    
    fig.savefig(OUT_DIR / "diagram_13_database_erd.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 14. ROLE AND PERMISSION MATRIX
# ==============================================================================
def gen_d14():
    fig, ax = setup_canvas(10, 6, "DIAGRAM 14: ROLE-BASED ACCESS CONTROL (RBAC) CAPABILITY MATRIX",
                           "Hierarchical separation between Employee (USER), Analyst (ANALYST), and Admin (ADMIN)")
    
    roles = [
        ("EMPLOYEE (USER)",
         "• File Access (/files/access)\n"
         "• My Files Directory (/user/files)\n"
         "• My Activity Logs (/user/activity)\n"
         "• Account Security & Password Change\n\n"
         "RESTRICTIONS:\n"
         "• No administrative settings access\n"
         "• No SOC alerts or audit chain view\n"
         "• Subject to adaptive deception",
         CYAN, 4),
        ("ANALYST (ANALYST)",
         "• Threat Monitoring Dashboard\n"
         "• Access Logs & Model Provenance\n"
         "• Watermark Leak Check (/trace/check)\n"
         "• Security Alerts Investigation\n"
         "• Event-bound Analyst Feedback\n\n"
         "RESTRICTIONS:\n"
         "• Cannot edit user accounts\n"
         "• Cannot change policy thresholds",
         AMBER, 36),
        ("ADMINISTRATOR (ADMIN)",
         "• Full User Lifecycle & Provisioning\n"
         "• Protected Files Registration\n"
         "• Adaptive Thresholds Settings\n"
         "• Cryptographic Audit Chain Verification\n"
         "• Step-Up Re-Authentication Gate\n\n"
         "PRIVILEGES:\n"
         "• Global system governance\n"
         "• Access ceiling override",
         RED, 68),
    ]
    
    for title, desc, color, x in roles:
        draw_card(ax, x, 12, 28, 72, title, desc, border_color=color)
        
    fig.savefig(OUT_DIR / "diagram_14_role_matrix.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 15. SETTINGS PERSISTENCE
# ==============================================================================
def gen_d15():
    fig, ax = setup_canvas(10, 5, "DIAGRAM 15: ADAPTIVE SETTINGS PERSISTENCE & DECISION IMPACT",
                           "Privileged step-up authentication, atomic SQLite update, audit chaining, and next-request effect")
    
    steps = [
        ("1. Step-Up Gate", "Admin enters password\nVerify within 15 min\nHTTP 403 if expired", RED, 4),
        ("2. Validation & Save", "Validate thresholds:\nsuspicious < high anomaly\nmoderate < high risk", AMBER, 28),
        ("3. Audit & Commit", "Write to settings table\nAppend HMAC audit row\nAtomic transaction", CYAN, 52),
        ("4. Runtime Impact", "Next access request loads\npersisted thresholds\nAlters response mode", TEAL, 76),
    ]
    for title, desc, color, x in steps:
        draw_card(ax, x, 25, 20, 40, title, desc, border_color=color)
    for i in range(len(steps)-1):
        draw_arrow(ax, steps[i][3]+20, 45, steps[i+1][3], 45, color=CYAN)
        
    fig.savefig(OUT_DIR / "diagram_15_settings_persistence.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 16. THREAT MODEL
# ==============================================================================
def gen_d16():
    fig, ax = setup_canvas(11, 6, "DIAGRAM 16: ADCS COMPREHENSIVE THREAT MODEL & MITIGATION BOUNDARIES",
                           "Analysis of insider threats, compromised credentials, exfiltration, and architectural boundaries")
    
    draw_card(ax, 4, 52, 28, 35, "Threat 1: Credential Theft",
              "Attacker steals valid user credentials.\n\n"
              "ADCS Mitigation:\n"
              "• Device familiarity check flags new device\n"
              "• Off-hours time deviation increases risk\n"
              "• Triggers SENSITIVE_FIRST_ACCESS (MODIFIED)\n"
              "• Prevents original file exposure",
              badge="DEFENSE 1", badge_color=TEAL, border_color=TEAL)
    
    draw_card(ax, 36, 52, 28, 35, "Threat 2: Bulk Harvesting",
              "Insider rapidly downloads sensitive files.\n\n"
              "ADCS Mitigation:\n"
              "• Hourly frequency surge increases S_freq\n"
              "• Triggers SENSITIVE_REPEATED_ACCESS\n"
              "• System switches to DECOY mode\n"
              "• Delivers deceptive honeytokens",
              badge="DEFENSE 2", badge_color=AMBER, border_color=AMBER)
    
    draw_card(ax, 68, 52, 28, 35, "Threat 3: Data Exfiltration",
              "Attacker leaks file to public or dark web.\n\n"
              "ADCS Mitigation:\n"
              "• Cryptographic watermark in file\n"
              "• /trace/check correlates leak to Request ID\n"
              "• Identifies compromised account\n"
              "• Fires CRITICAL SOC alert",
              badge="DEFENSE 3", badge_color=RED, border_color=RED)
    
    draw_card(ax, 20, 10, 60, 32, "Architectural Scope Boundary & Residual Risk",
              "• Application-Layer Mediation: ADCS intercepts all API/HTTP file requests.\n"
              "• Local OS Limitation: A user with direct Windows OS read permissions on data/originals\n"
              "  can read the file without traversing the ADCS gateway (kernel driver is out of scope).\n"
              "• Mitigation: In production, storage permissions must restrict file reads solely to the ADCS service user.",
              badge="SCOPE BOUNDARY", badge_color=AMBER, border_color=CARD_BORDER)
    
    fig.savefig(OUT_DIR / "diagram_16_threat_model.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 17. EVALUATION WORKFLOW
# ==============================================================================
def gen_d17():
    fig, ax = setup_canvas(10, 5, "DIAGRAM 17: ROADMAP EMPIRICAL SCENARIO EVALUATION HARNESS",
                           "160 automated trials across 8 scenarios measuring detection, false positives, and latency")
    
    steps = [
        ("1. Isolated Test DB", "Disposable SQLite fixture\nPre-seeded access histories\nNever touches adcs.db", CYAN, 4),
        ("2. 160 API Trials", "8 Scenarios x 20 Trials\nSeed 20261021 reproducibility\nReal HTTP pipeline", TEAL, 28),
        ("3. Metric Capture", "100% Attack Detection (80/80)\n0.0% False Positives (0/20)\n17.65 ms Mean Latency", AMBER, 52),
        ("4. Verified Report", "Holdout AUC 0.83 - 0.91\nAudit rate: 88-225 ops/s\nZero data exposures", TEAL, 76),
    ]
    for title, desc, color, x in steps:
        draw_card(ax, x, 25, 20, 40, title, desc, border_color=color)
    for i in range(len(steps)-1):
        draw_arrow(ax, steps[i][3]+20, 45, steps[i+1][3], 45, color=CYAN)
        
    fig.savefig(OUT_DIR / "diagram_17_evaluation_workflow.png", bbox_inches='tight')
    plt.close(fig)

# ==============================================================================
# 18. DEPLOYMENT & DEVELOPMENT TOPOLOGY
# ==============================================================================
def gen_d18():
    fig, ax = setup_canvas(10, 5.5, "DIAGRAM 18: ADCS RUNTIME & LOCAL DEVELOPMENT DEPLOYMENT TOPOLOGY",
                           "Local development architecture: React Vite frontend, FastAPI Uvicorn, and isolated vaults")
    
    draw_card(ax, 4, 50, 42, 38, "Web Browser (Client)",
              "• URL: http://127.0.0.1:5173\n"
              "• Vite Dev Server / React 19 SPA\n"
              "• TanStack Query state caching\n"
              "• Session-based HttpOnly Cookies\n"
              "• Interactive Guided Demo Suite",
              badge="PORT 5173", badge_color=CYAN, border_color=CYAN)
    
    draw_card(ax, 54, 50, 42, 38, "FastAPI Backend (Uvicorn)",
              "• URL: http://127.0.0.1:8000\n"
              "• Python 3.12 (.venv-adcs-audit)\n"
              "• Swagger Docs: /docs\n"
              "• Health Check: /health\n"
              "• Real-time Deception & Risk Pipeline",
              badge="PORT 8000", badge_color=TEAL, border_color=TEAL)
    
    draw_card(ax, 4, 10, 42, 30, "Protected Storage & Decoy Vault",
              "• Originals: .adcs-local/.../originals/\n"
              "• Decoys: .adcs-local/.../decoys/\n"
              "• Canary Vault: Decoy_Canary_Vault/\n"
              "• File Explorer Double-Click Triggers",
              badge="FILESYSTEM", badge_color=AMBER, border_color=AMBER)
    
    draw_card(ax, 54, 10, 42, 30, "Database & Audit State",
              "• Demo DB: adcs-demo.db\n"
              "• Demo Key: adcs-demo.key\n"
              "• Protected DBs (Untouched):\n"
              "  data/adcs.db, data/adcs_backup.db\n"
              "• Keyed HMAC Audit Checkpoint",
              badge="SQLITE & HMAC", badge_color=RED, border_color=RED)
    
    draw_arrow(ax, 46, 69, 54, 69, color=CYAN, text="REST / JSON", text_offset=(0, 2))
    draw_arrow(ax, 75, 50, 75, 40, color=TEAL, text="SQL / Query", text_offset=(6, 0))
    draw_arrow(ax, 25, 50, 25, 40, color=AMBER, text="Local Files", text_offset=(-6, 0))
    
    fig.savefig(OUT_DIR / "diagram_18_deployment_topology.png", bbox_inches='tight')
    plt.close(fig)

def main():
    print("Generating 18 publication-grade diagrams for ADCS Master Handbook...")
    generators = [
        gen_d01, gen_d02, gen_d03, gen_d04, gen_d05,
        gen_d06, gen_d07, gen_d08, gen_d09, gen_d10,
        gen_d11, gen_d12, gen_d13, gen_d14, gen_d15,
        gen_d16, gen_d17, gen_d18
    ]
    for i, gen in enumerate(generators, 1):
        gen()
        print(f"  [+] Generated Diagram {i:02d} / 18")
    print(f"All 18 diagrams generated successfully in {OUT_DIR.resolve()}!")

if __name__ == "__main__":
    main()
