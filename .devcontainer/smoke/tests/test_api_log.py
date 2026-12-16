"""Which settings the API's log says are invalid, read from pydantic's real error output."""

import pytest

from api import invalid_settings

STARTED = "2026-12-14 12:17:16,016 INFO:     Started reloader process [885] using WatchFiles\n"
RELOADED = (
    "2026-12-14 22:05:37,385 WARNING:  WatchFiles detected changes in 'app/config.py'. "
    "Reloading...\n"
)
FERNET = """pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
calendar.token_encryption_key
  Value error, must be a Fernet key [type=value_error, input_value='supersecret', input_type=str]
    For further information visit https://errors.pydantic.dev/2.14/v/value_error
"""
LOG_LEVEL_AND_FERNET = """pydantic_core._pydantic_core.ValidationError: 2 validation errors for Settings
log_level
  Input should be 'DEBUG', 'INFO', 'WARNING', 'ERROR' or 'CRITICAL' [type=enum, input_value='VERBOSE', input_type=str]
    For further information visit https://errors.pydantic.dev/2.14/v/enum
calendar.token_encryption_key
  Value error, must be a Fernet key [type=value_error, input_value='x', input_type=str]
    For further information visit https://errors.pydantic.dev/2.14/v/value_error
"""
MISSING_GROUPS = """pydantic_core._pydantic_core.ValidationError: 2 validation errors for Settings
clerk
  Field required [type=missing, input_value={}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/missing
google
  Field required [type=missing, input_value={}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/missing
"""


@pytest.mark.parametrize(
    ("log", "expected"),
    [
        (
            STARTED + FERNET,
            [("CALENDAR_TOKEN_ENCRYPTION_KEY", "must be a Fernet key")],
        ),
        (
            STARTED + LOG_LEVEL_AND_FERNET,
            [
                (
                    "LOG_LEVEL",
                    "Input should be 'DEBUG', 'INFO', 'WARNING', 'ERROR' or 'CRITICAL'",
                ),
                ("CALENDAR_TOKEN_ENCRYPTION_KEY", "must be a Fernet key"),
            ],
        ),
        (
            STARTED + MISSING_GROUPS,
            [
                ("every CLERK_* variable", "Field required"),
                ("every GOOGLE_* variable", "Field required"),
            ],
        ),
        (STARTED + "INFO:     Application startup complete.\n", []),
        ("", []),
    ],
    ids=["nested field", "top-level field", "missing groups", "no error", "empty log"],
)
def test_invalid_settings_names_each_variable(
    log: str, expected: list[tuple[str, str]]
) -> None:
    assert invalid_settings(log) == expected


def test_an_error_from_before_the_last_reload_is_ignored() -> None:
    log = (
        STARTED
        + FERNET
        + RELOADED
        + '  File "app/main.py", line 3\nSyntaxError: invalid\n'
    )

    assert invalid_settings(log) == []


def test_an_error_after_the_last_reload_is_read() -> None:
    log = STARTED + RELOADED + FERNET

    assert invalid_settings(log) == [
        ("CALENDAR_TOKEN_ENCRYPTION_KEY", "must be a Fernet key")
    ]


def test_no_secret_value_is_returned() -> None:
    assert "supersecret" not in repr(invalid_settings(STARTED + FERNET))


def test_a_missing_variable_inside_a_group_is_named_itself() -> None:
    log = (
        STARTED
        + """pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
clerk.issuer
  Field required [type=missing, input_value={'authorized_parties': 'x'}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/missing
"""
    )

    assert invalid_settings(log) == [("CLERK_ISSUER", "Field required")]
