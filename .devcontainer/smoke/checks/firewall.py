"""The domains dev-platform's egress firewall allows, read from the same allowlists it reads."""

from collections.abc import Iterable
from pathlib import Path

STACK_ALLOWLIST = (
    Path(__file__).resolve().parents[2] / "firewall/egress/allowed-domains.txt"
)
# The org's list, built into the image, and the hosts given to add-domain-to-firewall; both paths
# must change with dev-platform's init-firewall.sh.
ALLOWLISTS = [
    Path("/usr/local/share/firewall/egress/allowed-domains.txt"),
    STACK_ALLOWLIST,
    Path("/var/lib/firewall/egress/allowed-domains.txt"),
]


def allowed_domains() -> list[str]:
    domains: list[str] = []
    for allowlist in ALLOWLISTS:
        try:
            domains += allowlist.read_text().split()
        except OSError:  # the runtime list exists only once a domain is added
            continue
    return domains


def allows(host: str, domains: Iterable[str]) -> bool:
    """Whether a listed domain covers `host`: the domain itself or a subdomain of it, as dnsmasq
    matches them (https://thekelleys.org.uk/dnsmasq/docs/dnsmasq-man.html, --ipset)."""
    host = host.lower()
    return bool(host) and any(
        host == domain.lower() or host.endswith("." + domain.lower())
        for domain in domains
    )
