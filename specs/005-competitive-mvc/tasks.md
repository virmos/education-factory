> **Active remediation planning overlay (2026-09-14):** Current next work is [remediation/plan.md](remediation/plan.md) and [remediation/tasks.md](remediation/tasks.md). Prior implementation/checklist history is retained, but previous LOCAL acceptance is insufficient for renewed readiness until [the reopening map](remediation/reopen-map.json) and real-boundary requalification are completed. This planning update makes no product fix or runtime qualification claim.

# Tasks: Competitive MVC

Implementation complete for the local synthetic scope. All 108 tasks are checked; every checked box has an executed receipt under `evidence/competitive-mvc/codex-competitive-mvc-impl-20260913/`. A checked box records implementation, never authentic qualification, competitive superiority or MVC acceptance: CM25 and CM28–CM33 remain `BLOCKED_EXTERNAL` (no comparator, school, vendor, legal or teacher evidence exists). Each obligation has evaluator → implementation → verification tasks. External work is not fabricated or silently skipped. Independent verification is recorded in `final.json` and the run's challenge notes.

## Foundation

- [x] T001 Capture current source/fixtures/routes/dependencies and parent004 inventory in `evidence/competitive-mvc/<run>/startup.json`; preserve dirty/untracked files.
- [x] T002 Define actor/scope/claim policy and lock local original synthetic fixture manifest in `specs/005-competitive-mvc/contracts/interfaces.md`; depends on T001.
- [x] T003 Install fail-closed proposed runner skeleton in `scripts/verify_competitive_mvc.py` with missing-command/missing-child negative controls; depends on T002.

## CM01 — Evidence scope and AI labels

- [x] T004 [US1] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm01` for every child in `scenario-variants.json`; exact oracle: An executed synthetic browser check may be AI_VERIFIED with actor and hashes; the same receipt cannot satisfy HUMAN or EXTERNAL_AUTHORIZED evidence. Depends on T003.
- [x] T005 [US1] Implement evidence scope and ai labels in `src/khtn/governance/ai_evidence.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T004.
- [x] T006 [US1] Execute `tests/integration/test_competitive_mvc.py::test_cm01` and bind `CM01` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM01.json`, including all children and unchanged control. Depends on T005; missing environment/command is BLOCKED, not a skipped pass.

## CM26 — Independent AI critic panel

- [x] T079 [US6] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm26` for every child in `scenario-variants.json`; exact oracle: Builder cannot approve its own output; critics retain raw blind reviews/disagreements; fixture agents cannot mutate sealed challenge or promote human status. Depends on T006.
- [x] T080 [US6] Implement independent ai critic panel in `scripts/run_ai_review_panel.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T079.
- [x] T081 [US6] Execute `tests/integration/test_competitive_mvc.py::test_cm26` and bind `CM26` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM26.json`, including all children and unchanged control. Depends on T080; missing environment/command is BLOCKED, not a skipped pass.

## CM02 — Scoring evaluator repair

- [x] T007 [US1] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm02` for every child in `scenario-variants.json`; exact oracle: O21 requires the exact eligible schema/status and finite ordered intervals; INVALID or missing status rejects IMPROVEMENT_POLICY_INVALID. Depends on T006.
- [x] T008 [US1] Implement scoring evaluator repair in `scripts/compare_scoring_candidates.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T007.
- [x] T009 [US1] Execute `tests/integration/test_competitive_mvc.py::test_cm02` and bind `CM02` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM02.json`, including all children and unchanged control. Depends on T008; missing environment/command is BLOCKED, not a skipped pass.

## CM03 — Authentic runtime workloads

- [x] T010 [US1] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm03` for every child in `scenario-variants.json`; exact oracle: One attempt or no warm samples cannot qualify; NaN rejects ATTEMPT_RECORD_INVALID; actual clause/criteria/concurrency inventory and all outcomes match a frozen load manifest. Depends on T009.
- [x] T011 [US1] Implement authentic runtime workloads in `scripts/benchmark_scoring_runtime.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T010.
- [x] T012 [US1] Execute `tests/integration/test_competitive_mvc.py::test_cm03` and bind `CM03` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM03.json`, including all children and unchanged control. Depends on T011; missing environment/command is BLOCKED, not a skipped pass.

## CM04 — Data admission and model qualification tooling

- [x] T013 [US1] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm04` for every child in `scenario-variants.json`; exact oracle: Disallowed purpose rejects before inference; source family overlaps reject; synthetic origin survives downstream comparison; feature004 O01–O22 controls are inherited. Depends on T012.
- [x] T014 [US1] Implement data admission and model qualification tooling in `scripts/build_scoring_evaluation.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T013.
- [x] T015 [US1] Execute `tests/integration/test_competitive_mvc.py::test_cm04` and bind `CM04` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM04.json`, including all children and unchanged control. Depends on T014; missing environment/command is BLOCKED, not a skipped pass.

## CM05 — Source ingestion and assessment bridge

- [x] T016 [US2] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm05` for every child in `scenario-variants.json`; exact oracle: One selected library revision creates one assessment question with identical source/rubric identity; repeated import reuses it; withdrawn source blocks new use. Depends on T015.
- [x] T017 [US2] Implement source ingestion and assessment bridge in `src/khtn/application/library_assessments.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T016.
- [x] T018 [US2] Execute `tests/integration/test_competitive_mvc.py::test_cm05` and bind `CM05` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM05.json`, including all children and unchanged control. Depends on T017; missing environment/command is BLOCKED, not a skipped pass.

## CM06 — Effective search and metadata

- [x] T019 [US2] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm06` for every child in `scenario-variants.json`; exact oracle: 41 matching resources paginate as 40 plus 1 with exact total; accent/grade/subject/status filters and sort reflect saved metadata. Depends on T018.
- [x] T020 [US2] Implement effective search and metadata in `src/khtn/api/library.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T019.
- [x] T021 [US2] Execute `tests/integration/test_competitive_mvc.py::test_cm06` and bind `CM06` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM06.json`, including all children and unchanged control. Depends on T020; missing environment/command is BLOCKED, not a skipped pass.

## CM07 — Source-grounded lesson planning

- [x] T022 [US2] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm07` for every child in `scenario-variants.json`; exact oracle: A 45-minute plan totals 45 minutes and retains selected objective/source/assessment revisions in editor and DOCX. Depends on T021.
- [x] T023 [US2] Implement source-grounded lesson planning in `src/khtn/domain/lesson_planner.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T022.
- [x] T024 [US2] Execute `tests/integration/test_competitive_mvc.py::test_cm07` and bind `CM07` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM07.json`, including all children and unchanged control. Depends on T023; missing environment/command is BLOCKED, not a skipped pass.

## CM08 — Question bank and blueprint

- [x] T025 [US2] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm08` for every child in `scenario-variants.json`; exact oracle: A 20-item blueprint produces exact 5/5/10 cell counts and declared item types or INCOMPLETE with missing cells. Depends on T024.
- [x] T026 [US2] Implement question bank and blueprint in `src/khtn/api/questions.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T025.
- [x] T027 [US2] Execute `tests/integration/test_competitive_mvc.py::test_cm08` and bind `CM08` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM08.json`, including all children and unchanged control. Depends on T026; missing environment/command is BLOCKED, not a skipped pass.

## CM09 — Structured rubric and answer key

- [x] T028 [US2] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm09` for every child in `scenario-variants.json`; exact oracle: Criterion maximum ticks sum to assessment maximum; 2 of 4 equal components at maximum 200 is 100; learner artifact never contains key. Depends on T027.
- [x] T029 [US2] Implement structured rubric and answer key in `src/khtn/domain/assessment_authoring.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T028.
- [x] T030 [US2] Execute `tests/integration/test_competitive_mvc.py::test_cm09` and bind `CM09` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM09.json`, including all children and unchanged control. Depends on T029; missing environment/command is BLOCKED, not a skipped pass.

## CM10 — Class feedback and batch review

- [x] T031 [US3] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm10` for every child in `scenario-variants.json`; exact oracle: Every learner receives feedback tied to their own response; mixed batch results list exact success/failure IDs and never approve invalid rows. Depends on T030.
- [x] T032 [US3] Implement class feedback and batch review in `src/khtn/domain/evaluation_review.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T031.
- [x] T033 [US3] Execute `tests/integration/test_competitive_mvc.py::test_cm10` and bind `CM10` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM10.json`, including all children and unchanged control. Depends on T032; missing environment/command is BLOCKED, not a skipped pass.

## CM11 — Digital assignment and response lifecycle

- [x] T034 [US3] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm11` for every child in `scenario-variants.json`; exact oracle: All 20 items have persisted status; lost-response retry returns same submission; account switch clears actor-scoped drafts; actual duration replaces constant 30. Depends on T033.
- [x] T035 [US3] Implement digital assignment and response lifecycle in `src/khtn/domain/student_submissions.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T034.
- [x] T036 [US3] Execute `tests/integration/test_competitive_mvc.py::test_cm11` and bind `CM11` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM11.json`, including all children and unchanged control. Depends on T035; missing environment/command is BLOCKED, not a skipped pass.

## CM12 — Paper OMR and OCR review

- [x] T037 [US3] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm12` for every child in `scenario-variants.json`; exact oracle: Unsupported template, missing page, ambiguous learner or uncertain symbol yields NEEDS_REVIEW; corrected transcription retains raw hash and enters normal scoring once. Depends on T036.
- [x] T038 [US3] Implement paper omr and ocr review in `src/khtn/application/paper_assessments.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T037.
- [x] T039 [US3] Execute `tests/integration/test_competitive_mvc.py::test_cm12` and bind `CM12` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM12.json`, including all children and unchanged control. Depends on T038; missing environment/command is BLOCKED, not a skipped pass.

## CM13 — Teacher authority and criterion editor

- [x] T040 [US3] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm13` for every child in `scenario-variants.json`; exact oracle: MODEL_DRAFT is visibly pending; teacher confirms exact criterion ticks; divergent total returns 422 with zero writes; foreign/nonmember action returns 403. Depends on T039.
- [x] T041 [US3] Implement teacher authority and criterion editor in `web/teacher_review.js` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T040.
- [x] T042 [US3] Execute `tests/integration/test_competitive_mvc.py::test_cm13` and bind `CM13` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM13.json`, including all children and unchanged control. Depends on T041; missing environment/command is BLOCKED, not a skipped pass.

## CM14 — Correction retraction and execution lineage

- [x] T043 [US3] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm14` for every child in `scenario-variants.json`; exact oracle: Correction/retraction append one immutable event; stale revision returns 409; actual projection replay reaches one watermark; legacy rows remain LEGACY_UNBOUND. Depends on T042.
- [x] T044 [US3] Implement correction retraction and execution lineage in `src/khtn/domain/evidence_events.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T043.
- [x] T045 [US3] Execute `tests/integration/test_competitive_mvc.py::test_cm14` and bind `CM14` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM14.json`, including all children and unchanged control. Depends on T044; missing environment/command is BLOCKED, not a skipped pass.

## CM15 — Differentiated instructional variants

- [x] T046 [US4] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm15` for every child in `scenario-variants.json`; exact oracle: Easy/standard/stretch versions preserve objective and source revision; unknown mastery asks for evidence; teacher previews/assigns selected version. Depends on T045.
- [x] T047 [US4] Implement differentiated instructional variants in `src/khtn/domain/pedagogical_recommendations.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T046.
- [x] T048 [US4] Execute `tests/integration/test_competitive_mvc.py::test_cm15` and bind `CM15` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM15.json`, including all children and unchanged control. Depends on T047; missing environment/command is BLOCKED, not a skipped pass.

## CM16 — Class longitudinal and competency analytics

- [x] T049 [US4] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm16` for every child in `scenario-variants.json`; exact oracle: Only approved current eligible evidence contributes; correction affects current view while historical snapshot stays pinned; all filters/counts/pages agree. Depends on T048.
- [x] T050 [US4] Implement class longitudinal and competency analytics in `src/khtn/domain/aggregate_snapshot.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T049.
- [x] T051 [US4] Execute `tests/integration/test_competitive_mvc.py::test_cm16` and bind `CM16` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM16.json`, including all children and unchanged control. Depends on T050; missing environment/command is BLOCKED, not a skipped pass.

## CM17 — Reports and feedback artifacts

- [x] T052 [US4] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm17` for every child in `scenario-variants.json`; exact oracle: Actual worker CSV/XLSX and bulk feedback artifact match approved learner IDs/ticks/revisions; each format is independently parsed. Depends on T051.
- [x] T053 [US4] Implement reports and feedback artifacts in `src/khtn/application/exports.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T052.
- [x] T054 [US4] Execute `tests/integration/test_competitive_mvc.py::test_cm17` and bind `CM17` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM17.json`, including all children and unchanged control. Depends on T053; missing environment/command is BLOCKED, not a skipped pass.

## CM18 — Resource collaboration and shared libraries

- [x] T055 [US4] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm18` for every child in `scenario-variants.json`; exact oracle: Share/copy retains owner/version/source; revoking access blocks subsequent fetch; sharing resource grants no learner-data permission. Depends on T054.
- [x] T056 [US4] Implement resource collaboration and shared libraries in `src/khtn/api/library.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T055.
- [x] T057 [US4] Execute `tests/integration/test_competitive_mvc.py::test_cm18` and bind `CM18` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM18.json`, including all children and unchanged control. Depends on T056; missing environment/command is BLOCKED, not a skipped pass.

## CM19 — Supported LMS and gradebook synchronization

- [x] T058 [US4] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm19` for every child in `scenario-variants.json`; exact oracle: Supported adapter publishes approved revision with stable key; timeout-after-commit reconciles destination readback once; fixture receipt stays SYNTHETIC. Depends on T057.
- [x] T059 [US4] Implement supported lms and gradebook synchronization in `src/khtn/application/vendor.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T058.
- [x] T060 [US4] Execute `tests/integration/test_competitive_mvc.py::test_cm19` and bind `CM19` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM19.json`, including all children and unchanged control. Depends on T059; missing environment/command is BLOCKED, not a skipped pass.

## CM20 — Identity and tenant administration

- [x] T061 [US5] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm20` for every child in `scenario-variants.json`; exact oracle: Every list/detail/mutate/poll/export enforces tenant/class/actor; role revocation fences pending writes; real production identity is separately qualified. Depends on T060.
- [x] T062 [US5] Implement identity and tenant administration in `src/khtn/governance/authorization.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T061.
- [x] T063 [US5] Execute `tests/integration/test_competitive_mvc.py::test_cm20` and bind `CM20` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM20.json`, including all children and unchanged control. Depends on T062; missing environment/command is BLOCKED, not a skipped pass.

## CM21 — Privacy retention and rights inventory

- [x] T064 [US5] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm21` for every child in `scenario-variants.json`; exact oracle: Purpose/recipient rights are source-specific; deletion removes scoped objects/caches while retaining allowed audit metadata; expiry blocks future use. Depends on T063.
- [x] T065 [US5] Implement privacy retention and rights inventory in `src/khtn/library/retention.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T064.
- [x] T066 [US5] Execute `tests/integration/test_competitive_mvc.py::test_cm21` and bind `CM21` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM21.json`, including all children and unchanged control. Depends on T065; missing environment/command is BLOCKED, not a skipped pass.

## CM22 — Durable worker recovery

- [x] T067 [US5] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm22` for every child in `scenario-variants.json`; exact oracle: Committed outbox survives process kill; lease fencing prevents old worker publication; duplicate delivery produces one domain mutation. Depends on T066.
- [x] T068 [US5] Implement durable worker recovery in `src/khtn/persistence/jobs.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T067.
- [x] T069 [US5] Execute `tests/integration/test_competitive_mvc.py::test_cm22` and bind `CM22` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM22.json`, including all children and unchanged control. Depends on T068; missing environment/command is BLOCKED, not a skipped pass.

## CM23 — Accessibility and honest teacher UX

- [x] T070 [US5] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm23` for every child in `scenario-variants.json`; exact oracle: 390px and 200% zoom retain controls; keyboard completes all critical tasks; states and errors are visible; account switch cancels late responses. Depends on T069.
- [x] T071 [US5] Implement accessibility and honest teacher ux in `web/workspace.js` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T070.
- [x] T072 [US5] Execute `tests/integration/test_competitive_mvc.py::test_cm23` and bind `CM23` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM23.json`, including all children and unchanged control. Depends on T071; missing environment/command is BLOCKED, not a skipped pass.

## CM24 — Usage budgets and usable-output costs

- [x] T073 [US5] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm24` for every child in `scenario-variants.json`; exact oracle: All failed/retried/invalid calls counted; quota denial makes zero provider calls; report per-attempt and per-approved-output costs with nonzero denominators. Depends on T072.
- [x] T074 [US5] Implement usage budgets and usable-output costs in `src/khtn/library/provider.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T073.
- [x] T075 [US5] Execute `tests/integration/test_competitive_mvc.py::test_cm24` and bind `CM24` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM24.json`, including all children and unchanged control. Depends on T074; missing environment/command is BLOCKED, not a skipped pass.

## CM27 — Monitoring rollback and local readiness

- [x] T082 [US5] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm27` for every child in `scenario-variants.json`; exact oracle: O35 stop thresholds deliver a local alert and restore prior artifact/manual path; missing child keeps readiness false. Depends on T075, T081.
- [x] T083 [US5] Implement monitoring rollback and local readiness in `scripts/qualify_competitive_mvc.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T082.
- [x] T084 [US5] Execute `tests/integration/test_competitive_mvc.py::test_cm27` and bind `CM27` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM27.json`, including all children and unchanged control. Depends on T083; missing environment/command is BLOCKED, not a skipped pass.

## CM25 — Competitive paired experiment

- [x] T076 [US6] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm25` for every child in `scenario-variants.json`; exact oracle: Frozen tasks/prompt/version/plan and all attempts produce per-competitor per-feature results; missing comparator is NOT_EXECUTED; synthetic timing is labeled. Depends on T075, T081, T084.
- [x] T077 [US6] Implement competitive paired experiment in `scripts/compare_competitive_workflows.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T076.
- [x] T078 [US6] Execute `tests/integration/test_competitive_mvc.py::test_cm25` and bind `CM25` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM25.json`, including all children and unchanged control. Depends on T077; missing environment/command is BLOCKED, not a skipped pass.

## CM28 — A1 authentic AI acceptance

- [x] T085 [US7] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm28` for every child in `scenario-variants.json`; exact oracle: AI prepares dataset/model dossier, but A1 acceptance needs rights-qualified independently reviewed held-out improvement and actual deployed inference. Depends on T006, T081.
- [x] T086 [US7] Implement a1 authentic ai acceptance in `scripts/verify_acceptance.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T085.
- [x] T087 [US7] Execute `tests/integration/test_competitive_mvc.py::test_cm28` and bind `CM28` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM28.json`, including all children and unchanged control. Depends on T086; requires genuine external input for the school verdict; local AI preparation can finish separately.

## CM29 — A2 instructional effectiveness

- [x] T088 [US7] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm29` for every child in `scenario-variants.json`; exact oracle: AI verifies study tooling and simulated power; actual A2 requires authorized learner outcomes/delayed measurement and positive prespecified result. Depends on T006, T081.
- [x] T089 [US7] Implement a2 instructional effectiveness in `src/khtn/evaluation/studies.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T088.
- [x] T090 [US7] Execute `tests/integration/test_competitive_mvc.py::test_cm29` and bind `CM29` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM29.json`, including all children and unchanged control. Depends on T089; requires genuine external input for the school verdict; local AI preparation can finish separately.

## CM30 — A3 external integration acceptance

- [x] T091 [US7] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm30` for every child in `scenario-variants.json`; exact oracle: AI validates supported adapter mechanics; A3 needs named authorized interface and independently read destination receipt. Depends on T006, T081.
- [x] T092 [US7] Implement a3 external integration acceptance in `integrations/vendor-intake.json` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T091.
- [x] T093 [US7] Execute `tests/integration/test_competitive_mvc.py::test_cm30` and bind `CM30` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM30.json`, including all children and unchanged control. Depends on T092; requires genuine external input for the school verdict; local AI preparation can finish separately.

## CM31 — A4 production security acceptance

- [x] T094 [US7] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm31` for every child in `scenario-variants.json`; exact oracle: Local AI audit is technical evidence; exact deployment and independent assessment/retest with no unresolved critical/high findings remain required. Depends on T006, T081.
- [x] T095 [US7] Implement a4 production security acceptance in `docs/implementation/deployment-security-intake.json` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T094.
- [x] T096 [US7] Execute `tests/integration/test_competitive_mvc.py::test_cm31` and bind `CM31` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM31.json`, including all children and unchanged control. Depends on T095; requires genuine external input for the school verdict; local AI preparation can finish separately.

## CM32 — A5 exact-use authorization

- [x] T097 [US7] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm32` for every child in `scenario-variants.json`; exact oracle: AI prepares applicability/evidence register; existing gate rejects absent/expired school/legal/product authorization for deployment/purpose/cohort. Depends on T006, T081.
- [x] T098 [US7] Implement a5 exact-use authorization in `docs/implementation/legal-operational-intake.json` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T097.
- [x] T099 [US7] Execute `tests/integration/test_competitive_mvc.py::test_cm32` and bind `CM32` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM32.json`, including all children and unchanged control. Depends on T098; requires genuine external input for the school verdict; local AI preparation can finish separately.

## CM33 — A6 teacher net time and quality

- [x] T100 [US7] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm33` for every child in `scenario-variants.json`; exact oracle: Agent timings remain agent data; actual teacher paired tasks include prep/rework/abandonment and ≥30% median recurring comment-time reduction plus positive full-bundle savings. Depends on T006, T081.
- [x] T101 [US7] Implement a6 teacher net time and quality in `src/khtn/evaluation/studies.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T100.
- [x] T102 [US7] Execute `tests/integration/test_competitive_mvc.py::test_cm33` and bind `CM33` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM33.json`, including all children and unchanged control. Depends on T101; requires genuine external input for the school verdict; local AI preparation can finish separately.

## CM34 — Final complete reconciliation

- [x] T103 [US8] Add fail-first and nearest-control cases at `tests/integration/test_competitive_mvc.py::test_cm34` for every child in `scenario-variants.json`; exact oracle: Selected/executed/evidenced IDs and every mandatory child agree on current hashes; local readiness and A1–A6/competitor results remain separate verdicts. Depends on T084.
- [x] T104 [US8] Implement final complete reconciliation in `scripts/qualify_competitive_mvc.py` and mapped sibling consumers from `consumer-research.md`; preserve source identity and negative controls. Depends on T103.
- [x] T105 [US8] Execute `tests/integration/test_competitive_mvc.py::test_cm34` and bind `CM34` in `scripts/verify_competitive_mvc.py`; retain actual boundary evidence at `evidence/competitive-mvc/<run>/CM34.json`, including all children and unchanged control. Depends on T104; missing environment/command is BLOCKED, not a skipped pass.

## Final handoff

- [x] T106 Install affected E01–E30 inherited routes plus explicit feature005 routes in `feature_list.json` and `docs/general_harness/harness.md`; reconcile every CM child and parent004 obligation. Depends on T105.
- [x] T107 Execute every selected mandatory command on the frozen release manifest and independent challenge; publish scope-separated `evidence/competitive-mvc/<run>/final.json`. Depends on T106 and local tasks T001–T075, T079–T084, T103–T105; measured competitor verdict additionally requires T076–T078; school verdict additionally requires T085–T102.
- [x] T108 Refresh `specs/005-competitive-mvc/handoff.md`, `docs/agent-memory/implementation.md`, and exact evidence inventory; no ready claim if a required child failed/missing/stale. Depends on T107.

## Scheduling

Default dependencies deliberately serialize integration to prevent shared-file races. After T006, source UI fixture design, AI rubric review fixtures and security fixture design may be delegated in separate files; before merging, recompute source manifests and execute integration sequentially. Never skip external gates to obtain local readiness: select LOCAL explicitly and emit a separate BLOCKED_EXTERNAL school result. T001–T012 and T079–T081 are complete and receipt-bound; the remaining tasks are unimplemented and are not marked complete.

Task IDs are stable identifiers; execution order above follows dependencies rather than numeric sorting.
