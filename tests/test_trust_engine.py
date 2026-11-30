from adcs.trust.trust_database import TrustDatabase
from adcs.trust.trust_engine import TrustEngine


def test_trust_engine_apply_trust(tmp_path):
    db_path = tmp_path / "trust.db"
    trust_db = TrustDatabase(database_path=db_path)
    engine = TrustEngine(trust_db)

    # Initial trust for new user should be baseline 0.5
    assert engine.get_trust("alice") == 0.5

    # Trust may modulate a freshly computed score, but must never erase it.
    raw_risk = 0.8
    assert engine.apply_trust(risk_score=raw_risk, trust_value=0.0) == raw_risk
    assert engine.apply_trust(risk_score=raw_risk, trust_value=0.5) == 0.68
    assert engine.apply_trust(risk_score=raw_risk, trust_value=1.0) == 0.56
    assert engine.apply_trust(risk_score=raw_risk, trust_value=1.0) > 0.0


def test_trust_engine_update_trust(tmp_path):
    db_path = tmp_path / "trust.db"
    trust_db = TrustDatabase(database_path=db_path)
    engine = TrustEngine(trust_db)

    new_trust = engine.update_trust_from_feedback("bob", feedback_score=1.0, learning_rate=0.5)
    assert new_trust > 0.5


def test_request_risk_updates_trust_for_subsequent_requests(tmp_path):
    db_path = tmp_path / "risk-trust.db"
    trust_db = TrustDatabase(database_path=db_path)
    engine = TrustEngine(trust_db)

    low_risk_trust = engine.update_trust_from_risk("casey", risk_score=0.1)
    assert low_risk_trust == 0.58
    high_risk_trust = engine.update_trust_from_risk("casey", risk_score=0.9)
    assert high_risk_trust == 0.484
    assert trust_db.get_all_trust()[0]["last_risk_score"] == 0.9


def test_request_risk_trust_rejects_invalid_values(tmp_path):
    engine = TrustEngine(TrustDatabase(database_path=tmp_path / "invalid-risk.db"))
    for risk_score in (-0.1, 1.1, float("nan"), float("inf")):
        try:
            engine.update_trust_from_risk("casey", risk_score=risk_score)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted invalid risk score: {risk_score}")


def test_monitoring_profile_scales_model_refresh_without_skipping_verification():
    assert TrustEngine.monitoring_profile(0.2) == {
        "intensity": "HIGH",
        "model_refresh_after_new_events": 1,
    }
    assert TrustEngine.monitoring_profile(0.5) == {
        "intensity": "STANDARD",
        "model_refresh_after_new_events": 5,
    }
    assert TrustEngine.monitoring_profile(0.9) == {
        "intensity": "LIGHT",
        "model_refresh_after_new_events": 10,
    }

    for invalid in (-0.01, 1.01, float("nan")):
        try:
            TrustEngine.monitoring_profile(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted invalid trust value: {invalid}")
