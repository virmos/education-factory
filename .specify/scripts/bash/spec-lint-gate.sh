#!/usr/bin/env bash
# Thin stage-transition gate for Spec Kit workflow actions.
#
# Policy, not the caller, maps the action to its required stage. The external
# engine performs the validation; this wrapper only forwards the action, the
# subject and the exit code. It never edits `.specify/feature.json` or promotes
# registry status.
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: spec-lint-gate.sh <action> [engine arguments]

Actions and their required stages (policy-defined in the engine):
  generate-tasks | tasks   -> pre-tasks
  analyze | implement      -> ready
  promote | admit          -> admission

The wrapper refuses to set or promote feature status.
EOF
}

if [ "$#" -lt 1 ]; then
    usage >&2
    exit 2
fi

action="$1"
shift
case "$action" in
    -h|--help)
        usage
        exit 0
        ;;
esac

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
python="${SPEC_LINT_PYTHON:-python3.12}"

exec "$python" "$repo_root/scripts/lint_spec.py" \
    --repo-root "$repo_root" --action "$action" "$@"
