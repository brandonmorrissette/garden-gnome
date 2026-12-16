"""A repo's settings, read the way its app reads them, and the failure when one isn't usable."""

from pathlib import Path

import pytest

from environment import RepoEnvironment
from failure import SmokeFailure

EXAMPLE = """# --- Clerk ---
# Your Clerk instance's Frontend API URL.
# Where: Clerk Dashboard, API keys page.
CLERK_ISSUER=https://<your-instance>.clerk.accounts.dev
GOOGLE_CLIENT_ID=
"""


def _repo(tmp_path: Path, env: str) -> RepoEnvironment:
    (tmp_path / ".env.example").write_text(EXAMPLE)
    (tmp_path / ".env").write_text(env)
    return RepoEnvironment(tmp_path)


def test_a_set_variable_is_returned(tmp_path: Path) -> None:
    repo = _repo(tmp_path, "CLERK_ISSUER=https://fond-otter-12.clerk.accounts.dev\n")

    assert repo.require("CLERK_ISSUER") == "https://fond-otter-12.clerk.accounts.dev"


def test_the_process_environment_wins_over_the_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CLERK_ISSUER", "https://from-environment.clerk.accounts.dev")
    repo = _repo(tmp_path, "CLERK_ISSUER=https://from-file.clerk.accounts.dev\n")

    assert repo.require("CLERK_ISSUER") == "https://from-environment.clerk.accounts.dev"


@pytest.mark.parametrize("env", ["", "GOOGLE_CLIENT_ID=\n", "GOOGLE_CLIENT_ID=   \n"])
def test_a_missing_or_blank_variable_fails_as_not_set(tmp_path: Path, env: str) -> None:
    with pytest.raises(SmokeFailure, match="GOOGLE_CLIENT_ID is not set"):
        _repo(tmp_path, env).require("GOOGLE_CLIENT_ID")


def test_a_placeholder_from_the_example_fails_as_a_placeholder(tmp_path: Path) -> None:
    repo = _repo(tmp_path, "CLERK_ISSUER=https://<your-instance>.clerk.accounts.dev\n")

    with pytest.raises(
        SmokeFailure, match="CLERK_ISSUER is still a placeholder"
    ) as failure:
        repo.require("CLERK_ISSUER")

    assert "Where: Clerk Dashboard, API keys page." in failure.value.fix


def test_a_variable_two_checks_need_fails_once(tmp_path: Path) -> None:
    repo = _repo(tmp_path, "")

    failures = []
    for _ in range(2):
        with pytest.raises(SmokeFailure) as failure:
            repo.require("GOOGLE_CLIENT_ID")
        failures.append(failure.value)

    assert failures[0] is failures[1]


def test_a_secret_is_returned_hidden(tmp_path: Path) -> None:
    secret = _repo(tmp_path, "GOOGLE_CLIENT_ID=sk_test_SECRET\n").require_secret(
        "GOOGLE_CLIENT_ID"
    )

    assert secret.reveal() == "sk_test_SECRET"
    assert "sk_test_SECRET" not in repr(secret)


def test_a_value_with_a_line_break_fails_without_showing_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "sk_test_SECRET\nXYZ")

    with pytest.raises(SmokeFailure, match="contains a line break") as failure:
        _repo(tmp_path, "").require("GOOGLE_CLIENT_ID")

    assert "sk_test_SECRET" not in repr(failure.value)


def test_a_placeholder_is_reported_without_its_value(tmp_path: Path) -> None:
    repo = _repo(tmp_path, "GOOGLE_CLIENT_ID=<sk_test_SECRET>\n")

    with pytest.raises(SmokeFailure, match="still a placeholder") as failure:
        repo.require_secret("GOOGLE_CLIENT_ID")

    assert "sk_test_SECRET" not in repr(failure.value)


def test_a_secret_with_a_character_http_can_t_send_fails_as_itself(
    tmp_path: Path,
) -> None:
    repo = _repo(tmp_path, "GOOGLE_CLIENT_ID=sk_test_SECRET\u2019\n")

    with pytest.raises(SmokeFailure, match="isn't plain ASCII") as failure:
        repo.require_secret("GOOGLE_CLIENT_ID")

    assert "sk_test_SECRET" not in repr(failure.value)


@pytest.mark.parametrize(
    "value",
    ["fond-otter-12.clerk.accounts.dev", "ftp://fond-otter-12.clerk.accounts.dev"],
)
def test_a_url_without_http_fails_as_itself(tmp_path: Path, value: str) -> None:
    repo = _repo(tmp_path, f"CLERK_ISSUER={value}\n")

    with pytest.raises(SmokeFailure, match="CLERK_ISSUER isn't an http or https URL"):
        repo.require_url("CLERK_ISSUER")


def test_a_url_is_returned_as_written(tmp_path: Path) -> None:
    repo = _repo(tmp_path, "CLERK_ISSUER=https://fond-otter-12.clerk.accounts.dev/\n")

    assert (
        repo.require_url("CLERK_ISSUER") == "https://fond-otter-12.clerk.accounts.dev/"
    )
