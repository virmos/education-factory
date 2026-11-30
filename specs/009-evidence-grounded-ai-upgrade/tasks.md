# Planned implementation and verification tasks

**Status: Draft; every task is unchecked.** Partial W0 CLI inventory work is recorded in [implementation-status.md](implementation-status.md); no complete task or runtime qualification is claimed. The 18 obligations expand into 54 evaluator/implementation/verification tasks. Model, school and external integration gates may remain blocked while mechanical work progresses. The wave plan deliberately distinguishes early fixture work from later authentic verification.

Implement evaluator before product change, then obtain native proof. Run inherited routing as well as new selectors; do not replace browser/worker/artifact checks with the proposed pytest selectors. Each consumer must exercise valid, invalid/boundary, identity/authority, stale/context-switch and replay cases where applicable. Actual commands for new evaluators become executable only when their files exist.

Dependencies: freeze protocol and route contract first; gateway/packet precede router execution; authority/explanation precede learning-loop/report changes; retrieval and gateway precede lesson composition. Isolation is continuous, although real deployment qualification is W6. Rollout follows all affected native and external gates.

## AI-001 — Evaluation protocol and capability-loss baseline (FR-011)

Owner: evaluation lead. Dependency: Protocol can be implemented in W0; authentic comparison verification remains W5.

- [ ] **T001** Define fail-first evaluator `tests/integration/test_ai_upgrade_evaluation.py::test_protocol`. Reject: Missing/refused attempts or consumed R6 labeled fresh makes qualification invalid. Control: Same complete frozen inventory remains valid.
- [ ] **T002** Implement at `scripts/compare_scoring_candidates.py, existing custody and acceptance gates`; preserve existing contracts and document migration/authority changes.
- [ ] **T003** Execute evaluator and CLI + MODEL proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-002 — Criterion kinds and routing round trip (FR-001)

Owner: assessment lead. Dependency: W0 contract/fail-first fixture; W1 routing implementation.

- [ ] **T004** Define fail-first evaluator `tests/integration/test_ai_upgrade_routing.py::test_kind_roundtrip`. Reject: A numeric or manual criterion routes semantic siblings away from the selected adapter. Control: Mixed semantic/numeric/manual all keep their declared route.
- [ ] **T005** Implement at `scoring_contract.py, assessment_authoring.py, assessment_scoring.py, question_studio.js`; preserve existing contracts and document migration/authority changes.
- [ ] **T006** Execute evaluator and API + WORKER + BROWSER proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-003 — Frozen proposal provenance (FR-002)

Owner: backend lead. Dependency: After route contract.

- [ ] **T007** Define fail-first evaluator `tests/integration/test_ai_upgrade_receipts.py::test_provenance`. Reject: Rubric/answer/model identity changes across replay without new proposal. Control: Identical packet reproduces exact receipt projection.
- [ ] **T008** Implement at `proposed proposal/context records and provider adapter`; preserve existing contracts and document migration/authority changes.
- [ ] **T009** Execute evaluator and DATABASE + WORKER proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-004 — Exact composition and semantic disagreement (FR-003)

Owner: assessment lead. Dependency: After packet and route implementation.

- [ ] **T010** Define fail-first evaluator `tests/integration/test_ai_upgrade_routing.py::test_mixed_authority`. Reject: Unknown/manual criterion becomes zero or model awards final authority. Control: Known objective score remains exact and incomplete total remains null.
- [ ] **T011** Implement at `scoring_validator.py, semantic_evaluator.py, proposed criterion composer`; preserve existing contracts and document migration/authority changes.
- [ ] **T012** Execute evaluator and API + WORKER proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-005 — Typed provider failures and accounted attempts (FR-005)

Owner: AI engineer. Dependency: Protocol fixtures are not live model quality.

- [ ] **T013** Define fail-first evaluator `tests/integration/test_ai_upgrade_gateway.py::test_failure_matrix`. Reject: Invalid/refused response appears successful or repair usage is lost. Control: Valid response retains attempt identity and exact usage.
- [ ] **T014** Implement at `assessment_scoring.py, shared library provider patterns`; preserve existing contracts and document migration/authority changes.
- [ ] **T015** Execute evaluator and HTTPS_FIXTURE + WORKER proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-006 — Frozen inputs and current publication validity (ER-001)

Owner: backend lead. Dependency: After proposal persistence.

- [ ] **T016** Define fail-first evaluator `tests/integration/test_ai_upgrade_lifecycle.py::test_frozen_current`. Reject: Explicitly withdrawn source/revoked scope can publish, or ordinary newer rubric publication invalidates an older frozen attempt. Control: Unchanged authorized packet and older still-valid published rubric publish after teacher review.
- [ ] **T017** Implement at `jobs.py, worker.py, context_authority.py`; preserve existing contracts and document migration/authority changes.
- [ ] **T018** Execute evaluator and DATABASE + WORKER proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-007 — Local idempotency with uncertain remote execution (ER-002)

Owner: backend lead. Dependency: After durable provider attempt.

- [ ] **T019** Define fail-first evaluator `tests/integration/test_ai_upgrade_lifecycle.py::test_lost_response`. Reject: Lost ACK causes duplicate local operation or unrecorded attempt. Control: Same key/body reuses operation; different body409.
- [ ] **T020** Implement at `commands.py, jobs.py, gateway attempt receipts`; preserve existing contracts and document migration/authority changes.
- [ ] **T021** Execute evaluator and API + WORKER proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-008 — Evidence explanation and teacher readback (FR-004)

Owner: frontend lead. Dependency: After authority composition.

- [ ] **T022** Define fail-first evaluator `tests/integration/test_ai_upgrade_explanations.py::test_views`. Reject: Existing quote falsely treated as semantic proof; stale card remains actionable. Control: Supported judgment highlights correct revision; learner sees approved projection.
- [ ] **T023** Implement at `evaluation_review.py, teacher_review.js, student_exam.js`; preserve existing contracts and document migration/authority changes.
- [ ] **T024** Execute evaluator and API + BROWSER + ARTIFACT proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-009 — Atomic authority publication and sibling projections (ER-003)

Owner: backend lead. Dependency: After review workflow.

- [ ] **T025** Define fail-first evaluator `tests/integration/test_ai_upgrade_lifecycle.py::test_authority_replay`. Reject: Crash after decision commit duplicates or loses projection. Control: Replay yields one event and matching readbacks.
- [ ] **T026** Implement at `evidence_events.py, canonical_replay.py, worker.py, exports`; preserve existing contracts and document migration/authority changes.
- [ ] **T027** Execute evaluator and DATABASE + WORKER + ARTIFACT proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-010 — Accessible and truthful Vietnamese states (NFR-002)

Owner: frontend lead. Dependency: After visible explanation surfaces.

- [ ] **T028** Define fail-first evaluator `tests/integration/test_ai_upgrade_accessibility.py::test_review_flow`. Reject: Null score displays0 or keyboard cannot complete review. Control: Valid zero is0; unknown says unscored; keyboard and390px control.
- [ ] **T029** Implement at `web/teacher_review.js, student_exam.js, lesson-plans.js`; preserve existing contracts and document migration/authority changes.
- [ ] **T030** Execute evaluator and BROWSER proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-011 — Scoped semantic retrieval and citation integrity (FR-006)

Owner: content/AI lead. Dependency: Use reviewed retrieval corpus.

- [ ] **T031** Define fail-first evaluator `tests/integration/test_ai_upgrade_retrieval.py::test_packet_scope`. Reject: Foreign/withdrawn/unsent source cited or relevant paraphrase missing. Control: Equivalent authorized query finds supported passage; absent source explicit.
- [ ] **T032** Implement at `library/service.py, grounding.py, context.py, extraction.py`; preserve existing contracts and document migration/authority changes.
- [ ] **T033** Execute evaluator and API + MODEL + BROWSER proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-012 — Grounded lesson alternatives and section revision (FR-007)

Owner: AI/application lead. Dependency: After packet retrieval and gateway.

- [ ] **T034** Define fail-first evaluator `tests/integration/test_ai_upgrade_lessons.py::test_candidate_lifecycle`. Reject: Model changes locked time/equipment or unrelated section during regeneration. Control: Novel feasible candidate survives; unchanged section hash preserved.
- [ ] **T035** Implement at `lesson_provider.py, lesson_worker.py, execution_spec.py, lesson editor/export`; preserve existing contracts and document migration/authority changes.
- [ ] **T036** Execute evaluator and WORKER + BROWSER + ARTIFACT proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-013 — Rich rubric and equivalent differentiation (FR-008)

Owner: assessment/content lead. Dependency: After new evaluator kinds.

- [ ] **T037** Define fail-first evaluator `tests/integration/test_ai_upgrade_variants.py::test_rubric_variant`. Reject: Generic criterion masquerades as reviewed semantic rubric or key leaks. Control: Teacher-reviewed criteria and equivalent objective survive publication.
- [ ] **T038** Implement at `library_assessments.py, assessment_variants.py, questions API`; preserve existing contracts and document migration/authority changes.
- [ ] **T039** Execute evaluator and API + BROWSER + ARTIFACT proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-014 — Qualified hypotheses and next-check loop (FR-009)

Owner: education/application lead. Dependency: After approved assessment and lesson evidence.

- [ ] **T040** Define fail-first evaluator `tests/integration/test_ai_upgrade_learning_loop.py::test_followup`. Reject: Repeated model hypotheses create a confirmed deficiency without new evidence. Control: Unknown, observed, recovered and corroborated controls remain distinct.
- [ ] **T041** Implement at `knowledge_diagnostics.py, instruction.py, adaptive_recommender.py`; preserve existing contracts and document migration/authority changes.
- [ ] **T042** Execute evaluator and API + WORKER + BROWSER proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-015 — Narrative fact links and correct populations (FR-010)

Owner: application lead. Dependency: After effective revision projections.

- [ ] **T043** Define fail-first evaluator `tests/integration/test_ai_upgrade_reports.py::test_narrative_lineage`. Reject: Fluent sentence invents a fact or stale denominator. Control: Every factual sentence maps to current approved claim; suggestion labeled.
- [ ] **T044** Implement at `claims.py, reporting.py, aggregate_snapshot.py, renderers`; preserve existing contracts and document migration/authority changes.
- [ ] **T045** Execute evaluator and API + BROWSER + ARTIFACT proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-016 — Full workload, deadlines and economics (NFR-003)

Owner: operations/eval lead. Dependency: W5 includes FR011 authentic/teacher outcome verification.

- [ ] **T046** Define fail-first evaluator `tests/integration/test_ai_upgrade_evaluation.py::test_cost_latency`. Reject: Fast successful subset hides failed attempts or provider repair cost. Control: 1000-attempt workload includes every terminal outcome.
- [ ] **T047** Implement at `existing benchmark_scoring_runtime.py plus operation runtime trace`; preserve existing contracts and document migration/authority changes.
- [ ] **T048** Execute evaluator and RUNTIME + MODEL proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-017 — Scope purpose and ecosystem qualification (NFR-001)

Owner: operations lead. Dependency: Core scope tests run from W1; real deployment/integration gate in W6.

- [ ] **T049** Define fail-first evaluator `tests/integration/test_ai_upgrade_scope.py::test_all_consumers`. Reject: Queued/cache/export/connector path exposes foreign or revoked data. Control: Authorized same-tenant workflow survives with reconciled connector readback.
- [ ] **T050** Implement at `scope/admission/cache/export/vendor surfaces and deletion replay`; preserve existing contracts and document migration/authority changes.
- [ ] **T051** Execute evaluator and API + WORKER + BROWSER + ARTIFACT + EXTERNAL proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.

## AI-018 — Safe rollout and exact-manifest acceptance (FR-012)

Owner: release lead. Dependency: Final inheritance and A1–A6 reconciliation.

- [ ] **T052** Define fail-first evaluator `tests/integration/test_ai_upgrade_release.py::test_qualification`. Reject: Incomplete/mock/stale evidence enables serving or rollback destroys history. Control: Qualified exact local manifest remains local; explicit authorized pilot scope only.
- [ ] **T053** Implement at `existing acceptance/release routing, feature flags and migrations`; preserve existing contracts and document migration/authority changes.
- [ ] **T054** Execute evaluator and CLI + DATABASE + WORKER + EXTERNAL proof; retain exact source/fixture/model/policy hashes, failed negative control, successful nearest control and same-consumer readbacks. Block affected qualification; preserve failed record and rerun exact scenario plus control.
