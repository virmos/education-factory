# Quickstart and verification handoff

Status: planning package. Commands in the first section exist today; future interfaces are documented separately in contracts/cli.md.

## Inspect this plan through Spec Kit

```bash
cd /home/ubuntu/web-server
SPECIFY_FEATURE_DIRECTORY=specs/006-spec-lint-enforcement bash .specify/scripts/bash/check-prerequisites.sh --json
```

Read plan.md, research.md, consumer-research.md, data-model.md, contracts/ and scenario-catalog.json. The active local feature pointer is 006. Actual Git branch remains develop. The pointer is local state; use the explicit environment override on a clean checkout.

## Existing engine checks

Use Python 3.12 with pytest/PyYAML available. The prior review's temporary environment is convenient if it still exists, not a reproducible dependency lock:

```bash
/tmp/codex-spec-lint-review-venv/bin/python /home/ubuntu/web-server/scripts/lint_spec.py --verify-lock /home/ubuntu/web-server/docs/standards/spec-lint-engine.lock.json
/tmp/codex-spec-lint-review-venv/bin/python /home/ubuntu/web-server/scripts/lint_spec.py --spec specs/006-spec-lint-enforcement --stage pre-tasks --format json --report /home/ubuntu/web-server/.assets/spec-lint/plan-20260915/pre-tasks.json
```

A pre-tasks pass certifies only existing v1 static checks. It does not certify the proposed source/review/receipt enforcement. `ready` is expected to block without tasks.md and actual bindings. Do not downgrade an implementation-ready claim to pre-tasks to obtain success.

## Fresh regression baseline before implementation

The original review probe is at `/home/ubuntu/web-server/.assets/spec-lint/review-20260915/probe.py`. It is a local review artifact, not an installed external runner. W01 must port its sanitized cases into the external test tree and make it portable.

```bash
python3.12 /home/ubuntu/web-server/.assets/spec-lint/review-20260915/probe.py
/tmp/codex-spec-lint-review-venv/bin/python -m pytest /home/ubuntu/.config/reasonix/workspaces/web-server/scripts/harness/validators/spec_lint/tests -q
```

Before fixes, the review mutation cases can still exit 0; record that as the failing enforcement assertion. After fixes, require the intended rule and exact exit 1/2 with false eligibility, and preserve nearest valid controls. A dependency crash cannot count as rejection evidence.

## Next Spec Kit operation

Run the `speckit-tasks` workflow against this feature when implementation task generation is requested. Consume handoff-matrix.md, preserve reserved T001–T192 mappings, and add foundation/integration/release work after T192. Every scenario must retain fail-first, implementation and verification work; mandatory tests are never optional. Then run ready lint and independent speckit-analyze against original intake/source ledgers.

The installed update-agent-context.sh is missing. This turn records the failure and creates agent-context.md plus a marked manual context addition. W07 must restore and verify the actual portable updater; do not call this manual handoff an automatic updater success.

## Work-package completion evidence

For each package: source/engine/policy digests; affected symbols and upstream impact; exact raw-input fixture; old behavior assertion; repair; nearest control; CLI JSON/text/report equality; mapped adapter results; skipped/blocked ID sets; cleanup; and current run ID. Receipt/CI packages additionally require actual trusted provider and clean runner evidence.

## Recovery and rollback

- Missing Python dependency: install the reviewed pinned environment; exit 2 remains visible.
- Missing canonical source: use its owning source workflow; do not guess a replacement.
- Unknown provider/status command: resolve OP-01 with platform owner; lint stays read-only and admission-ineligible.
- Source or policy drift: re-capture affected source/review and rerun the same stage.
- Broken bundle: restore last compatible reviewed bundle, retaining all findings. Never restore a known false admission path; disable admission if needed.

No application stack or deployment is needed for static plan validation. Product admission tests require their separately authorized target runtime and mapped browser/worker evidence.
