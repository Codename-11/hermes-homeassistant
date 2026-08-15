#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python_bin="${PYTHON:-$repo_root/.venv/bin/python}"
if [[ ! -x "$python_bin" ]]; then
  python_bin="python3"
fi

cd "$repo_root"
"$python_bin" -m ruff check provider tests/provider
"$python_bin" -m mypy provider/hermes_ha_provider
"$python_bin" -m pytest -q tests/provider
