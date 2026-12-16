"""A setting whose value must never be printed."""


class Secret:
    """Holds a credential, such as an API key. Printing it, or anything holding it (a traceback, a
    dataclass, an error), shows a mask; only `reveal()` gives the value, where a check sends it."""

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return "Secret('••••')"

    __str__ = __repr__
