#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"

PYTHON=${PYTHON:-.venv/bin/python}
RUFF=${RUFF:-.venv/bin/ruff}
MYPY=${MYPY:-.venv/bin/mypy}

PYTHONPATH="$ROOT/provider${PYTHONPATH:+:$PYTHONPATH}" "$PYTHON" -m pytest -q tests/provider
"$PYTHON" -m pytest -q tests/ha_core
"$PYTHON" -m pytest -q tests/ha_platforms
"$RUFF" check provider custom_components/hermes_agent tests
"$MYPY" provider/hermes_ha_provider
git diff --check
