#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Keep uv outside the environment it creates/replaces when selecting Python.
if [ ! -x .local/tooling/bin/uv ]; then
  python3 -m venv .local/tooling
  .local/tooling/bin/pip install 'uv==0.8.17'
fi
.local/tooling/bin/uv sync --locked
