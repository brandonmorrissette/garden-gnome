"""A throwaway `npm run dev`, on a port of its own so it never collides with the developer's."""

import os
import re
import signal
import socket
import subprocess
import threading
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from html.parser import HTMLParser

from environment import web
from failure import SmokeFailure
from fetch import fetch

READY_TIMEOUT_SECONDS = 60
STOP_TIMEOUT_SECONDS = 10


@contextmanager
def running_dev_server() -> Iterator[str]:
    """Starts `npm run dev`, yields its origin once it serves the app, and always stops it."""
    port = _free_port()
    origin = f"http://127.0.0.1:{port}"
    # Its own session, so stopping it signals npm, Vite and esbuild together.
    process = subprocess.Popen(
        ["npm", "run", "dev", "--", "--port", str(port), "--strictPort"],
        cwd=web.repo,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,
    )
    output = _Output()
    assert process.stdout
    reader = threading.Thread(target=output.read, args=(process.stdout,), daemon=True)
    reader.start()
    try:
        _wait_until_serving(process, origin, output, reader)
        yield origin
    finally:
        _stop(process, port)


def _wait_until_serving(
    process: subprocess.Popen[str],
    origin: str,
    output: "_Output",
    reader: threading.Thread,
) -> None:
    deadline = time.monotonic() + READY_TIMEOUT_SECONDS
    last = "no answer"
    while time.monotonic() < deadline and process.poll() is None:
        try:
            answer = fetch(origin, timeout=2)
            if answer.status == 200:
                return
            last = answer.summary()
        except SmokeFailure:
            pass
        time.sleep(1)
    if process.returncode is not None:
        # The pipe still holds its last lines, often the error itself.
        reader.join(timeout=2)
        seen = f"It exited with code {process.returncode}."
    else:
        seen = f"{origin} didn't serve the app within {READY_TIMEOUT_SECONDS}s; last answer: {last}."
    raise SmokeFailure(
        title="`npm run dev` didn't start",
        seen=seen + " Its last output:\n" + output.last(),
        effect="You can't run the app.",
        fix=f"Run `npm run dev` in {web.repo} and fix the error it prints. "
        "If modules are missing: `npm ci`.",
        docs=f"{web.repo}/README.md#usage",
    )


def _stop(process: subprocess.Popen[str], port: int) -> None:
    # npm can exit on SIGTERM while Vite, in the same group, still holds the port, so the
    # group gets SIGKILL whenever the port isn't free after the polite stop.
    for stop_signal in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, stop_signal)
            process.wait(timeout=STOP_TIMEOUT_SECONDS)
        except ProcessLookupError:
            break
        except subprocess.TimeoutExpired:
            pass
        deadline = time.monotonic() + STOP_TIMEOUT_SECONDS
        while _in_use(port) and time.monotonic() < deadline:
            time.sleep(0.5)
        if not _in_use(port):
            break
    if _in_use(port):
        raise SmokeFailure(
            title="The smoke test's dev server didn't stop",
            seen=f"Port {port} still answers after stopping process group {process.pid}.",
            effect="A stray Vite server keeps running and holds memory.",
            fix=f"Stop it: `kill -9 -- -{process.pid}`",
        )


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


def _in_use(port: int) -> bool:
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0


class _ModuleScripts(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.sources: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if (
            tag == "script"
            and attributes.get("type") == "module"
            and attributes.get("src")
        ):
            self.sources.append(attributes["src"] or "")


def entry_modules(page: str) -> list[str]:
    """The module scripts a page loads. Vite compiles each when it's requested, so one that
    doesn't compile answers an error while the page itself still answers 200
    (https://vite.dev/guide/why.html#slow-server-start)."""
    parser = _ModuleScripts()
    parser.feed(page)
    return parser.sources


# Vite serves each module with its imports rewritten to absolute paths, such as
# "/src/app/router.tsx". Only the app's own modules matter; dependencies are pre-bundled.
_APP_IMPORT = re.compile(r"""(?:\bfrom|\bimport)\s*\(?\s*["'](/src/[^"']+)["']""")


def module_imports(compiled: str) -> list[str]:
    """The app's own modules a compiled module imports, statically or dynamically."""
    return _APP_IMPORT.findall(compiled)


class _Output:
    """The dev server's last lines, read on one thread and reported from another."""

    def __init__(self) -> None:
        self._lines: deque[str] = deque(maxlen=20)
        self._lock = threading.Lock()

    def read(self, stream: Iterator[str]) -> None:
        for line in stream:
            with self._lock:
                self._lines.append(line)

    def last(self) -> str:
        with self._lock:
            return "".join(self._lines).rstrip()
