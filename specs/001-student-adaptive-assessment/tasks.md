# Tasks: Student Management & Adaptive Assessment (Non-MCQ)

**Input**: Design documents from `specs/001-student-adaptive-assessment/`  
**Prerequisites**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [contracts/](contracts/)  
**Readiness State**: Implementation-Ready

---

## Phase 1: Setup & Database Schema (Shared Infrastructure)

**Purpose**: Establish database tables, foreign keys, constraints, and Row-Level Security policies.

- [ ] **T001**: Create database migration `src/khtn/persistence/migrations/023_student_adaptive_assessments.sql` implementing tables: `questions`, `question_rubrics`, `assignments`, `student_drafts`, `student_submissions`, `student_evaluations`, `student_mastery_states`, and `outbox_scoring_intents`.
- [ ] **T002**: Add RLS tenant-scoping policies (`tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid`) and grants to `khtn_runtime` role.
- [ ] **T003**: Apply and verify database migration using `python scripts/migrate.py --local`.

---

## Phase 2: User Story 1 - Teacher Non-MCQ Question & Rubric Authoring (Priority: P1)

**Goal**: Enable teachers to author free-response questions with structured analytic rubrics and versioned revisions.

- [ ] **T004 [US1]**: Implement domain model and validation in `src/khtn/domain/assessment_authoring.py` for creating and updating questions with multi-criterion rubrics.
- [ ] **T005 [US1]**: Enforce rubric validation: each criterion must have `max_points > 0`, non-empty description, benchmark exemplars, and valid misconception codes.
- [ ] **T006 [US1]**: Implement rubric revisioning: editing an active question locks the existing version and creates a new incremental version (`question_rubrics.version + 1`).
- [ ] **T007 [US1]**: Create REST API endpoints in `src/khtn/api/questions.py` (`POST /api/v1/questions`, `GET /api/v1/questions`, `PUT /api/v1/questions/{id}`) conforming to `contracts/question-authoring.json`.
- [ ] **T008 [US1]**: Add unit tests in `tests/unit/test_question_authoring.py` asserting rubric criteria point validation and version immutability.

---

## Phase 3: User Story 2 - Student Answering & Draft Auto-Saving (Priority: P1)

**Goal**: Deliver a student answering interface with 15-second draft auto-saving and idempotent submission.

- [ ] **T009 [US2]**: Implement assignment distribution service in `src/khtn/domain/assignments.py` linking classes/students to published questions.
- [ ] **T010 [US2]**: Implement draft persistence in `src/khtn/domain/student_drafts.py` (`upsert_draft`) saving in-progress student answers.
- [ ] **T011 [US2]**: Implement idempotent submission handler in `src/khtn/domain/student_submissions.py` (`submit_answer`) committing submission snapshot and registering `outbox_scoring_intents` in a single transaction.
- [ ] **T012 [US2]**: Create REST API endpoints in `src/khtn/api/submissions.py`:
  - `POST /api/v1/assignments/{id}/draft` (auto-sync every 15s)
  - `POST /api/v1/assignments/{id}/submit` (idempotent finalization)
  - `GET /api/v1/assignments/{id}/status` (polling submission and evaluation state)
- [ ] **T013 [US2]**: Add integration tests in `tests/integration/test_submission_resilience.py` verifying draft recovery and duplicate submission rejection (`HTTP 409` or identical receipt).

---

## Phase 4: User Story 3 - Automated Semantic Scoring & Misconception Diagnostics (Priority: P2)

**Goal**: Asynchronously evaluate student answers against rubrics with temperature 0.0, prompt injection defense, and structured schema verification.

- [ ] **T014 [US3]**: Implement scoring prompt builder in `src/khtn/domain/semantic_evaluator.py` enclosing student text inside `<student_untrusted_response>` data delimiters.
- [ ] **T015 [US3]**: Implement LLM scoring client invoking structured output with temperature `0.0`, returning criteria breakdown, awarded points, feedback, and detected misconception codes.
- [ ] **T016 [US3]**: Implement mathematical scoring oracle in `src/khtn/domain/scoring_validator.py` verifying:
  - `0.0 <= criterion.awarded_points <= criterion.max_points`
  - `sum(criteria.awarded_points) == total_score`
  - Automatic fallback to `SCORING_FALLBACK_REVIEW` if schema or math validation fails.
- [ ] **T017 [US3]**: Add worker task in `src/khtn/worker.py` polling `outbox_scoring_intents` with `FOR UPDATE SKIP LOCKED`, updating submission state to `SCORED`.
- [ ] **T018 [US3]**: Add watchdog task in `src/khtn/worker.py` (`reconcile_orphaned_scoring_jobs`) recovering stranded jobs older than 180s.
- [ ] **T019 [US3]**: Add adversarial test suite in `tests/unit/test_prompt_injection_defense.py` verifying prompt injection strings cannot alter grading logic.

---

## Phase 5: User Story 4 - Teacher Review Queue & Score Override Audit (Priority: P2)

**Goal**: Provide teachers with a review interface to inspect AI grades, override scores, and approve official records (Circular 22 compliance).

- [ ] **T020 [US4]**: Implement teacher review service in `src/khtn/domain/evaluation_review.py` supporting 1-click batch approval and point/feedback overrides.
- [ ] **T021 [US4]**: Add audit logger recording every score change in `audit_events` with actor ID, original score, modified score, and teacher justification.
- [ ] **T022 [US4]**: Create review queue API endpoints in `src/khtn/api/evaluations.py` (`GET /api/v1/evaluations/review-queue`, `POST /api/v1/evaluations/{id}/override`).
- [ ] **T023 [US4]**: Add integration tests in `tests/integration/test_teacher_override.py` asserting audit event recording and state transition to `TEACHER_APPROVED`.

---

## Phase 6: User Story 5 - Knowledge Graph Traversal & Learning Path Diagnosis (Priority: P3)

**Goal**: Trace student deficiencies through curriculum prerequisite graph and update longitudinal mastery states.

- [ ] **T024 [US5]**: Implement bounded BFS prerequisite traversal in `src/khtn/domain/knowledge_diagnostics.py` searching prerequisite edges (`max_depth = 4`).
- [ ] **T025 [US5]**: Implement Bayesian mastery state updater aggregating recent attempts into confidence bands (`INSUFFICIENT`, `PRELIMINARY`, `CORROBORATED`, `CONFLICTED`).
- [ ] **T026 [US5]**: Create student learning path API in `src/khtn/api/analytics.py` (`GET /api/v1/analytics/student/{id}/learning-path`) conforming to `contracts/learning-path-analytics.json`.
- [ ] **T027 [US5]**: Add unit tests in `tests/unit/test_knowledge_graph_traversal.py` verifying acyclic bounds and prerequisite gap identification.

---

## Phase 7: User Story 6 - Adaptive Question Recommendation & Teacher Instructional Planning (Priority: P3)

**Goal**: Recommend targeted practice to students and generate class-wide deficiency heatmaps and remedial lesson recommendations for teachers.

- [ ] **T028 [US6]**: Implement question recommendation engine in `src/khtn/domain/adaptive_recommender.py` selecting 2 targeted foundational practice items for corroborated gaps.
- [ ] **T029 [US6]**: Implement class instructional planner in `src/khtn/domain/instructional_planner.py` aggregating class mastery heatmaps and identifying top 3 class-wide skill bottlenecks.
- [ ] **T030 [US6]**: Create instructional planning API in `src/khtn/api/analytics.py` (`GET /api/v1/analytics/class/{id}/instructional-plan`).
- [ ] **T031 [US6]**: Add integration tests in `tests/integration/test_instructional_planner.py` verifying class aggregation and recommended remedial intervention cards.

---

## Phase 8: Frontend Web Interfaces & End-to-End Gauntlet

**Goal**: Build intuitive web surfaces for teachers and students and run full automated verification.

- [ ] **T032 [UI]**: Build Teacher Question Studio UI in `web/question_studio.html` & `web/question_studio.js` (prompt editor, formula preview, rubric builder).
- [ ] **T033 [UI]**: Build Student Assessment Workspace in `web/student_exam.html` & `web/student_exam.js` (15s auto-save indicator, formula input, submit button).
- [ ] **T034 [UI]**: Build Teacher Review & Override Queue UI in `web/teacher_review.html` & `web/teacher_review.js`.
- [ ] **T035 [UI]**: Build Teacher Instructional Planning Dashboard in `web/instructional_planner.html` & `web/instructional_planner.js` (class mastery heatmap, top gaps, lesson plans).
- [ ] **T036 [E2E]**: Run full end-to-end verification suite across all 6 User Stories and verify zero regression in existing test suites (`pytest`).
