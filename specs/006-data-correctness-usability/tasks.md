# Tasks: data, correctness and usability

**Readiness:** Implemented and machine-verified for the LOCAL synthetic scope under `evidence/data-correctness-usability/final-006/`. Every task below is checked; authentic, competitive and school scopes remain explicitly blocked. Exact parametrized children are mandatory in scenario-variants.json; each evaluator task must implement every child, and every verification task must reject missing/skipped/failed children. Tests/evidence required by the constitution are mandatory. Paths marked new and all feature006 selectors/runner commands are proposals, not installed evaluators. Read plan.md, contracts/interfaces.md and obligations.json first.

## Setup

- [x] T001 Record new implementation run/context and a source/fixture/config/dependency/migration manifest in `evidence/data-correctness-usability/<run>/startup.json`; preserve dirty work and consumed R6.
- [x] T002 Add fail-closed runner `scripts/verify_data_correctness_usability.py` and evaluator module `tests/integration/test_data_correctness_usability.py`; missing bindings must block. Depends on T001.
- [x] T003 Bind proposed obligations to additive routing in `feature_list.json` after checking current E/O/CM/RM identities; preserve inherited commands and external scopes. Depends on T002.

## US1 — Trustworthy evidence and data

Execution follows explicit dependencies and waves, not the order of headings. Independent outcome: the story acceptance cases in spec.md plus all its listed controls.

### Q01 / W0 — Truthful status overlay

- [x] T004 [US1] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_status_overlay`. Scenario: Historical accepted subset plus blocked parent renders both statuses; 34 audited CM entries and 27 LOCAL selections. Reject: Check all tasks and report whole system ready. Nearest control: Fully verified selected local scope can qualify. Depends on T003.
- [x] T005 [US1] Implement through `scripts/qualify_competitive_mvc.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T004.
- [x] T006 [US1] Execute `scripts/verify_data_correctness_usability.py --obligation Q01 --run-id UNIQUE_RUN_ID`; capture CLI scenario/control evidence under `evidence/data-correctness-usability/<run>/Q01/`, separate verifier provenance and fresh manifest. Depends on T005.

### Q02 / W0 — Strict boundary and final-consumer validation

- [x] T007 [US1] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_evidence_consumption`. Scenario: Reject label-only browser trace, manifest bypass, empty ALL profile, minimal forged receipts, changed hashes and sibling artifacts with exact reasons. Reject: Trust boundary.ok or filename instead of validated bytes and correlation. Nearest control: Complete native child-specific run qualifies. Depends on T006.
- [x] T008 [US1] Implement through `scripts/competitive_evidence.py`, `scripts/qualify_competitive_mvc.py`, `scripts/rehearse_competitive_remediation.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T007.
- [x] T009 [US1] Execute `scripts/verify_data_correctness_usability.py --obligation Q02 --run-id UNIQUE_RUN_ID`; capture CLI+SUBPROCESS+BROWSER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q02/`, separate verifier provenance and fresh manifest. Depends on T008.

### Q03 / W0 — Dataset and exposure inventory

- [x] T010 [US1] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_dataset_inventory`. Scenario: All rows account for origin, purpose, family, hash and exposure; V5-derived test remains exposed after rename/resplit. Reject: Rename exposed holdout and admit as fresh. Nearest control: New untouched family can seal after valid admission. Depends on T006.
- [x] T011 [US1] Implement through `ml/data_custody.py`, `ml/training_admission.py`, `scripts/build_scoring_evaluation.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T010.
- [x] T012 [US1] Execute `scripts/verify_data_correctness_usability.py --obligation Q03 --run-id UNIQUE_RUN_ID`; capture CLI scenario/control evidence under `evidence/data-correctness-usability/<run>/Q03/`, separate verifier provenance and fresh manifest. Depends on T011.

### Q04 / W1 — Blind label workflow

- [x] T013 [US1] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_blind_label_roundtrip`. Scenario: Two distinct eligible synthetic reviewers commit without seeing suggestions or each other; adjudication retains raw votes; revoked/author-alias denied. Reject: Reveal model labels before blind commit or trust caller-appointed identity. Nearest control: Authorized independent fixture reviews and resumes successfully. Depends on T012.
- [x] T014 [US1] Implement through `src/khtn/api/data_reviews.py (new)`, `src/khtn/application/data_reviews.py (new)`, `web/data_reviews.js (new)` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T013.
- [x] T015 [US1] Execute `scripts/verify_data_correctness_usability.py --obligation Q04 --run-id UNIQUE_RUN_ID`; capture API_DB+BROWSER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q04/`, separate verifier provenance and fresh manifest. Depends on T014.

### Q05 / W1 — Coverage and independent scoring oracles

- [x] T016 [US1] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_coverage_oracles`. Scenario: Applicable critical concept/type/tick/ambiguity cells have independent families and wrong/control pairs; missing numeric slice blocks scoped quality claim. Reject: Count 6000 templated rows as comprehensive coverage. Nearest control: Adequate declared scoped dataset produces complete report. Depends on T012.
- [x] T017 [US1] Implement through `tests/fixtures/scoring/ (new original fixtures)`, `scripts/build_scoring_evaluation.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T016.
- [x] T018 [US1] Execute `scripts/verify_data_correctness_usability.py --obligation Q05 --run-id UNIQUE_RUN_ID`; capture CLI+API_DB scenario/control evidence under `evidence/data-correctness-usability/<run>/Q05/`, separate verifier provenance and fresh manifest. Depends on T017.

### Q06 / W1 — Agreement and partial-credit evaluation

- [x] T019 [US1] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_label_agreement`. Scenario: Initial votes yield exact and weighted agreement, normalized error and denominators before adjudication; sparse cases report insufficient precision; constant identical votes give exact agreement=1 and normalized disagreement=0, while chance-adjusted agreement is undefined if its denominator is zero. Reject: Compute agreement only after adjudication or against generated gold and call independent. Nearest control: Independent nonconstant fixture gives manually computed metrics. Depends on T015, T018.
- [x] T020 [US1] Implement through `scripts/build_scoring_evaluation.py`, `ml/ordinal_calibration.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T019.
- [x] T021 [US1] Execute `scripts/verify_data_correctness_usability.py --obligation Q06 --run-id UNIQUE_RUN_ID`; capture CLI scenario/control evidence under `evidence/data-correctness-usability/<run>/Q06/`, separate verifier provenance and fresh manifest. Depends on T020.

### Q19 / W4 — Actionable CI and mapped checks

- [x] T058 [US1] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_gate_routing`. Scenario: Every applicable critical obligation routes exact evaluator with owner/failure response; missing/quarantined critical proof blocks release. Reject: Silently skip absent child or rerun flaky failure into pass. Nearest control: Complete deterministic selected route inventory executes. Depends on T009, T018, T033, T054.
- [x] T059 [US1] Implement through `feature_list.json`, `docs/general_harness/harness.md`, `tests/ (inventory)` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T058.
- [x] T060 [US1] Execute `scripts/verify_data_correctness_usability.py --obligation Q19 --run-id UNIQUE_RUN_ID`; capture CLI+SUBPROCESS scenario/control evidence under `evidence/data-correctness-usability/<run>/Q19/`, separate verifier provenance and fresh manifest. Depends on T059.

### Q21 / W1 — Withdrawal, retention and label revisions

- [x] T064 [US1] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_label_withdrawal`. Scenario: Withdraw source or correct label; future build admission and review eligibility invalidated; historical manifest retained with scope-safe minimization; dependent calibration/checkpoint/evaluation/qualification invalidated and admission→publish withdrawal race rejected. Reject: Continue training from withdrawn source or overwrite sealed gold. Nearest control: Unchanged eligible source remains admissible. Depends on T012, T015.
- [x] T065 [US1] Implement through `ml/data_custody.py`, `ml/training_admission.py`, `src/khtn/application/data_reviews.py (new)` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T064.
- [x] T066 [US1] Execute `scripts/verify_data_correctness_usability.py --obligation Q21 --run-id UNIQUE_RUN_ID`; capture CLI+API_DB+BROWSER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q21/`, separate verifier provenance and fresh manifest. Depends on T065.

## US2 — Exact lifecycle results

Execution follows explicit dependencies and waves, not the order of headings. Independent outcome: the story acceptance cases in spec.md plus all its listed controls.

### Q07 / W1 — Independent scan corpus and safe extraction

- [x] T022 [US2] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_scan_robustness`. Scenario: Independent original template and transformed scans retain exact learner/page/item choices or NEEDS_REVIEW; no confidently wrong unsupported scan. Reject: Generate gold with production bubble_center and silently accept shifted marks. Nearest control: Clean independently specified supported scan succeeds. Depends on T018.
- [x] T023 [US2] Implement through `src/khtn/application/paper_assessments.py`, `tests/fixtures/paper/ (new)` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T022.
- [x] T024 [US2] Execute `scripts/verify_data_correctness_usability.py --obligation Q07 --run-id UNIQUE_RUN_ID`; capture API_DB+WORKER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q07/`, separate verifier provenance and fresh manifest. Depends on T023.

### Q08 / W2 — Exact scoring across dispatch paths

- [x] T025 [US2] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_scoring_paths`. Scenario: Criteria maxima [2,3], awards [1.5,2] yield 3.5/5; invalid spans/nonfinite/out-of-range output rejected; uncertain cases review. Reject: Award points from irrelevant evidence or round inconsistent totals. Nearest control: Valid exact evidence and finite correct output completes. Depends on T018.
- [x] T026 [US2] Implement through `src/khtn/application/assessment_scoring.py`, `src/khtn/domain/scoring_validator.py`, `ml/scoring_model.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T025.
- [x] T027 [US2] Execute `scripts/verify_data_correctness_usability.py --obligation Q08 --run-id UNIQUE_RUN_ID`; capture API_DB+WORKER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q08/`, separate verifier provenance and fresh manifest. Depends on T026.

### Q09 / W2 — Correction and retraction parity

- [x] T028 [US2] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_revision_parity`. Scenario: Correct [1.5,2] to [1.5,2.5], all effective consumers 4/5; retract excludes current aggregate and stales old files; control learner unchanged. Reject: Use latest rubric/live concept instead of pinned revision or retain stale export. Nearest control: Unchanged approved row retains values and authorized download. Depends on T027.
- [x] T029 [US2] Implement through `src/khtn/domain/evaluation_review.py`, `src/khtn/domain/aggregate_snapshot.py`, `src/khtn/application/exports.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T028.
- [x] T030 [US2] Execute `scripts/verify_data_correctness_usability.py --obligation Q09 --run-id UNIQUE_RUN_ID`; capture API_DB+WORKER+BROWSER+DOWNLOAD scenario/control evidence under `evidence/data-correctness-usability/<run>/Q09/`, separate verifier provenance and fresh manifest. Depends on T029.

### Q10 / W2 — Submission and worker failure schedules

- [x] T031 [US2] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_failure_schedules`. Scenario: Lost commit response, duplicate retry, process crash and expired lease yield one final submission/evaluation and stable ID. Reject: Retry creates duplicate or old lease publishes. Nearest control: Distinct legitimate request and current lease complete. Depends on T027.
- [x] T032 [US2] Implement through `src/khtn/domain/student_submissions.py`, `src/khtn/worker.py`, `src/khtn/persistence/jobs.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T031.
- [x] T033 [US2] Execute `scripts/verify_data_correctness_usability.py --obligation Q10 --run-id UNIQUE_RUN_ID`; capture API_DB+WORKER+BROWSER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q10/`, separate verifier provenance and fresh manifest. Depends on T032.

### Q17 / W2 — Authority and context transitions

- [x] T052 [US2] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_context_authority`. Scenario: Revoked/foreign actor next read/mutation/download denied403 under route policy; delayed prior-class response discarded; no cross-actor draft. Reject: Only hide button but allow API or late response to expose old class. Nearest control: Still-authorized class and own draft work. Depends on T030, T036.
- [x] T053 [US2] Implement through `src/khtn/api/evaluations.py`, `src/khtn/api/exports.py`, `web/teacher_review.js`, `web/student_exam.js` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T052.
- [x] T054 [US2] Execute `scripts/verify_data_correctness_usability.py --obligation Q17 --run-id UNIQUE_RUN_ID`; capture API_DB+WORKER+BROWSER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q17/`, separate verifier provenance and fresh manifest. Depends on T053.

## US3 — Usable workflows

Execution follows explicit dependencies and waves, not the order of headings. Independent outcome: the story acceptance cases in spec.md plus all its listed controls.

### Q11 / W2 — Review count, filter and paging completeness

- [x] T034 [US3] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_review_pagination`. Scenario: 101 stable matching rows give total101 and pages50/50/1 with all IDs exactly once; filter and class reset; empty not error. Reject: Return total=len(page) or only first page accessible. Nearest control: Single-page class and valid empty class render accurately. Depends on T009.
- [x] T035 [US3] Implement through `src/khtn/domain/evaluation_review.py`, `src/khtn/api/evaluations.py`, `web/teacher_review.js` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T034.
- [x] T036 [US3] Execute `scripts/verify_data_correctness_usability.py --obligation Q11 --run-id UNIQUE_RUN_ID`; capture API_DB+BROWSER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q11/`, separate verifier provenance and fresh manifest. Depends on T035.

### Q12 / W3 — Paper upload and correction journey

- [x] T037 [US3] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_paper_journey`. Scenario: Teacher uploads, sees raw crop, resolves learner/transcription, confirms revision, submits and sees scored result; unsupported/oversize clear recovery. Reject: API works but no discoverable controls or unchecked uncertainty submitted. Nearest control: Clean import and authorized correction reach ordinary review. Depends on T024, T030, T033.
- [x] T038 [US3] Implement through `web/paper_review.html (new)`, `web/paper_review.js (new)`, `src/khtn/main.py`, `src/khtn/api/paper_imports.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T037.
- [x] T039 [US3] Execute `scripts/verify_data_correctness_usability.py --obligation Q12 --run-id UNIQUE_RUN_ID`; capture API_DB+WORKER+BROWSER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q12/`, separate verifier provenance and fresh manifest. Depends on T038.

### Q13 / W3 — Blueprint publication journey

- [x] T040 [US3] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_blueprint_journey`. Scenario: 5/5/10 preview and published assignment have exactly20 pinned unique item identities; shortfall blocks; clone preserves original. Reject: Fill shortfall by duplicate items or preview differs from published assignment. Nearest control: Complete valid blueprint publishes and learner reads it. Depends on T027.
- [x] T041 [US3] Implement through `web/question_studio.js`, `src/khtn/application/assessment_blueprints.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T040.
- [x] T042 [US3] Execute `scripts/verify_data_correctness_usability.py --obligation Q13 --run-id UNIQUE_RUN_ID`; capture API_DB+BROWSER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q13/`, separate verifier provenance and fresh manifest. Depends on T041.

### Q14 / W3 — Variant preview to learner assignment

- [x] T043 [US3] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_variant_journey`. Scenario: Preview content/accommodations exactly match selected learner assignment; reset visible; foreign learner denied. Reject: Deliver standard text despite variant preview or retain reset accommodation. Nearest control: Authorized member receives correct content. Depends on T042.
- [x] T044 [US3] Implement through `web/question_studio.js`, `web/student_exam.js`, `src/khtn/application/assessment_variants.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T043.
- [x] T045 [US3] Execute `scripts/verify_data_correctness_usability.py --obligation Q14 --run-id UNIQUE_RUN_ID`; capture API_DB+BROWSER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q14/`, separate verifier provenance and fresh manifest. Depends on T044.

### Q15 / W3 — Feedback create/poll/download journey

- [x] T046 [US3] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_feedback_journey`. Scenario: Preview inclusion/exclusion, actual worker, four downloaded formats with exact current rows, Vietnamese text and literal-safe formulas; no learner key leaks. Reject: Valid file signature but wrong/missing visible content or stale rows. Nearest control: Authorized current bundle opens and independent parse matches. Depends on T030, T039, T045.
- [x] T047 [US3] Implement through `web/teacher_review.js`, `web/reporting.js`, `src/khtn/api/exports.py`, `src/khtn/application/exports.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T046.
- [x] T048 [US3] Execute `scripts/verify_data_correctness_usability.py --obligation Q15 --run-id UNIQUE_RUN_ID`; capture API_DB+WORKER+BROWSER+DOWNLOAD+INDEPENDENT_PARSE+RENDER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q15/`, separate verifier provenance and fresh manifest. Depends on T047.

### Q16 / W3 — Recovery and accessibility

- [x] T049 [US3] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_accessible_recovery`. Scenario: J1-J5 keyboard complete;390px no page overflow;200percent zoom; save/retry/conflict/empty states legible; human protocol separate. Reject: Screenshot-only check misses disabled dead end or unannounced failure. Nearest control: Healthy journey and recovered draft remain usable. Depends on T015, T036, T039, T042, T045, T048.
- [x] T050 [US3] Implement through `web/assessment.js`, `web/teacher_review.js`, `web/student_exam.js`, `scripts/rehearse_accessibility.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T049.
- [x] T051 [US3] Execute `scripts/verify_data_correctness_usability.py --obligation Q16 --run-id UNIQUE_RUN_ID`; capture BROWSER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q16/`, separate verifier provenance and fresh manifest. Depends on T050.

## US4 — Meaningful evaluation and qualification

Execution follows explicit dependencies and waves, not the order of headings. Independent outcome: the story acceptance cases in spec.md plus all its listed controls.

### Q18 / W4 — Prospective comparison and promotion gate

- [x] T055 [US4] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_prospective_comparison`. Scenario: Frozen paired cases include all attempts and independent-family intervals; consumed/changed data or sparse slices cannot produce qualification. Reject: Retune after test exposure or drop failed attempts to improve metrics. Nearest control: Eligible sufficiently sized governed synthetic mechanics fixture executes; authentic claim remains separate. Depends on T012, T021, T027.
- [x] T056 [US4] Implement through `scripts/compare_scoring_candidates.py`, `scripts/freeze_scoring_candidate.py`, `scripts/build_scoring_evaluation.py` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T055.
- [x] T057 [US4] Execute `scripts/verify_data_correctness_usability.py --obligation Q18 --run-id UNIQUE_RUN_ID`; capture CLI+WORKER scenario/control evidence under `evidence/data-correctness-usability/<run>/Q18/`, separate verifier provenance and fresh manifest. Depends on T056.

### Q20 / W4 — Frozen inherited and workflow qualification

- [x] T061 [US4] Add fail-first cases at `tests/integration/test_data_correctness_usability.py::test_frozen_qualification`. Scenario: Audit E/O/CM/RM and run selected mapped checks with current manifests; all LOCAL obligations required; external scopes remain explicit. Reject: Declare global readiness from16RM receipts or omit outstanding parent. Nearest control: Complete native local scope qualifies without granting external authority. Depends on T048, T051, T054, T057, T060, T066.
- [x] T062 [US4] Implement through `scripts/qualify_competitive_mvc.py`, `feature_list.json`, `docs/implementation/ (status overlay)` using contracts/interfaces.md and consumer-research.md; preserve sibling consumers. Depends on T061.
- [x] T063 [US4] Execute `scripts/verify_data_correctness_usability.py --obligation Q20 --run-id UNIQUE_RUN_ID`; capture ALL_DECLARED_PROFILES scenario/control evidence under `evidence/data-correctness-usability/<run>/Q20/`, separate verifier provenance and fresh manifest. Depends on T062.

## Dependency and delivery notes

W0 Q01→Q02 and Q03 first. W1 Q04/Q05→Q06 and Q07; Q21 follows Q04. W2 Q08→Q09/Q10, Q11→Q17. W3 Q12/Q13→Q14→Q15, then Q16. W4 Q18/Q19→Q20. Q20 also requires Q21 before final qualification.

Disjoint work candidates: Q04 reviewer UI versus Q07 independent scan fixtures; Q10 worker failure fixtures versus Q11 pagination; Q18 offline comparison versus Q16 accessibility after dependencies. Shared migrations and final evidence runs serialize.

MVP increment: Q01/Q02/Q03 plus Q11 gives truthful status, data inventory and a usable complete review queue; it does not close paper workflows or model quality. The full requested improvement requires all obligations. No checkbox completion from helper-only evidence or successful authoring validation.
