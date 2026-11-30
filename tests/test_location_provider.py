import pytest

from adcs.context.location_provider import NetworkLocationProvider
from adcs.context.timezone_provider import LocationTimezoneProvider


def test_network_location_provider_uses_most_specific_server_owned_range():
    provider = NetworkLocationProvider({
        "Corporate": ["10.0.0.0/8"],
        "Remote-VPN": ["10.24.0.0/16"],
    })

    assert provider.resolve("10.24.2.8") == "Remote-VPN"
    assert provider.resolve("10.25.2.8") == "Corporate"
    assert provider.resolve("203.0.113.8") is None
    assert provider.resolve("testclient") is None


def test_forwarded_address_is_used_only_from_trusted_proxy_and_walks_right_to_left():
    provider = NetworkLocationProvider(
        {"Remote-VPN": ["198.51.100.0/24"], "Public": ["203.0.113.0/24"]},
        trusted_proxies=["10.20.0.0/16"],
    )

    # A client-supplied left-most value is ignored after the trusted proxy's
    # appended address is selected from the right side of the chain.
    assert provider.resolve(
        "10.20.1.2", "203.0.113.8, 198.51.100.12"
    ) == "Remote-VPN"
    # An untrusted socket peer cannot choose its location with X-Forwarded-For.
    assert provider.resolve("203.0.113.8", "198.51.100.12") == "Public"


@pytest.mark.parametrize("forwarded", [None, "", "203.0.113.8,", "not-an-ip", "10.20.1.5"])
def test_trusted_proxy_without_valid_untrusted_client_hop_is_unknown(forwarded):
    provider = NetworkLocationProvider(
        {"Proxy": ["10.20.0.0/16"]}, trusted_proxies=["10.20.0.0/16"]
    )
    assert provider.resolve("10.20.1.2", forwarded) is None


def test_trusted_proxy_configuration_rejects_non_cidr_values():
    with pytest.raises(RuntimeError, match="invalid CIDR"):
        NetworkLocationProvider({}, trusted_proxies=["not-a-cidr"])


def test_network_location_provider_rejects_malformed_configuration():
    with pytest.raises(RuntimeError, match="Invalid trusted location network"):
        NetworkLocationProvider({"Remote": ["not-a-cidr"]})


def test_timezone_provider_matches_server_owned_labels_case_insensitively():
    provider = LocationTimezoneProvider({"Corporate-HQ": "America/New_York"})

    assert provider.resolve("corporate-hq") == "America/New_York"
    assert provider.resolve("Unmapped") is None
    assert provider.resolve(None) is None


@pytest.mark.parametrize("mapping", [
    {"": "UTC"},
    {"Corporate": "Not/A_Real_Zone"},
    ["UTC"],
])
def test_timezone_provider_rejects_invalid_configuration(mapping):
    with pytest.raises(RuntimeError):
        LocationTimezoneProvider(mapping)
