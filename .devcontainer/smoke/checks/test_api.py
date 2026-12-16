"""The API in the `api` service. Its settings, such as the calendar encryption key, are checked
when it starts, so a wrong one shows here, named by the API's own validation."""

import pytest

from api import API
from failure import SmokeFailure
from fetch import fetch

pytestmark = pytest.mark.api


def test_api_is_alive(api_alive: None) -> None:
    assert fetch(f"{API}/healthz").status == 200


def test_api_is_ready(api_alive: None) -> None:
    answer = fetch(f"{API}/readyz")
    if answer.status != 200 or answer.field("status") != "ok":
        raise SmokeFailure(
            title="The API isn't ready",
            seen=f"{API}/readyz answered {answer.summary()}",
            effect="Requests that need the failing dependency fail.",
            fix="Each check in the answer that isn't ok names the dependency to fix.",
        )
