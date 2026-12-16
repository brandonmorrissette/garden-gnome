"""Clerk, which signs gardeners in, and the user the end-to-end tests sign in as."""

import urllib.parse
from dataclasses import dataclass

import pytest

from clerk import publishable_key_host
from environment import server, web
from failure import SmokeFailure
from fetch import Response, fetch
from frontend import FRONT_END_ORIGIN
from secret import Secret

pytestmark = pytest.mark.clerk

CLERK_API = "https://api.clerk.com/v1"


def _key_ids(answer: Response) -> set[str]:
    """The ids of the signing keys a JWKS answer lists; none for anything else."""
    keys = answer.field("keys")
    if not isinstance(keys, list):
        return set()
    return {
        key["kid"]
        for key in keys
        if isinstance(key, dict) and isinstance(key.get("kid"), str)
    }


@pytest.fixture(scope="session")
def issuer_key_ids() -> set[str]:
    """The keys CLERK_ISSUER signs with, once it serves them: checked once for every check that
    compares against them."""
    issuer = server.require_url("CLERK_ISSUER")
    # As written: the API passes it to PyJWT, which requires the token's `iss` to match exactly,
    # and Clerk's `iss` has no trailing slash.
    answer = fetch(f"{issuer}/.well-known/jwks.json")
    key_ids = _key_ids(answer)
    if answer.status != 200 or not key_ids:
        raise SmokeFailure(
            title="CLERK_ISSUER isn't a Clerk instance",
            seen=f"{issuer}/.well-known/jwks.json answered {answer.summary()}, "
            "not a list of signing keys.",
            effect="Every signed-in request fails: the API can't verify Clerk's tokens.",
            fix=f"Set CLERK_ISSUER in {server.repo}/.env to the Frontend API URL, exactly, with no "
            f"trailing slash. {server.hint('CLERK_ISSUER')}",
            docs=f"{server.repo}/README.md#environment-variables",
        )
    return key_ids


def test_clerk_issuer_serves_its_signing_keys(issuer_key_ids: set[str]) -> None:
    assert issuer_key_ids


def test_publishable_key_belongs_to_the_issuers_instance() -> None:
    issuer = server.require_url("CLERK_ISSUER")
    key_host = publishable_key_host(web.require("VITE_CLERK_PUBLISHABLE_KEY"))
    # The API compares the token's `iss`, `https://<instance>`, with CLERK_ISSUER exactly.
    if issuer != f"https://{key_host}":
        raise SmokeFailure(
            title="CLERK_ISSUER doesn't match the front end's Clerk instance",
            seen=f"VITE_CLERK_PUBLISHABLE_KEY is for "
            f"{key_host or 'no instance (not a publishable key)'}; CLERK_ISSUER is {issuer!r}, "
            f"not 'https://{key_host or '<instance>'}'.",
            effect="Sign-in works, then every API call answers 401.",
            fix="Copy both from the same Clerk application (Clerk Dashboard, API keys page): "
            f"VITE_CLERK_PUBLISHABLE_KEY into {web.repo}/.env, the Frontend API URL, exactly and "
            f"with no trailing slash, as CLERK_ISSUER into {server.repo}/.env.",
            docs=f"{web.repo}/README.md#environment-variables",
        )


def test_clerk_authorized_parties_include_the_front_end() -> None:
    # The API rejects a token minted for an origin not in this list (its auth.py, `azp`).
    # Split and trimmed as the API's settings do, then compared exactly, as its `azp` check does.
    parties = [
        party.strip() for party in server.require("CLERK_AUTHORIZED_PARTIES").split(",")
    ]
    if FRONT_END_ORIGIN not in parties:
        raise SmokeFailure(
            title="CLERK_AUTHORIZED_PARTIES leaves out the front end",
            seen=f"It lists {', '.join(parties)}, not exactly {FRONT_END_ORIGIN}.",
            effect="Sign-in works, then every API call answers 401.",
            fix=f"Add {FRONT_END_ORIGIN} to CLERK_AUTHORIZED_PARTIES in {server.repo}/.env. "
            f"{server.hint('CLERK_AUTHORIZED_PARTIES')}",
            docs=f"{server.repo}/README.md#environment-variables",
        )


@dataclass
class ClerkBackend:
    secret_key: Secret
    key_ids: set[str]  # the keys the secret key's instance signs with


@pytest.fixture(scope="session")
def clerk_backend() -> ClerkBackend:
    """Clerk's Backend API, once it accepts CLERK_SECRET_KEY: checked once for every check that
    uses the key. Its JWKS is the secret key's own instance's
    (https://clerk.com/docs/reference/backend-api/tag/JWKS)."""
    secret_key = web.require_secret("CLERK_SECRET_KEY")
    answer = fetch(f"{CLERK_API}/jwks", bearer=secret_key)
    if answer.status != 200:
        raise SmokeFailure(
            title="Clerk rejects CLERK_SECRET_KEY"
            if answer.status in (401, 403)
            else "Clerk's Backend API didn't accept the request",
            seen=f"Clerk's Backend API answered {answer.summary()}",
            effect="The end-to-end tests can't get a testing token or sign in.",
            fix=f"Set CLERK_SECRET_KEY in {web.repo}/.env. {web.hint('CLERK_SECRET_KEY')} If Clerk is "
            "rate-limiting or down (429, 5xx), rerun the smoke check shortly.",
            docs=f"{web.repo}/README.md#environment-variables",
        )
    return ClerkBackend(secret_key, _key_ids(answer))


def test_secret_key_belongs_to_the_issuers_instance(
    clerk_backend: ClerkBackend, issuer_key_ids: set[str]
) -> None:
    # Each instance signs with its own keys, so the secret key's instance and the issuer share a
    # key id only when they're one instance.
    issuer = server.require_url("CLERK_ISSUER")
    if not clerk_backend.key_ids & issuer_key_ids:
        raise SmokeFailure(
            title="CLERK_SECRET_KEY is from a different Clerk instance than CLERK_ISSUER",
            seen=f"The secret key's instance signs with {sorted(clerk_backend.key_ids) or 'no keys'}; "
            f"{issuer} signs with {sorted(issuer_key_ids)}.",
            effect="The end-to-end tests get testing tokens for another instance and can't sign in.",
            fix="Copy CLERK_SECRET_KEY from the same Clerk application as CLERK_ISSUER and "
            f"VITE_CLERK_PUBLISHABLE_KEY (Clerk Dashboard, API keys page) into {web.repo}/.env.",
            docs=f"{web.repo}/README.md#environment-variables",
        )


def test_end_to_end_user_exists_in_clerk(clerk_backend: ClerkBackend) -> None:
    email = web.require("E2E_CLERK_USER_USERNAME")
    answer = fetch(
        f"{CLERK_API}/users?" + urllib.parse.urlencode({"email_address": email}),
        bearer=clerk_backend.secret_key,
    )
    users = answer.json()
    if answer.status == 200 and users == []:
        raise SmokeFailure(
            title="The end-to-end test user isn't in Clerk",
            seen=f"No Clerk user has the email in E2E_CLERK_USER_USERNAME ({email}).",
            effect="The end-to-end tests can't sign in.",
            fix="Create the user in the Clerk Dashboard (Users page), or correct "
            f"E2E_CLERK_USER_USERNAME in {web.repo}/.env. {web.hint('E2E_CLERK_USER_USERNAME')}",
            docs=f"{web.repo}/README.md#environment-variables",
        )
    if answer.status != 200 or not isinstance(users, list) or len(users) != 1:
        raise SmokeFailure(
            title="Clerk's user lookup didn't find exactly one end-to-end user",
            seen=f"Clerk's Backend API answered {answer.summary()}",
            effect="The end-to-end tests can't rely on their user.",
            fix="If Clerk is rate-limiting or down (429, 5xx), rerun the smoke check shortly. "
            "If several users share the email, keep one.",
            docs=f"{web.repo}/README.md#environment-variables",
        )
