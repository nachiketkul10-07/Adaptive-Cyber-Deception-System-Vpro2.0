from pathlib import Path


class FeedbackEngine:

    def __init__(
        self,
        feedback_database,
        trust_engine
    ):

        self.feedback_database = feedback_database

        self.trust_engine = trust_engine
        feedback_path = Path(feedback_database.db_path).resolve()
        trust_path = Path(trust_engine.trust_database.database_path).resolve()
        if feedback_path != trust_path:
            raise ValueError("Feedback and trust records must share the configured database for atomic updates.")


        # ====================================================
        # FEEDBACK DEFINITIONS
        # ====================================================

        self.feedback_rules = {

            # Strong negative signal
            "TRACE_DETECTED": {
                "score": 0.00,
                "learning_rate": 0.25,
                "description":
                    "An ADCS deception trace was detected."
            },

            # Manual SOC analyst input
            "MANUAL_SUSPICIOUS": {
                "score": 0.10,
                "learning_rate": 0.20,
                "description":
                    "A security analyst marked the activity suspicious."
            },

            # Manual analyst confirmation
            "MANUAL_NORMAL": {
                "score": 0.90,
                "learning_rate": 0.15,
                "description":
                    "A security analyst confirmed the activity as normal."
            }
        }


    # ========================================================
    # PROCESS FEEDBACK
    # ========================================================

    def process_feedback(
        self,
        username,
        feedback_type,
        event_id=None,
        trace_id=None,
        details="",
        connection=None,
        transaction_hook=None,
    ):

        if feedback_type not in self.feedback_rules:

            raise ValueError(
                "Unknown feedback type: "
                + feedback_type
            )

        if feedback_type in {"TRACE_DETECTED", "MANUAL_SUSPICIOUS", "MANUAL_NORMAL"}:
            if event_id is None:
                raise ValueError("Evidence-based feedback requires an access event.")
            if feedback_type == "TRACE_DETECTED" and not trace_id:
                raise ValueError("Trace feedback requires a validated trace identifier.")

        rule = self.feedback_rules[
            feedback_type
        ]


        feedback_score = rule["score"]

        learning_rate = rule["learning_rate"]


        # ----------------------------------------------------
        feedback_id, old_trust, new_trust = self.feedback_database.record_feedback_and_update_trust(
            event_id=event_id,
            username=username,
            feedback_type=feedback_type,
            feedback_score=feedback_score,
            learning_rate=learning_rate,
            trace_id=trace_id,
            details=details,
            connection=connection,
            transaction_hook=transaction_hook,
        )


        return {

            "feedback_id": feedback_id,

            "username": username,

            "feedback_type": feedback_type,

            "feedback_score": feedback_score,

            "old_trust": round(
                old_trust,
                3
            ),

            "new_trust": new_trust,

            "details": details
        }
