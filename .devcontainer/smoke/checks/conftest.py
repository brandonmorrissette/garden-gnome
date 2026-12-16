"""Checks other checks depend on, as session fixtures, and the report plugin (report.py)."""

import signal
from collections.abc import Iterator
from dataclasses import dataclass
from types import FrameType

import pytest

from api import wait_until_alive
from dev_server import running_dev_server
from environment import server
from failure import SmokeFailure
from fetch import fetch
from secret import Secret

pytest_plugins = ["report"]

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"


def _interrupt(signum: int, frame: FrameType | None) -> None:
    raise KeyboardInterrupt


def pytest_configure(config: pytest.Config) -> None:
    # VS Code ends the attach-time run with SIGHUP or SIGTERM when the window closes or reloads.
    # As an interrupt, like Ctrl-C, they still run the fixtures' teardown, which stops the dev
    # server; by default they'd end Python at once and leave it running.
    for hangup in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(hangup, _interrupt)


@pytest.fixture(scope="session")
def api_alive() -> None:
    wait_until_alive()


@pytest.fixture(scope="session")
def dev_server() -> Iterator[str]:
    with running_dev_server() as origin:
        yield origin


@dataclass
class GoogleClient:
    client_id: str
    client_secret: Secret
    redirect_uri: str


@pytest.fixture(scope="session")
def google_client() -> GoogleClient:
    """The OAuth client, once Google accepts its ID and secret.

    Exchanging a made-up code tells the two apart without a gardener: Google checks the client
    first, answering `invalid_client` for a wrong ID or secret, and `invalid_grant` for the code
    (RFC 6749 §5.2, https://www.rfc-editor.org/rfc/rfc6749#section-5.2).
    """
    client = GoogleClient(
        server.require("GOOGLE_CLIENT_ID"),
        server.require_secret("GOOGLE_CLIENT_SECRET"),
        server.require_url("GOOGLE_REDIRECT_URI"),
    )
    answer = fetch(
        GOOGLE_TOKEN_URL,
        data={
            "grant_type": "authorization_code",
            "code": "smoke-test-code",
            "client_id": client.client_id,
            "client_secret": client.client_secret.reveal(),
            "redirect_uri": client.redirect_uri,
        },
    )
    error = answer.field("error")
    if error != "invalid_grant":
        raise SmokeFailure(
            title="Google rejects the OAuth client",
            seen=f"Google's token endpoint answered {answer.summary()}"
            + (
                ": the client ID or secret is wrong."
                if error == "invalid_client"
                else "."
            ),
            effect="Connecting Google Calendar fails after the gardener consents.",
            fix="Copy GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET from the same OAuth client "
            f"into {server.repo}/.env. {server.hint('GOOGLE_CLIENT_ID')}",
            docs=f"{server.repo}/docs/google-calendar.md",
        )
    return client
