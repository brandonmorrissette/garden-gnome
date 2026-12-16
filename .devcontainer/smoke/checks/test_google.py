"""Google Calendar: the OAuth client, where Google sends the gardener back, and where the API then
sends them."""

import urllib.parse

import pytest

from conftest import GoogleClient
from environment import server
from failure import SmokeFailure
from fetch import fetch
from frontend import FRONT_END_ORIGIN

pytestmark = pytest.mark.google

GOOGLE_CONSENT_URL = "https://accounts.google.com/o/oauth2/v2/auth"
CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.app.created"


def test_google_accepts_the_oauth_client(google_client: GoogleClient) -> None:
    assert google_client.client_id


def test_google_redirect_uri_is_registered_on_the_client(
    google_client: GoogleClient,
) -> None:
    query = urllib.parse.urlencode(
        {
            "client_id": google_client.client_id,
            "redirect_uri": google_client.redirect_uri,
            "response_type": "code",
            "scope": CALENDAR_SCOPE,
        }
    )
    answer = fetch(f"{GOOGLE_CONSENT_URL}?{query}")
    location = answer.headers.get("Location", "")
    # A registered URI sends the browser on to sign-in; an unregistered one to Google's error page.
    if answer.status != 302 or "/error" in urllib.parse.urlsplit(location).path:
        raise SmokeFailure(
            title="GOOGLE_REDIRECT_URI isn't registered on the OAuth client",
            seen=f"Google's consent page answered {answer.status} for "
            f"{google_client.redirect_uri} and sent the browser to {location or 'no page'}.",
            effect="Connecting Google Calendar stops at Google's redirect_uri_mismatch error.",
            fix=f"In Google Cloud Console, Credentials page, open the OAuth client and add "
            f"{google_client.redirect_uri} under Authorized redirect URIs.",
            docs=f"{server.repo}/docs/google-calendar.md",
        )


def test_google_redirect_uri_reaches_the_api_callback(
    google_client: GoogleClient, dev_server: str, api_alive: None
) -> None:
    redirect = urllib.parse.urlsplit(google_client.redirect_uri)
    return_url = server.require_url("CALENDAR_CONNECT_RETURN_URL")
    # Without a code, the callback sends the browser to the return page with calendar=error.
    answer = fetch(f"{dev_server}{redirect.path}")
    location = answer.headers.get("Location", "")
    if (
        f"{redirect.scheme}://{redirect.netloc}" != FRONT_END_ORIGIN
        or answer.status != 302
        or not location.startswith(return_url)
    ):
        raise SmokeFailure(
            title="GOOGLE_REDIRECT_URI doesn't lead to the API's callback",
            seen=f"{google_client.redirect_uri} answered {answer.status} through the dev "
            f"server, sending the browser to {location or 'no page'}. It must be on "
            f"{FRONT_END_ORIGIN} and send the browser to CALENDAR_CONNECT_RETURN_URL ({return_url}).",
            effect="After consenting, the gardener lands on an error instead of connecting.",
            fix=f"Set GOOGLE_REDIRECT_URI in {server.repo}/.env to "
            f"{FRONT_END_ORIGIN}/api/v1/calendar-connection/callback, and register that URI on "
            "the OAuth client. If you just edited .env, restart the API on the host: "
            "`docker compose restart api`.",
            docs=f"{server.repo}/docs/google-calendar.md",
        )


def test_calendar_connect_return_url_is_a_front_end_page(dev_server: str) -> None:
    return_url = urllib.parse.urlsplit(
        server.require_url("CALENDAR_CONNECT_RETURN_URL")
    )
    # The dev server serves the app at every path (a single-page app), so this proves the origin
    # and that the page loads, not that the app has a route there.
    answer = fetch(f"{dev_server}{return_url.path}")
    if (
        f"{return_url.scheme}://{return_url.netloc}" != FRONT_END_ORIGIN
        or answer.status != 200
        or "text/html" not in answer.headers.get("Content-Type", "")
    ):
        raise SmokeFailure(
            title="CALENDAR_CONNECT_RETURN_URL isn't a front-end page",
            seen=f"{return_url.geturl()} is on {return_url.scheme}://{return_url.netloc} and "
            f"answered {answer.status} through the dev server; the front end is {FRONT_END_ORIGIN}.",
            effect="After connecting Google Calendar, the browser lands on the wrong page.",
            fix=f"Set CALENDAR_CONNECT_RETURN_URL in {server.repo}/.env to a page on "
            f"{FRONT_END_ORIGIN}. {server.hint('CALENDAR_CONNECT_RETURN_URL')}",
            docs=f"{server.repo}/docs/google-calendar.md",
        )
