"""The modules a page loads, which the dev server compiles when they're requested."""

from dev_server import entry_modules, module_imports


def test_the_page_names_its_module_scripts() -> None:
    page = """<!doctype html><html><head>
    <script src="/legacy.js"></script>
    <script src="/src/app/main.tsx" type="module"></script>
    </head><body><script type="module" src='/src/other.ts'></script></body></html>"""

    assert entry_modules(page) == ["/src/app/main.tsx", "/src/other.ts"]


def test_a_page_without_module_scripts_names_none() -> None:
    assert entry_modules("<html><body>Hello</body></html>") == []


def test_a_compiled_module_names_the_app_modules_it_imports() -> None:
    compiled = """import { createRoot } from "/node_modules/.vite/deps/react-dom_client.js?v=1";
import { router } from "/src/app/router.tsx";
import App from "/src/app/App.tsx?t=123";
const lazy = () => import("/src/pages/planner/index.ts");
"""

    assert module_imports(compiled) == [
        "/src/app/router.tsx",
        "/src/app/App.tsx?t=123",
        "/src/pages/planner/index.ts",
    ]
