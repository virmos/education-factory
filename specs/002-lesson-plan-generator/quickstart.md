# Quickstart and verification contract

This pack specifies future implementation. Commands in “Product verification” are task deliverables and do not exist yet. Do not infer a working lesson generator from these instructions.

## Verify this specification pack now

From the repository root, using an interpreter with jsonschema4:

```bash
python3 specs/002-lesson-plan-generator/tools/validate_pack.py
```

The validator checks all schema documents and local references offline, positive/single-fault negative fixtures, source/task/consumer bindings and basic cross-artifact invariants. It exits nonzero on failure. It does not prove real provider output, scientific truth, API authorization, browser behavior or export layout. Examples explicitly say SYNTHETIC_SCHEMA_FIXTURE_ONLY.

For the proposed base SQL on the repository's already running, labeled isolated PostgreSQL service:

```bash
.venv/bin/python specs/002-lesson-plan-generator/tools/verify_sql.py
```

This creates and drops a unique database, installs existing001–022 there and rehearses the proposed024 DDL, positive fixture/projection and selected raw-SQL negatives. It does not migrate a user's working database, install product files, or qualify optional025/feature001.

## Implementation order and prerequisite decisions

Follow [tasks.md](tasks.md). P1 first: DB → reviewed packets/domain → API/worker → browser/reviewer. P2 editor follows the immutable revision foundation. P3 exports can proceed independently of001, but direct assessment handoff requires023 and the pinned authoring reader described in data-model.md. No automatically guessed question IDs.

Prepare two synthetic schools, two classes in school A, teacher and separate reviewer accounts, and server-admitted **synthetic** lesson packets. Use application/runtime fixture tooling to establish policies and persisted data; never invent production review signatures. Do not process real children or enable external providers until the deployment operator has recorded applicable purpose/region/provider/profile authorization. Curriculum existence is not publication.

## Product verification after implementation

Expected command interfaces (create in named tasks):

```bash
.venv/bin/python -m pytest -q tests/integration/test_lesson_schema.py tests/integration/test_lesson_content.py tests/integration/test_lesson_api.py tests/integration/test_lesson_worker.py
.venv/bin/python -m pytest -q tests/unit/test_lesson_grounding.py tests/unit/test_lesson_pedagogy.py tests/unit/test_lesson_editing.py tests/integration/test_lesson_editing.py
.venv/bin/python -m pytest -q tests/unit/test_lesson_export.py tests/integration/test_lesson_export.py tests/integration/test_lesson_assessment_links.py
.venv/bin/python scripts/rehearse_lesson_browser.py --local --story US1 --external-fixture
.venv/bin/python scripts/rehearse_lesson_browser.py --local --story US2
.venv/bin/python scripts/rehearse_lesson_browser.py --local --story US3
.venv/bin/python scripts/rehearse_lesson_recovery.py --local
.venv/bin/python scripts/rehearse_lesson_accessibility.py --local
.venv/bin/python scripts/benchmark_lesson_plans.py --local
```

The real API/worker fixture provider is a controlled test double and cannot establish NFR-008. T037 additionally executes a rights-backed, independently reviewed, frozen30-lesson model corpus and10-adult-teacher study. Missing actual001 results make that portion unmet, not skipped success. Document renderer test parses DOCX and PDF separately and records visual page review; a MIME/HTTP200 check alone fails the gate.

## Exact manual teacher journey for rehearsal

1. Authenticate as teacher school A/class8A; choose admitted `solution`,45,5E,32 learners. Create returns202. Record POST body/receipt, committed job and actual worker process.
2. Poll by receipt; onREADY follow GET plan and expand six activities. In-class minutes5/12/10/10/8; outside10;18 tier cards. Check8×4 roles and equipment units in Explore. Keep school B control absent.
3. Validate and submit; sign in as independently scoped reviewer. Compare hash/revision and all5 checks, approve, then return to teacher. Never self-approve or bypass the provider validation gate.
4. Edit Explore to15, lock, preview rebalance, accept, save and GET. Assert5/15/9/9/7 and newDRAFT; earlier approved revision unchanged. POE replacement requires all3 steps and current safe sources.
5. Export selected revision to each format, run LESSON_EXPORT worker, poll then download. Parse header/section order/activities/tiers/45total/10outside, correct draft label, symbols and sources. Inspect rasterized pages for clipping.
6. Open teaching mode; test start/pause/resume/next with visual cue/sound off, reload paused and class/logout clearing. If001 is present, choose active question/rubric, link, reopen exact pinned question; otherwise confirm409 capability denial. Inspect zero scoring/mastery writes.

## Failure rehearsal schedules

- Lost acceptance response: commit, sever client response, repeat same key; original IDs and exactly one intent.
- Kill worker before commit, expire lease, restart; one usable result. Kill after commit, restart; no duplicate result. Make stale worker return after new lease;409 LEASE_LOST.
- Queue before model/policy edit; frozen payload unchanged. Revoke selected source during call; publication blocked. Revoke author class while queued; no output; other class control remains accessible.
- Concurrent cancel/publish: use transaction barriers and test each winner. Simulated clock at300s settles QUEUED/RUNNING/RETRY jobs; no indefinite spinner. At72h authorized poll/download410, foreign403 before expiry lookup.
- Export3 then edit4: parsed file3, current detail4. Revoke source before download:409 even if bytes already rendered.

## Evidence manifest

Each runtime run owns a new `codex_harness_run_id`, startup/global/project/harness read receipt, source+dependency+schema+fixture+provider+profile hashes, selected obligation IDs, exact commands/results and artifact hashes. For every obligation include real versus mocked boundary, expected/actual values, nearest control, mutant rejection and owner. Phases: startup, domain_impact, reproduction, fix, harness_update, mapped_checks, exact_verification. For specification-only work label product phases not applicable and keep runtime_acceptance NOT_CLAIMED. Never copy old route status as proof.

## PRE design checks and new teacher journey

```bash
python3 specs/002-lesson-plan-generator/tools/validate_pre.py
.venv/bin/python specs/002-lesson-plan-generator/tools/verify_sql.py --pre
```

The first checks versioned fixtures and deterministic arithmetic/grouping/fallback vectors. The second additionally rehearses proposed026 in the same owned disposable database as024. Neither executes the product advisor. Run all three artifact/DDL commands after editing contracts or policy. Changes to the reference policy require regenerated hashed examples: `python3 specs/002-lesson-plan-generator/tools/build_pre_examples.py`; the expected vector answers are fixed independently inside that builder.

T041–T055 integrate with the original story tasks at their dependency boundaries; do not defer PRE until after legacy UI implementation. Before enabling PRE, provision administrator-authorized verified profiles and reviewed PRE content annotations. The existing manual journey above remains the v1 compatibility control.

Future v2 rehearsal: authenticate into the provisioned32-learner movable-room class; select only an admitted concept. Read the card and its exactly two explanations, full score factors, seat/role allocation and feasible Plan B. Change Equipment to no equipment, Room to fixed rows and Pace to needs support; capture request, replacement card and removal of infeasible lab/Jigsaw. Debounced older responses cannot overwrite the newest card. Generate using the selected recommendation ID/hash; verify activity and revision metadata and later parsed exports match the selected record. After generation, choose Plan B; capture async receipt, worker, follow-up revision and rendered grouping, preserving earlier revision and resetting approval. Revoke/change the profile between recommendation and consumption; stale card fails409 with refresh, while its history remains readable and the current-profile control works. Test a single viable candidate: Plan B is explicitly unavailable, never a fabricated lab. T049/T053 own same-surface browser/network/console evidence; T054 owns the latency and teacher-study evidence.
