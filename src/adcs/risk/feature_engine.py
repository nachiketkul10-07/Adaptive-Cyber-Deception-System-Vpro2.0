
from datetime import datetime, timedelta, timezone
import math
from zoneinfo import ZoneInfo

from adcs.ml.anomaly_detector import AnomalyDetector


class FeatureDataUnavailable(RuntimeError):
    """Required resource metadata could not be loaded for a decision."""


class FeatureEngine:

    def __init__(self, behavior_database, system_database=None, clock=None, feedback_database=None):

        self.behavior_database = behavior_database
        self.system_database = system_database
        self.clock = clock or datetime.now
        self.feedback_database = feedback_database

        self.anomaly_detector = AnomalyDetector()

    def calculate_features(
        self,
        username,
        device,
        filename,
        request_location=None,
        expected_location=None,
        timezone_name=None,
        monitoring_refresh_interval=5,
        registered_sensitivity=None,
    ):

        events = self.behavior_database.get_user_events(username)
        if self.feedback_database is not None:
            feedback_by_event = self.feedback_database.get_user_feedback_types(username)
            for event in events:
                event.feedback_types = feedback_by_event.get(event.event_id, ())

        first_access_to_resource = not any(
            event.filename.casefold() == filename.casefold()
            for event in events
        )

        current_time = self.clock()

        local_current_time = self._local_time(current_time, timezone_name)
        time_deviation = self.calculate_time_deviation(
            events,
            local_current_time,
            timezone_name=timezone_name,
        )

        device_consistency = self.calculate_device_consistency(
            events,
            device
        )

        access_frequency = self.calculate_access_frequency(
            events,
            current_time
        )

        rapid_resource_access = self.calculate_rapid_resource_access(
            events,
            current_time,
            filename,
        )

        post_deception_retry, post_deception_retry_available = (
            self.calculate_post_deception_retry(events, filename, device)
        )

        if registered_sensitivity is None:
            file_sensitivity = self.calculate_file_sensitivity(filename)
        else:
            try:
                file_sensitivity = float(registered_sensitivity)
            except (TypeError, ValueError) as error:
                raise FeatureDataUnavailable(
                    "Registered resource sensitivity is invalid."
                ) from error
            if not math.isfinite(file_sensitivity) or not 0.0 <= file_sensitivity <= 1.0:
                raise FeatureDataUnavailable("Registered resource sensitivity is invalid.")

        location_consistency, location_available = self.calculate_location_consistency(
            expected_location,
            request_location,
        )

        anomaly_score, anomaly_available = self.anomaly_detector.calculate_anomaly_result(
            username,
            events,
            device,
            local_current_time.hour + local_current_time.minute / 60 + local_current_time.second / 3600,
            access_frequency,
            file_sensitivity,
            monitoring_refresh_interval,
        )
        if not anomaly_available:
            # A cold-start or unavailable model is unknown, not evidence of
            # normal behavior. The availability flag lets callers distinguish
            # the neutral fallback from an actual model inference.
            anomaly_score = 0.5

        model_metadata = getattr(self.anomaly_detector, "get_model_metadata", None)
        model_provenance = (
            model_metadata(username, events)
            if callable(model_metadata)
            else {"status": "UNAVAILABLE", "model_version": None}
        )

        return {
            "time_deviation": time_deviation,
            "device_consistency": device_consistency,
            "access_frequency": access_frequency,
            "rapid_resource_access": rapid_resource_access,
            "post_deception_retry": post_deception_retry,
            "file_sensitivity": file_sensitivity,
            "location_consistency": location_consistency,
            "anomaly_score": anomaly_score,
            "model_provenance": model_provenance,
            "feature_availability": {
                "time_deviation": bool(events),
                "device_consistency": bool(events),
                "access_frequency": True,
                "rapid_resource_access": True,
                "post_deception_retry": post_deception_retry_available,
                "file_sensitivity": True,
                "location_consistency": location_available,
                "anomaly_score": anomaly_available,
            },
            "history_count": len(events),
            "first_access_to_resource": first_access_to_resource,
            "timezone_name": timezone_name,
            "local_hour": local_current_time.hour + local_current_time.minute / 60 + local_current_time.second / 3600,
        }

    @staticmethod
    def calculate_post_deception_retry(events, filename, device):
        """Score retries after MODIFIED/DECOY delivery for this user/device/resource.

        No prior events means no prior deception could have triggered a retry,
        so the signal is zero and unavailable rather than neutral-risk 0.5.
        """
        if not events:
            return 0.0, False

        matching = [
            event for event in events
            if (getattr(event, "filename", "") or "").casefold() == filename.casefold()
            and getattr(event, "device", None) == device
        ]
        deception_positions = [
            index for index, event in enumerate(matching)
            if str(getattr(event, "response_mode", "") or "").upper() in {"MODIFIED", "DECOY"}
        ]
        if not deception_positions:
            return 0.0, True

        # The deceptive delivery itself is the trigger, not a retry. The
        # current request is one retry when it follows that delivery; earlier
        # matching requests after the trigger also contribute. Three retries
        # saturate this feature.
        retries = len(matching) - deception_positions[-1]
        return min(retries / 3.0, 1.0), True

    @staticmethod
    def _local_time(value, timezone_name=None):
        if not timezone_name:
            return value
        # Naive legacy timestamps are interpreted in the host's local zone;
        # new event snapshots record the zone used when each event was scored.
        return value.astimezone(ZoneInfo(timezone_name))

    @staticmethod
    def _utc_instant(value):
        # Legacy SQLite timestamps are naive host-local values. `astimezone`
        # applies the host zone to those values and handles aware values by
        # converting their represented instant.
        return value.astimezone(timezone.utc)

    @staticmethod
    def calculate_location_consistency(expected_location, request_location):
        if not expected_location or not request_location:
            return 0.5, False
        return (
            0.0 if expected_location.strip().casefold() == request_location.strip().casefold() else 1.0,
            True,
        )

    def calculate_time_deviation(
        self,
        events,
        current_time,
        timezone_name=None,
    ):

        if len(events) == 0:

            return 0.5

        # Clock time is circular: 23:30 and 00:30 are one hour apart, not
        # twenty-three hours apart. A diffuse history has no reliable normal
        # hour, so return a neutral value instead of manufacturing an anomaly.
        hours = []
        for event in events:
            snapshot = getattr(event, "feature_snapshot", None)
            context = snapshot.get("context", {}) if isinstance(snapshot, dict) else {}
            recorded_hour = context.get("local_hour") if isinstance(context, dict) else None
            if isinstance(recorded_hour, (int, float)) and math.isfinite(recorded_hour) and 0 <= recorded_hour < 24:
                hours.append(float(recorded_hour))
            else:
                local_event_time = self._local_time(event.timestamp, timezone_name)
                hours.append(
                    local_event_time.hour
                    + local_event_time.minute / 60
                    + local_event_time.second / 3600
                )
        angles = [hour * math.tau / 24 for hour in hours]
        mean_sin = sum(math.sin(angle) for angle in angles) / len(angles)
        mean_cos = sum(math.cos(angle) for angle in angles) / len(angles)
        if math.hypot(mean_sin, mean_cos) < 0.1:
            return 0.5

        baseline_hour = (math.atan2(mean_sin, mean_cos) % math.tau) * 24 / math.tau
        current_hour = (
            current_time.hour
            + current_time.minute / 60
            + current_time.second / 3600
        )
        difference = abs(current_hour - baseline_hour)
        difference = min(difference, 24 - difference)
        return round(min(difference / 12, 1.0), 3)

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

        start_time = self._utc_instant(current_time) - timedelta(hours=1)

        recent_accesses = 0

        for event in events:

            if self._utc_instant(event.timestamp) >= start_time:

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

    def calculate_rapid_resource_access(
        self,
        events,
        current_time,
        filename,
    ):
        """Score repeated requests for the same resource in a 10-minute window."""

        start_time = self._utc_instant(current_time) - timedelta(minutes=10)
        recent_resource_accesses = sum(
            1
            for event in events
            if str(getattr(event, "filename", "") or "").casefold() == filename.casefold()
            and self._utc_instant(event.timestamp) >= start_time
        )

        if recent_resource_accesses < 3:
            return 0.0
        if recent_resource_accesses == 3:
            return 0.75
        return 1.0

    def calculate_file_sensitivity(
        self,
        filename
    ):

        if self.system_database:
            try:
                files = self.system_database.get_files()
                for f in files:
                    if f["filename"].lower() == filename.lower():
                        return float(f["sensitivity"])
            except Exception as error:
                raise FeatureDataUnavailable(
                    "Registered resource sensitivity is unavailable."
                ) from error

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
