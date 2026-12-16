"""The Clerk instance a publishable key belongs to."""

import base64

import pytest

from clerk import publishable_key_host


def _key(prefix: str, host: str, *, padded: bool) -> str:
    encoded = base64.b64encode(f"{host}$".encode()).decode()
    return prefix + (encoded if padded else encoded.rstrip("="))


@pytest.mark.parametrize("prefix", ["pk_test_", "pk_live_"])
@pytest.mark.parametrize("padded", [True, False])
def test_a_publishable_key_names_its_instance_host(prefix: str, padded: bool) -> None:
    key = _key(prefix, "fond-otter-12.clerk.accounts.dev", padded=padded)

    assert publishable_key_host(key) == "fond-otter-12.clerk.accounts.dev"


@pytest.mark.parametrize(
    "key",
    [
        "sk_test_abc",  # a secret key in the publishable key's place
        "pk_test_!!!not-base64",
        "pk_test_" + base64.b64encode(b"no-stop-character.dev").decode(),
        "",
    ],
    ids=["secret key", "not base64", "no stop character", "empty"],
)
def test_anything_else_names_no_instance(key: str) -> None:
    assert publishable_key_host(key) is None
