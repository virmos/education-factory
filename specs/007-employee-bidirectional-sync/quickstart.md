# Design review and future verification

Status: Draft; commands below distinguish document checks from future runtime work.

## Inspect this change

```bash
cd /home/ubuntu/web-server
bash .specify/scripts/bash/check-prerequisites.sh --json
python3.12 scripts/lint_spec.py --spec specs/007-employee-bidirectional-sync --stage authoring --format json
```

Review spec.md, decisions.md, plan.md, data-model.md, contracts/interfaces.md, consumer-research.md and the planned enforcement ledger. `implementation-status.md` owns remaining gates. Minimal installed Spec Kit has no `update-agent-context.sh`; agent-context.md is a feature-local handoff, not a claim that the missing generator ran.

## Before implementation

Run the pre-tasks gate before generating tasks, bind all T006/T007 evaluators, resolve migration decisions, inventory exact registered delete/restore/email/partner paths, review impact/lock graph, then run ready-stage lint and P1–P8. No local stack startup is part of specification generation.

```bash
SPEC_LINT_PYTHON=python3.12 bash .specify/scripts/bash/spec-lint-gate.sh generate-tasks --spec specs/007-employee-bidirectional-sync --format json
```

## Future acceptance

Select the target environment, verify host/image/source identity, create the deterministic fixture via its application runtime, and run every routed overlapping pack with the updated external semantic source. Main pack rerun after source synchronization:

```bash
reasonix run --workspace /home/ubuntu/web-server --feature audit-employee-update --environment box13
```

This is a future command, not authorization to deploy now. Use a real browser for S01–S10/S15, separate database sessions for S11/S12, live worker crash/replay for S13/S14 and individually parsed exports for S16. Verify refresh/restart/retry, cleanup, foreign-scope controls and zero deadlock detections. A successful retry after a deadlock does not count as acceptance.
