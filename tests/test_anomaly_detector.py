from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
import math
from types import SimpleNamespace
import threading
import time

import pytest

from adcs.ml.anomaly_detector import AnomalyDetector


def _baseline_event(index, *, mode="ORIGINAL", level="LOW", hour=9, frequency=0.0, sensitivity=0.2):
    timestamp = datetime(2026, 10, 1, hour, 0) + timedelta(days=index)
    return SimpleNamespace(
        event_id=index + 1,
        timestamp=timestamp,
        device="known-device",
        filename="normal-file.txt",
        response_mode=mode,
        risk_level=level,
        feature_snapshot={
            "scores": {"access_frequency": frequency, "file_sensitivity": sensitivity},
            "availability": {"access_frequency": True, "file_sensitivity": True},
        },
    )


def test_missing_model_runtime_falls_back_without_failing_request(monkeypatch):
    detector = AnomalyDetector()
    events = [_baseline_event(index) for index in range(5)]
    original_import = __import__

    def import_without_sklearn(name, *args, **kwargs):
        if name == "sklearn.ensemble":
            raise ModuleNotFoundError("sklearn unavailable in test runtime")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", import_without_sklearn)

    score, available = detector.calculate_anomaly_result(
        "user",
        events,
        "new-device",
        datetime.now().hour,
        0.8,
        0.8,
    )

    assert score == 0.5
    assert available is False
    assert "user" not in detector.models


def test_only_low_risk_original_history_trains_model():
    detector = AnomalyDetector()
    events = [_baseline_event(index, mode="DECOY") for index in range(5)]
    assert detector.calculate_anomaly_result("user", events, "device", 9, 0.0, 0.2) == (0.5, False)
    assert "user" not in detector.models
    metadata = detector.get_model_metadata("user", events)
    assert metadata["status"] == "INSUFFICIENT_BASELINE"
    assert metadata["eligible_event_count"] == 0
    assert metadata["model_version"] is None


def test_feedback_labels_control_training_eligibility():
    confirmed_normal = _baseline_event(0, mode="DECOY", level="HIGH")
    confirmed_normal.feedback_types = ("MANUAL_NORMAL",)
    suspicious = _baseline_event(1)
    suspicious.feedback_types = ("MANUAL_SUSPICIOUS",)
    trace_detected = _baseline_event(2)
    trace_detected.feedback_types = ("TRACE_DETECTED",)

    assert AnomalyDetector._eligible_feature_row(confirmed_normal) is not None
    assert AnomalyDetector._eligible_feature_row(suspicious) is None
    assert AnomalyDetector._eligible_feature_row(trace_detected) is None


def test_feedback_removal_forces_model_refresh_even_during_light_monitoring():
    pytest.importorskip("numpy")
    pytest.importorskip("sklearn")
    detector = AnomalyDetector()
    events = [_baseline_event(index) for index in range(6)]
    assert detector.calculate_anomaly_result("user", events, "device", 9, 0.0, 0.2, 10)[1]
    assert detector.models["user"]["trained_event_count"] == 6

    events[0].feedback_types = ("MANUAL_SUSPICIOUS",)
    assert detector.calculate_anomaly_result("user", events, "device", 9, 0.0, 0.2, 10)[1]
    assert detector.models["user"]["trained_event_count"] == 5
    assert ("1", ()) not in detector.models["user"]["baseline_tokens"]


def test_malformed_persisted_features_are_not_used_as_training_evidence():
    detector = AnomalyDetector()
    events = [_baseline_event(index) for index in range(4)]
    events.append(_baseline_event(4, frequency=float("nan")))

    assert detector.calculate_anomaly_result("user", events, "device", 9, 0.0, 0.2) == (0.5, False)
    assert "user" not in detector.models


def test_baseline_prefers_persisted_normalized_local_hour():
    event = _baseline_event(0, hour=22)
    event.feature_snapshot["context"] = {"timezone_name": "Asia/Kolkata", "local_hour": 9.25}

    row = AnomalyDetector._eligible_feature_row(event)

    assert row is not None
    assert row[0] == pytest.approx(math.sin(9.25 * math.tau / 24))
    assert row[1] == pytest.approx(math.cos(9.25 * math.tau / 24))


def test_model_refreshes_from_new_persisted_baseline_and_scores_empirical_tail():
    pytest.importorskip("numpy")
    pytest.importorskip("sklearn")
    detector = AnomalyDetector()
    events = [_baseline_event(index) for index in range(5)]

    normal_score, available = detector.calculate_anomaly_result(
        "user", events, "device", 9, 0.0, 0.2
    )
    assert available is True
    assert normal_score == 0.5
    assert detector.models["user"]["trained_event_count"] == 5
    first_metadata = detector.get_model_metadata("user", events)
    assert first_metadata["status"] == "TRAINED"
    assert len(first_metadata["model_version"]) == 64
    assert first_metadata["feature_schema"] == list(detector.FEATURE_SCHEMA)

    events.extend(_baseline_event(index) for index in range(5, 9))
    detector.calculate_anomaly_result("user", events, "device", 9, 0.0, 0.2)
    assert detector.models["user"]["trained_event_count"] == 5
    assert detector.get_model_metadata("user", events)["status"] == "TRAINED_STALE"

    events.append(_baseline_event(9))
    detector.calculate_anomaly_result("user", events, "device", 9, 0.0, 0.2)
    assert detector.models["user"]["trained_event_count"] == 10
    refreshed_metadata = detector.get_model_metadata("user", events)
    assert refreshed_metadata["status"] == "TRAINED"
    assert refreshed_metadata["model_version"] != first_metadata["model_version"]

    restarted_detector = AnomalyDetector()
    _, restored_available = restarted_detector.calculate_anomaly_result(
        "user", events, "device", 9, 0.0, 0.2
    )
    assert restored_available is True
    assert restarted_detector.models["user"]["trained_event_count"] == 10

    unusual_score, unusual_available = detector.calculate_anomaly_result(
        "user", events, "device", 21, 1.0, 1.0
    )
    assert unusual_available is True
    assert 0.0 <= unusual_score <= 1.0


def test_lower_trust_refresh_interval_retrains_on_each_new_eligible_event():
    pytest.importorskip("numpy")
    pytest.importorskip("sklearn")
    detector = AnomalyDetector()
    events = [_baseline_event(index) for index in range(5)]
    assert detector.calculate_anomaly_result("user", events, "device", 9, 0.0, 0.2, 10)[1]
    assert detector.models["user"]["trained_event_count"] == 5

    events.append(_baseline_event(5))
    detector.calculate_anomaly_result("user", events, "device", 9, 0.0, 0.2, 10)
    assert detector.models["user"]["trained_event_count"] == 5

    detector.calculate_anomaly_result("user", events, "device", 9, 0.0, 0.2, 1)
    assert detector.models["user"]["trained_event_count"] == 6


def test_concurrent_cold_start_requests_train_one_model_per_user(monkeypatch):
    pytest.importorskip("numpy")
    pytest.importorskip("sklearn")
    detector = AnomalyDetector()
    events = [_baseline_event(index) for index in range(20)]
    original_train = detector.train_user_model
    train_count = 0
    train_count_lock = threading.Lock()

    def counted_train(username, history):
        nonlocal train_count
        with train_count_lock:
            train_count += 1
        time.sleep(0.01)
        return original_train(username, history)

    monkeypatch.setattr(detector, "train_user_model", counted_train)

    def score(_):
        return detector.calculate_anomaly_result("concurrent-user", events, "device", 9, 0.0, 0.2)

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(score, range(16)))

    assert train_count == 1
    assert all(available for _, available in results)
    assert detector.get_model_metadata("concurrent-user", events)["status"] == "TRAINED"
