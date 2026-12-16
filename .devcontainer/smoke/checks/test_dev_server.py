"""`npm run dev`, started on a spare port and stopped once checked (the dev_server fixture)."""

import pytest

from dev_server import entry_modules, module_imports
from environment import web
from failure import SmokeFailure
from fetch import fetch

pytestmark = pytest.mark.dev_server

# A bound on the crawl, far above the app's module count, so a cycle can't run away.
MAX_MODULES = 2000


def test_dev_server_serves_the_app(dev_server: str) -> None:
    # A browser requests the page, its module scripts and every module they import; Vite compiles
    # each when it's requested, so one that doesn't compile answers an error.
    page = fetch(dev_server)
    pending = entry_modules(page.body)
    compiled: set[str] = set()
    broken: list[str] = []
    while pending and len(compiled) < MAX_MODULES:
        module = pending.pop()
        if module in compiled:
            continue
        compiled.add(module)
        answer = fetch(f"{dev_server}{module}")
        if answer.status != 200:
            broken.append(f"{module} answered {answer.summary()}")
        pending += module_imports(answer.body)
    if page.status != 200 or not compiled or broken:
        raise SmokeFailure(
            title="The dev server doesn't serve a working app",
            seen=f"The page answered {page.status}; {len(compiled)} modules requested. "
            + (" ".join(broken) or "No module scripts on the page."),
            effect="The browser shows a blank page or Vite's error overlay.",
            fix=f"Run `npm run dev` in {web.repo}, open the app and fix the error the overlay "
            "shows, or run `npx tsc -b` to find it.",
            docs=f"{web.repo}/README.md#usage",
        )


def test_dev_server_proxies_to_the_api(dev_server: str, api_alive: None) -> None:
    # A signed-out call to a protected route: only the API answers its JSON 401.
    answer = fetch(f"{dev_server}/api/v1/settings")
    if answer.status != 401 or "application/json" not in answer.headers.get(
        "Content-Type", ""
    ):
        raise SmokeFailure(
            title="The dev server doesn't reach the API",
            seen=f"/api/v1/settings answered {answer.summary()} through the dev server, "
            "not the API's JSON 401.",
            effect="The app loads, but every API call fails.",
            fix="vite.config.ts proxies /api to API_PROXY_TARGET from the process environment, "
            "not from a .env file. In the stack, compose.yaml sets it to http://api:8000: check "
            "`echo $API_PROXY_TARGET` in a workspace terminal, and rebuild the container if "
            "it's wrong.",
            docs=f"{web.repo}/README.md#environment-variables",
        )
