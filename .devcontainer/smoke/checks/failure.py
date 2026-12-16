"""The failure every smoke check raises, carrying what the report tells the developer."""

from dataclasses import dataclass


@dataclass
class SmokeFailure(Exception):
    """A check that failed, with what was seen, what it breaks, and how to fix it.

    Never put a secret's value in any field: the report prints them all.
    """

    title: str
    seen: str
    effect: str
    fix: str
    docs: str = ""

    def __str__(self) -> str:
        return self.title
