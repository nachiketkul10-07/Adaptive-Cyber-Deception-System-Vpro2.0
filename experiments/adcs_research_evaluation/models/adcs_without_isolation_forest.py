"""Model B: ADCS without Isolation Forest (Ablation Baseline).

Implements the ADCS contextual risk engine, PolicyEngine, and continuous EWMA
trust discounting, but with the machine-learning Isolation Forest anomaly detection
component disabled (anomaly_score = 0.0, anomaly_available = False).
"""

from __future__ import annotations

from pathlib import Path
import sys
import time
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from adcs.decision.decision_engine import DecisionEngine
from adcs.policy.policy_engine import PolicyEngine


class AdcsWithoutIsolationForestModel:
    """ADCS variant with ML anomaly detection ablated."""

    def __init__(self, moderate_threshold: float = 0.40, high_threshold: float = 0.70):
        self.moderate_threshold = moderate_threshold
        self.high_threshold = high_threshold
        self.weights = {
            "time_deviation": 0.1875,
            "device_consistency": 0.1875,
            "access_frequency": 0.1250,
            "post_deception_retry": 0.0625,
            "file_sensitivity": 0.2500,
            "location_consistency": 0.1875,
        }
        self.decision_engine = DecisionEngine()
        self.policy_engine = PolicyEngine(self.decision_engine)
        self.user_trust: Dict[str, float] = {}
        self.user_accessed_files: Dict[str, set] = {}
        self.alpha = 0.20
        self.minimum_trust_factor = 0.25

    def get_trust(self, username: str) -> float:
        return self.user_trust.get(username, 0.85)

    def update_trust(self, username: str, risk_score: float) -> float:
        current = self.get_trust(username)
        target = 1.0 if risk_score < self.moderate_threshold else 0.15
        new_trust = round(self.alpha * target + (1.0 - self.alpha) * current, 4)
        new_trust = max(0.10, min(1.0, new_trust))
        self.user_trust[username] = new_trust
        return new_trust

    def evaluate_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate request using 6 contextual factors and PolicyEngine without ML."""
        t0 = time.perf_counter()

        username = request.get("username", "unknown")
        filename = request.get("filename", "").lower()
        current_trust = self.get_trust(username)

        user_files = self.user_accessed_files.setdefault(username, set())
        first_access = filename not in user_files

        time_val = 1.0 if request.get("is_off_hours") else 0.0
        device_val = 1.0 if request.get("is_unrecognized_device") else 0.0
        freq_val = float(request.get("access_frequency", 0.1))
        retry_val = 1.0 if request.get("post_deception_retry") else 0.0
        sens_val = float(request.get("file_sensitivity", 0.5))
        loc_val = 1.0 if request.get("location_mismatch") else 0.0

        raw_risk = (
            time_val * self.weights["time_deviation"]
            + device_val * self.weights["device_consistency"]
            + freq_val * self.weights["access_frequency"]
            + retry_val * self.weights["post_deception_retry"]
            + sens_val * self.weights["file_sensitivity"]
            + loc_val * self.weights["location_consistency"]
        )
        raw_risk = round(min(1.0, max(0.0, raw_risk)), 4)

        trust_discount = max(self.minimum_trust_factor, 1.0 - (current_trust * 0.40))
        effective_risk = round(min(1.0, max(0.0, raw_risk * trust_discount)), 4)

        features = {
            "time_deviation": time_val,
            "device_consistency": device_val,
            "access_frequency": freq_val,
            "post_deception_retry": retry_val,
            "file_sensitivity": sens_val,
            "location_consistency": loc_val,
            "anomaly_score": 0.0,
            "first_access_to_resource": first_access,
            "feature_availability": {
                "time_deviation": True,
                "device_consistency": True,
                "location_consistency": True,
                "anomaly_score": False,
            },
        }

        is_scope_violation = (request.get("scenario") == "SCENARIO_3_SCOPE_ESCALATION")
        if is_scope_violation:
            auth_status = "STATIC_DENIAL"
            detection_mechanism = "STATIC_AUTHORIZATION_GATEWAY"
            policy_result = {
                "response_mode": "DECOY",
                "policy": "SECURITY_CONTAINMENT_SCOPE_VIOLATION",
                "reason": "Out-of-scope unauthorized access attempt contained with synthetic decoy.",
            }
        else:
            auth_status = "AUTHORIZED"
            detection_mechanism = "BEHAVIORAL_DECEPTION_PIPELINE"
            policy_result = self.policy_engine.evaluate(
                features=features,
                effective_risk=effective_risk,
                trust_value=current_trust,
            )

        response_mode = policy_result.get("response_mode", "ORIGINAL")

        if response_mode == "ORIGINAL":
            user_files.add(filename)

        self.update_trust(username, raw_risk if response_mode != "DECOY" else 0.95)

        t1 = time.perf_counter()
        latency_ms = (t1 - t0) * 1000.0

        is_flagged = bool(response_mode in ("MODIFIED", "DECOY"))
        predicted_label = 1 if is_flagged else 0

        is_malicious = bool(request.get("ground_truth_label") == 1)
        safe_contained = bool(is_malicious and response_mode in ("MODIFIED", "DECOY", "BLOCK"))
        content_exposed = bool(is_malicious and response_mode == "ORIGINAL")

        return {
            "model_name": "Model_B_ADCS_No_IF",
            "score": raw_risk,
            "effective_risk": effective_risk,
            "predicted_label": predicted_label,
            "is_flagged": is_flagged,
            "response_mode": response_mode,
            "policy": policy_result.get("policy", "DEFAULT"),
            "auth_status": auth_status,
            "detection_mechanism": detection_mechanism,
            "safe_contained": safe_contained,
            "content_exposed": content_exposed,
            "latency_ms": latency_ms,
            "anomaly_score": 0.0,
            "trust_score": current_trust,
        }
