class TrustEngine:

    def __init__(
        self,
        trust_database
    ):

        self.trust_database = trust_database

        self.alpha = 0.20

        self.minimum_trust_factor = 0.25

    def get_trust(
        self,
        username
    ):

        return self.trust_database.get_trust(
            username
        )

    def update_trust(
        self,
        username,
        risk_score
    ):

        old_trust = self.trust_database.get_trust(
            username
        )

        safety_score = 1.0 - risk_score

        new_trust = (
            (1.0 - self.alpha) * old_trust
            + self.alpha * safety_score
        )

        if new_trust < 0.0:

            new_trust = 0.0

        if new_trust > 1.0:

            new_trust = 1.0

        self.trust_database.save_trust(
            username,
            new_trust,
            risk_score,
            self.get_current_time()
        )

        return round(
            new_trust,
            3
        )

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

        if effective_risk > 1.0:

            effective_risk = 1.0

        return round(
            effective_risk,
            3
        )

    def get_current_time(self):

        from datetime import datetime

        return datetime.now().isoformat()