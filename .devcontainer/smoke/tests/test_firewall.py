"""Whether the egress firewall allows a host: a listed domain covers itself and its subdomains."""

import pytest

from firewall import allows

DOMAINS = ["oauth2.googleapis.com", "clerk.accounts.dev"]


@pytest.mark.parametrize(
    "host",
    [
        "oauth2.googleapis.com",
        "fond-otter-12.clerk.accounts.dev",
        "OAUTH2.googleapis.com",
    ],
)
def test_a_listed_domain_and_its_subdomains_are_allowed(host: str) -> None:
    assert allows(host, DOMAINS)


@pytest.mark.parametrize(
    "host",
    [
        "googleapis.com",
        "evilclerk.accounts.dev.example",
        "notclerk.accounts.dev.org",
        "",
    ],
)
def test_other_hosts_are_not(host: str) -> None:
    assert not allows(host, DOMAINS)
