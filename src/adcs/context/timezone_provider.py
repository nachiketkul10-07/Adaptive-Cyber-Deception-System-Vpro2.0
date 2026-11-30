"""Resolve server-configured time zones for trusted location labels."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class LocationTimezoneProvider:
    """Map registered/network location labels to IANA time-zone names.

    The labels are supplied by server-owned user records or the trusted
    network-location provider. Request-body values are never consulted.
    """

    def __init__(self, timezones: Mapping[str, str] | None = None):
        if timezones is None:
            raw = os.environ.get("ADCS_LOCATION_TIMEZONES", "{}")
            try:
                timezones = json.loads(raw)
            except json.JSONDecodeError as error:
                raise RuntimeError("ADCS_LOCATION_TIMEZONES must be a JSON object.") from error
        if not isinstance(timezones, Mapping):
            raise RuntimeError("ADCS_LOCATION_TIMEZONES must map location labels to IANA zone names.")

        self.timezones: dict[str, str] = {}
        for location, zone_name in timezones.items():
            if not isinstance(location, str) or not location.strip() or not isinstance(zone_name, str):
                raise RuntimeError("Each location time-zone mapping must contain a label and zone name.")
            try:
                zone = ZoneInfo(zone_name)
            except (ValueError, ZoneInfoNotFoundError) as error:
                raise RuntimeError(f"Invalid IANA time zone configured for {location!r}.") from error
            self.timezones[location.strip().casefold()] = zone.key

    def resolve(self, location: str | None) -> str | None:
        if not location:
            return None
        return self.timezones.get(location.strip().casefold())
