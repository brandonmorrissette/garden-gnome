"""A secret's value is never printed: only `reveal()` gives it, where a check sends it."""

from secret import Secret


def test_printing_a_secret_hides_its_value() -> None:
    secret = Secret("sk_test_SECRET")
    holders = ([secret], {"key": secret})

    assert "sk_test_SECRET" not in f"{secret} {secret!r} {holders}"


def test_reveal_gives_the_value() -> None:
    assert Secret("sk_test_SECRET").reveal() == "sk_test_SECRET"
