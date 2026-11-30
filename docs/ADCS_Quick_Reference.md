# ADCS Quick Reference & Defense Cheat Sheet

This reference document summarizes core operational commands, API endpoints, risk calculation weights, demonstration steps, and presentation talking points for the **Adaptive Cyber Deception System (ADCS)**. For exhaustive technical, architectural, and patent details, refer to [`docs/ADCS_Master_Project_Handbook.docx`](file:///c:/Users/Lenovo/OneDrive/Desktop/adaptive-cyber-deception-system/docs/ADCS_Master_Project_Handbook.docx).

---

## 1. Single-Command Startup & Access Links

### Launch Entire Application
```powershell
# From project root:
powershell -ExecutionPolicy Bypass -File .\run-all.ps1
```

### Access Portals
| Portal | URL | Description |
| :--- | :--- | :--- |
| **Frontend Command Center** | `http://localhost:5173` | React 19 / TypeScript Security Operations Console |
| **Backend API Gateway & Swagger** | `http://localhost:8000/docs` | Interactive OpenAPI Swagger UI |
| **System Health Check** | `http://localhost:8000/health` | Service and SQLite database connectivity status |

### Default Credentials
| Username | Password | Role | Notes |
| :--- | :--- | :--- | :--- |
| `admin` | `admin123` | `ADMIN` | Forces onboarding & TOTP MFA enrollment on first login |
| `analyst` | `analyst123` | `ANALYST` | SOC analyst role for alert investigations and feedback |
| `user1` | `user123` | `USER` | Standard operational employee account |

---

## 2. Mathematical Foundations at a Glance

### Multi-Factor Raw Risk Equation
$$R_{raw} = \sum_{i=1}^{8} w_i \cdot f_i(x)$$

| Factor | Weight ($w_i$) | Dimension Evaluated | Critical Trigger |
| :--- | :---: | :--- | :--- |
| **$f_1$: Time Anomaly** | `0.15` | Request hour vs 08:00–18:00 | 01:00–04:00 AM or weekend access |
| **$f_2$: Device Fingerprint** | `0.15` | Client User-Agent & OS headers | Unrecognized tool (`curl`, `python-requests`) |
| **$f_3$: Request Frequency** | `0.15` | Sliding 60s request rate | Burst scraping $> 20$ requests/minute |
| **$f_4$: Sensitivity** | `0.20` | Asset confidentiality classification | Top Secret ($1.0$), Confidential ($0.7$) |
| **$f_5$: History Anomaly** | `0.10` | User historical access baseline | Resource outside user's department |
| **$f_6$: First Access** | `0.05` | Novelty of session | First 15 minutes of user onboarding |
| **$f_7$: Geo/IP Anomaly** | `0.15` | Client IP subnet vs historical logs | IP subnet shift or external Tor node |
| **$f_8$: Failed Retries** | `0.05` | Recent authentication failures | 3+ failed MFA or login attempts |

### Trust Modulation & EWMA Equations
- **Effective Risk:** $R_{effective} = R_{raw} \cdot (1 - 0.30 \cdot T)$
- **EWMA Trust Update:** $T_{new} = 0.10 \cdot (1 - R_{raw}) + 0.90 \cdot T_{old}$
- **Canary Tripwire Penalty:** $T_{slashed} = \max(0.0, T_{old} - 0.50)$

### Tri-Modal Decision Boundaries
- **Tier 1 (Original):** $R_{effective} < 0.40$ $\rightarrow$ Unmodified genuine file delivered.
- **Tier 2 (Modified):** $0.40 \le R_{effective} \le 0.70$ $\rightarrow$ Obfuscated, perturbed values, warning watermark.
- **Tier 3 (Decoy):** $R_{effective} > 0.70$ $\rightarrow$ Synthetic decoy file seeded with active canary token.

---

## 3. Core API Routes Reference

| Method | Path | Role | Description |
| :--- | :--- | :---: | :--- |
| `POST` | `/api/v1/auth/login` | Public | Initial username & password validation |
| `POST` | `/api/v1/auth/mfa/verify` | Public | RFC 6238 TOTP verification (issues 256-bit session token) |
| `POST` | `/api/v1/auth/onboarding/complete` | Auth | First-time password rotation & TOTP confirmation |
| `GET` | `/api/v1/files` | User+ | Lists accessible enterprise assets |
| `GET` | `/api/v1/files/{file_id}/download` | User+ | Risk-intercepted file download (routes to Tier 1, 2, or 3) |
| `GET` | `/canary/trigger` | Public | Canary beacon detonation endpoint (slashes trust, alerts SOC) |
| `GET` | `/api/v1/alerts` | Analyst+ | Real-time security alerts dashboard |
| `POST` | `/api/v1/feedback` | Analyst+ | Analyst feedback (`CONFIRMED_MALICIOUS`, `FALSE_POSITIVE`) |
| `GET` | `/api/v1/audit/verify` | Admin | Sequentially audits SHA-256 hash-chain integrity |
| `GET/PUT` | `/api/v1/settings` | Admin | Dynamic runtime risk weight and threshold configuration |

---

## 4. Live Demonstration Cheat Sheet

### Demonstration 1: Topbar "Interactive Demo" Modal
1. Log in to `http://localhost:5173` as `admin`.
2. Click the **Interactive Demo** button on the top navigation bar.
3. Follow the 5 guided steps:
   - **Step 1:** View verified user identity and trust baseline.
   - **Step 2:** Request standard file under normal parameters $\rightarrow$ Tier 1 Original file delivered.
   - **Step 3:** Adjust risk slider to moderate $\rightarrow$ Tier 2 Modified/Watermarked file delivered.
   - **Step 4:** Adjust risk slider to high $\rightarrow$ Tier 3 Decoy file delivered with canary token.
   - **Step 5:** Navigate to Audit and click **Verify Hash Chain** $\rightarrow$ Green cryptographic integrity confirmed.

### Demonstration 2: Physical Windows File Explorer Canary Tripwire
1. Open Windows File Explorer and navigate to `Decoy_Canary_Vault/`.
2. Double-click `Confidential_Executive_Payroll_2026.html` (or `Open_Decoy_Credentials.cmd`).
3. The decoy file opens in default browser displaying synthetic salary figures.
4. Immediately switch to the ADCS Alerts console: a **CRITICAL** alert flashes on screen: `CANARY TOKEN DETONATED — Decoy Payroll Opened Offline`.
5. Check User Trust: automatically reduced by $0.50$ points.

---

## 5. Viva Voce 60-Second Talking Points

- **Why Not Traditional Honeypots?** Traditional honeypots sit idle in isolated subnets and get fingerprinted easily. ADCS is an *inline* deception platform protecting *production* files; attackers cannot avoid deception without avoiding enterprise data.
- **Why Weighted Math Over Black-Box ML?** Access control requires sub-millisecond execution, determinism, and forensic auditability. The 8-factor mathematical model is fully explainable, transparent to regulators, and hot-tunable via API without model retraining.
- **How Are Audit Logs Protected?** Every entry is cryptographically linked via SHA-256 hash chaining: $\text{Hash}_n = \text{SHA-256}(\text{Hash}_{n-1} \,\|\, \text{Timestamp} \,\|\, \text{Payload})$. Modifying any historical database row breaks the chain at that exact record ID.
- **Canary Trigger Offline:** Decoy files contain zero-pixel tracking beacons (`<img>` tags) pointing to `/canary/trigger`. Opening the file in Windows File Explorer forces the OS browser to fetch the beacon, instantly alerting defenders.
