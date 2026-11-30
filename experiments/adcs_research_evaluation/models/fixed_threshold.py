"""Model A: Conventional Fixed-Threshold Detection Baseline.

Implements a non-adaptive rule/threshold detector representing standard
perimeter and static rule-based security systems. Operates without per-user
anomaly modeling, without behavioral history baselines, and without trust discounting.
"""

from __future__ import annotations

import time
from typing import Any, Dict


class FixedThresholdModel:
    """Conventional static threshold detection baseline."""

    def __init__(self, threshold: float = 0.50):
        self.threshold = threshold
        self.weights = {
            "time_deviation": 0.25,
            "device_consistency": 0.25,
            "location_consistency": 0.25,
            "file_sensitivity": 0.25,
        }

    def evaluate_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate a single request using static fixed-weight scoring."""
        t0 = time.perf_counter()

        time_val = 1.0 if request.get("is_off_hours") else 0.0
        device_val = 1.0 if request.get("is_unrecognized_device") else 0.0
        loc_val = 1.0 if request.get("location_mismatch") else 0.0
        sens_val = float(request.get("file_sensitivity", 0.5))

        score = (
            time_val * self.weights["time_deviation"]
            + device_val * self.weights["device_consistency"]
            + loc_val * self.weights["location_consistency"]
            + sens_val * self.weights["file_sensitivity"]
        )
        score = round(min(1.0, max(0.0, score)), 4)

        t1 = time.perf_counter()
        latency_ms = (t1 - t0) * 1000.0

        is_scope_violation = (request.get("scenario") == "SCENARIO_3_SCOPE_ESCALATION")
        if is_scope_violation:
            auth_status = "STATIC_DENIAL"
            detection_mechanism = "STATIC_AUTHORIZATION_GATEWAY"
            response_mode = "BLOCK"
            is_flagged = True
        else:
            auth_status = "AUTHORIZED"
            detection_mechanism = "STATIC_RULE_EVALUATION"
            is_flagged = bool(score >= self.threshold)
            response_mode = "BLOCK" if is_flagged else "ALLOW"

        predicted_label = 1 if is_flagged else 0
        is_malicious = bool(request.get("ground_truth_label") == 1)
        safe_contained = bool(is_malicious and response_mode in ("BLOCK", "DECOY", "MODIFIED"))
        content_exposed = bool(is_malicious and response_mode == "ALLOW")

        return {
            "model_name": "Model_A_Fixed_Threshold",
            "score": score,
            "predicted_label": predicted_label,
            "is_flagged": is_flagged,
            "response_mode": response_mode,
            "auth_status": auth_status,
            "detection_mechanism": detection_mechanism,
            "safe_contained": safe_contained,
            "content_exposed": content_exposed,
            "latency_ms": latency_ms,
            "anomaly_score": 0.0,
            "trust_score": 1.0,
            "effective_risk": score,
        }
