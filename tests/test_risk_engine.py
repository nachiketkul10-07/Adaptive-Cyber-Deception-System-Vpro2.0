from adcs.risk.risk_engine import RiskEngine
from adcs.decision.decision_engine import DecisionEngine
from adcs.policy.policy_engine import PolicyEngine


def test_low_risk():

    engine = RiskEngine()

    features = {
        "time_deviation": 0.1,
        "device_consistency": 0.0,
        "access_frequency": 0.1,
        "file_sensitivity": 0.2,
        "location_consistency": 0.0,
        "anomaly_score": 0.1
    }

    risk = engine.calculate_risk(features)

    level = engine.get_risk_level(risk)

    assert risk < 0.40

    assert level == "LOW"


def test_high_risk():

    engine = RiskEngine()

    features = {
        "time_deviation": 0.9,
        "device_consistency": 1.0,
        "access_frequency": 0.8,
        "file_sensitivity": 1.0,
        "location_consistency": 0.9,
        "anomaly_score": 0.95
    }

    risk = engine.calculate_risk(features)

    level = engine.get_risk_level(risk)

    assert risk >= 0.70

    assert level == "HIGH"


def test_response_linked_retry_can_move_risk_across_policy_threshold():
    risk_engine = RiskEngine()
    policy_engine = PolicyEngine(DecisionEngine(), random_draw=lambda: 0.0)
    features = {
        "time_deviation": 0.5,
        "device_consistency": 0.3,
        "access_frequency": 0.3,
        "post_deception_retry": 0.0,
        "file_sensitivity": 0.475,
        "location_consistency": 0.4,
        "anomaly_score": 0.275,
        "first_access_to_resource": False,
        "feature_availability": {
            "time_deviation": True,
            "device_consistency": True,
            "location_consistency": True,
            "anomaly_score": True,
        },
    }

    ordinary_risk = risk_engine.calculate_risk(features)
    ordinary = policy_engine.evaluate(features, ordinary_risk, trust_value=0.0)
    features["post_deception_retry"] = 1.0
    retry_risk = risk_engine.calculate_risk(features)
    after_retry = policy_engine.evaluate(features, retry_risk, trust_value=0.0)

    assert ordinary_risk == 0.36
    assert ordinary["response_mode"] == "ORIGINAL"
    assert retry_risk == 0.41
    assert after_retry["response_mode"] == "DECOY"
    assert after_retry["policy"] == "PROBABILISTIC_MEDIUM_RISK_DECOY"
