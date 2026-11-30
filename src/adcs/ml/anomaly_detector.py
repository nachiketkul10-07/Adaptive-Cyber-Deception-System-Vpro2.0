"""Per-user anomaly scoring rebuilt from persisted low-risk access history.

Only ORIGINAL events classified LOW are eligible for a baseline. This keeps
deception responses and already-suspicious activity from teaching the model
that attacker behavior is normal. The fitted estimator is an in-process cache;
it is reconstructed from persisted event snapshots after a restart.
"""

import math
import hashlib
import json
import threading


class AnomalyDetector:
    MINIMUM_BASELINE_EVENTS = 5
    REFRESH_AFTER_NEW_EVENTS = 5
    MAX_TRAINING_EVENTS = 250
    FEATURE_SCHEMA = ("local_hour_sin", "local_hour_cos", "access_frequency", "file_sensitivity")
    MODEL_CONFIGURATION = {
        "algorithm": "IsolationForest",
        "contamination": "auto",
        "random_state": 42,
        "n_estimators": 16,
        "n_jobs": 1,
    }

    def __init__(self):
        self.models = {}
        self._user_locks = {}
        self._user_locks_guard = threading.Lock()

    def _lock_for_user(self, username):
        with self._user_locks_guard:
            lock = self._user_locks.get(username)
            if lock is None:
                lock = threading.RLock()
                self._user_locks[username] = lock
            return lock

    @staticmethod
    def _eligible_feature_row(event):
        feedback_types = set(getattr(event, "feedback_types", ()) or ())
        if feedback_types.intersection({"MANUAL_SUSPICIOUS", "TRACE_DETECTED"}):
            return None
        analyst_confirmed_normal = "MANUAL_NORMAL" in feedback_types
        if not analyst_confirmed_normal and (
            getattr(event, "response_mode", None) != "ORIGINAL"
            or getattr(event, "risk_level", None) != "LOW"
        ):
            return None

        snapshot = getattr(event, "feature_snapshot", None) or {}
        if not isinstance(snapshot, dict):
            return None
        features = snapshot.get("scores", snapshot)
        availability = snapshot.get("availability", {})
        if not isinstance(features, dict) or not isinstance(availability, dict):
            return None
        required = ("access_frequency", "file_sensitivity")
        if any(name not in features for name in required):
            return None
        if any(availability.get(name, True) is not True for name in required):
            return None

        snapshot = getattr(event, "feature_snapshot", None) or {}
        context = snapshot.get("context", {}) if isinstance(snapshot, dict) else {}
        hour = context.get("local_hour") if isinstance(context, dict) else None
        if not isinstance(hour, (int, float)) or not math.isfinite(hour) or not 0 <= hour < 24:
            timestamp = getattr(event, "timestamp", None)
            if timestamp is None:
                return None
            hour = timestamp.hour + timestamp.minute / 60 + timestamp.second / 3600
        angle = hour * math.tau / 24
        try:
            frequency = float(features["access_frequency"])
            sensitivity = float(features["file_sensitivity"])
            if not all(math.isfinite(value) and 0.0 <= value <= 1.0 for value in (frequency, sensitivity)):
                return None
            return [
                math.sin(angle),
                math.cos(angle),
                frequency,
                sensitivity,
            ]
        except (TypeError, ValueError):
            return None

    def _training_rows(self, events):
        eligible = [
            (event, row)
            for event in events
            if (row := self._eligible_feature_row(event)) is not None
        ]
        recent = eligible[-self.MAX_TRAINING_EVENTS :]
        rows = [row for _, row in recent]
        tokens = tuple(self._baseline_token(event) for event, _ in recent)
        return rows, len(eligible), tokens

    @classmethod
    def _model_version(cls, baseline_tokens, training_rows):
        """Return a stable identifier for model configuration and exact training inputs."""
        material = {
            "configuration": cls.MODEL_CONFIGURATION,
            "feature_schema": cls.FEATURE_SCHEMA,
            "max_training_events": cls.MAX_TRAINING_EVENTS,
            "baseline_tokens": baseline_tokens,
            "training_rows": training_rows,
        }
        canonical = json.dumps(material, separators=(",", ":"), sort_keys=True).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()

    def get_model_metadata(self, username, events):
        """Describe the baseline used by inference without exposing its feature values."""
        with self._lock_for_user(username):
            _, eligible_count, baseline_tokens = self._training_rows(events)
            model = self.models.get(username)
            if model is None:
                status = "INSUFFICIENT_BASELINE" if eligible_count < self.MINIMUM_BASELINE_EVENTS else "UNAVAILABLE"
                return {
                    "status": status,
                    "algorithm": self.MODEL_CONFIGURATION["algorithm"],
                    "model_version": None,
                    "eligible_event_count": eligible_count,
                    "trained_event_count": 0,
                    "feature_schema": list(self.FEATURE_SCHEMA),
                }
            trained_count = model["trained_event_count"]
            return {
                "status": "TRAINED" if model["baseline_tokens"] == baseline_tokens else "TRAINED_STALE",
                "algorithm": self.MODEL_CONFIGURATION["algorithm"],
                "model_version": model["model_version"],
                "eligible_event_count": eligible_count,
                "trained_event_count": trained_count,
                "feature_schema": list(self.FEATURE_SCHEMA),
            }

    @staticmethod
    def _baseline_token(event):
        event_id = getattr(event, "event_id", None)
        if event_id is None:
            timestamp = getattr(event, "timestamp", None)
            event_id = timestamp.isoformat() if timestamp is not None else repr(event)
        feedback_types = tuple(sorted(set(getattr(event, "feedback_types", ()) or ())))
        return str(event_id), feedback_types

    def train_user_model(self, username, events):
        with self._lock_for_user(username):
            return self._train_user_model_locked(username, events)

    def _train_user_model_locked(self, username, events):
        rows, eligible_count, baseline_tokens = self._training_rows(events)
        if eligible_count < self.MINIMUM_BASELINE_EVENTS:
            return False

        try:
            import numpy as np
            from sklearn.ensemble import IsolationForest
        except ImportError:
            # Keep rule-based evaluation available when the optional model
            # runtime is missing, and report the model feature as unavailable.
            return False

        model = IsolationForest(
            contamination=self.MODEL_CONFIGURATION["contamination"],
            random_state=self.MODEL_CONFIGURATION["random_state"],
            n_estimators=self.MODEL_CONFIGURATION["n_estimators"],
            n_jobs=self.MODEL_CONFIGURATION["n_jobs"],
        )
        training_matrix = np.asarray(rows, dtype=float)
        try:
            model.fit(training_matrix)
            reference_scores = model.score_samples(training_matrix)
        except (ArithmeticError, ValueError):
            return False
        if not np.isfinite(reference_scores).all():
            return False
        self.models[username] = {
            "estimator": model,
            "reference_scores": np.sort(reference_scores),
            "trained_event_count": eligible_count,
            "baseline_tokens": baseline_tokens,
            "model_version": self._model_version(baseline_tokens, rows),
        }
        return True

    def calculate_anomaly_score(
        self,
        username,
        events,
        current_device,
        current_hour,
        current_access_frequency,
        current_file_sensitivity,
        refresh_after_new_events=None,
    ):
        score, _ = self.calculate_anomaly_result(
            username,
            events,
            current_device,
            current_hour,
            current_access_frequency,
            current_file_sensitivity,
            refresh_after_new_events,
        )
        return score

    def calculate_anomaly_result(
        self,
        username,
        events,
        current_device,
        current_hour,
        current_access_frequency,
        current_file_sensitivity,
        refresh_after_new_events=None,
    ):
        with self._lock_for_user(username):
            return self._calculate_anomaly_result_locked(
                username,
                events,
                current_device,
                current_hour,
                current_access_frequency,
                current_file_sensitivity,
                refresh_after_new_events,
            )

    def _calculate_anomaly_result_locked(
        self,
        username,
        events,
        current_device,
        current_hour,
        current_access_frequency,
        current_file_sensitivity,
        refresh_after_new_events,
    ):
        rows, eligible_count, baseline_tokens = self._training_rows(events)
        if eligible_count < self.MINIMUM_BASELINE_EVENTS:
            return 0.5, False

        cached = self.models.get(username)
        refresh_interval = (
            self.REFRESH_AFTER_NEW_EVENTS
            if refresh_after_new_events is None
            else refresh_after_new_events
        )
        if isinstance(refresh_interval, bool) or not isinstance(refresh_interval, int) or refresh_interval < 1:
            return 0.5, False
        should_refresh = (
            cached is None
            or eligible_count - cached["trained_event_count"] >= refresh_interval
        )
        if cached is not None:
            prior_tokens = set(cached.get("baseline_tokens", ()))
            current_tokens = set(baseline_tokens)
            if tuple(cached.get("baseline_tokens", ())) != baseline_tokens and not prior_tokens.issubset(current_tokens):
                # A feedback change removed or relabeled training evidence.
                # Refit immediately so a suspicious event cannot remain in a
                # cached personal baseline merely because the trusted refresh
                # interval has not elapsed.
                should_refresh = True
        if should_refresh and not self.train_user_model(username, events):
            return 0.5, False

        try:
            import numpy as np
        except ImportError:
            return 0.5, False

        model_state = self.models[username]
        hour_angle = float(current_hour) * math.tau / 24
        try:
            frequency = float(current_access_frequency)
            sensitivity = float(current_file_sensitivity)
        except (TypeError, ValueError):
            return 0.5, False
        if not all(math.isfinite(value) and 0.0 <= value <= 1.0 for value in (frequency, sensitivity)):
            return 0.5, False

        current_row = np.asarray(
            [[
                math.sin(hour_angle),
                math.cos(hour_angle),
                frequency,
                sensitivity,
            ]],
            dtype=float,
        )
        try:
            current_score = float(model_state["estimator"].score_samples(current_row)[0])
        except (ArithmeticError, ValueError):
            return 0.5, False
        if not math.isfinite(current_score):
            return 0.5, False
        reference_scores = model_state["reference_scores"]

        # Convert IsolationForest's model-specific score scale to a stable
        # empirical lower-tail rank. A score tied with the whole baseline maps
        # to 0.5 instead of being treated as either perfectly normal or extreme.
        less = int(np.searchsorted(reference_scores, current_score, side="left"))
        equal = int(np.searchsorted(reference_scores, current_score, side="right")) - less
        baseline_cdf = (less + 0.5 * equal) / len(reference_scores)
        return round(float(1.0 - baseline_cdf), 3), True
