"""The report the checks print: READY only when checks ran and all passed, and every problem shown."""

import pytest

pytest_plugins = ["pytester"]

PLUGIN = ["-p", "report", "--tb=no", "-rN"]
CHECKS = """
import pytest
from failure import SmokeFailure

def test_passes():
    pass

def test_fails_with_a_smoke_failure():
    raise SmokeFailure(title="Clerk is down", seen="503", effect="sign-in", fix="wait")

def test_fails_unexpectedly():
    raise KeyError("Bearer sk_test_SECRET")

def test_fails_unexpectedly_too():
    raise ValueError("Invalid header value b'Bearer sk_test_SECRET'")
"""


def test_all_checks_passing_is_ready(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(test_checks="def test_passes():\n    pass\n")

    output = pytester.runpytest(*PLUGIN).stdout.str()

    assert "READY: 1 checks passed" in output
    assert "NOT READY" not in output


def test_a_check_left_out_of_the_run_is_named_with_its_label_s_reason(
    pytester: pytest.Pytester,
) -> None:
    pytester.makeini(
        "[pytest]\nmarkers =\n    ngrok: the optional tunnel; not run on attach\n"
    )
    pytester.makepyfile(
        test_checks="""
import pytest

def test_passes():
    pass

@pytest.mark.ngrok
def test_tunnel_forwards():
    pass
"""
    )

    output = pytester.runpytest(*PLUGIN, "-m", "not ngrok").stdout.str()

    assert "READY: 1 checks passed" in output
    assert "Tunnel forwards (ngrok: the optional tunnel; not run on attach)" in output
    assert "run.sh -m <label>" in output


def test_a_run_that_leaves_nothing_out_names_nothing(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(test_checks="def test_passes():\n    pass\n")

    output = pytester.runpytest(*PLUGIN).stdout.str()

    assert "Not run" not in output


@pytest.mark.parametrize(
    "arguments",
    [["-m", "nosuchlabel"], ["-k", "nosuchcheck"], ["missing_file.py"]],
    ids=["unknown label", "no check selected", "missing file"],
)
def test_running_no_check_is_not_ready(
    pytester: pytest.Pytester, arguments: list[str]
) -> None:
    pytester.makeini("[pytest]\nmarkers =\n    clerk: Clerk\n")
    pytester.makepyfile(test_checks="def test_passes():\n    pass\n")

    output = pytester.runpytest(*PLUGIN, "--strict-markers", *arguments).stdout.str()

    assert "NOT READY" in output
    assert " READY: " not in output.replace("NOT READY", "")


def test_a_check_that_fails_to_load_is_not_ready(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(
        test_checks="import nosuchmodule\n\ndef test_passes():\n    pass\n"
    )

    output = pytester.runpytest(*PLUGIN).stdout.str()

    assert "NOT READY" in output


def test_every_problem_is_shown(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(test_checks=CHECKS)

    output = pytester.runpytest(*PLUGIN).stdout.str()

    assert "NOT READY: 3 problem(s) to fix, 1 checks passed" in output
    assert "Clerk is down" in output
    assert "Fails unexpectedly: KeyError" in output
    assert "Fails unexpectedly too: ValueError" in output


def test_an_unexpected_error_shows_where_it_happened_but_never_its_message(
    pytester: pytest.Pytester,
) -> None:
    pytester.makepyfile(test_checks=CHECKS)

    output = pytester.runpytest(*PLUGIN).stdout.str()

    assert "sk_test_SECRET" not in output
    assert "test_checks.py:" in output


def test_long_tracebacks_never_show_a_frame_s_values(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> None:
    # As in the checks, the secret comes from the environment, never from the source.
    monkeypatch.setenv("SMOKE_TEST_SECRET", "sk_test_SECRET")
    pytester.makepyfile(
        test_checks="""
import os

def send(secret):
    raise ConnectionError("down")

def test_sends():
    send(os.environ["SMOKE_TEST_SECRET"])
"""
    )

    output = pytester.runpytest(
        "-p", "report", "--tb=long", "--showlocals"
    ).stdout.str()

    assert "sk_test_SECRET" not in output


def test_listing_the_checks_prints_no_verdict(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(test_checks="def test_passes():\n    pass\n")

    output = pytester.runpytest(*PLUGIN, "--collect-only").stdout.str()

    assert "READY" not in output
