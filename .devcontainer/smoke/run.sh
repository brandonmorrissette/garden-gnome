#!/usr/bin/env bash
# Runs the smoke checks (checks/). The workspace's UV_PROJECT_ENVIRONMENT points uv at
# garden-gnome-server's venv (compose.yaml), so the suite names its own, or uv would sync its
# packages into the server's (https://docs.astral.sh/uv/reference/environment/#uv_project_environment).
# The checks print their own report (checks/conftest.py), so pytest's tracebacks and summary are
# off. The optional ngrok tunnel is left out; a later `-m`, such as `run.sh -m ngrok`, replaces this one.
set -euo pipefail
cd "$(dirname "$0")"
UV_PROJECT_ENVIRONMENT=.venv exec uv run --frozen pytest checks --tb=no -rN -m 'not ngrok' "$@"
