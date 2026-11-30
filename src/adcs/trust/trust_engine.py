from datetime import datetime
import math


class TrustEngine:

    def __init__(self, trust_database):

        self.trust_database = trust_database

        # Learning rate used for normal trust updates
        self.alpha = 0.20

        # Prevent trust from completely cancelling risk
        self.minimum_trust_factor = 0.25


    # ========================================================
    # GET CURRENT TRUST
    # ========================================================

    def get_trust(self, username):

        return self.trust_database.get_trust(
            username
        )

    @staticmethod
    def monitoring_profile(trust_value):
        """Choose anomaly-baseline refresh scrutiny without skipping a request.

        Lower trust refreshes the per-user baseline after every new eligible
        event; established trust refreshes less often to reduce model work.
        Every request still computes features, risk, trust, and a policy result.
        These prototype cutoffs are explicit policy constants, not calibrated.
        """
        trust = float(trust_value)
        if not math.isfinite(trust) or not 0.0 <= trust <= 1.0:
            raise ValueError("Trust value must be finite and between 0 and 1.")
        if trust < 0.4:
            return {"intensity": "HIGH", "model_refresh_after_new_events": 1}
        if trust >= 0.8:
            return {"intensity": "LIGHT", "model_refresh_after_new_events": 10}
        return {"intensity": "STANDARD", "model_refresh_after_new_events": 5}


    # ========================================================
    # APPLY TRUST TO RISK
    # ========================================================

    def apply_trust(
        self,
        risk_score,
        trust_value
    ):

        trust_factor = 1.0 - (
            trust_value * 0.30
        )


        if trust_factor < self.minimum_trust_factor:

            trust_factor = (
                self.minimum_trust_factor
            )


        effective_risk = (
            risk_score * trust_factor
        )


        return round(
            effective_risk,
            3
        )


    # ========================================================
    # UPDATE TRUST FROM FEEDBACK
    # ========================================================

    def update_trust_from_feedback(
        self,
        username,
        feedback_score,
        learning_rate=None
    ):

        current_trust = self.get_trust(
            username
        )


        if learning_rate is None:

            learning_rate = self.alpha


        # ----------------------------------------------------
        # EXPONENTIALLY WEIGHTED TRUST UPDATE
        # ----------------------------------------------------

        new_trust = (

            (1.0 - learning_rate)
            * current_trust

            +

            learning_rate
            * feedback_score
        )


        # ----------------------------------------------------
        # KEEP TRUST BETWEEN 0 AND 1
        # ----------------------------------------------------

        if new_trust < 0.0:

            new_trust = 0.0


        if new_trust > 1.0:

            new_trust = 1.0


        # ----------------------------------------------------
        # CURRENT TIME
        # ----------------------------------------------------

        updated_at = datetime.now().isoformat()


        # ----------------------------------------------------
        # SAVE TRUST
        # ----------------------------------------------------

        self.trust_database.save_trust(

            username,

            new_trust,

            1.0 - feedback_score,

            updated_at
        )


        return round(
            new_trust,
            3
        )

    def update_trust_from_risk(self, username, risk_score, learning_rate=None, connection=None):
        """Update trust from a completed request for use by subsequent requests."""
        if not math.isfinite(float(risk_score)) or not 0.0 <= float(risk_score) <= 1.0:
            raise ValueError("Risk score must be finite and between 0 and 1.")
        if learning_rate is None:
            learning_rate = self.alpha
        if not math.isfinite(float(learning_rate)) or not 0.0 < float(learning_rate) <= 1.0:
            raise ValueError("Learning rate must be finite and in (0, 1].")

        _, new_trust = self.trust_database.update_from_risk(
            username=username,
            risk_score=float(risk_score),
            learning_rate=float(learning_rate),
            updated_at=datetime.now().isoformat(),
            connection=connection,
        )
        return new_trust


    # ========================================================
    # LEGACY RISK-BASED UPDATE
    # ========================================================
    #
    # Kept for compatibility with older code.
    #
    # New code should use update_trust_from_feedback().
    #

    def update_trust(
        self,
        username,
        risk_score
    ):

        safety_score = (
            1.0 - risk_score
        )


        return self.update_trust_from_feedback(

            username,

            safety_score
        )
