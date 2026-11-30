# Planning handoff and future execution

Repository: `/home/ubuntu/Documents/education`. New active planning package: `specs/006-data-correctness-usability`. Existing feature005 implementation and receipts remain intact. Start with review.md, plan.md, data-audit.md, contracts/interfaces.md and obligations.json. All 66 tasks are unchecked.

## Spec Kit manual workflow

The repository lacks `.specify/scripts/bash/check-prerequisites.sh`, `setup-plan.sh`, `update-agent-context.sh` and extensions.yml. No commands from those missing helpers were represented as executed. This package follows the local spec/plan/tasks templates, reads the constitution and records manual pointer/context synchronization. `docs/harness/` is also absent; derive scenarios from current source, constitution and existing general harness instead.

## Safe implementation startup

Read `/home/ubuntu/.codex/AGENTS.md`, project memory, constitution and current routing first. Record a unique codex_harness_run_id and all phases in a new evidence directory. Capture dirty/untracked source hashes, not only git HEAD. Do not mutate `data/demo.db`, existing receipts, consumed R6 or authentic datasets. Use existing isolated-runtime/test fixtures. If new browser work is started, load the relevant browser skill then run actual browser journeys.

Existing commands (not executed for product qualification in this planning review):

```bash
.venv/bin/python scripts/verify_competitive_mvc.py --self-test
.venv/bin/pytest -q tests/unit
.venv/bin/pytest -q tests/integration/test_competitive_remediation.py
```

These alone cannot qualify browser/worker/download obligations. Follow `feature_list.json` and the relevant E/O/CM/RM route commands when implementing affected behavior. External gates remain explicit blockers. Never reuse `run-20260914` for fresh receipts.

Proposed feature006 commands become runnable only after T002 and their evaluator tasks:

```bash
.venv/bin/pytest -q tests/integration/test_data_correctness_usability.py::test_evidence_consumption
.venv/bin/python scripts/verify_data_correctness_usability.py --obligation Q02 --run-id UNIQUE_RUN_ID
```

A missing runner or selector is NOT_IMPLEMENTED, not a skipped pass. W0 closes only after native positive controls and the reproduced bypasses are rejected. Continue to data/label fixtures, exact lifecycle checks and served workflows in task dependency order. Final local qualification requires Q20 plus all dependencies and inherited selected routes; new output must show unresolved external acceptance separately.

## Planning verification

This review's fresh evidence is in `evidence/codex-system-improvement-review-20260914/`: run note, source-level boundary probes and direct reconciler counterexample. Authoring consistency checks validate task/requirement/dependency/link structure only. No product fix, full regression pass, browser run, deployment check or new model-quality result was produced by this planning delivery.
