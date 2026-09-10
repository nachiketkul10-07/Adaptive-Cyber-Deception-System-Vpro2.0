from adcs.risk.risk_engine import RiskEngine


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