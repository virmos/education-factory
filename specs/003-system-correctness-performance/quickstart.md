# Reproduce the review and start implementation

Run from /home/ubuntu/Documents/education. Never reset the user's database. tests/integration/conftest.py creates/drops uniquely named test databases using local development configuration without printing credentials.

## Available now

```bash
.venv/bin/python specs/003-system-correctness-performance/tools/validate_plan.py
.venv/bin/python specs/002-lesson-plan-generator/tools/validate_pack.py
.venv/bin/python specs/002-lesson-plan-generator/tools/validate_pre.py
.venv/bin/python -m pytest -q tests/unit/test_pedagogy_advisor.py tests/unit/test_pre_contracts.py tests/integration/test_pre_projection.py tests/integration/test_pre_contracts.py
```

Current .venv lacks jsonschema: validate_pack reports PARTIAL with no schema checks and validate_pre fails import. Restore the locked environment (`uv sync --locked`, after checking current project/lock compatibility) before using them as schema gates. These failures are recorded, not repaired during this documentation review.

Fresh R01 reproducer (expected FAIL on the reviewed product; writes only synthetic artifacts into the review directory):

```bash
.venv/bin/python -m pytest -q -p tests.integration.conftest evidence/codex-system-review-20260911-01/test_review_probes.py
```

For a new acceptance run, copy the probe into a new uniquely identified evidence directory and preserve this turn's outputs. The test performs API recommendation/consume, durable worker functions, DB publication, export worker and parsed HTTP download. It is not browser proof or a separately scheduled worker run.

## Planned implementation handoff

1. Run the semantic O01–O101 audit; correct selector/oracle mismatches and retain explicit unimplemented status. Expand new ledger I/E/V IDs into tasks.md using speckit-tasks. Expand and validate exact interface schemas before Implementation-Ready.
2. Create fail-first tests for each ledger row; the planned test_system_improvements.py and scripts/verify_pre_workflow.py do not yet exist. No collection count can substitute for those assertions.
3. Add mandatory feature routes for PRE workflow, rubric/mastery, performance and LMS qualification to feature_list.json with owner/cadence/source hashes and explicit partial/blocked outcomes. Existing E01–E21 remain unchanged.
4. Implement W0/W1/W2; run API/DB tests then owned separate application+worker processes and browser scenario, parse downloaded DOCX/PDF independently. Preserve network/console/screenshot plus follow-up read and control revision/class. For local browser verification use the project-supported browser tooling.
5. Run benchmark_pre.py, benchmark_diagnostics.py and evaluate_pre_policy.py only after creating them and freezing fixtures/manifests. Planned commands in ledger are not execution receipts. Missing external credentials or reviewers blocks only applicable qualification, never silently skips it.
6. Record codex_harness_run_id, startup/context/memory, impact, reproduction, fix, harness update, mapped checks and exact verification. Every gate uses current hashes. Do not claim fixed/green/competitive/Accepted if any required surface is missing.

Feature metadata points to003 after this plan; original002 artifacts are intact. Manual agent-context is the supported fallback until genuine Spec Kit scripts are restored. Local document validator checks references/IDs/coverage only; it explicitly cannot declare runtime readiness.

## Algorithm amendment verification

Read the three files under algorithms/ before expanding S030–S049 into implementation/evaluator/verification tasks. No actual model training was run. Current review probes and existing tests are runnable:

```bash
PYTHONPATH=src:. .venv/bin/python evidence/codex-algorithm-review-20260911-02/probe_algorithms.py
.venv/bin/python -m pytest -q tests/unit/test_prompt_injection_defense.py tests/unit/test_lesson_pedagogy.py tests/unit/test_library_grounding.py tests/unit/test_ml_release_controls.py tests/unit/test_split_policy_transfer.py
.venv/bin/python specs/003-system-correctness-performance/tools/validate_plan.py
```

Probe exits0 after recording current unsafe outcomes; it is an observation script, NOT a safety pass. Copy it into a new evidence directory before a future run. Forty existing tests succeeded in run02. New tests/integration/test_algorithm_contracts.py and scripts/verify_algorithm_contracts.py are planned and do not exist yet. Model fit/generalization, browser scoring/highlights, teacher-reviewed science, separate-process worker and full training/serving policy parity require their mapped future real-path checks. Preserve all original29 clause IDs and historical evidence.

## Remaining-gap specification review

Read [resolution plan](resolution-plan.md), [data program](data-program.md), [contracts](contracts/resolution-contracts.md) and [supplemental ledger](resolution-obligations.json). Existing validate_plan.py checks the original49 rows and all local file links; it does not validate supplemental semantics or execute any product check. Review the29 RG rows against spec.md and their RI/RE/RV IDs, parents, exact oracles, controls and NOT_EXECUTED status. Commands in the supplemental ledger are future deliverables, including scripts/verify_remaining_gaps.py and tests/integration/test_remaining_gap_contracts.py; do not run them as if implemented. Data classification/validation agents are future protocol steps, not actions for specification review.
