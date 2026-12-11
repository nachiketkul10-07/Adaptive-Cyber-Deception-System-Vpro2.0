from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from adcs.risk.feature_engine import FeatureEngine
from adcs.risk.risk_engine import RiskEngine


class EmptyBehaviorDatabase:
    def get_user_events(self, username):
        return []


class UnavailableAnomalyDetector:
    def calculate_anomaly_result(self, *args):
        return 0.0, False


def test_unobserved_context_and_unavailable_model_are_neutral_not_clean():
    engine = FeatureEngine(EmptyBehaviorDatabase())
    engine.anomaly_detector = UnavailableAnomalyDetector()

    features = engine.calculate_features("test-user", "test-device", "ordinary.txt")

    assert features["location_consistency"] == 0.5
    assert features["anomaly_score"] == 0.5
    assert features["feature_availability"] == {
        "time_deviation": False,
        "device_consistency": False,
        "access_frequency": True,
        "rapid_resource_access": True,
        "post_deception_retry": False,
        "file_sensitivity": True,
        "location_consistency": False,
        "anomaly_score": False,
    }

    # The two unknown inputs contribute neutral weight rather than lowering
    # risk as if location and behavioral-model evidence were reassuring.
    assert RiskEngine().calculate_risk(features) == 0.365


def test_feature_engine_uses_injected_clock_for_reproducible_time_context():
    fixed_now = datetime(2026, 10, 20, 10, 30)
    history = [
        SimpleNamespace(
            timestamp=fixed_now - timedelta(days=1),
            device="known-device",
            filename="ordinary.txt",
        )
    ]

    class BehaviorDatabase:
        def get_user_events(self, username):
            return history

    class AvailableAnomalyDetector:
        def calculate_anomaly_result(self, *args):
            return 0.1, True

    engine = FeatureEngine(BehaviorDatabase(), clock=lambda: fixed_now)
    engine.anomaly_detector = AvailableAnomalyDetector()

    features = engine.calculate_features("test-user", "known-device", "ordinary.txt")

    assert features["time_deviation"] == 0.0
    assert features["device_consistency"] == 0.0
    assert features["first_access_to_resource"] is False
    assert features["feature_availability"]["time_deviation"] is True


def test_location_feature_compares_trusted_request_network_to_registered_baseline():
    engine = FeatureEngine(EmptyBehaviorDatabase())
    engine.anomaly_detector = UnavailableAnomalyDetector()

    features = engine.calculate_features(
        "test-user",
        "test-device",
        "sensitive.txt",
        request_location="Remote-VPN",
        expected_location="Corporate-HQ",
    )

    assert features["location_consistency"] == 1.0
    assert features["feature_availability"]["location_consistency"] is True


def test_unmatched_network_location_remains_unknown():
    engine = FeatureEngine(EmptyBehaviorDatabase())
    engine.anomaly_detector = UnavailableAnomalyDetector()

    features = engine.calculate_features(
        "test-user",
        "test-device",
        "sensitive.txt",
        request_location=None,
        expected_location="Corporate-HQ",
    )

    assert features["location_consistency"] == 0.5
    assert features["feature_availability"]["location_consistency"] is False


def test_post_deception_retry_counts_only_following_same_resource_device_requests():
    def event(filename, device, response_mode):
        return SimpleNamespace(filename=filename, device=device, response_mode=response_mode)

    assert FeatureEngine.calculate_post_deception_retry(
        [event("report.txt", "laptop", "DECOY")], "report.txt", "laptop"
    ) == (pytest.approx(1 / 3), True)
    assert FeatureEngine.calculate_post_deception_retry(
        [
            event("report.txt", "laptop", "DECOY"),
            event("other.txt", "laptop", "ORIGINAL"),
            event("report.txt", "phone", "ORIGINAL"),
            event("report.txt", "laptop", "ORIGINAL"),
        ],
        "report.txt",
        "laptop",
    ) == (pytest.approx(2 / 3), True)


def test_post_deception_retry_is_zero_without_prior_deception_and_unavailable_at_cold_start():
    plain = SimpleNamespace(filename="report.txt", device="laptop", response_mode="ORIGINAL")

    assert FeatureEngine.calculate_post_deception_retry([plain], "report.txt", "laptop") == (0.0, True)
    assert FeatureEngine.calculate_post_deception_retry([], "report.txt", "laptop") == (0.0, False)


def test_rapid_resource_access_counts_only_the_same_file_in_the_window():
    fixed_now = datetime(2026, 11, 1, 12, 30, tzinfo=timezone.utc)
    recent_report = [
        SimpleNamespace(filename="payroll.csv", timestamp=fixed_now - timedelta(minutes=minutes))
        for minutes in (1, 3, 5)
    ]
    old_report = SimpleNamespace(filename="payroll.csv", timestamp=fixed_now - timedelta(minutes=20))
    other_file = SimpleNamespace(filename="engineering.csv", timestamp=fixed_now - timedelta(minutes=1))

    engine = FeatureEngine(EmptyBehaviorDatabase(), clock=lambda: fixed_now)

    assert engine.calculate_rapid_resource_access(recent_report, fixed_now, "payroll.csv") == 0.75
    assert engine.calculate_rapid_resource_access(
        recent_report + [old_report, other_file],
        fixed_now,
        "payroll.csv",
    ) == 0.75
    assert engine.calculate_rapid_resource_access(
        recent_report + [SimpleNamespace(filename="payroll.csv", timestamp=fixed_now - timedelta(minutes=6))],
        fixed_now,
        "payroll.csv",
    ) == 1.0


def test_risk_increases_monotonically_with_post_deception_retry():
    engine = RiskEngine()
    features = {
        "time_deviation": 0.2,
        "device_consistency": 0.0,
        "access_frequency": 0.2,
        "file_sensitivity": 0.2,
        "location_consistency": 0.0,
        "anomaly_score": 0.2,
    }

    scores = [engine.calculate_risk({**features, "post_deception_retry": value}) for value in (0, 1 / 3, 2 / 3, 1)]

    assert scores == sorted(scores)
    assert scores[-1] > scores[0]


def test_time_context_uses_recorded_local_hour_across_dst_fallback():
    history = [
        SimpleNamespace(
            timestamp=datetime(2026, 11, 1, 5, 30, tzinfo=timezone.utc),
            device="known-device",
            filename="ordinary.txt",
            feature_snapshot={"context": {"timezone_name": "America/New_York", "local_hour": 1.5}},
        )
    ]

    class BehaviorDatabase:
        def get_user_events(self, username):
            return history

    engine = FeatureEngine(BehaviorDatabase(), clock=lambda: datetime(2026, 11, 1, 6, 30, tzinfo=timezone.utc))
    engine.anomaly_detector = UnavailableAnomalyDetector()

    features = engine.calculate_features(
        "test-user", "known-device", "ordinary.txt", timezone_name="America/New_York"
    )

    assert features["local_hour"] == 1.5
    assert features["time_deviation"] == 0.0
    assert features["timezone_name"] == "America/New_York"


def test_frequency_window_compares_aware_and_legacy_naive_instants():
    fixed_now = datetime(2026, 11, 1, 6, 30, tzinfo=timezone.utc)
    recent_naive_local = (fixed_now - timedelta(minutes=30)).astimezone().replace(tzinfo=None)
    history = [
        SimpleNamespace(timestamp=recent_naive_local),
        SimpleNamespace(timestamp=fixed_now - timedelta(hours=2)),
    ]

    assert FeatureEngine(EmptyBehaviorDatabase()).calculate_access_frequency(history, fixed_now) == 0.2


def test_feature_engine_attaches_event_bound_analyst_labels_for_baseline_use():
    event = SimpleNamespace(
        event_id=41,
        timestamp=datetime(2026, 10, 1, 9),
        device="known-device",
        filename="ordinary.txt",
        feature_snapshot={},
    )

    class BehaviorDatabase:
        def get_user_events(self, username):
            return [event]

    class FeedbackDatabase:
        def get_user_feedback_types(self, username):
            return {41: ("MANUAL_SUSPICIOUS",)}

    class CapturingDetector:
        feedback_types = None

        def calculate_anomaly_result(self, username, events, *args):
            self.feedback_types = events[0].feedback_types
            return 0.5, False

    detector = CapturingDetector()
    engine = FeatureEngine(
        BehaviorDatabase(),
        clock=lambda: datetime(2026, 10, 2, 9),
        feedback_database=FeedbackDatabase(),
    )
    engine.anomaly_detector = detector
    engine.calculate_features("test-user", "known-device", "ordinary.txt")

    assert detector.feedback_types == ("MANUAL_SUSPICIOUS",)
