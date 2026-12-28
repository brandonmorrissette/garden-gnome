"""The report the checks print instead of pytest's: a READY or NOT READY banner, then each problem
with what was seen, what it breaks and how to fix it (dev-platform's standards:smoke-tests).

A check that depends on another requests it as a session fixture. When the fixture fails, pytest
re-raises its one failure for every dependent, so a problem is keyed by its exception and lists
every check it failed (https://docs.pytest.org/en/stable/how-to/fixtures.html).
"""

from collections.abc import Generator
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from failure import SmokeFailure

# pytest's exit codes other than 0 and 1 mean the checks didn't all run
# (https://docs.pytest.org/en/stable/reference/exit-codes.html).
DIDNT_RUN = {
    2: "the run was interrupted, or a check failed to load",
    3: "pytest hit an internal error",
    4: "pytest was called wrongly, such as with an unknown label",
    5: "no check matched what was asked for",
}


@dataclass
class Problem:
    error: BaseException  # kept, so no two problems share an id() during the run
    where: str  # file:line in the suite where an unexpected error was raised
    failed: list[str] = field(default_factory=list)


problems_key = pytest.StashKey[dict[int, Problem]]()
left_out_key = pytest.StashKey[list[pytest.Item]]()


def pytest_configure(config: pytest.Config) -> None:
    config.stash[problems_key] = {}
    config.stash[left_out_key] = []
    # Long tracebacks and --showlocals print each frame's arguments and locals, which hold the
    # credentials a check sends, so the checks only ever print short ones.
    if config.option.tbstyle in ("long", "auto"):
        config.option.tbstyle = "short"
    config.option.showlocals = False


def _title(item: pytest.Item) -> str:
    return item.name.removeprefix("test_").replace("_", " ").capitalize()


def pytest_deselected(items: list[pytest.Item]) -> None:
    # Called with the checks a `-m` or `-k` left out, such as run.sh's optional ngrok tunnel
    # (https://docs.pytest.org/en/stable/reference/reference.html#pytest.hookspec.pytest_deselected).
    for item in items:
        item.config.stash[left_out_key].append(item)


def _write_left_out(writer: pytest.TerminalReporter) -> None:
    left_out = writer.config.stash[left_out_key]
    if not left_out:
        return
    # The reason is each label's description in pyproject.toml's markers, so it's written once.
    reasons = dict(
        line.split(":", 1) for line in writer.config.getini("markers") if ":" in line
    )
    writer.write_line("")
    writer.write_line("Not run (`run.sh -m <label>` runs them):")
    for item in left_out:
        labels = [
            f"{mark.name}:{reasons[mark.name]}"
            for mark in item.iter_markers()
            if mark.name in reasons
        ]
        why = f" ({'; '.join(labels)})" if labels else ""
        writer.write_line(f"  {_title(item)}{why}")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    report = yield
    if report.failed and call.excinfo:
        error = call.excinfo.value
        problem = item.config.stash[problems_key].setdefault(
            id(error), Problem(error, _where(call.excinfo, item.config.rootpath))
        )
        # A teardown failure, such as the dev server not stopping, belongs to no one check.
        if report.when != "teardown":
            problem.failed.append(_title(item))
    return report


def _where(excinfo: pytest.ExceptionInfo[BaseException], root: Path) -> str:
    """The suite's last frame in the traceback: where a check called what failed."""
    frames = [
        entry
        for entry in excinfo.traceback
        if root in Path(entry.path).parents and ".venv" not in Path(entry.path).parts
    ]
    entry = (frames or list(excinfo.traceback))[-1]
    return f"{entry.path}:{entry.lineno + 1}"


def _block(writer: pytest.TerminalReporter, label: str, text: str) -> None:
    lines = text.splitlines() or [""]
    writer.write_line(f"    {label:<8}{lines[0]}")
    for line in lines[1:]:
        writer.write_line(f"            {line}")


def _write_problem(writer: pytest.TerminalReporter, problem: Problem) -> None:
    writer.write_line("")
    error = problem.error
    if isinstance(error, SmokeFailure):
        writer.write_line(f"✗ {error.title}", red=True, bold=True)
        _block(writer, "Seen:", error.seen)
        _block(writer, "Breaks:", error.effect)
        _block(writer, "Fix:", error.fix)
        if error.docs:
            _block(writer, "Docs:", error.docs)
    else:
        # The message can quote a value the check was handling, such as a header with a key in it,
        # so only the error's type and place are shown.
        failed = ", ".join(problem.failed) or "teardown"
        writer.write_line(
            f"✗ Unexpected error: {failed}: {type(error).__name__}", red=True, bold=True
        )
        _block(writer, "Where:", problem.where)
        _block(
            writer, "Fix:", "This is a bug in the smoke suite: rerun with `--tb=short`."
        )
    if problem.failed and isinstance(error, SmokeFailure):
        _block(writer, "Failed:", ", ".join(problem.failed))


def pytest_terminal_summary(
    terminalreporter: pytest.TerminalReporter, exitstatus: int
) -> None:
    writer = terminalreporter
    if (
        writer.config.option.collectonly
    ):  # listing the checks runs none, so there's no verdict
        return
    problems = list(writer.config.stash[problems_key].values())
    unloaded = [
        report.nodeid
        for report in writer.stats.get("error", [])
        if isinstance(report, pytest.CollectReport)
    ]
    passed = len(writer.stats.get("passed", []))
    writer.write_line("")
    if exitstatus == 0 and passed:
        writer.write_line(f" READY: {passed} checks passed ", green=True, bold=True)
        _write_left_out(writer)
        return
    count = len(problems) + len(unloaded) or 1
    banner = f" NOT READY: {count} problem(s) to fix, {passed} checks passed "
    writer.write_line("=" * len(banner), red=True, bold=True)
    writer.write_line(banner, red=True, bold=True)
    writer.write_line("=" * len(banner), red=True, bold=True)
    _write_left_out(writer)
    for problem in problems:
        _write_problem(writer, problem)
    for nodeid in unloaded:
        writer.write_line("")
        writer.write_line(f"✗ A check failed to load: {nodeid}", red=True, bold=True)
        _block(
            writer,
            "Fix:",
            f"See why without running it: `test.sh {nodeid} --collect-only`.",
        )
    if not problems and not unloaded:
        writer.write_line("")
        reason = DIDNT_RUN.get(
            int(exitstatus), f"pytest exited with code {int(exitstatus)}"
        )
        writer.write_line(f"✗ The checks didn't run: {reason}", red=True, bold=True)
        _block(
            writer,
            "Fix:",
            "Check the run.sh arguments; `run.sh` alone runs every check.",
        )
    writer.write_line("")
    writer.write_line(
        " NOT READY: fix the problems above, then rerun the smoke check ",
        red=True,
        bold=True,
    )
