#!/usr/bin/env bash
# Runs the smoke suite's own tests (tests/), with pytest's usual output. See run.sh for the venv.
set -euo pipefail
cd "$(dirname "$0")"
UV_PROJECT_ENVIRONMENT=.venv exec uv run --frozen pytest "$@"
