"""HTTP requests for the checks, with the standard library: they need nothing a client library adds."""

import ipaddress
import json
import socket
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from email.message import Message
from typing import Any

from failure import SmokeFailure
from firewall import STACK_ALLOWLIST, allowed_domains, allows
from secret import Secret

FIREWALL_DOCS = "/workspaces/garden-gnome/README.md#allow-an-egress-host"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    # The checks read redirects themselves, such as where Google or the API's callback sends the
    # browser, so they must not be followed.
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


_opener = urllib.request.build_opener(_NoRedirect)
# Cloudflare, in front of Clerk's API, refuses Python's default user agent (error 1010).
_opener.addheaders = [("User-Agent", "garden-gnome-smoke")]


@dataclass
class Response:
    status: int
    headers: Message  # names match case-insensitively, as HTTP's do
    body: str

    def json(self) -> Any:
        """The body as JSON, or None when it isn't JSON: a vendor may answer with an HTML error
        page, and the check reports what it got rather than crashing."""
        try:
            return json.loads(self.body)
        except ValueError:
            return None

    def field(self, name: str) -> Any:
        """A top-level field of a JSON object body, or None."""
        body = self.json()
        return body.get(name) if isinstance(body, dict) else None

    def summary(self) -> str:
        """The status and the start of the body, for a failure's Seen line."""
        kind = self.headers.get("Content-Type", "no content type").split(";")[0]
        start = " ".join(self.body.split())[:160]
        return f"{self.status} ({kind}): {start or 'an empty body'}"


def fetch(
    url: str,
    *,
    data: dict[str, str] | None = None,
    bearer: Secret | None = None,
    timeout: float = 10,
    unreachable: SmokeFailure | None = None,
) -> Response:
    """Sends a GET, or a form POST when `data` is given, and returns any HTTP answer. A `bearer`
    token stays wrapped until the request is built, so no caller holds it in plain text.

    When nothing answers, raises `unreachable`, or by default a failure that says whether the
    egress firewall is the likely cause.
    """
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    request = urllib.request.Request(url, data=body)
    if bearer is not None:
        request.add_header("Authorization", f"Bearer {bearer.reveal()}")
    try:
        with _opener.open(request, timeout=timeout) as answer:
            return Response(answer.status, answer.headers, answer.read().decode())
    except urllib.error.HTTPError as answer:
        return Response(answer.code, answer.headers, answer.read().decode())
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise unreachable or _unreachable(url, error) from error


# One failure per host, so a host several checks need is one problem in the report.
_unreachable_hosts: dict[str, SmokeFailure] = {}


def _unreachable(url: str, error: Exception) -> SmokeFailure:
    host = urllib.parse.urlsplit(url).hostname or url
    if host not in _unreachable_hosts:
        _unreachable_hosts[host] = _diagnose(host, error)
    return _unreachable_hosts[host]


def _diagnose(host: str, error: Exception) -> SmokeFailure:
    reason = getattr(error, "reason", error)
    seen = f"No answer from {host}: {reason}"
    if _is_local(host):
        # Loopback and Compose service names never leave the Docker network, so the egress
        # firewall doesn't govern them: the service itself is down.
        return SmokeFailure(
            title=f"{host} isn't answering",
            seen=f"{seen}.",
            effect="Every check that needs it is blocked.",
            fix=f"Check that the service at {host} is running. For the API, on the host: "
            "`docker compose ps` and `docker compose logs api`.",
            docs="/workspaces/garden-gnome/README.md#run-the-app",
        )
    if isinstance(reason, socket.gaierror):
        return SmokeFailure(
            title=f"{host} doesn't resolve",
            seen=f"{seen}.",
            effect="Every check that needs this host is blocked.",
            fix=f"Check the setting that names {host} for a typo.",
            docs=FIREWALL_DOCS,
        )
    if allows(host, allowed_domains()):
        # The firewall allows a listed domain's addresses as it's looked up, so it isn't the cause.
        return SmokeFailure(
            title=f"Can't reach {host}",
            seen=f"{seen}. The firewall allows {host}.",
            effect="Every check that needs this host is blocked.",
            fix=f"Check that {host} is up, and the container's network.",
            docs=FIREWALL_DOCS,
        )
    return SmokeFailure(
        title=f"Can't reach {host}: the firewall doesn't allow it",
        seen=f"{seen}. No egress allowlist names {host}.",
        effect="Every check that needs this host is blocked.",
        fix=f"Allow it now: `add-domain-to-firewall {host}`. To keep it, add it to "
        f"{STACK_ALLOWLIST} and commit.",
        docs=FIREWALL_DOCS,
    )


def _is_local(host: str) -> bool:
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host == "localhost" or "." not in host
