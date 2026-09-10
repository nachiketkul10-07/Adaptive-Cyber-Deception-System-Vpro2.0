import numpy as np
from sklearn.ensemble import IsolationForest


class AnomalyDetector:

    def __init__(self):

        self.models = {}

    def train_user_model(
        self,
        username,
        events
    ):

        if len(events) < 5:

            return False

        data = []

        for event in events:

            hour = event.timestamp.hour

            device_value = self.device_to_number(
                event.device
            )

            access_frequency = self.calculate_event_frequency(
                events,
                event
            )

            file_sensitivity = self.file_sensitivity(
                event.filename
            )

            data.append([
                hour,
                device_value,
                access_frequency,
                file_sensitivity
            ])

        model = IsolationForest(
            contamination=0.20,
            random_state=42
        )

        model.fit(
            np.array(data)
        )

        self.models[username] = model

        return True

    def calculate_anomaly_score(
        self,
        username,
        events,
        current_device,
        current_hour,
        current_access_frequency,
        current_file_sensitivity
    ):

        if len(events) < 5:

            return 0.0

        if username not in self.models:

            trained = self.train_user_model(
                username,
                events
            )

            if not trained:

                return 0.0

        model = self.models[username]

        current_data = np.array([[
            current_hour,
            self.device_to_number(
                current_device
            ),
            current_access_frequency,
            current_file_sensitivity
        ]])

        score = model.decision_function(
            current_data
        )[0]

        anomaly_score = 0.5 - score

        if anomaly_score < 0:

            anomaly_score = 0

        if anomaly_score > 1:

            anomaly_score = 1

        return round(
            float(anomaly_score),
            3
        )

    def calculate_event_frequency(
        self,
        events,
        current_event
    ):

        count = 0

        for event in events:

            if event.timestamp <= current_event.timestamp:

                if (
                    event.timestamp.date()
                    == current_event.timestamp.date()
                ):

                    count = count + 1

        return min(
            count / 10,
            1.0
        )

    def device_to_number(
        self,
        device
    ):

        value = 0

        for character in device:

            value = value + ord(character)

        return value % 1000

    def file_sensitivity(
        self,
        filename
    ):

        filename_lower = filename.lower()

        high_sensitivity_keywords = [
            "salary",
            "password",
            "credential",
            "confidential",
            "secret",
            "financial",
            "private"
        ]

        for keyword in high_sensitivity_keywords:

            if keyword in filename_lower:

                return 1.0

        medium_sensitivity_keywords = [
            "report",
            "employee",
            "customer",
            "internal",
            "database"
        ]

        for keyword in medium_sensitivity_keywords:

            if keyword in filename_lower:

                return 0.6

        return 0.2