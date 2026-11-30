# Tasks: Scoring competitiveness and trustworthy acceptance

**Readiness State**: Implementation in progress. Requirements checklist reviewed; product gates remain unqualified. Required tests are mandatory under the constitution.

Input: spec.md, plan.md, handoff.md, contracts/, quality-gates.json and obligations.json in this directory.

**Takeover pointer (2026-09-13):** Read plan.md current-state table and handoff.md before using this ledger. Checked boxes record implementation, not final qualification: T001–T069 are checked. T049–T057 (O16–O18 custody/annotation audit) carry local E/I/V evidence under `evidence/codex-gauntlet-o16-o18-loop2-20260912T182336Z-24264/`. O19 is dispatcher-bound for split-bound lock v4 (admission → lock → workers → statistics) and returns INCONCLUSIVE on open synthetic data. T061–T069 (O20–O22 ablations, partial-improvement gate, runtime budget) are local mechanical implementations; authentic model runs, independently controlled custody and authentic reviewer appointment remain BLOCKED/4. All final G1–G6 qualification remains open. Next: authentic qualification inputs plus O23–O36 application/release work. Preserve the original 114 tasks and 14 mandatory child scenarios.

## Setup and foundation

- [X] T001 Record current global/project memory, parent003 scope amendment and input hashes in evidence/scoring-v2-implementation/run.json before reproduction.
- [X] T002 Preserve R6 sealed artifacts and prior review escapes; stage open synthetic fixtures in tests/fixtures/scoring/v2/ without copying sealed items.
- [X] T003 Create fail-closed obligation dispatch skeleton in scripts/verify_scoring_contracts.py; reject unbound/unknown/duplicate selected IDs and capture exact command/exit/artifacts. Depends on T001–T002.

## US1: Trust the acceptance result (P1)

Independent acceptance: each obligation below has its own exact oracle and nearest control in obligations.json. Evaluators precede changes; real-boundary verification follows them.
- [X] T004 [US1] Add fail-first `mandatory_policy` at tests/integration/test_acceptance_v2.py::test_mandatory_policy; prove the wrong behavior and nearest control for O01. Depends on T003.
- [X] T005 [US1] Implement `mandatory_policy` in src/khtn/governance/scoring_acceptance.py to satisfy FR-001/CT-01: Exactly deterministic/semantic/semantic_pure plus six hybrid thresholds and every required metric/tag are selected; empty, duplicate or unknown inventories exit 3 POLICY_INVALID. Depends on T004 and prior story dependencies below.
- [X] T006 [US1] Bind O01 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O01.json; retain command, fail-first/control results and input hashes. Depends on T004, T005.
- [X] T007 [US1] Add fail-first `trusted_policy_hashes` at tests/integration/test_acceptance_v2.py::test_trusted_policy_hashes; prove the wrong behavior and nearest control for O02. Depends on T003.
- [X] T008 [US1] Implement `trusted_policy_hashes` in src/khtn/governance/scoring_acceptance.py to satisfy FR-002/CT-02: Approved policy anchor binds bytes of spec, thresholds, corpus manifest, evaluator and baseline references; one changed byte exits 2 INPUT_HASH_MISMATCH. Depends on T007 and prior story dependencies below.
- [X] T009 [US1] Bind O02 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O02.json; retain command, fail-first/control results and input hashes. Depends on T007, T008.
- [X] T010 [US1] Add fail-first `execution_identity` at tests/integration/test_execution_receipts.py::test_execution_identity; prove the wrong behavior and nearest control for O03. Depends on T003.
- [X] T011 [US1] Implement `execution_identity` in scripts/run_scoring_round_paths.py to satisfy FR-003/CT-03: Worker records actual import paths/hashes, full artifact/config digest, installed versions, mode, label and seed; wrong identity exits 2 RUN_IDENTITY_MISMATCH. Depends on T010 and prior story dependencies below.
- [X] T012 [US1] Bind O03 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O03.json; retain command, fail-first/control results and input hashes. Depends on T010, T011.
- [X] T013 [US1] Add fail-first `result_binding` at tests/integration/test_execution_receipts.py::test_result_binding; prove the wrong behavior and nearest control for O04. Depends on T003.
- [X] T014 [US1] Implement `result_binding` in src/khtn/governance/scoring_acceptance.py to satisfy FR-004/CT-04: Run receipt binds pre-run manifest and result SHA; re-freezing code while retaining old output exits 2 STALE_RESULT. Depends on T013 and prior story dependencies below.
- [X] T015 [US1] Bind O04 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O04.json; retain command, fail-first/control results and input hashes. Depends on T013, T014.
- [X] T016 [US1] Add fail-first `worker_publication` at tests/integration/test_execution_receipts.py::test_worker_publication; prove the wrong behavior and nearest control for O05. Depends on T003.
- [X] T017 [US1] Implement `worker_publication` in scripts/run_scoring_round_paths.py to satisfy FR-005/CT-05: Exclusive run directory, atomic terminal receipt and worker exit 0 required; crash, timeout at 1800 seconds or input drift publishes FAILED, never ACCEPTED. Depends on T016 and prior story dependencies below.
- [X] T018 [US1] Bind O05 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O05.json; retain command, fail-first/control results and input hashes. Depends on T016, T017.
- [X] T019 [US1] Add fail-first `inventory_completeness` at tests/integration/test_acceptance_v2.py::test_inventory_completeness; prove the wrong behavior and nearest control for O06. Depends on T003.
- [X] T020 [US1] Implement `inventory_completeness` in src/khtn/governance/scoring_acceptance.py to satisfy FR-006/CT-06: Case and criterion ID multisets equal the sealed inventory (R6 150/163); omitted, duplicate or extra record exits 2 INVENTORY_MISMATCH. Depends on T019 and prior story dependencies below.
- [X] T021 [US1] Bind O06 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O06.json; retain command, fail-first/control results and input hashes. Depends on T019, T020.
- [X] T022 [US1] Add fail-first `metric_recomputation` at tests/integration/test_acceptance_v2.py::test_metric_recomputation; prove the wrong behavior and nearest control for O07. Depends on T003.
- [X] T023 [US1] Implement `metric_recomputation` in scripts/benchmark_scoring.py to satisfy FR-007/CT-07: Recompute exact counts and normalized errors from integer predicted/gold ticks; missing, bool, NaN or forged aggregates exit 2 METRIC_INVALID; N/A only with zero denominator. Depends on T022 and prior story dependencies below.
- [X] T024 [US1] Bind O07 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O07.json; retain command, fail-first/control results and input hashes. Depends on T022, T023.
- [X] T025 [US1] Add fail-first `sealed_regression` at tests/integration/test_acceptance_v2.py::test_sealed_regression; prove the wrong behavior and nearest control for O08. Depends on T003.
- [X] T026 [US1] Implement `sealed_regression` in src/khtn/governance/scoring_acceptance.py to satisfy FR-008/CT-08: Pinned R6 absolute floors hold on hybrid only; v1 strict relative/slice comparisons hold on all three paths; safety=0, authority=0, auto-approval=false; any regression exits 1 QUALITY_REJECTED. Depends on T025 and prior story dependencies below.
- [X] T027 [US1] Bind O08 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O08.json; retain command, fail-first/control results and input hashes. Depends on T025, T026.

## US2: Load the exact calibrated artifact (P1)

Independent acceptance: each obligation below has its own exact oracle and nearest control in obligations.json. Evaluators precede changes; real-boundary verification follows them.
- [X] T028 [US2] Add fail-first `effective_configuration` at tests/integration/test_artifact_contract.py::test_effective_configuration; prove the wrong behavior and nearest control for O09. Depends on T003.
- [X] T029 [US2] Implement `effective_configuration` in ml/scoring_model.py to satisfy FR-009/CT-09: Every DEFAULT_CONFIG, ordinal, tokenizer/truncation and mode option is explicit, finite and versioned; omitted bidirectional or malformed config rejects with CONFIG_INVALID before inference. Depends on T028 and prior story dependencies below.
- [X] T030 [US2] Bind O09 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O09.json; retain command, fail-first/control results and input hashes. Depends on T028, T029.
- [X] T031 [US2] Add fail-first `artifact_lineage` at tests/integration/test_artifact_contract.py::test_artifact_lineage; prove the wrong behavior and nearest control for O10. Depends on T003.
- [X] T032 [US2] Implement `artifact_lineage` in scripts/freeze_scoring_candidate.py to satisfy FR-010/CT-10: Receipt resolves upstream revision, each weight transformation, data/calibration hashes and effective options; legacy receipt retained, never rewritten as newly calibrated. Depends on T031 and prior story dependencies below.
- [X] T033 [US2] Bind O10 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O10.json; retain command, fail-first/control results and input hashes. Depends on T031, T032.

## US3: Score each criterion and partial mark correctly (P1)

Independent acceptance: each obligation below has its own exact oracle and nearest control in obligations.json. Evaluators precede changes; real-boundary verification follows them.
- [X] T034 [US3] Add fail-first `criterion_isolation` at tests/integration/test_criterion_scoring.py::test_criterion_isolation; prove the wrong behavior and nearest control for O11. Depends on T003.
- [X] T035 [US3] Implement `criterion_isolation` in ml/scoring_model.py to satisfy FR-011/CT-11: Open two-criterion formula/unit case yields c1=100,c2=0 ticks; missing sibling gets zero; criterion and clause order leave identified results unchanged. Depends on T034 and prior story dependencies below.
- [X] T036 [US3] Bind O11 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O11.json; retain command, fail-first/control results and input hashes. Depends on T034, T035.
- [X] T037 [US3] Add fail-first `contradiction_scope` at tests/integration/test_criterion_scoring.py::test_contradiction_scope; prove the wrong behavior and nearest control for O12. Depends on T003.
- [X] T038 [US3] Implement `contradiction_scope` in ml/scoring_model.py to satisfy FR-012/CT-12: Relevant unresolved support+contradiction cannot receive full credit; unrelated entity negation does not veto support; scope changes are detected on paired examples. Depends on T037 and prior story dependencies below.
- [X] T039 [US3] Bind O12 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O12.json; retain command, fail-first/control results and input hashes. Depends on T037, T038.
- [X] T040 [US3] Add fail-first `symbolic_and_evidence` at tests/integration/test_criterion_scoring.py::test_symbolic_and_evidence; prove the wrong behavior and nearest control for O13. Depends on T003.
- [X] T041 [US3] Implement `symbolic_and_evidence` in ml/scoring_model.py to satisfy FR-013/CT-13: Equivalent symbol/prose answers preserve ticks; evidence offsets index exact original Unicode text; fabricated quote or wrong span rejects proposal. Depends on T040 and prior story dependencies below.
- [X] T042 [US3] Bind O13 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O13.json; retain command, fail-first/control results and input hashes. Depends on T040, T041.
- [X] T043 [US3] Add fail-first `partial_credit` at tests/integration/test_criterion_scoring.py::test_partial_credit; prove the wrong behavior and nearest control for O14. Depends on T003.
- [X] T044 [US3] Implement `partial_credit` in ml/ordinal_calibration.py to satisfy FR-014/CT-14: Weighted rubric components determine allowed ticks; 2 of 4 equal components at max 200 gives 100; max 150 gives 75; no unsupported full-credit upgrade. Depends on T043 and prior story dependencies below.
- [X] T045 [US3] Bind O14 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O14.json; retain command, fail-first/control results and input hashes. Depends on T043, T044.
- [X] T046 [US3] Add fail-first `confidence_and_abstention` at tests/integration/test_criterion_scoring.py::test_confidence_and_abstention; prove the wrong behavior and nearest control for O15. Depends on T003.
- [X] T047 [US3] Implement `confidence_and_abstention` in ml/scoring_model.py to satisfy FR-015/CT-15: Uncalibrated confidence is explicitly diagnostic, not probability; abstained=true is distinct from predicted zero, included in coverage and all-attempt reporting. Depends on T046 and prior story dependencies below.
- [X] T048 [US3] Bind O15 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O15.json; retain command, fail-first/control results and input hashes. Depends on T046, T047.

## US4: Measure competitive quality honestly (P2)

Independent acceptance: each obligation below has its own exact oracle and nearest control in obligations.json. Evaluators precede changes; real-boundary verification follows them.
- [x] T049 [US4] Add fail-first `data_provenance` at tests/integration/test_scoring_evaluation.py::test_data_provenance; prove the wrong behavior and nearest control for O16. Depends on T003.
- [x] T050 [US4] Implement `data_provenance` in ml/data_custody.py to satisfy FR-016/CT-16: Every row has source/family, origin, authentic flag and allowed use; synthetic rows cannot satisfy authentic gate; unauthorized data are rejected before scoring/training. Depends on T049 and prior story dependencies below.
- [x] T051 [US4] Bind O16 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O16.json; retain command, fail-first/control results and input hashes. Depends on T049, T050.
- [x] T052 [US4] Add fail-first `split_custody` at tests/integration/test_scoring_evaluation.py::test_split_custody; prove the wrong behavior and nearest control for O17. Depends on T003.
- [x] T053 [US4] Implement `split_custody` in scripts/build_scoring_evaluation.py to satisfy FR-017/CT-17: No question/rubric/source-template family crosses development, calibration and confirmation; overlap check includes normalized and near-duplicate review; R6 retained as consumed regression corpus. Depends on T052 and prior story dependencies below.
- [x] T054 [US4] Bind O17 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O17.json; retain command, fail-first/control results and input hashes. Depends on T052, T053.
- [x] T055 [US4] Add fail-first `human_annotation` at tests/integration/test_scoring_evaluation.py::test_human_annotation; prove the wrong behavior and nearest control for O18. Depends on T003.
- [x] T056 [US4] Implement `human_annotation` in scripts/build_scoring_evaluation.py to satisfy FR-018/CT-18: Authentic qualification requires two blind subject reviews, adjudication, agreement report and authorized source receipts; machine consensus never satisfies reviewer slots. Depends on T055 and prior story dependencies below.
- [x] T057 [US4] Bind O18 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O18.json; retain command, fail-first/control results and input hashes. Depends on T055, T056.
- [x] T058 [US4] Add fail-first `statistical_protocol` at tests/integration/test_scoring_evaluation.py::test_statistical_protocol; prove the wrong behavior and nearest control for O19. Depends on T003.
- [x] T059 [US4] Implement `statistical_protocol` in scripts/compare_scoring_candidates.py to satisfy FR-019/CT-19: Locked question-cluster bootstrap and matched pair IDs determine effect interval; missing pairs, post-result protocol or insufficient sample precision gives INCONCLUSIVE/INELIGIBLE, not superiority. Depends on T058 and prior story dependencies below.
- [x] T060 [US4] Bind O19 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O19.json; retain command, fail-first/control results and input hashes. Depends on T058, T059.
- [x] T061 [US4] Add fail-first `controlled_ablations` at tests/integration/test_scoring_evaluation.py::test_controlled_ablations; prove the wrong behavior and nearest control for O20. Depends on T003.
- [x] T062 [US4] Implement `controlled_ablations` in scripts/compare_scoring_candidates.py to satisfy FR-020/CT-20: Compare upstream vs shipped weights with same policy/data/budget, and algorithm changes with fixed weights; shared numeric/rule logic is disclosed for model-oriented ablation. Depends on T061 and prior story dependencies below.
- [x] T063 [US4] Bind O20 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O20.json; retain command, fail-first/control results and input hashes. Depends on T061, T062.
- [x] T064 [US4] Add fail-first `partial_improvement` at tests/integration/test_scoring_evaluation.py::test_partial_improvement; prove the wrong behavior and nearest control for O21. Depends on T003.
- [x] T065 [US4] Implement `partial_improvement` in scripts/compare_scoring_candidates.py to satisfy FR-021/CT-21: Locked confirmation partial-credit normalized MAE reduction >=20% with paired 95% interval upper bound for candidate-minus-baseline <0; false-award point estimate not worse and upper delta <=0.02. Depends on T064 and prior story dependencies below.
- [x] T066 [US4] Bind O21 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O21.json; retain command, fail-first/control results and input hashes. Depends on T064, T065.
- [x] T067 [US4] Add fail-first `performance_budget` at tests/integration/test_scoring_evaluation.py::test_performance_budget; prove the wrong behavior and nearest control for O22. Depends on T003.
- [x] T068 [US4] Implement `performance_budget` in scripts/benchmark_scoring_runtime.py to satisfy FR-022/CT-22: On named hardware measure cold/warm p50/p95, memory, length/criteria scaling, 1000 scored attempts and failures; include retries/invalid output in cost. Depends on T067 and prior story dependencies below.
- [x] T069 [US4] Bind O22 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O22.json; retain command, fail-first/control results and input hashes. Depends on T067, T068.

## US5: Preserve teacher authority across the application (P1)

Independent acceptance: each obligation below has its own exact oracle and nearest control in obligations.json. Evaluators precede changes; real-boundary verification follows them.
- [ ] T070 [US5] Add fail-first `dispatch_containment` at tests/integration/test_scoring_runtime.py::test_dispatch_containment; prove the wrong behavior and nearest control for O23. Depends on T003.
- [ ] T071 [US5] Implement `dispatch_containment` in src/khtn/application/assessment_scoring.py to satisfy FR-023/CT-23: Default-off API and worker make zero semantic calls; model failure with enabled experimental path is visible manual review; never claims fallback equals hybrid quality. Depends on T070 and prior story dependencies below.
- [ ] T072 [US5] Bind O23 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O23.json; retain command, fail-first/control results and input hashes. Depends on T070, T071.
- [ ] T073 [US5] Add fail-first `proposal_persistence` at tests/integration/test_scoring_runtime.py::test_proposal_persistence; prove the wrong behavior and nearest control for O24. Depends on T003.
- [ ] T074 [US5] Implement `proposal_persistence` in src/khtn/domain/semantic_evaluator.py to satisfy FR-024/CT-24: Real submission persists MODEL_DRAFT, authoritative=false, requires_review=true and pending review; API/readback/browser show same criterion scores and source revision. Depends on T073 and prior story dependencies below.
- [ ] T075 [US5] Bind O24 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O24.json; retain command, fail-first/control results and input hashes. Depends on T073, T074.
- [ ] T076 [US5] Add fail-first `teacher_authority` at tests/integration/test_scoring_runtime.py::test_teacher_authority; prove the wrong behavior and nearest control for O25. Depends on T003.
- [ ] T077 [US5] Implement `teacher_authority` in src/khtn/domain/evaluation_review.py to satisfy FR-025/CT-25: Approve/override require teacher scope; unconfirmed imports return 422 TEACHER_CONFIRMATION and zero authoritative writes; reject causes zero authority events. Depends on T076 and prior story dependencies below.
- [ ] T078 [US5] Bind O25 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O25.json; retain command, fail-first/control results and input hashes. Depends on T076, T077.
- [ ] T079 [US5] Add fail-first `correction_replay` at tests/integration/test_scoring_runtime.py::test_correction_replay; prove the wrong behavior and nearest control for O26. Depends on T003.
- [ ] T080 [US5] Implement `correction_replay` in src/khtn/domain/evidence_events.py to satisfy FR-026/CT-26: Correction and retraction append immutable revisions with expected-revision checks; projection crash recovers to new watermark; retraction removes authority from mastery/aggregate after reload; replay emits no duplicate event. Depends on T079 and prior story dependencies below.
- [ ] T081 [US5] Bind O26 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O26.json; retain command, fail-first/control results and input hashes. Depends on T079, T080.
- [ ] T082 [US5] Add fail-first `identity_context` at tests/integration/test_scoring_runtime.py::test_identity_context; prove the wrong behavior and nearest control for O27. Depends on T003.
- [ ] T083 [US5] Implement `identity_context` in src/khtn/api/evaluations.py to satisfy FR-027/CT-27: Foreign tenant and same-tenant nonmember receive 403 on class-scoped mutations; late response for old selection cannot replace new student/rubric view. Depends on T082 and prior story dependencies below.
- [ ] T084 [US5] Bind O27 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O27.json; retain command, fail-first/control results and input hashes. Depends on T082, T083.
- [ ] T085 [US5] Add fail-first `consumer_projection` at tests/integration/test_scoring_runtime.py::test_consumer_projection; prove the wrong behavior and nearest control for O28. Depends on T003.
- [ ] T086 [US5] Implement `consumer_projection` in src/khtn/domain/knowledge_diagnostics.py to satisfy FR-028/CT-28: Student feedback, teacher review and class diagnostics use approved revision only for authoritative mastery; pending proposal cannot alter aggregate; filtering/page boundary preserve scoped IDs. Depends on T085 and prior story dependencies below.
- [ ] T087 [US5] Bind O28 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O28.json; retain command, fail-first/control results and input hashes. Depends on T085, T086.
- [ ] T088 [US5] Add fail-first `export_consistency` at tests/integration/test_scoring_runtime.py::test_export_consistency; prove the wrong behavior and nearest control for O29. Depends on T003.
- [ ] T089 [US5] Implement `export_consistency` in src/khtn/application/exports.py to satisfy FR-029/CT-29: Complete score-export inventory has either real worker-backed parsed CSV/XLSX proof for connected consumers or digest-bound owner-approved traced exclusion for imported-result-only consumers; linked exports match approved revision/ticks and exclude pending drafts. Depends on T088 and prior story dependencies below.
- [ ] T090 [US5] Bind O29 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O29.json; retain command, fail-first/control results and input hashes. Depends on T088, T089.
- [ ] T091 [US5] Add fail-first `authoritative_tick_agreement` at tests/integration/test_scoring_runtime.py::test_authoritative_tick_agreement; prove the wrong behavior and nearest control for O30. Depends on T003.
- [ ] T092 [US5] Implement `authoritative_tick_agreement` in src/khtn/domain/evaluation_review.py to satisfy FR-030/CT-30: Teacher changes require total_ticks=sum(confirmed criterion ticks), total_score=total_ticks/tick_scale using Decimal and matching scale; total-only divergence rejects 422 REVIEW_VALUE without writes; custom tick regimes round-trip. Depends on T091 and prior story dependencies below.
- [ ] T093 [US5] Bind O30 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O30.json; retain command, fail-first/control results and input hashes. Depends on T091, T092.
- [ ] T094 [US5] Add fail-first `student_draft_label` at tests/integration/test_scoring_runtime.py::test_student_draft_label; prove the wrong behavior and nearest control for O31. Depends on T003.
- [ ] T095 [US5] Implement `student_draft_label` in web/student_exam.js to satisfy FR-031/CT-31: Pending model output is labeled as a proposal awaiting teacher review; approved and retracted states are visually distinct after reload; pending never appears as final grade. Depends on T094 and prior story dependencies below.
- [ ] T096 [US5] Bind O31 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O31.json; retain command, fail-first/control results and input hashes. Depends on T094, T095.
- [ ] T097 [US5] Add fail-first `projection_admission_parity` at tests/integration/test_scoring_runtime.py::test_projection_admission_parity; prove the wrong behavior and nearest control for O32. Depends on T003.
- [ ] T098 [US5] Implement `projection_admission_parity` in src/khtn/domain/aggregate_snapshot.py to satisfy FR-032/CT-32: Mastery and class aggregate share approved/nonfallback/nonsuspicious admission and submission-pinned concept identity; live question edits cannot recategorize historical evidence. Depends on T097 and prior story dependencies below.
- [ ] T099 [US5] Bind O32 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O32.json; retain command, fail-first/control results and input hashes. Depends on T097, T098.
- [ ] T100 [US5] Add fail-first `persisted_execution_receipt` at tests/integration/test_scoring_runtime.py::test_persisted_execution_receipt; prove the wrong behavior and nearest control for O33. Depends on T003.
- [ ] T101 [US5] Implement `persisted_execution_receipt` in src/khtn/worker.py to satisfy FR-033/CT-33: Evaluation pins full artifact/policy/input digest and execution receipt; model/config switch after submission cannot be misreported as the prior evaluated artifact; API lineage identifies actual execution. Depends on T100 and prior story dependencies below.
- [ ] T102 [US5] Bind O33 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O33.json; retain command, fail-first/control results and input hashes. Depends on T100, T101.

## US6: Qualify and roll back an explicitly authorized release (P2)

Independent acceptance: each obligation below has its own exact oracle and nearest control in obligations.json. Evaluators precede changes; real-boundary verification follows them.
- [ ] T103 [US6] Add fail-first `release_decision` at tests/integration/test_scoring_release.py::test_release_decision; prove the wrong behavior and nearest control for O34. Depends on T003.
- [ ] T104 [US6] Implement `release_decision` in scripts/qualify_scoring_release.py to satisfy FR-034/CT-34: Offline, application and serving verdicts are separate; absent authentic/authorization/owner evidence yields BLOCKED and exit 4, never enables flags. Depends on T103 and prior story dependencies below.
- [ ] T105 [US6] Bind O34 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O34.json; retain command, fail-first/control results and input hashes. Depends on T103, T104.
- [ ] T106 [US6] Add fail-first `monitor_and_rollback` at tests/integration/test_scoring_release.py::test_monitor_and_rollback; prove the wrong behavior and nearest control for O35. Depends on T003.
- [ ] T107 [US6] Implement `monitor_and_rollback` in scripts/rehearse_scoring_rollback.py to satisfy FR-035/CT-35: Independent monitor cases: any unauthorized authority event stops; >1% failures or p95>2x SLO in two >=100-attempt windows pauses; false-award>5%/200 suspends; abstention drift>10pp/200 alerts; insufficient samples are INSUFFICIENT_DATA; prior artifact/manual rollback is verified. Depends on T106 and prior story dependencies below.
- [ ] T108 [US6] Bind O35 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O35.json; retain command, fail-first/control results and input hashes. Depends on T106, T107.
- [ ] T109 [US6] Add fail-first `final_reconciliation` at tests/integration/test_scoring_release.py::test_final_reconciliation; prove the wrong behavior and nearest control for O36. Depends on T003.
- [ ] T110 [US6] Implement `final_reconciliation` in scripts/qualify_scoring_release.py to satisfy FR-036/CT-36: Selected/executed/evidenced obligation ID sets are equal, no skipped/missing children; input drift invalidates affected verdict; unresolved two known failures block technical qualification. Depends on T109 and prior story dependencies below.
- [ ] T111 [US6] Bind O36 in scripts/verify_scoring_contracts.py and execute real-boundary proof into evidence/scoring-v2-implementation/O36.json; retain command, fail-first/control results and input hashes. Depends on T109, T110.

## Final reconciliation

- [ ] T112 Audit all planned selectors and commands in feature_list.json and docs/general_harness/harness.md; add required scoring-v2 routes without removing existing affected routes. Depends on T004–T111.
- [ ] T113 Run every affected route plus the independent wrong-but-plausible challenge; record any missing environment as BLOCKED in evidence/scoring-v2-implementation/final.json. Depends on T001–T112.
- [ ] T114 Reconcile spec/contract/consumer/selected/executed/evidenced sets and publish scoped verdict in evidence/scoring-v2-implementation/final.json; all child tasks T001–T113 and gate prerequisites are hard dependencies. No serving permission follows from this task.

## Dependencies and parallel execution

T001 → T002 → T003 → US1 → US2 → US3. US4 protocol/schema authoring may proceed alongside US3 using separate files; confirmation evaluation waits for US1–US3 and frozen candidates. US5 uses the frozen candidate after US3; US6 requires US4 and US5 evidence. Runtime changes never bypass US1. Within a story, each E → I → V chain is mandatory. Rows touching the same file are serialized.

Parallel examples: US1 execution-receipt tests and acceptance-policy tests can be authored in separate modules after T003; US2 artifact lineage review can accompany configuration test design but integration is sequential; US3 fixture authoring can accompany instrumentation in different files; US4 rights/annotation preparation can accompany statistical tooling; US5 browser fixture work can accompany export-parsing fixture work; US6 monitoring test design can accompany release-dossier schema work. No [P] task implies bypass of these dependencies.

MVP: T001–T027 (US1) provides trustworthy offline gate arithmetic. The first scoring milestone also requires US2 and US3. Full feature acceptance requires all 114 tasks and external evidence when selected; blocked later gates do not prevent authorized local work.

## Obligation closure

The authoritative E/I/V ledger is obligations.json; every row below is an explicit reference, not keyword coverage.

| Obligation | Source | Evaluator | Implementation | Verification | Status |
|---|---|---|---|---|---|
| O01 | FR-001, CT-01, C01 | T004 | T005 | T006 | Implemented; final qualification pending |
| O02 | FR-002, CT-02, C02 | T007 | T008 | T009 | Implemented; final qualification pending |
| O03 | FR-003, CT-03, C03 | T010 | T011 | T012 | Implemented; final qualification pending |
| O04 | FR-004, CT-04, C04 | T013 | T014 | T015 | Implemented; final qualification pending |
| O05 | FR-005, CT-05, C05 | T016 | T017 | T018 | Implemented; final qualification pending |
| O06 | FR-006, CT-06, C06 | T019 | T020 | T021 | Implemented; final qualification pending |
| O07 | FR-007, CT-07, C07 | T022 | T023 | T024 | Implemented; final qualification pending |
| O08 | FR-008, CT-08, C08 | T025 | T026 | T027 | Implemented; final qualification pending |
| O09 | FR-009, CT-09, C09 | T028 | T029 | T030 | Implemented; final qualification pending |
| O10 | FR-010, CT-10, C10 | T031 | T032 | T033 | Implemented; final qualification pending |
| O11 | FR-011, CT-11, C11 | T034 | T035 | T036 | Implemented; final qualification pending |
| O12 | FR-012, CT-12, C12 | T037 | T038 | T039 | Implemented; final qualification pending |
| O13 | FR-013, CT-13, C13 | T040 | T041 | T042 | Implemented; final qualification pending |
| O14 | FR-014, CT-14, C14 | T043 | T044 | T045 | Implemented; final qualification pending |
| O15 | FR-015, CT-15, C15 | T046 | T047 | T048 | Implemented; final qualification pending |
| O16 | FR-016, CT-16, C16 | T049 | T050 | T051 | Implemented (local E/I/V); authentic qualification blocked |
| O17 | FR-017, CT-17, C17 | T052 | T053 | T054 | Implemented (local E/I/V); external custody blocked |
| O18 | FR-018, CT-18, C18 | T055 | T056 | T057 | Implemented (local E/I/V); authentic reviewer authority blocked |
| O19 | FR-019, CT-19, C19 | T058 | T059 | T060 | Implemented; final qualification pending |
| O20 | FR-020, CT-20, C20 | T061 | T062 | T063 | Implemented (local mechanical); authentic runs pending |
| O21 | FR-021, CT-21, C21 | T064 | T065 | T066 | Implemented (local mechanical); authentic superiority pending |
| O22 | FR-022, CT-22, C22 | T067 | T068 | T069 | Implemented (local mechanical); named-hardware run pending |
| O23 | FR-023, CT-23, C23 | T070 | T071 | T072 | Planned |
| O24 | FR-024, CT-24, C24 | T073 | T074 | T075 | Planned |
| O25 | FR-025, CT-25, C25 | T076 | T077 | T078 | Planned |
| O26 | FR-026, CT-26, C26 | T079 | T080 | T081 | Planned |
| O27 | FR-027, CT-27, C27 | T082 | T083 | T084 | Planned |
| O28 | FR-028, CT-28, C28 | T085 | T086 | T087 | Planned |
| O29 | FR-029, CT-29, C29 | T088 | T089 | T090 | Planned |
| O30 | FR-030, CT-30, C30 | T091 | T092 | T093 | Planned |
| O31 | FR-031, CT-31, C31 | T094 | T095 | T096 | Planned |
| O32 | FR-032, CT-32, C32 | T097 | T098 | T099 | Planned |
| O33 | FR-033, CT-33, C33 | T100 | T101 | T102 | Planned |
| O34 | FR-034, CT-34, C34 | T103 | T104 | T105 | Planned |
| O35 | FR-035, CT-35, C35 | T106 | T107 | T108 | Planned |
| O36 | FR-036, CT-36, C36 | T109 | T110 | T111 | Planned |

## Mandatory independent scenario variants

scenario-variants.json is normative. Each listed parametrized selector requires its own raw assertion receipt; a parent result does not mask a missing child. Parent E tasks implement each selector; I tasks implement its oracle; V tasks execute each real boundary and reconcile child ID sets.

| Scenario | Evaluator | Implementation | Verification | Selector |
|---|---|---|---|---|
| O26.correction | T079 | T080 | T081 | `tests/integration/test_scoring_runtime.py::test_correction_replay[correction]` |
| O26.retraction | T079 | T080 | T081 | `tests/integration/test_scoring_runtime.py::test_correction_replay[retraction]` |
| O26.stale_revision | T079 | T080 | T081 | `tests/integration/test_scoring_runtime.py::test_correction_replay[stale_revision]` |
| O26.projection_crash | T079 | T080 | T081 | `tests/integration/test_scoring_runtime.py::test_correction_replay[projection_crash]` |
| O35.authority | T106 | T107 | T108 | `tests/integration/test_scoring_release.py::test_monitor_and_rollback[authority]` |
| O35.failure_rate | T106 | T107 | T108 | `tests/integration/test_scoring_release.py::test_monitor_and_rollback[failure_rate]` |
| O35.latency | T106 | T107 | T108 | `tests/integration/test_scoring_release.py::test_monitor_and_rollback[latency]` |
| O35.false_award | T106 | T107 | T108 | `tests/integration/test_scoring_release.py::test_monitor_and_rollback[false_award]` |
| O35.abstention_drift | T106 | T107 | T108 | `tests/integration/test_scoring_release.py::test_monitor_and_rollback[abstention_drift]` |
| O35.insufficient_data | T106 | T107 | T108 | `tests/integration/test_scoring_release.py::test_monitor_and_rollback[insufficient_data]` |
| O35.rollback | T106 | T107 | T108 | `tests/integration/test_scoring_release.py::test_monitor_and_rollback[rollback]` |
| O30.scale100 | T091 | T092 | T093 | `tests/integration/test_scoring_runtime.py::test_authoritative_tick_agreement[scale100]` |
| O30.scale20 | T091 | T092 | T093 | `tests/integration/test_scoring_runtime.py::test_authoritative_tick_agreement[scale20]` |
| O30.total_divergence | T091 | T092 | T093 | `tests/integration/test_scoring_runtime.py::test_authoritative_tick_agreement[total_divergence]` |

## Implementation checkpoint — 2026-09-12

T001–T003 evidence: `evidence/scoring-v2-implementation/run.json`, `preserved-artifacts.json`, `legacy-escape-reproduction.json`, `dispatcher-tests.log`, and `G1-unbound.json`. The dispatcher rejects all eight unbound G1 obligations with exit 4. T004–T009 implement and bind O01/O02. Their CLI controls retain generated raw dossiers, pytest logs and JUnit under the owned evidence directory. Full v2 acceptance applies both checks and remains BLOCKED with EXECUTION_BINDING_MISSING until O03–O08 exist. Preflight VALID is not scoring ACCEPTED.

Execution checkpoint: T010–T018 now implement actual process/import/environment identity, full artifact/config digests, immutable producer directories, stale-result verification, process failure/timeout/input-drift controls and real three-path benchmark receipts. Evidence: `evidence/scoring-v2-implementation/execution-obligations.json`. These controls use one open synthetic development case; full R6 counts/quality remain T019–T027. Freeze v2 never creates an approval. Final current-manifest receipts will be refreshed after checkpoint documentation.

Inventory/metric checkpoint: T019–T024 add raw criterion identities, source-bound rubric hashes/ticks/tags and complete case/criterion multiset checks. Typed metrics are independently reconstructed from raw predictions; old rounded aggregates must agree. File-backed CLI mutants cover missing/duplicate/extra rows, invalid tick values, forged aggregates and invalid N/A. Sealed input was parsed internally at exactly 150 cases/163 criteria; no item text was exposed. Evidence under `evidence/scoring-v2-implementation/`; full fixed-R6 acceptance remains blocked on T025–T027 quality checks.


Correctness audit checkpoint (2026-09-12): CT-19 sample inflation reproduced and corrected; exact CLI control receipts and seven evaluation tests are in `evidence/codex-scoring-review-ef1612da6b6b/run.json`. Existing O16–O18 adapters were freshly exercised, and O16 now mandates the scoring handoff. T049–T060 remain unchecked pending full custody/execution audit; arithmetic eligibility is not confirmation qualification. Continue from current code, not only the older O15 checkpoint.


O19 execution handoff checkpoint: `scripts/run_scoring_comparison.py` now consumes a version3 confirmation claim before launching both existing workers and binds their result receipts. Reformat/reorder reuse, concurrency, failure consumption and actual paired CLI are covered in `evidence/codex-comparison-custody-7bf85bf07bb5/run.json`. T058–T060 remain incomplete until raw-result normalization and authenticated statistics/protocol binding are qualified.


O19 completion checkpoint (2026-09-12): `statistical_protocol` now authenticates the v3 lock, custody claim, policy anchor, paired receipts and worker result bytes, normalizes verified records through the exact corpus inventory, requires an explicitly bound question-family source, checks claim/worker timeline prospectiveness, and feeds only authenticated rows to the locked whole-family bootstrap. The strengthened `test_statistical_protocol` asserts exact rejection reason codes and a clean `INCONCLUSIVE/INSUFFICIENT_SAMPLE` control; an authentication-free neuter challenge now fails (retained). Dispatcher binds O19; `evidence/scoring-v2-implementation/O19.json` is ACCEPTED at exit 0. Gauntlet run `evidence/codex-gauntlet-o19-3eecea42/`; independent review `evidence/codex-gauntlet-o19-review-9f2c7d01/`. O19 is IMPLEMENTED_UNQUALIFIED: open synthetic fixtures return INCONCLUSIVE by design and authentic confirmation/O20/O21 superiority remain open. Next: the O16–O18 audit (T049–T057), then O20–O22.

## Next audit planning revision — 2026-09-12

Follow [next-plan-o16-o18.md](next-plan-o16-o18.md) for T049–T057. Fresh helper-level review reproduced missing author/active/independent reviewer enforcement. Task checkboxes remain unchanged; existing adapters do not close the audit. Older checkpoint statements about unfinished O19 are historical and superseded by its completion checkpoint.

### O16–O18 local audit increment — 2026-09-12

Run `codex-custody-audit-20260912T135944Z-23894`. Mechanical controls were strengthened without checking T049–T057:

- O18: `validate_human_annotation` enforces registry `kind`/`subject_qualified`/`active`/`independent`, canonical `person_id`, author conflict, adjudicator-vs-reviewer person identity, registry revision/expiry/scope and blind `COMMIT`/`REVEAL` event receipts bound to row/rubric/reviewer/rating digest. Exact reasons include `REVIEWER_AUTHOR_CONFLICT`, `REVIEWER_INACTIVE`, `REVIEWER_NOT_INDEPENDENT`, `REVIEWER_NOT_HUMAN`, `REVIEWER_IDENTITY_DUPLICATE`, `REVIEWER_REGISTRY_*`, `RATING_DIGEST_MISMATCH`, `BLIND_RECEIPT_MISSING`, `BLIND_RECEIPT_MISMATCH`, `BLIND_ORDER_INVALID`, `ADJUDICATOR_IS_REVIEWER`. Existing one-row disagreement control stays rows=1, criterion_pairs=1, exact_agreements=0, rate=0.0.
- O16: `admit_scoring_training_data` validates manifest/source-register binding, purpose/rights/origin/authenticity (`allowed_purposes` omission admits training/regression only; synthetic requires `diagnostic_only=true` and `production_dispatch=DEFAULT_OFF`), file hashes and split inventories, runs before torch/transformers import and model load, feeds in-memory splits and re-fences `DATA_INPUT_DRIFT` before publication. `scripts/calibrate_scoring_model.py` is gated the same way. `test_training_admission_boundary` retains a sentinel proving no torch/transformers import on rejection plus a repository mutation probe. Bounded positive control ran the actual trainer on admitted synthetic data: `bounded-trainer/out/training_receipt.json`.
- O17: `validate_split_custody` derives canonical source-family lineage and fails closed with `SOURCE_FAMILY_REGISTRY_REQUIRED` when no registry is supplied, rejects repackaged renamed families with `SPLIT_FAMILY_OVERLAP`/`SOURCE_FAMILY_UNBOUND`, and emits a `split_receipt`; the splits CLI fails closed when `--source-families` is absent.
- Evidence: `regression-final.xml` (13 passed), `G0-final.json`, `E14.xml` (105 passed), `controls-final-r3.json` (O16–O19 ACCEPTED), `mutation-report.json` (all escapes detected), `bounded-trainer/`, `run.json`. Two pre-existing failures in `tests/integration/test_rg_scoring_model.py` are documented as unrelated (`mapped-consumers.xml`).

Still required before any checkbox: split-receipt→lock→actual worker-corpus binding, downstream authentic annotation readback, gating the remaining direct diagnostic consumers (`eval_scoring_nli.py`, `calibrate_scoring_ordinal.py`), and externally owned authority. `authentic_qualified=false` and `serving_authorized=false`.

### O16–O18 gauntlet closure increment — 2026-09-13

Run `codex-gauntlet-o16-o18-20260912T173523Z-28981`. T049–T057 are checked on local E/I/V evidence; authentic qualification stays blocked. This supersedes the 2026-09-12 omission rule:

- O16: `validate_scoring_training_data` now rejects an omitted or empty `allowed_purposes` with `PURPOSE_UNAUTHORIZED` (the earlier "omission admits training/regression only" behavior is historical). Missing required row identity fields report `DATA_IDENTITY_INVALID`. `test_data_provenance` asserts exact reason/exit/row identity for identity, origin, rights, purpose, content, digest and path-escape mutations plus `DATA_POLICY_INVALID` exit 3 and `AUTHENTIC_EVIDENCE_REQUIRED` exit 4. `test_training_boundary_purpose_tracing` proves a training-only corpus denies the diagnostic read and an evaluation-only corpus denies fitting. The direct-script and `-m` trainer entrypoints both run; the actual bounded trainer produced positive/negative/denied-rights/drift receipts under `bounded-trainer-receipt.json`.
- O17: near-duplicate review authority now binds registry revision (`REVIEWER_REGISTRY_REVISION_MISMATCH`), resolved person uniqueness (`REVIEWER_IDENTITY_DUPLICATE`), author conflict, expiry/scope and exact two-row digests; the renamed/paraphrased source-derived counterexample is caught through canonical lineage and blocks when lineage is missing. `scripts/admit_split_corpus.py` consumes a sealed split admission against a worker corpus with a digest-bound access log (`SPLIT_ADMISSION_MISSING`/4, `SPLIT_RECEIPT_CHANGED`/2, `SPLIT_CORPUS_CHANGED`/2, `SPLIT_ACCESS_BEFORE_SEALING`/2); `lock_comparison` emits a `scoring-comparison-lock-v4` when `split_receipt`/`split_admission` are bound and `run_scoring_comparison` verifies them at the worker corpus path.
- O18: author identity is resolved through the registry `person_id` so a `ghost` alias of a reviewer person is rejected with `REVIEWER_AUTHOR_CONFLICT`; adjudicator-same-person stays rejected. `validate_human_annotation` returns a `review_inventory` preserving both initial ratings and reports `agreement_basis=pre_adjudication_initial_ratings`; multi-criterion and invalid-row controls keep denominators honest. Legacy `DataCustody.human_admission` no longer emits self-generated `blind:*` receipts (`independent_blind_receipt=None`, `independent_evidence=False`) and has no production consumer.
- Evidence: `run.json`, `regression.xml` (23 passed), `G0.json`, `controls.json` (O16–O19 ACCEPTED, exit 0), `mutants/mutation-report.json` (all selective/canonical/reject-all probes detected), `bounded-trainer-receipt.json`, `E14.xml` (105 passed). Residual blocker: the statistical protocol remains bound to lock v3; the split-bound v4 path is verified at the lock/worker corpus layer only. `authentic_qualified=false`, `serving_authorized=false`.
