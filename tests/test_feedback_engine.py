import pytest
from adcs.trust.trust_database import TrustDatabase
from adcs.trust.trust_engine import TrustEngine
from adcs.feedback.feedback_database import FeedbackDatabase
from adcs.feedback.feedback_engine import FeedbackEngine


def test_feedback_engine_process(tmp_path):
    db_path = tmp_path / "test.db"
    trust_db = TrustDatabase(database_path=db_path)
    trust_engine = TrustEngine(trust_db)
    feedback_db = FeedbackDatabase(db_path=db_path)
    feedback_engine = FeedbackEngine(feedback_db, trust_engine)

    result = feedback_engine.process_feedback(
        username="charlie",
        feedback_type="MANUAL_NORMAL",
        event_id=7,
        details="Analyst confirmed the event after review.",
    )

    assert result["username"] == "charlie"
    assert result["feedback_type"] == "MANUAL_NORMAL"
    assert result["feedback_score"] == 0.90
    assert result["new_trust"] > result["old_trust"]
    assert trust_db.get_all_trust()[0]["last_risk_score"] == 0.5

    trust_engine.update_trust_from_risk("charlie", risk_score=0.73)
    feedback_engine.process_feedback(
        username="charlie",
        feedback_type="MANUAL_SUSPICIOUS",
        event_id=8,
        details="Analyst confirmed suspicious behavior.",
    )
    assert trust_db.get_all_trust()[0]["last_risk_score"] == 0.73
    assert feedback_db.get_user_feedback_types("charlie") == {
        7: ("MANUAL_NORMAL",),
        8: ("MANUAL_SUSPICIOUS",),
    }

    with pytest.raises(ValueError, match="already been processed"):
        feedback_engine.process_feedback(
            username="charlie", feedback_type="MANUAL_NORMAL", event_id=7
        )

    with pytest.raises(ValueError, match="already been processed as an analyst assessment"):
        feedback_engine.process_feedback(
            username="charlie", feedback_type="MANUAL_SUSPICIOUS", event_id=7
        )

    with pytest.raises(ValueError):
        feedback_engine.process_feedback(
            username="charlie",
            feedback_type="INVALID_TYPE"
        )

    for response_only_signal in ("NORMAL_ACCESS", "MODIFIED_SERVED", "DECOY_SERVED"):
        with pytest.raises(ValueError, match="Unknown feedback type"):
            feedback_engine.process_feedback(
                username="charlie", feedback_type=response_only_signal, event_id=8
            )
