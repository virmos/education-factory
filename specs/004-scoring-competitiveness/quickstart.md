# Implementation and verification quickstart

Feature004 is in implementation, with qualification open. Start at [plan.md](plan.md) → [handoff.md](handoff.md) → contracts/interfaces.md → obligations.json → tasks.md. Resume the [O16–O18 audit](next-plan-o16-o18.md); O19 normalization/protocol implementation is complete but unqualified; do not restart T001–T027. T001–T060 checked boxes record implementation, not final acceptance. The 2026-09-12 increment (run `codex-custody-audit-20260912T135944Z-23894`) strengthened reviewer/family/training admission controls. The 2026-09-13 gauntlet (run `codex-gauntlet-o16-o18-20260912T173523Z-28981`) closes local T049–T057 E/I/V: explicit purpose/rights admission, per-purpose tracing, bounded actual-trainer receipts, near-duplicate authority binding, split-admission lock/worker consumption, author person-identity resolution and denominator controls. Authentic authority, authentic reviewer appointment and statistical-protocol re-authentication of the split-bound lock remain BLOCKED/4.

## Inspect the current checkout

```bash
cd /home/ubuntu/Documents/education
git status --short
git branch --show-current
cat .specify/feature.json
```

Read global/project memory before implementation. The Spec Kit setup/prerequisite/context scripts and extensions.yml are absent in this checkout. `.specify/feature.json` selects this pack; manual synchronization is recorded in agent-context.md. Keep all unrelated tracked/untracked work.

Use the locked `.venv/bin/python`; inspect `pyproject.toml` and `uv.lock` before changing the environment. `scripts/setup.sh` is the existing environment setup entry point; inspect it before running it on a different host. Model paths and local processes are not guaranteed portable. Do not start or reset persistent demo services merely to run offline checks.

## Available authoring check (no model execution)

```bash
.venv/bin/python specs/004-scoring-competitiveness/tools/validate_pack.py --self-test
```

Optional `--output` writes a report to an owner-chosen fresh evidence path. This validates the 114 task IDs, 36 obligations, 14 scenario variants, source mappings and schema examples plus rejection controls. It proves structure only. Missing schema dependency is blocked, never a successful skip.

## Available focused implementation checks

These commands execute local synthetic fixtures. The second includes actual model loading; inspect model availability before running, and do not edit source during either run.

```bash
.venv/bin/python -m pytest -q tests/integration/test_scoring_evaluation.py
.venv/bin/python -m pytest -q tests/integration/test_execution_receipts.py
```

For custody only: `tests/integration/test_scoring_evaluation.py::test_confirmation_lock`. For actual paired worker/claim proof: `tests/integration/test_scoring_evaluation.py::test_paired_execution_custody`. For actual model paths: `tests/integration/test_execution_receipts.py::test_real_benchmark_receipt`. Small synthetic execution fixtures do not demonstrate model quality.

The dispatcher currently binds O01–O19. O20–O36 remain unbound and intentionally block; do not interpret that as a failed product negative-control fixture. Use a fresh directory for each command because evidence adapters reject reused destinations:

```bash
scoring_run_dir="evidence/scoring-handoff-$(date -u +%Y%m%dT%H%M%SZ)-${RANDOM}"
mkdir -p "$scoring_run_dir"
.venv/bin/python scripts/verify_scoring_contracts.py --obligation O16 --obligation O17 --obligation O18 --output "$scoring_run_dir/data-controls.json"
```

Before calling a run complete, add the required structured phase note and inspect every child receipt/exit code. `ACCEPTED` from a selected contract adapter means its synthetic controls succeeded, not that the dataset, model, feature or serving deployment is accepted.

## Existing offline CLIs and their limits

| CLI | Required inputs / controls | Current output scope |
|---|---|---|
| `scripts/build_scoring_evaluation.py` | `--rows --sources --repo-root --check provenance|splits|annotation --output`; annotation also needs reviewer/annotation files | Admission/split/annotation validation; never creates authentic approval |
| `scripts/run_admitted_scoring.py` | `--rows --sources --repo-root --output` | Source-authorized deterministic diagnostic scoring; purpose denial occurs before inference |
| `scripts/compare_scoring_candidates.py` | `--protocol --baseline --candidate --output` | Arithmetic only; `execution_authenticated=false`, `superiority_claim=false`; 0 eligible, 4 inconclusive, 2 ineligible |
| `scripts/run_scoring_comparison.py` | `--lock --custody --expected-lock-sha256 --anchor --output` | Actual paired workers and execution receipt; no statistical/authentic qualification |
| `scripts/run_scoring_round_paths.py` | Frozen `--input-manifest --anchor --label --output-dir`; `--paths` is comma-separated | Existing producer receipts for selected scoring paths |

Lock/claim creation is currently exposed as `lock_comparison` / `claim_confirmation` Python functions in the comparison module; no lock-creation CLI is claimed. Use the file-backed fixture as the current mechanical example. Do not manufacture an independent approval while building a lock. Protocol `execution_paths` is a JSON array; do not confuse it with the worker CLI comma-separated option.

## Full gates after prerequisites are qualified

G1–G3 commands exist but require final current-manifest offline qualification, including full R6 baseline/candidate executions. G4/G5/G6 expand prerequisites and will block on unbound obligations. Do not weaken inventories or remove paths to obtain a pass. Refer to quality-gates.json for exact obligations and `handoff.md` for pending work.

Application closure requires isolated persisted submissions, separate workers, teacher/student browser evidence, projection readback, and independent parsed exports where mapped. T112–T114 inherit affected existing E routes. Keep serving disabled and A1–A6/other parent acceptance boundaries separate. Document actual external blockers without substituting synthetic authorization.

Authenticated O19 comparison is exposed by `statistical_protocol(lock, claim, pair, anchor, family_manifest=None, output=None)`; the direct arithmetic CLI remains unauthenticated. See `test_statistical_protocol` for the file-backed call. Do not invent an authenticated CLI flag.
