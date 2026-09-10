class DecisionEngine:

    def __init__(self):

        self.moderate_threshold = 0.40
        self.high_threshold = 0.70

    def decide(self, risk_score):

        if risk_score < self.moderate_threshold:

            return "ORIGINAL"

        elif risk_score < self.high_threshold:

            return "MODIFIED"

        else:

            return "DECOY"