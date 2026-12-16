"""What the report says when a host doesn't answer: the cause it can tell, and once per host."""

import pytest

from failure import SmokeFailure
from fetch import fetch


@pytest.mark.parametrize("url", ["http://127.0.0.1:1/", "http://localhost:1/"])
def test_a_local_service_that_doesn_t_answer_isn_t_blamed_on_the_firewall(
    url: str,
) -> None:
    with pytest.raises(SmokeFailure) as failure:
        fetch(url, timeout=2)

    assert "isn't answering" in failure.value.title
    assert "firewall" not in failure.value.title


def test_a_name_that_doesn_t_resolve_says_so() -> None:
    with pytest.raises(SmokeFailure) as failure:
        fetch("https://no-such-host.invalid/", timeout=2)

    assert "doesn't resolve" in failure.value.title


def test_one_host_that_doesn_t_answer_is_one_failure() -> None:
    failures = []
    for path in ("/a", "/b"):
        with pytest.raises(SmokeFailure) as failure:
            fetch(f"http://127.0.0.1:1{path}", timeout=2)
        failures.append(failure.value)

    assert failures[0] is failures[1]
