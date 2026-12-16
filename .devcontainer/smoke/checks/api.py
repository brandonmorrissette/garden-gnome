"""The API in the `api` service, and why it isn't answering when it isn't."""

import itertools
import re
import time
from pathlib import Path

from environment import server
from failure import SmokeFailure
from fetch import fetch

API = "http://api:8000"
LOG = Path("/var/log/garden-gnome-api/api.log")
# The api service's healthcheck start_period (compose.yaml): how long a first start may take.
START_PERIOD_SECONDS = 60
# What uvicorn logs when the container starts the server, and when --reload restarts it.
START_MARKERS = ("Started reloader process", "WatchFiles detected changes")


def wait_until_alive() -> None:
    """Waits for `/healthz`, and explains from the API's log why it never answered."""
    deadline = time.monotonic() + START_PERIOD_SECONDS
    while time.monotonic() < deadline:
        try:
            if fetch(f"{API}/healthz", timeout=5).status == 200:
                return
        except SmokeFailure:
            pass
        time.sleep(2)
    raise _why_not_alive()


def _why_not_alive() -> SmokeFailure:
    invalid = invalid_settings(LOG.read_text() if LOG.exists() else "")
    restart = "Then restart it, on the host: `docker compose restart api`."
    if invalid:
        return SmokeFailure(
            title="The API won't start: its settings are invalid",
            seen="\n".join(f"{name}: {message}" for name, message in invalid),
            effect="Nothing that calls the API works: sign-in, the planner, calendar, the gnome.",
            fix="\n".join(
                f"{name}: {server.hint(name) or 'see .env.example'}"
                for name, _ in invalid
            )
            + f"\nEdit {server.repo}/.env. {restart}",
            docs=f"{server.repo}/README.md#environment-variables",
        )
    return SmokeFailure(
        title="The API isn't answering",
        seen=f"No answer from {API}/healthz within {START_PERIOD_SECONDS}s. Last log lines:\n"
        + _log_tail(),
        effect="Nothing that calls the API works: sign-in, the planner, calendar, the gnome.",
        fix=f"Read {LOG} for the error. {restart}",
        docs="/workspaces/garden-gnome/README.md#run-the-app",
    )


def invalid_settings(log: str) -> list[tuple[str, str]]:
    """The variables and messages of the settings ValidationError in the API's newest start.

    The log is appended to across reloads, so only what follows the last start or reload counts.
    A field path such as `calendar.token_encryption_key` names `CALENDAR_TOKEN_ENCRYPTION_KEY`
    (the server's `Settings` docstring); a whole group missing, a path without a dot that pydantic
    reports with `input_type=dict`, names every variable of that group. The `[type=…, input_value=…]` part is
    dropped, because it can hold the secret's value.
    """
    newest = max(log.rfind(marker) for marker in START_MARKERS)
    blocks = log[max(newest, 0) :].split("validation error")
    if len(blocks) < 2 or not blocks[-1].lstrip().startswith(
        ("for Settings", "s for Settings")
    ):
        return []
    errors: list[tuple[str, str]] = []
    lines = blocks[-1].splitlines()[1:]
    for field, message in itertools.pairwise(lines):
        if re.fullmatch(r"[a-z_.]+", field) and message.startswith("  "):
            name = field.replace(".", "_").upper()
            if "." not in field and "input_type=dict" in message:
                name = f"every {name}_* variable"
            errors.append(
                (
                    name,
                    message.strip().split(" [type=")[0].removeprefix("Value error, "),
                )
            )
    return errors


def _log_tail(lines: int = 15) -> str:
    if not LOG.exists():
        return f"({LOG} doesn't exist)"
    tail = LOG.read_text().splitlines()[-lines:]
    return "\n".join(line for line in tail if "input_value" not in line)
