class RiskEngine:

    def __init__(self):

        self.weights = {
            "time_deviation": 0.15,
            "device_consistency": 0.15,
            "access_frequency": 0.10,
            "post_deception_retry": 0.05,
            "file_sensitivity": 0.20,
            "location_consistency": 0.15,
            "anomaly_score": 0.20
        }

    def calculate_risk(self, features):

        risk_score = 0

        for feature, weight in self.weights.items():

            value = features.get(feature, 0)

            risk_score = risk_score + (value * weight)

        return round(risk_score, 3)

    def get_risk_level(self, risk_score, medium_threshold=0.40, high_threshold=0.70):

        if risk_score < medium_threshold:

            return "LOW"

        elif risk_score < high_threshold:

            return "MEDIUM"

        else:

            return "HIGH"
