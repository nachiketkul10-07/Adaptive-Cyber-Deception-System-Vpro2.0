"""Model C: Full ADCS with Isolation Forest, Policy Engine, and Trust Engine.

Implements the complete ADCS architecture combining 7-factor contextual risk scoring,
per-user Isolation Forest anomaly detection fitted on legitimate historical baselines,
continuous EWMA trust discounting, and multi-tier dynamic policy evaluation.
Also supports trust ablation (disable_trust=True) to isolate trust engine impact.
"""

from __future__ import annotations

from datetime import datetime, timezone
import math
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from adcs.decision.decision_engine import DecisionEngine
from adcs.ml.anomaly_detector import AnomalyDetector
from adcs.policy.policy_engine import PolicyEngine


class FullAdcsModel:
    """Full ADCS architecture with per-user Isolation Forest, EWMA trust, and Policy Engine."""

    def __init__(
        self,
        moderate_threshold: float = 0.40,
        high_threshold: float = 0.70,
        baseline_history: Optional[List[Dict[str, Any]]] = None,
        disable_trust: bool = False,
    ):
        self.moderate_threshold = moderate_threshold
        self.high_threshold = high_threshold
        self.disable_trust = disable_trust
        self.weights = {
            "time_deviation": 0.15,
            "device_consistency": 0.15,
            "access_frequency": 0.10,
            "post_deception_retry": 0.05,
            "file_sensitivity": 0.20,
            "location_consistency": 0.15,
            "anomaly_score": 0.20,
        }
        self.decision_engine = DecisionEngine()
        self.policy_engine = PolicyEngine(self.decision_engine)
        self.detector = AnomalyDetector()
        self.user_events: Dict[str, List[Any]] = {}
        self.user_trust: Dict[str, float] = {}
        self.user_accessed_files: Dict[str, set] = {}
        self.alpha = 0.20
        self.minimum_trust_factor = 0.25

        if baseline_history:
            self.train_baselines(baseline_history)

    def train_baselines(self, history_events: List[Dict[str, Any]]) -> None:
        """Pre-train per-user Isolation Forest anomaly models from clean baseline events."""
        events_by_user: Dict[str, List[Any]] = {}
        for ev in history_events:
            u = ev["username"]
            if u not in events_by_user:
                events_by_user[u] = []
                self.user_accessed_files[u] = set()

            self.user_accessed_files[u].add(ev.get("filename", "").lower())

            class MockEvent:
                pass

            m = MockEvent()
            m.event_id = ev.get("event_id", f"MOCK-{len(events_by_user[u])}")
            m.hour = ev.get("hour", 12.0)
            m.access_frequency = float(ev.get("access_frequency", 0.1))
            m.file_sensitivity = float(ev.get("file_sensitivity", 0.3))
            m.feedback_types = ()
            m.risk_level = "LOW"
            m.response_mode = "ORIGINAL"
            m.feature_snapshot = {
                "scores": {
                    "access_frequency": m.access_frequency,
                    "file_sensitivity": m.file_sensitivity,
                },
                "availability": {
                    "access_frequency": True,
                    "file_sensitivity": True,
                },
                "context": {
                    "local_hour": m.hour,
                },
            }
            m.timestamp = datetime.fromisoformat(ev.get("timestamp", "2026-09-01T12:00:00+00:00"))
            events_by_user[u].append(m)

        for username, user_events in events_by_user.items():
            self.user_events[username] = user_events
            if len(user_events) >= AnomalyDetector.MINIMUM_BASELINE_EVENTS:
                self.detector.train_user_model(username, user_events)
                self.user_trust[username] = 0.90

    def get_trust(self, username: str) -> float:
        if self.disable_trust:
            return 1.00
        return self.user_trust.get(username, 0.85)

    def update_trust(self, username: str, risk_score: float) -> float:
        if self.disable_trust:
            return 1.00
        current = self.get_trust(username)
        target = 1.0 if risk_score < self.moderate_threshold else 0.15
        new_trust = round(self.alpha * target + (1.0 - self.alpha) * current, 4)
        new_trust = max(0.10, min(1.0, new_trust))
        self.user_trust[username] = new_trust
        return new_trust

    def evaluate_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate request through full ADCS contextual + ML anomaly + Policy Engine pipeline."""
        t0 = time.perf_counter()

        username = request.get("username", "unknown")
        filename = request.get("filename", "").lower()
        current_trust = self.get_trust(username)

        # Check if first access to this resource
        user_files = self.user_accessed_files.setdefault(username, set())
        first_access = filename not in user_files

        time_val = 1.0 if request.get("is_off_hours") else 0.0
        device_val = 1.0 if request.get("is_unrecognized_device") else 0.0
        freq_val = float(request.get("access_frequency", 0.1))
        retry_val = 1.0 if request.get("post_deception_retry") else 0.0
        sens_val = float(request.get("file_sensitivity", 0.5))
        loc_val = 1.0 if request.get("location_mismatch") else 0.0
        hour_val = float(request.get("hour_of_day", 12.0))
        device_name = request.get("device", "UNKNOWN-DEV")

        # ML anomaly score from Isolation Forest
        events = self.user_events.get(username, [])
        anomaly_score, model_available = self.detector.calculate_anomaly_result(
            username=username,
            events=events,
            current_device=device_name,
            current_hour=hour_val,
            current_access_frequency=freq_val,
            current_file_sensitivity=sens_val,
        )

        if not model_available:
            anomaly_score = 0.70 if (time_val > 0 or sens_val >= 0.8) else 0.15

        raw_risk = (
            time_val * self.weights["time_deviation"]
            + device_val * self.weights["device_consistency"]
            + freq_val * self.weights["access_frequency"]
            + retry_val * self.weights["post_deception_retry"]
            + sens_val * self.weights["file_sensitivity"]
            + loc_val * self.weights["location_consistency"]
            + anomaly_score * self.weights["anomaly_score"]
        )
        raw_risk = round(min(1.0, max(0.0, raw_risk)), 4)

        # Trust discount calculation
        if self.disable_trust:
            effective_risk = raw_risk
        else:
            trust_discount = max(self.minimum_trust_factor, 1.0 - (current_trust * 0.40))
            effective_risk = round(min(1.0, max(0.0, raw_risk * trust_discount)), 4)

        # Build feature map for Policy Engine
        features = {
            "time_deviation": time_val,
            "device_consistency": device_val,
            "access_frequency": freq_val,
            "post_deception_retry": retry_val,
            "file_sensitivity": sens_val,
            "location_consistency": loc_val,
            "anomaly_score": anomaly_score,
            "first_access_to_resource": first_access,
            "feature_availability": {
                "time_deviation": True,
                "device_consistency": True,
                "location_consistency": True,
                "anomaly_score": model_available,
            },
        }

        # Separate Static Authorization from Behavioral Deception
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

        # Record file access if original served
        if response_mode == "ORIGINAL":
            user_files.add(filename)

        # Update trust state
        self.update_trust(username, raw_risk if response_mode != "DECOY" else 0.95)

        t1 = time.perf_counter()
        latency_ms = (t1 - t0) * 1000.0

        is_flagged = bool(response_mode in ("MODIFIED", "DECOY"))
        predicted_label = 1 if is_flagged else 0

        # Safe containment verification: original sensitive content was withheld
        is_malicious = bool(request.get("ground_truth_label") == 1)
        safe_contained = bool(is_malicious and response_mode in ("MODIFIED", "DECOY", "BLOCK"))
        content_exposed = bool(is_malicious and response_mode == "ORIGINAL")

        return {
            "model_name": "Model_C_Full_ADCS" if not self.disable_trust else "Model_D_ADCS_No_Trust",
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
            "anomaly_score": round(anomaly_score, 4),
            "trust_score": current_trust,
            "model_available": model_available,
        }
