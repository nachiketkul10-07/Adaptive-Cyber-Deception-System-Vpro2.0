
from datetime import datetime, timedelta

from adcs.ml.anomaly_detector import AnomalyDetector


class FeatureEngine:

    def __init__(self, behavior_database):

        self.behavior_database = behavior_database

        self.anomaly_detector = AnomalyDetector()

    def calculate_features(
        self,
        username,
        device,
        filename
    ):

        events = self.behavior_database.get_user_events(username)

        current_time = datetime.now()

        time_deviation = self.calculate_time_deviation(
            events,
            current_time
        )

        device_consistency = self.calculate_device_consistency(
            events,
            device
        )

        access_frequency = self.calculate_access_frequency(
            events,
            current_time
        )

        file_sensitivity = self.calculate_file_sensitivity(
            filename
        )

        location_consistency = 0.0

        anomaly_score = self.anomaly_detector.calculate_anomaly_score(
            username,
            events,
            device,
            current_time.hour,
            access_frequency,
            file_sensitivity
        )

        return {
            "time_deviation": time_deviation,
            "device_consistency": device_consistency,
            "access_frequency": access_frequency,
            "file_sensitivity": file_sensitivity,
            "location_consistency": location_consistency,
            "anomaly_score": anomaly_score
        }

    def calculate_time_deviation(
        self,
        events,
        current_time
    ):

        if len(events) == 0:

            return 0.5

        normal_hours = []

        for event in events:

            normal_hours.append(
                event.timestamp.hour
            )

        average_hour = sum(normal_hours) / len(normal_hours)

        difference = abs(
            current_time.hour - average_hour
        )

        if difference > 12:

            difference = 24 - difference

        deviation = difference / 12

        if deviation > 1:

            deviation = 1

        return round(deviation, 3)

    def calculate_device_consistency(
        self,
        events,
        device
    ):

        if len(events) == 0:

            return 0.5

        for event in events:

            if event.device == device:

                return 0.0

        return 1.0

    def calculate_access_frequency(
        self,
        events,
        current_time
    ):

        start_time = current_time - timedelta(
            hours=1
        )

        recent_accesses = 0

        for event in events:

            if event.timestamp >= start_time:

                recent_accesses = recent_accesses + 1

        if recent_accesses == 0:

            return 0.0

        if recent_accesses == 1:

            return 0.2

        if recent_accesses == 2:

            return 0.4

        if recent_accesses == 3:

            return 0.6

        if recent_accesses == 4:

            return 0.8

        return 1.0

    def calculate_file_sensitivity(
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
