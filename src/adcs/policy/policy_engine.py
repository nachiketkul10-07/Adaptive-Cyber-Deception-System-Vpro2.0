import secrets

from adcs.decision.decision_engine import DecisionEngine


class PolicyEngine:

    def __init__(self, decision_engine: DecisionEngine, random_draw=None):

        self.decision_engine = decision_engine
        self.random_draw = random_draw or (lambda: secrets.randbelow(1_000_000) / 1_000_000)
        self.maximum_medium_band_decoy_probability = 0.20

        self.high_risk_threshold = 0.70
        self.medium_risk_threshold = 0.40

        self.high_sensitivity_threshold = 0.80
        # These are conservative, provisional score-rank cutoffs. They are
        # persisted as administrator settings and must be calibrated on a
        # representative holdout before any operational deployment.
        self.high_anomaly_threshold = 0.99
        self.suspicious_anomaly_threshold = 0.95
        self.suspicious_time_threshold = 0.70
        self.suspicious_location_threshold = 0.75
        self.new_device_threshold = 0.80
        self.high_frequency_threshold = 0.80
        self.rapid_resource_access_threshold = 1.0

    def update_thresholds(self, thresholds: dict[str, float]) -> None:
        """Dynamically update active policy thresholds at runtime."""
        if not thresholds:
            return
        if "risk_threshold_moderate" in thresholds:
            self.medium_risk_threshold = float(thresholds["risk_threshold_moderate"])
        if "risk_threshold_high" in thresholds:
            self.high_risk_threshold = float(thresholds["risk_threshold_high"])
        if "suspicious_anomaly_threshold" in thresholds:
            self.suspicious_anomaly_threshold = float(thresholds["suspicious_anomaly_threshold"])
        if "high_anomaly_threshold" in thresholds:
            self.high_anomaly_threshold = float(thresholds["high_anomaly_threshold"])


    # ========================================================
    # MAIN POLICY EVALUATION
    # ========================================================

    def evaluate(
        self,
        features,
        effective_risk,
        trust_value,
        thresholds=None
    ):

        thresholds = thresholds or {}
        medium_threshold = float(thresholds.get("risk_threshold_moderate", self.medium_risk_threshold))
        high_threshold = float(thresholds.get("risk_threshold_high", self.high_risk_threshold))
        suspicious_anomaly_threshold = float(
            thresholds.get("suspicious_anomaly_threshold", self.suspicious_anomaly_threshold)
        )
        high_anomaly_threshold = float(
            thresholds.get("high_anomaly_threshold", self.high_anomaly_threshold)
        )
        if not (0.0 <= suspicious_anomaly_threshold < high_anomaly_threshold <= 1.0):
            raise ValueError("Anomaly thresholds must satisfy 0 <= suspicious < high <= 1.")

        baseline_decision = self.decision_engine.decide(
            effective_risk,
            moderate_threshold=medium_threshold,
            high_threshold=high_threshold
        )


        file_sensitivity = features["file_sensitivity"]

        anomaly_score = features["anomaly_score"]
        feature_availability = features.get("feature_availability", {})
        anomaly_available = feature_availability.get("anomaly_score", True)
        time_available = feature_availability.get("time_deviation", True)
        device_available = feature_availability.get("device_consistency", True)
        location_available = feature_availability.get("location_consistency", False)

        time_deviation = features["time_deviation"]

        device_consistency = features["device_consistency"]


        # ====================================================
        # POLICY 1
        # HIGH EFFECTIVE RISK
        # ====================================================

        if effective_risk >= high_threshold:

            return {
                "response_mode": "DECOY",
                "policy": "HIGH_EFFECTIVE_RISK",
                "reason": (
                    "Effective risk exceeded the high-risk threshold."
                )
            }


        # ====================================================
        # POLICY 2
        # SENSITIVE FILE + NEW DEVICE + ANOMALY
        # ====================================================

        if (
            file_sensitivity >= self.high_sensitivity_threshold
            and
            device_available
            and
            device_consistency >= self.new_device_threshold
            and anomaly_available
            and
            anomaly_score >= suspicious_anomaly_threshold
        ):

            return {
                "response_mode": "DECOY",
                "policy": "SENSITIVE_NEW_DEVICE_ANOMALY",
                "reason": (
                    "Highly sensitive file accessed from an unfamiliar "
                    "device with anomalous behavior."
                )
            }


        # ====================================================
        # POLICY 3
        # VERY HIGH ANOMALY ON SENSITIVE FILE
        # ====================================================

        if (
            file_sensitivity >= self.high_sensitivity_threshold
            and anomaly_available
            and
            anomaly_score >= high_anomaly_threshold
        ):

            return {
                "response_mode": "DECOY",
                "policy": "SENSITIVE_HIGH_ANOMALY",
                "reason": (
                    "Highly sensitive file access produced a very high "
                    "behavioral anomaly score."
                )
            }

        if features.get("rapid_resource_access", 0.0) >= self.rapid_resource_access_threshold:
            return {
                "response_mode": "DECOY",
                "policy": "RAPID_RESOURCE_REPEATED_ACCESS",
                "reason": "The same protected file was requested repeatedly within a short time window.",
            }

        if (
            file_sensitivity >= self.high_sensitivity_threshold
            and features.get("access_frequency", 0.0) >= self.high_frequency_threshold
        ):
            return {
                "response_mode": "DECOY",
                "policy": "SENSITIVE_REPEATED_ACCESS",
                "reason": "Repeated access to a highly sensitive resource exceeded the configured behavioral frequency band.",
            }

        # A previously unseen highly sensitive resource is protected even
        # when a cold-start behavioral model has no evidence of misconduct.
        # This is a low-noise safeguard, not an authorization substitute:
        # resource ACL checks have already completed in the API gateway.
        if (
            file_sensitivity >= self.high_sensitivity_threshold
            and features.get("first_access_to_resource", False)
        ):
            return {
                "response_mode": "MODIFIED",
                "policy": "SENSITIVE_FIRST_ACCESS",
                "reason": "A highly sensitive resource is being accessed for the first time; restricted content was served.",
            }


        # ====================================================
        # POLICY 4
        # SENSITIVE FILE + SUSPICIOUS CONTEXT
        # ====================================================

        if file_sensitivity >= self.high_sensitivity_threshold:

            suspicious_context = False


            if time_available and time_deviation >= self.suspicious_time_threshold:

                suspicious_context = True


            if device_available and device_consistency >= self.new_device_threshold:

                suspicious_context = True


            if anomaly_available and anomaly_score >= suspicious_anomaly_threshold:

                suspicious_context = True

            if location_available and features.get("location_consistency", 0.5) >= self.suspicious_location_threshold:
                suspicious_context = True


            if suspicious_context:

                return {
                    "response_mode": "MODIFIED",
                    "policy": "SENSITIVE_SUSPICIOUS_CONTEXT",
                    "reason": (
                        "Sensitive file accessed with suspicious "
                        "behavioral or contextual characteristics."
                    )
                }


        # ====================================================
        # POLICY 5
        # BASELINE DECISION
        # ====================================================

        if baseline_decision == "DECOY":

            return {
                "response_mode": "DECOY",
                "policy": "BASELINE_HIGH_RISK",
                "reason": (
                    "Baseline decision engine classified the request "
                    "as high risk."
                )
            }


        if baseline_decision == "MODIFIED":

            band_width = high_threshold - medium_threshold
            band_position = (effective_risk - medium_threshold) / band_width
            decoy_probability = min(
                self.maximum_medium_band_decoy_probability,
                max(0.0, band_position * self.maximum_medium_band_decoy_probability),
            )
            draw = float(self.random_draw())
            if not 0.0 <= draw < 1.0:
                raise ValueError("Probabilistic policy source must return a value in [0, 1).")
            if draw < decoy_probability:
                return {
                    "response_mode": "DECOY",
                    "policy": "PROBABILISTIC_MEDIUM_RISK_DECOY",
                    "reason": (
                        "Moderate-risk randomized selection chose a decoy "
                        f"(probability={decoy_probability:.3f}, draw={draw:.6f})."
                    ),
                }

            return {
                "response_mode": "MODIFIED",
                "policy": "PROBABILISTIC_MEDIUM_RISK_MODIFIED",
                "reason": (
                    "Moderate-risk randomized selection chose modified content "
                    f"(decoy_probability={decoy_probability:.3f}, draw={draw:.6f})."
                )
            }


        # ====================================================
        # POLICY 6
        # NORMAL REQUEST
        # ====================================================

        return {
            "response_mode": "ORIGINAL",
            "policy": "NORMAL_ACCESS",
            "reason": (
                "Access behavior is within the current acceptable "
                "risk policy."
            )
        }
