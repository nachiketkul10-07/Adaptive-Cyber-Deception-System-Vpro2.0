"""Resolve trusted network locations from server-owned CIDR configuration.

Forwarded client addresses are accepted only when the direct socket peer is
inside an explicitly configured trusted-proxy network. The forwarding chain
is walked from the socket peer towards the client; malformed chains fail to an
unknown location rather than being used as evidence.
"""

from __future__ import annotations

import ipaddress
import json
import os
from collections.abc import Mapping


class NetworkLocationProvider:
    def __init__(
        self,
        locations: Mapping[str, list[str]] | None = None,
        trusted_proxies: list[str] | None = None,
    ):
        if locations is None:
            raw = os.environ.get("ADCS_TRUSTED_LOCATION_NETWORKS", "{}")
            try:
                locations = json.loads(raw)
            except json.JSONDecodeError as error:
                raise RuntimeError("ADCS_TRUSTED_LOCATION_NETWORKS must be a JSON object.") from error
        if not isinstance(locations, Mapping):
            raise RuntimeError("ADCS_TRUSTED_LOCATION_NETWORKS must map location names to CIDR lists.")

        networks = []
        for location, ranges in locations.items():
            if not isinstance(location, str) or not location.strip() or not isinstance(ranges, list):
                raise RuntimeError("Each trusted location must have a non-empty name and a CIDR list.")
            for value in ranges:
                if not isinstance(value, str) or not value.strip():
                    raise RuntimeError(f"Invalid trusted location network for {location!r}.")
                try:
                    network = ipaddress.ip_network(value, strict=False)
                except (TypeError, ValueError) as error:
                    raise RuntimeError(f"Invalid trusted location network for {location!r}.") from error
                networks.append((network, location.strip()))

        # Most-specific matching makes a narrower site/VPN range override a
        # broader corporate range while keeping configuration deterministic.
        self.networks = sorted(networks, key=lambda item: (-item[0].prefixlen, str(item[0]), item[1]))

        if trusted_proxies is None:
            raw_proxies = os.environ.get("ADCS_TRUSTED_PROXY_CIDRS", "[]")
            try:
                trusted_proxies = json.loads(raw_proxies)
            except json.JSONDecodeError as error:
                raise RuntimeError("ADCS_TRUSTED_PROXY_CIDRS must be a JSON list of CIDR strings.") from error
        if not isinstance(trusted_proxies, list):
            raise RuntimeError("ADCS_TRUSTED_PROXY_CIDRS must be a JSON list of CIDR strings.")
        if any(not isinstance(value, str) or not value.strip() for value in trusted_proxies):
            raise RuntimeError("ADCS_TRUSTED_PROXY_CIDRS must contain only non-empty CIDR strings.")
        try:
            self.trusted_proxies = tuple(
                ipaddress.ip_network(value, strict=False) for value in trusted_proxies
            )
        except (TypeError, ValueError) as error:
            raise RuntimeError("ADCS_TRUSTED_PROXY_CIDRS contains an invalid CIDR.") from error

    @staticmethod
    def _parse_address(value: str | None):
        if not value:
            return None
        try:
            return ipaddress.ip_address(value.strip().split("%", 1)[0])
        except ValueError:
            return None

    @staticmethod
    def _contains(networks, address) -> bool:
        return any(network.version == address.version and address in network for network in networks)

    def resolve_client_address(self, peer_host: str | None, forwarded_for: str | None = None):
        """Return a trustworthy client IP, or None when a trusted proxy gives invalid evidence."""
        peer = self._parse_address(peer_host)
        if peer is None:
            return None
        if not self._contains(self.trusted_proxies, peer):
            return peer
        if not forwarded_for:
            return None

        tokens = forwarded_for.split(",")
        if any(not token.strip() for token in tokens):
            return None
        chain = [self._parse_address(token) for token in tokens]
        if any(address is None for address in chain):
            return None
        chain.append(peer)
        index = len(chain) - 1
        while index > 0 and self._contains(self.trusted_proxies, chain[index]):
            index -= 1
        if self._contains(self.trusted_proxies, chain[index]):
            return None
        return chain[index]

    def resolve(self, peer_host: str | None, forwarded_for: str | None = None) -> str | None:
        address = self.resolve_client_address(peer_host, forwarded_for)
        if address is None:
            return None
        for network, location in self.networks:
            if address.version == network.version and address in network:
                return location
        return None
