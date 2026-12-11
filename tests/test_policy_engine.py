import random
import pytest

from adcs.decision.decision_engine import DecisionEngine
from adcs.policy.policy_engine import PolicyEngine


def test_policy_high_risk():
    decision_engine = DecisionEngine()
    policy_engine = PolicyEngine(decision_engine)

    features = {
        "file_sensitivity": 0.5,
        "anomaly_score": 0.2,
        "time_deviation": 0.1,
        "device_consistency": 0.0,
    }

    result = policy_engine.evaluate(features, effective_risk=0.85, trust_value=0.5)
    assert result["response_mode"] == "DECOY"
    assert result["policy"] == "HIGH_EFFECTIVE_RISK"


def test_policy_sensitive_new_device_anomaly():
    decision_engine = DecisionEngine()
    policy_engine = PolicyEngine(decision_engine)

    features = {
        "file_sensitivity": 0.9,
        "anomaly_score": 0.96,
        "time_deviation": 0.1,
        "device_consistency": 0.9,
    }

    result = policy_engine.evaluate(features, effective_risk=0.5, trust_value=0.5)
    assert result["response_mode"] == "DECOY"
    assert result["policy"] == "SENSITIVE_NEW_DEVICE_ANOMALY"


def test_policy_normal_access():
    decision_engine = DecisionEngine()
    policy_engine = PolicyEngine(decision_engine)

    features = {
        "file_sensitivity": 0.2,
        "anomaly_score": 0.1,
        "time_deviation": 0.1,
        "device_consistency": 0.0,
    }

    result = policy_engine.evaluate(features, effective_risk=0.1, trust_value=0.9)
    assert result["response_mode"] == "ORIGINAL"
    assert result["policy"] == "NORMAL_ACCESS"


def test_first_access_to_sensitive_resource_is_modified_with_cold_start():
    policy_engine = PolicyEngine(DecisionEngine())
    features = {
        "file_sensitivity": 0.95,
        "anomaly_score": 0.0,
        "time_deviation": 0.0,
        "device_consistency": 0.0,
        "first_access_to_resource": True,
        "history_count": 0,
    }

    result = policy_engine.evaluate(features, effective_risk=0.25, trust_value=0.5)

    assert result["response_mode"] == "MODIFIED"


def test_unavailable_context_and_model_scores_do_not_trigger_suspicious_policy():
    engine = PolicyEngine(DecisionEngine(), random_draw=lambda: 0.99)
    features = {
        "file_sensitivity": 0.95,
        "anomaly_score": 0.9,
        "time_deviation": 0.9,
        "device_consistency": 0.9,
        "access_frequency": 0.0,
        "first_access_to_resource": False,
        "feature_availability": {
            "anomaly_score": False,
            "time_deviation": False,
            "device_consistency": False,
        },
    }

    result = engine.evaluate(features, effective_risk=0.1, trust_value=0.5)

    assert result["response_mode"] == "ORIGINAL"
    assert result["policy"] == "NORMAL_ACCESS"


def test_repeated_access_to_sensitive_resource_selects_decoy():
    policy_engine = PolicyEngine(DecisionEngine())
    result = policy_engine.evaluate(
        {
            "file_sensitivity": 0.95,
            "anomaly_score": 0.0,
            "time_deviation": 0.0,
            "device_consistency": 0.0,
            "access_frequency": 0.8,
            "first_access_to_resource": False,
        },
        effective_risk=0.3,
        trust_value=0.5,
    )

    assert result["response_mode"] == "DECOY"
    assert result["policy"] == "SENSITIVE_REPEATED_ACCESS"


def test_rapid_repeated_resource_access_selects_decoy_even_without_sensitive_frequency():
    policy_engine = PolicyEngine(DecisionEngine())
    result = policy_engine.evaluate(
        {
            "file_sensitivity": 0.4,
            "anomaly_score": 0.0,
            "time_deviation": 0.0,
            "device_consistency": 0.0,
            "access_frequency": 0.2,
            "rapid_resource_access": 1.0,
            "first_access_to_resource": False,
        },
        effective_risk=0.3,
        trust_value=0.5,
    )

    assert result["response_mode"] == "DECOY"
    assert result["policy"] == "RAPID_RESOURCE_REPEATED_ACCESS"


def test_trusted_location_deviation_on_sensitive_file_selects_modified_response():
    engine = PolicyEngine(DecisionEngine())
    features = {
        "file_sensitivity": 0.95,
        "anomaly_score": 0.5,
        "time_deviation": 0.0,
        "device_consistency": 0.0,
        "location_consistency": 1.0,
        "access_frequency": 0.0,
        "first_access_to_resource": False,
        "feature_availability": {
            "anomaly_score": False,
            "time_deviation": True,
            "device_consistency": True,
            "location_consistency": True,
        },
    }

    result = engine.evaluate(features, effective_risk=0.35, trust_value=0.5)

    assert result["response_mode"] == "MODIFIED"
    assert result["policy"] == "SENSITIVE_SUSPICIOUS_CONTEXT"


def test_moderate_risk_band_uses_bounded_randomized_response():
    features = {
        "file_sensitivity": 0.2,
        "anomaly_score": 0.0,
        "time_deviation": 0.0,
        "device_consistency": 0.0,
    }
    draw_decoy = PolicyEngine(DecisionEngine(), random_draw=lambda: 0.05)
    draw_modified = PolicyEngine(DecisionEngine(), random_draw=lambda: 0.50)

    decoy = draw_decoy.evaluate(features, effective_risk=0.55, trust_value=0.5)
    modified = draw_modified.evaluate(features, effective_risk=0.55, trust_value=0.5)

    assert decoy["response_mode"] == "DECOY"
    assert decoy["policy"] == "PROBABILISTIC_MEDIUM_RISK_DECOY"
    assert "probability=0.100" in decoy["reason"]
    assert modified["response_mode"] == "MODIFIED"
    assert modified["policy"] == "PROBABILISTIC_MEDIUM_RISK_MODIFIED"


def test_randomized_selection_cannot_override_low_or_high_risk_containment():
    policy = PolicyEngine(DecisionEngine(), random_draw=lambda: 0.0)
    features = {
        "file_sensitivity": 0.2,
        "anomaly_score": 0.0,
        "time_deviation": 0.0,
        "device_consistency": 0.0,
    }

    low = policy.evaluate(features, effective_risk=0.39, trust_value=0.5)
    high = policy.evaluate(features, effective_risk=0.70, trust_value=0.5)

    assert low["response_mode"] == "ORIGINAL"
    assert high["response_mode"] == "DECOY"
    assert high["policy"] == "HIGH_EFFECTIVE_RISK"


def test_moderate_risk_randomization_is_reproducible_and_bounded():
    rng = random.Random(20261020)
    policy = PolicyEngine(DecisionEngine(), random_draw=rng.random)
    features = {
        "file_sensitivity": 0.2,
        "anomaly_score": 0.0,
        "time_deviation": 0.0,
        "device_consistency": 0.0,
    }

    outcomes = [
        policy.evaluate(features, effective_risk=0.69, trust_value=0.5)["response_mode"]
        for _ in range(1000)
    ]
    decoy_rate = outcomes.count("DECOY") / len(outcomes)

    assert 0.15 <= decoy_rate <= 0.24


def test_persisted_anomaly_cutoffs_override_policy_defaults():
    policy = PolicyEngine(DecisionEngine())
    features = {
        "file_sensitivity": 0.95,
        "anomaly_score": 0.6,
        "time_deviation": 0.0,
        "device_consistency": 0.0,
        "access_frequency": 0.0,
        "first_access_to_resource": False,
    }

    default_result = policy.evaluate(features, effective_risk=0.3, trust_value=0.5)
    lowered_cutoff_result = policy.evaluate(
        features,
        effective_risk=0.3,
        trust_value=0.5,
        thresholds={"suspicious_anomaly_threshold": 0.5, "high_anomaly_threshold": 0.8},
    )

    assert default_result["response_mode"] == "ORIGINAL"
    assert lowered_cutoff_result["response_mode"] == "MODIFIED"
    assert lowered_cutoff_result["policy"] == "SENSITIVE_SUSPICIOUS_CONTEXT"


def test_policy_rejects_invalid_anomaly_threshold_order():
    policy = PolicyEngine(DecisionEngine())
    with pytest.raises(ValueError, match="Anomaly thresholds"):
        policy.evaluate(
            {
                "file_sensitivity": 0.2,
                "anomaly_score": 0.0,
                "time_deviation": 0.0,
                "device_consistency": 0.0,
            },
            effective_risk=0.1,
            trust_value=0.5,
            thresholds={"suspicious_anomaly_threshold": 0.9, "high_anomaly_threshold": 0.8},
        )
