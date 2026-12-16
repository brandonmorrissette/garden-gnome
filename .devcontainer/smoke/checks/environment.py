"""Reads a repo's settings the way its app does: its .env, overridden by the process environment."""

import os
import re
import urllib.parse
from pathlib import Path

from dotenv import dotenv_values

from failure import SmokeFailure
from secret import Secret

ROOT = Path(__file__).resolve().parents[3]
# .env.example marks a value the developer must replace with <angle brackets>, such as
# https://<your-instance>.clerk.accounts.dev.
PLACEHOLDER = re.compile(r"<[^<>]+>")
# A line break or other control character, which no setting holds, and which makes an HTTP library
# quote the whole header, value included, in its error.
CONTROL_CHARACTER = re.compile(r"[\x00-\x1f\x7f]")


class RepoEnvironment:
    """One repo's environment variables, and where its .env.example says to get each one."""

    def __init__(self, repo: Path) -> None:
        self.repo = repo
        # An environment variable wins over .env, as in pydantic-settings and dotenv
        # (https://docs.pydantic.dev/latest/concepts/pydantic_settings/#dotenv-env-support).
        self.values = {**dotenv_values(repo / ".env"), **os.environ}
        # One failure per variable, so a variable several checks need is one problem in the report.
        self.failures: dict[str, SmokeFailure] = {}

    def require(self, name: str) -> str:
        value = (self.values.get(name) or "").strip()
        if not value:
            self._fail(name, f"{name} is not set", f"{name} is missing or blank")
        if CONTROL_CHARACTER.search(value):
            self._fail(
                name,
                f"{name} contains a line break or control character",
                f"{name} has a line break or control character in its value",
            )
        if PLACEHOLDER.search(value):
            # The value itself isn't quoted: a credential pasted inside <...> would be printed.
            self._fail(
                name,
                f"{name} is still a placeholder",
                f"{name} still holds a <placeholder> like .env.example's",
            )
        return value

    def require_secret(self, name: str) -> Secret:
        """A credential the checks send but never print, such as an API key."""
        value = self.require(name)
        # HTTP headers carry only plain ASCII; a pasted smart quote would make the request fail.
        if not value.isascii():
            self._fail(
                name,
                f"{name} has a character that isn't plain ASCII",
                f"{name} holds a character such as a smart quote, which no key contains",
            )
        return Secret(value)

    def require_url(self, name: str) -> str:
        """A URL setting, as written: the app compares it exactly, so the checks do too."""
        value = self.require(name)
        if urllib.parse.urlsplit(value).scheme not in ("http", "https"):
            self._fail(
                name,
                f"{name} isn't an http or https URL",
                f"{name} is {value!r}, without http:// or https://",
            )
        return value

    def _fail(self, name: str, title: str, seen: str) -> None:
        raise self.failures.setdefault(
            name,
            SmokeFailure(
                title=title,
                seen=f"{seen} in {self.repo}/.env.",
                effect="Every check that uses it is blocked.",
                fix=f"Set {name} in {self.repo}/.env. {self.hint(name)}",
                docs=f"{self.repo}/README.md#environment-variables",
            ),
        )

    def hint(self, name: str) -> str:
        """The comment above `name` in .env.example, which says what it is and where to get it."""
        lines = (self.repo / ".env.example").read_text().splitlines()
        for index, line in enumerate(lines):
            if line.startswith(f"{name}="):
                comments: list[str] = []
                for above in reversed(lines[:index]):
                    if not above.startswith("#") or above.startswith("# ---"):
                        break
                    comments.insert(0, above.lstrip("# ").strip())
                return " ".join(comments)
        return ""


server = RepoEnvironment(ROOT / "garden-gnome-server")
web = RepoEnvironment(ROOT / "garden-gnome-web")
stack = RepoEnvironment(ROOT)
