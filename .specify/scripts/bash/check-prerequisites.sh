#!/usr/bin/env bash

set -e

JSON_MODE=false
PATHS_ONLY=false
REQUIRE_TASKS=false
INCLUDE_TASKS=false

usage() {
    cat <<'EOF'
Usage: check-prerequisites.sh [--json] [--paths-only] [--require-tasks] [--include-tasks]

  --json           Output resolved paths and AVAILABLE_DOCS as JSON
  --paths-only     Output shell variable assignments only (no validation chatter)
  --require-tasks  Fail when tasks.md is missing
  --include-tasks  Include tasks.md in AVAILABLE_DOCS
  --help, -h       Show this help message
EOF
}

for arg in "$@"; do
    case "$arg" in
        --json)
            JSON_MODE=true
            ;;
        --paths-only)
            PATHS_ONLY=true
            ;;
        --require-tasks)
            REQUIRE_TASKS=true
            ;;
        --include-tasks)
            INCLUDE_TASKS=true
            ;;
        --help|-h)
            usage
            exit 0
            ;;
        *)
            echo "ERROR: unknown argument: $arg" >&2
            usage >&2
            exit 1
            ;;
    esac
done

SCRIPT_DIR="$(CDPATH="" cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"

_paths_output=$(get_feature_paths --no-persist) || {
    echo "ERROR: Failed to resolve feature paths. Set SPECIFY_FEATURE_DIRECTORY or run the specify command to create .specify/feature.json." >&2
    exit 1
}
eval "$_paths_output"
unset _paths_output

if [[ -z "${FEATURE_DIR:-}" || ! -d "$FEATURE_DIR" ]]; then
    echo "ERROR: Feature directory not found: ${FEATURE_DIR:-<unset>}. Run the specify command first." >&2
    exit 1
fi

if [[ ! -f "$FEATURE_SPEC" ]]; then
    echo "ERROR: spec.md not found in $FEATURE_DIR. Run the specify command first." >&2
    exit 1
fi

if $REQUIRE_TASKS && [[ ! -f "$TASKS" ]]; then
    echo "ERROR: tasks.md not found in $FEATURE_DIR. Run the tasks command first." >&2
    exit 1
fi

AVAILABLE_DOCS=()
[[ -f "$FEATURE_DIR/research.md" ]] && AVAILABLE_DOCS+=("research.md")
[[ -f "$FEATURE_DIR/data-model.md" ]] && AVAILABLE_DOCS+=("data-model.md")
[[ -d "$FEATURE_DIR/contracts" ]] && AVAILABLE_DOCS+=("contracts/")
[[ -f "$FEATURE_DIR/quickstart.md" ]] && AVAILABLE_DOCS+=("quickstart.md")
if $INCLUDE_TASKS || $REQUIRE_TASKS; then
    [[ -f "$TASKS" ]] && AVAILABLE_DOCS+=("tasks.md")
fi

if $PATHS_ONLY; then
    printf 'FEATURE_DIR=%q\n' "$FEATURE_DIR"
    printf 'FEATURE_SPEC=%q\n' "$FEATURE_SPEC"
    printf 'IMPL_PLAN=%q\n' "$IMPL_PLAN"
    printf 'TASKS=%q\n' "$TASKS"
    if [[ ${#AVAILABLE_DOCS[@]} -gt 0 ]]; then
        printf 'AVAILABLE_DOCS=%q\n' "${AVAILABLE_DOCS[*]}"
    else
        printf 'AVAILABLE_DOCS=%q\n' ""
    fi
    exit 0
fi

if $JSON_MODE; then
    docs_json="["
    first=true
    for doc in "${AVAILABLE_DOCS[@]}"; do
        if $first; then
            first=false
        else
            docs_json+=","
        fi
        docs_json+="\"$(json_escape "$doc")\""
    done
    docs_json+="]"
    printf '{"FEATURE_DIR":"%s","FEATURE_SPEC":"%s","IMPL_PLAN":"%s","TASKS":"%s","AVAILABLE_DOCS":%s}\n' \
        "$(json_escape "$FEATURE_DIR")" \
        "$(json_escape "$FEATURE_SPEC")" \
        "$(json_escape "$IMPL_PLAN")" \
        "$(json_escape "$TASKS")" \
        "$docs_json"
else
    echo "FEATURE_DIR: $FEATURE_DIR"
    echo "FEATURE_SPEC: $FEATURE_SPEC"
    echo "IMPL_PLAN: $IMPL_PLAN"
    echo "TASKS: $TASKS"
    if [[ ${#AVAILABLE_DOCS[@]} -gt 0 ]]; then
        echo "AVAILABLE_DOCS: ${AVAILABLE_DOCS[*]}"
    else
        echo "AVAILABLE_DOCS: (none)"
    fi
fi
