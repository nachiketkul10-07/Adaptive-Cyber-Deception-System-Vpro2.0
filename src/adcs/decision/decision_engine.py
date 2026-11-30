class DecisionEngine:

    def __init__(self):

        self.moderate_threshold = 0.40
        self.high_threshold = 0.70

    def decide(self, risk_score, moderate_threshold=None, high_threshold=None):

        moderate_threshold = self.moderate_threshold if moderate_threshold is None else moderate_threshold
        high_threshold = self.high_threshold if high_threshold is None else high_threshold

        if risk_score < moderate_threshold:

            return "ORIGINAL"

        elif risk_score < high_threshold:

            return "MODIFIED"

        else:

            return "DECOY"
