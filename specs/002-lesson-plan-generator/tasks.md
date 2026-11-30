# Tasks: Multi-Domain Lesson Plan Generator

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [research.md](research.md), [consumer-research.md](consumer-research.md), [contracts/](contracts/).

**Readiness State**: Implementation-Ready design (v1 + PRE v1); **Amendment 2** tasks T056–T066 are mandatory and currently Draft. All implementation/evaluator/verification tasks below remain unchecked. Product acceptance is blocked until real execution evidence exists.

Tests are mandatory under the constitution. Each test task must first demonstrate rejection at the intended assertion, not an import/setup failure. File paths are repository-relative implementation targets. Owners: implementing maintainer, except scientific/educator evaluation and institutional authorization owned by accountable reviewers.

## Phase 1: Setup and database (shared foundation)

- [ ] T001 Record fresh source/config/migration/fixture hashes and routing context in `evidence/<new-run-id>/run.json`; confirm numbering024 free, feature001/023 capability and agreed packet/export profile; do not apply to shared/demo DB.
- [ ] T002 Create fail-first DB tests in `tests/integration/test_lesson_schema.py` for composite FK/RLS/projection/immutability, exact45/90 period totals, duplicate tiers, raw-SQL malformed JSON, and base022→024 plus022→023→024 paths; controls include valid insert and unchanged existing EXPORT/library rows.
- [ ] T003 Implement024 DDL, projection/time triggers, packet/plan identity, review-hash/author and terminal receipt/export immutability guards in `src/khtn/persistence/migrations/024_lesson_plan_generator.sql`, including safe expired-byte purge and preserved existing durable job kinds.
- [ ] T004 Rehearse024 twice in a disposable database and run T002 via `scripts/rehearse_lesson_migration.py --local`; save schema/role/constraint outputs and cleanup evidence under `evidence/<new-run-id>/migration/`.

## Phase 2: Domain services by story

### US1 — grounded generation and review

- [ ] T005 [P] [US1] Create fail-first source/model tests in `tests/unit/test_lesson_grounding.py` and `tests/integration/test_lesson_content.py`:30-concept draft denied, missing-one-source/outcome/prerequisite rejected, explicit empty prerequisites valid, claim/equation/unit/prompt-injection negatives, expired/revoked packet and two-reviewer coverage.
- [ ] T006 [US1] Implement reviewed lesson packet types/admission CLI in `src/khtn/domain/lesson_curriculum.py` and `scripts/publish_lesson_curriculum.py`; bind exact standards/rights/reviewer hashes, keep existing content validator intact and allow synthetic fixtures only under server-controlled local mode.
- [ ] T007 [US1] Implement strict Pydantic request/response/activity schemas in `src/khtn/domain/lesson_contracts.py` matching JSON contracts; add canonical NFC serialization, complete reference checks and explicit field diagnostics without coercing JSON booleans/strings to integers.
- [ ] T008 [P] [US1] Add fail-first invariants in `tests/unit/test_lesson_pedagogy.py`:5E/Gagné coverage, four cognitive demands, distinct tiers, meaningful aids, safe equipment, group counts including1/2/5/30/32/60, outside-class exclusion and all45/90 boundaries.
- [ ] T009 [US1] Implement `src/khtn/domain/pedagogy_engine.py`:5E/Gagné stages, activity pattern validation, scaffold/dual-code/worked-example/retrieval rules, role allocation, equipment sums and semantic gates with exact errors.
- [ ] T010 [US1] Implement `src/khtn/domain/lesson_planner.py`:immutable revision aggregate, current/shell list queries, ownership/review actions, revision-based review and clone/archive, source staleness checks; no student evidence writes.

### US2 — editing and rebalance

- [ ] T011 [P] [US2] Add fail-first tests in `tests/unit/test_lesson_editing.py` for5/15/9/9/7 rebalance, tie ordering, all-locked/impossible minima,90-minute period split, outside-class exclusion, pattern replacement, invalid precedence, reset dependencies and no-op revision behavior.
- [ ] T012 [US2] Implement revision editing and rebalance in `src/khtn/domain/lesson_editor.py`; recompute server-side after preview, whole-block replacement, full PUT validation and dependency-aware resets; preserve historical reviews.

## Phase 3: API and outbox by story

### US1 — durable end-to-end generation

- [ ] T013 [P] [US1] Create fail-first raw-HTTP tests in `tests/integration/test_lesson_api.py`:every endpoint/type/header/error/replay/status, actor/class/purpose permission, public/own/review visibility, source diagnostics, query/count/order/pagination, catalog→selection and reference closure.
- [ ] T014 [P] [US1] Create fail-first process/concurrency tests in `tests/integration/test_lesson_worker.py`:lost response, crashes before/after commit, cancellation/deadline/revocation races, five-attempt exhaustion, stale lease, receipt replay after revoke, retention410 and provider usage/admission.
- [ ] T015 [US1] Implement transaction orchestration in `src/khtn/application/lesson_plans.py`:authorize-before-replay, lock order, atomic shell/input/outbox/audit, checkpoint hashing, state transitions and exact response shape.
- [ ] T016 [US1] Implement typed lesson routes in `src/khtn/api/lesson_plans.py`; register in `src/khtn/main.py`, namespace403 translation, body-size/strict-header checks, curriculum/list/detail/revision/review and job routes; preserve existing namespace behavior.
- [ ] T017 [US1] Implement provider/semantic verifier adapter in `src/khtn/application/lesson_provider.py`:temperature0.0 capability test, no tools/remote fetch, bounded untrusted notes, exact packet/candidate hash, saved generation checkpoint, separate verifier verdict, durable per-call usage and explicit refusal/timeout handling.
- [ ] T018 [US1] Add `src/khtn/application/lesson_worker.py` plus explicit `--lessons` dispatch in `src/khtn/worker.py`; preserve default EXPORT behavior, lease120s, call45s, deadline300s, max5 attempts, tenant admission2-running/10-pending/100daily calls and bounded sweeper/purge.
- [ ] T019 [US1] Create seeded raw-source runtime fixture in `scripts/lesson_fixtures.py` and an owned TLS provider fixture in `scripts/lesson_provider_fixture.py`; label as synthetic, record sent packet, positive and corrupt claims/tiers/equations, and keep app/DB/worker real.

### US2 — edit transaction integration

- [ ] T020 [US2] Add fail-first concurrent HTTP editor tests in `tests/integration/test_lesson_editing.py`; wire edit/validate/rebalance routes in `src/khtn/api/lesson_plans.py` and application transaction handler to T012, including409 stale writer, rejection-resubmit exception and unchanged unrelated plan.

## Phase 4: UI and export by story

### US1 — independently usable MVP

- [ ] T021 [US1] Create fail-first browser rehearsal `scripts/rehearse_lesson_browser.py --local --story US1` with generated fixture inputs, two authorized identities, create→poll→readback→source/tier expansion→submit→review plus26-row search/filter/sort/page and late class/session responses.
- [ ] T022 [US1] Implement `web/lesson-plans.html`, `web/lesson-plans.js`, `web/lesson-plans.css` and navigation/static allowlist entries in `web/index.html` and `src/khtn/main.py`; provide Vietnamese draft/review/error controls, authority-aware catalog, no raw HTML, request-sequence fencing and current/historical/stale labels.
- [ ] T023 [US1] Execute `scripts/rehearse_lesson_browser.py --local --story US1 --external-fixture` with real app/DB/worker/TLS test double; save browser action/request/readback/screenshot/console, exact18-card output, independent review and control tenant; execute T013/T014 suites and preserve rejection evidence.

### US2 — adaptable editor

- [ ] T024 [US2] Extend fail-first browser rehearsal `scripts/rehearse_lesson_browser.py --local --story US2` for keyboard reorder, POE swap,5/15/9/9/7 save/readback, stale writer, equipment clear and90-minute two-period plan.
- [ ] T025 [US2] Implement editor/pattern/lock/rebalance/reset UI in `web/lesson-plans.js` and `web/lesson-plans.css`; preview then explicit save, retain valid draft on422/409, clear concept/class dependencies, and rerender all sibling preview/tier/source cards from authoritative revision.
- [ ] T026 [US2] Run T011/T020 and the real US2 browser rehearsal; capture exact changed revision/minutes/pattern and unchanged historical approved revision/control in `evidence/<new-run-id>/editing/`.

### US3 — portable documents, teaching sheet and assessment

- [ ] T027 [P] [US3] Create fail-first export projection/schema/format tests in `tests/unit/test_lesson_export.py` and `tests/integration/test_lesson_export.py`:10-document boundary corpus, exact headings/IDs/prompts/totals/source refs, draft labels, frozen revision, revoked/expired download, actual worker and independent DOCX/PDF parsing.
- [ ] T028 [US3] Add pinned DOCX/PDF runtime dependencies/fonts in `pyproject.toml`/`uv.lock` and implement `src/khtn/rendering/lesson_plan.py` plus `src/khtn/application/lesson_exports.py`; reviewed profile mapping, sandboxed no-network rendering, byte hashes,72h file expiry, atomic manifest and LESSON_EXPORT dispatch.
- [ ] T029 [US3] Add export buttons and teaching mode to `web/lesson-plans.js`:selected revision, download, role/tier cards, start/pause/resume/next using monotonic elapsed time, pause on reload, visible cues and print layout.
- [ ] T030 [P] [US3] Create fail-first001 integration tests in `tests/integration/test_lesson_assessment_links.py`:missing023 capability409, authorized active question/rubric picker, foreign/archived/mismatched rubric denial, frozen prompt hash after001 edit, clear link and zero scoring/mastery writes.
- [ ] T031 [US3] Implement optional `src/khtn/persistence/migrations/025_lesson_assessment_links.sql` and `src/khtn/application/lesson_assessments.py`; add explicit001 capability migration dependency, composite identity and immutable snapshot, authorized picker/link endpoints and pinned question/rubric read adapter in001 authoring module; coordinate its compatibility tests.
- [ ] T032 [US3] Implement assessment picker/handoff in `web/lesson-plans.js` and feature001 question-authoring page; when001 absent, disable with actionable explanation and preserve server409. Do not implement scoring inside lesson code.
- [ ] T033 [US3] Add and execute `scripts/rehearse_lesson_browser.py --local --story US3` with real export worker, each downloaded DOCX/PDF parsed and rendered for visual inspection; exercise teaching controls and independently authenticated assessment handoff; save manifests/control/revocation/expiry proof.

## Phase 5: End-to-end qualification and integration gates

- [ ] T034 Create and run `scripts/rehearse_lesson_recovery.py --local` covering all TL-01–TL-06 with owned subprocess crashes, queued deadlines, response loss, concurrent cancellation, source/permission revocation and expiry; retain exact one-result/zero-leak counts and cleanup.
- [ ] T035 Run `scripts/rehearse_lesson_accessibility.py --local` for all C01–C10 controls at390px/200% zoom/keyboard and teaching clock pause/reload/logout; record accessible names/focus order, screenshots and visual-only cue control.
- [ ] T036 Create and run `scripts/benchmark_lesson_plans.py --local` with the NFR-001 manifest,100 generation/export requests,20 metadata sessions and concurrency2; record p95, failures/timeouts/unknown usage and environment/provider limitations separately.
- [ ] T037 Author and run `scripts/evaluate_lesson_quality.py --manifest PATH --require-reviewed` on30 independent subject-reviewed lessons and10 export boundary fixtures, then a10-adult-teacher task study via `docs/implementation/lesson-plan-study.md`; reject synthetic/unreviewed/expired manifests and preserve all failures. Real provider and school profile authorization are required for release claims.
- [ ] T038 Bind O01 onward and adjacent shared-component routes in `feature_list.json` and `docs/general_harness/harness.md` with owners, fresh commands, mutant assertions, receipts and artifact sets; create no completed route until its real checks exist. Preserve all existing acceptance flags and external blockers.
- [ ] T039 Execute new lesson route and affected E03/E05/E07/E11/E12 (E21 only if shared admission/provider code changes) via `scripts/verify_mvc.py`; record exact selected/executed artifact sets, current hashes and all required phases in `evidence/<new-run-id>/run.json`; no ignored skips/failures.
- [ ] T040 Reconcile every obligation and contract against final code, run feature-local `tools/validate_pack.py`, refresh `specs/002-lesson-plan-generator/agent-context.md`, and record reviewer decision in `checklists/requirements.md`; keep product acceptance blocked for any unexecuted evaluator, failed outcome, missing authorization or live qualification.

## Dependencies and independent delivery

Foundation T001→T002→T003→T004. Then US1 T005→T006→T007→T009→T010→T015→T016→T017→T018→T019→T022→T023, with T008 beforeT009 and T013/T014/T021 bound before their implementations. US1 MVP endsT023; no001 or DOCX/PDF required. UI read-only teaching sheet preview is available in US1; interactive timers and exports are US3.

US2 builds on the revision/API foundation: T011→T012→T020→T024→T025→T026. US3 export T027→T028→T029→T033; assessment T030→T031→T032→T033 requires001. Export/teaching can be tested without001, but US3 is not fully complete until the handoff works. Final T034–T040 close cross-cutting gates; they never substitute for story proof.

Parallel examples: afterT004, source testsT005 and pedagogy testsT008 use separate files; after contracts stabilize, API testsT013 and worker testsT014 are independent. AfterUS1, export testsT027 and assessment testsT030 can run in separate files/databases. Never parallelize tasks editing the same router/web file without explicit ownership. `[P]` means available parallel work, not permission to bypass prerequisites.

## PRE upgrade phases (T041–T055; additive, mandatory for the upgraded feature)

These tasks extend US1/US2/US3 rather than replacing T001–T040. The original manual fixture and v1 contract tests remain controls. Perform PRE design/schema/DB/domain tasks before finishing the corresponding original API/UI stages. Source research is already documented; T041 refreshes it for the implementation manifest and binds evaluator fixtures. Product tests are still unexecuted.

### PRE Phase A: Research bindings, contracts and profile storage

- [ ] T041 [US1] Refresh research provenance, conditional learning-science rules and PRE-B01–B06 competitor protocol in `specs/002-lesson-plan-generator/research.md`; bind `examples/pre-policy-v1.json` and `examples/pre-vectors.json` to reviewed annotations; all competitor outcomes remain NOT_RUN until recorded execution.
- [ ] T042 [US1] Add fail-first contract/backward-compatibility tests in `tests/unit/test_pre_contracts.py` for all new context/advice/V2 definitions, exact original v1 requests/responses, concept-only resolution types, null/unknown fields, metadata mismatch and unavailable fallback; implement strict models in `src/khtn/domain/lesson_contracts.py` matching the pack.
- [ ] T043 [US1] Add fail-first real PostgreSQL tests in `tests/integration/test_pre_schema.py` and implement `src/khtn/persistence/migrations/026_pedagogical_recommendations.sql`: tenant/class composite FKs, immutable profile/recommendation revisions, current head, 900s card/30day profile limits, legacy-null columns and V2 metadata bindings; test base024→026 without025.
- [ ] T044 [US1] Implement `src/khtn/domain/classroom_context.py` and PRE curriculum annotation admission in `src/khtn/domain/lesson_curriculum.py`; explicit admin/class grant, school-template snapshot provenance, complete resources/seat blocks, profile validity, class-summary privacy, override reductions/reset rules and publication/revocation; no fabricated school capabilities.

### PRE Phase B: Deterministic advisor and real handoffs

- [ ] T045 [P] [US1] Implement fail-first rules in `tests/unit/test_pedagogy_advisor.py`: fixed/full/no-equipment conditions, all N1–60/row/bench partitions, exact vectors/ties/scores, kit concurrency, Jigsaw expert/home completeness, quiet/attention adaptations, source suitability, role rotation/accountability and recomputed/unavailable fallback; compare independent oracles, not function output copied as expected data.
- [ ] T046 [US1] Implement `src/khtn/domain/pedagogy_advisor.py` with pinned catalog6, hard pruning before utility, integer35/30/20/15 scoring, stable ties, deterministic solver and exactly2 context/principle-grounded Vietnamese rationale templates; preserve unknown expertise and forbid model-authored policy/math.
- [ ] T047 [P] [US1] Implement fail-first raw-HTTP/concurrency tests in `tests/integration/test_pedagogical_recommendations.py`: admin→teacher default handoff, concept-only missing/ambiguous defaults, profile revoke/stale/expiry races, override reset, owner/tenant IDOR, source completeness, immutable selected/fallback context, idempotent switch, job publication fences and legacy compatibility.
- [ ] T048 [US1] Implement `src/khtn/application/pedagogical_recommendations.py` and `src/khtn/api/pedagogical_recommendations.py`; register v2 profile/advice/generation/versioned reads, current-profile/source/policy checks, source→profile→command→job lock ordering, immutable metadata and PRE worker publication in `src/khtn/application/lesson_worker.py`; no provider call for recommendation.

### PRE Phase C: Express context, fallback and sibling projections

- [ ] T049 [US2] Add fail-first browser scenarios to `scripts/rehearse_pre_browser.py --local`:3chips/movable-default badge, admin/teacher sessions, concept/card/grouping/why, stale response switching, override clear, unavailable/valid PlanB, exact changed materials/roles/time/revision and original control; include keyboard/390px/200% zoom.
- [ ] T050 [US2] Implement Express Context, instantaneous recommendation/rationale drawer, feasible override reason, PlanA/PlanB generation/switch and profile management in `web/lesson-plans.js`, `web/lesson-plans.html` and `web/lesson-plans.css`; actions disabled while pending/stale,150ms debounce and no hidden context escalation.
- [ ] T051 [P] [US3] Add fail-first projection/compatibility tests in `tests/integration/test_pre_projection.py`: selected advice survives edit/review/clone/versioned list/detail/teaching/DOCX/PDF, failed replacement keeps old revision, v1 remains parseable, incompatible assessment link rejected, historical profile change never rewrites hashes.
- [ ] T052 [US3] Extend `src/khtn/application/lesson_exports.py`, `src/khtn/rendering/lesson_plan.py`, `src/khtn/application/lesson_assessments.py` and `web/lesson-plans.js` to preserve V2 selected-method/context/rationale/override metadata, revalidate physical use, regenerate actor-owned advice on clone, and retain v1 render/read behavior without fake backfill.

### PRE Phase D: Demonstration and qualification

- [ ] T053 Run `scripts/rehearse_pre_browser.py --local` plus T042/T043/T045/T047/T051 suites with owned real app/DB/worker and optional TLS model fixture; parse both export formats and capture profile-publication→teacher-use→card→PlanB→worker→newrevision→artifact/control, exact source/hash manifests and all rejection evidence in `evidence/<new-run-id>/pre/`.
- [ ] T054 Implement and execute `scripts/benchmark_pedagogy_advisor.py --local` and `scripts/evaluate_pre_recommendations.py --manifest PATH --require-reviewed` for200ms p95/400ms p99 server,500ms card budget,1000requests/20sessions/2tenants and adversarial/paired contexts; independently review rule utility and teacher effort, execute PRE-B01–B06 fairly when access exists, retain NOT_TESTABLE separately from failures and no unsupported competitor claims.
- [ ] T055 Bind every PRE obligation/selector/consumer in `feature_list.json` and `docs/general_harness/harness.md`; run affected original routes, full feature validators and required real checks, refresh `specs/002-lesson-plan-generator/agent-context.md` and `checklists/requirements.md`, and record current rejection evidence. No feature acceptance until T053/T054 and existing mandatory gates are complete.

PRE dependency order: T041→T042→T043→T044; T045→T046; both chains→T047→T048→T049→T050; T051→T052; all→T053→T054→T055. T045 can run independently alongside T043 after schemas/rules are frozen; T047 tests must be bound before T048 product code. T048 integrates with original T015–T019; T050 extends T022/T025; T052 extends T028–T032. US1 upgraded MVP requires T048 plus Express Context part of T050 and its T053 proof; PlanB replacement is US2; export/assessment projection is US3. Do not defer core PRE verification to optional polish.

## Expert-calibration, rationale and data-governance phases (T056–T066; additive, mandatory for Amendment 2)

These tasks realize Amendment 2 (see `plan.md`): expert-elicited `pre-policy-v2` (no learned or model-authored weights), a verifier-grounded L3 rationale, passive override telemetry, an evidence gate for any learned L2, and program scope containment. They extend T041–T055; O01–O95 remain in force, with O93 restated as expert-elicited rather than "uncalibrated." All product evidence remains unexecuted.

### Amendment 2 Phase A: Expert-calibrated policy

- [ ] T056 [US1] Add the `pre-policy-v2` provenance contract (panel, method, date, raw pairwise matrices, `CR`, aggregation, dissent, hashes, `EXPERT_ELICITED_POLICY_V2`) in `specs/002-lesson-plan-generator/contracts/` and strict models in `src/khtn/domain/lesson_contracts.py`; no learned or model-authored weight field exists.
- [ ] T057 [P] [US1] Add fail-first tests in `tests/unit/test_pedagogy_advisor.py`: `test_expert_policy_provenance` (O96) and `test_policy_invariants` (O97) for `CR<0.10`, recorded dissent, integer/versioned weights, `w_M≥w_E`, ICL monotonicity, feasibility-never-compensated and stable ties; recompute and assert every frozen vector in `examples/pre-vectors.json`.
- [ ] T058 [US1] Implement `pre-policy-v2` loading and binding in `src/khtn/domain/pedagogy_advisor.py` (policy hash stored with each recommendation; stored immutable scores never mutate on policy change); keep `pre_reference.py` as the design oracle and regenerate `validate_pre.py`/`build_pre_examples.py` under v2.

### Amendment 2 Phase B: Verified AI rationale

- [ ] T059 [P] [US1] Add fail-first tests in `tests/unit/test_pedagogy_advisor.py::test_rationale_faithfulness` (O98): each of the two reasons must map to a computed factor/context/principle; invented citations and efficacy probabilities rejected; deterministic template fallback when no model is available.
- [ ] T060 [US1] Implement a bounded L3 rationale service (application layer) plus verifier in `src/khtn/application/`/`src/khtn/domain/` that consumes the computed factor contributions, prune codes and principle IDs and emits exactly two grounded Vietnamese reasons; the model cannot author scores, constraints, citations or recommendation provenance. No network call on the advice path when the deterministic fallback is active.

### Amendment 2 Phase C: Data governance and scope containment

- [ ] T061 [US1] Add fail-first tests in `tests/integration/test_pedagogical_recommendations.py::test_override_telemetry` (O99) and implement content-free selected/fallback/override telemetry with the declared reason; ensure no child text/profiles and no advice block when a teacher does not label.
- [ ] T062 [US1] Add `tests/unit/test_pre_contracts.py::test_learning_gate` (O100) and implement the learned-L2 evidence gate: refuse training/reflection without the override-volume threshold and an independent time-split holdout; reject public/derived transfer; permit promotion only through `governance/acceptance.py` and `ml/promotion_registry.py`; expert policy remains the default.
- [ ] T063 [US1] Add `tests/integration/test_application_boundary.py::test_scope_containment` (O101): no runtime model-scoring path, `library/**`/sibling specs cannot write learner evidence, and no auto-grading/65%/85% language appears on any surface. Add the corresponding static/AST boundary check.

### Amendment 2 Phase D: Qualification

- [ ] T064 [US3] Extend `scripts/benchmark_pedagogy_advisor.py` and a calibration sensitivity report for `pre-policy-v2` (OAT/Sobol-lite), asserting advisor latency `<5ms` pure-function, server p95≤200ms/p99≤400ms and card≤500ms remain unchanged under the new weights.
- [ ] T065 [US3] Execute T057/T059/T061/T062/T063 plus T041–T055 suites with owned real app/DB/worker and optional TLS model fixture; record panel/provenance artifacts, the AHP matrices, dissent, CR and all rejection evidence under `evidence/<new-run-id>/amendment-2/`; run `tools/validate_pack.py`, refresh `agent-context.md` and `checklists/requirements.md`.
- [ ] T066 [US3] Bind O96–O101 in `feature_list.json` and `docs/general_harness/harness.md` with owners, fresh commands, mutant assertions and receipts; keep the product blocked until every new evaluator and the earlier mandatory gates have real execution evidence.

Amendment 2 dependency order: T056→T057→T058; T059→T060; T061→T062→T063; all→T064→T065→T066. T058 depends on T041/T046 (PRE advisor); T060 integrates with T046/T048; T063 may extend T013/T030 boundary tests. No learned L2 code is written before T062's gate exists; a passing synthetic suite or local demo is not evidence of instructional effect or time savings.
