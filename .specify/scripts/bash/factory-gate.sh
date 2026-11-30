#!/usr/bin/env bash
set -euo pipefail

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"

if [ -x "$repo_root/.venv/bin/python" ]; then
    python="$repo_root/.venv/bin/python"
elif command -v python3.12 >/dev/null 2>&1; then
    python="python3.12"
else
    python="python3"
fi

exec "$python" -I "$repo_root/tools/factory_gate.py" --repo-root "$repo_root" "$@"
