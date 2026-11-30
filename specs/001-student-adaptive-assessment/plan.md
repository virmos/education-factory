# Implementation Plan: Student Management & Adaptive Assessment (Non-MCQ)

**Branch**: `001-student-adaptive-assessment` | **Date**: 2026-09-09 | **Spec**: [spec.md](spec.md)  
**Readiness State**: Implementation-Ready

---

## Summary

Build an end-to-end adaptive assessment subsystem within the existing FastAPI/PostgreSQL architecture (`src/khtn`) providing:
1. Teacher Non-MCQ question authoring with versioned multi-criteria analytic rubrics.
2. Resilient student answering workspace with 15-second IndexedDB + backend draft auto-saving and idempotent submission.
3. Asynchronous semantic scoring workers executing temperature `0.0` LLM rubric evaluation with prompt injection boundaries and structured schema validation.
4. Human-in-the-loop teacher review queue with full audit history (Circular 22 & Vietnam AI Law compliance).
5. Curriculum DAG traversal for prerequisite knowledge gap identification.
6. Adaptive question recommendation and teacher instructional planning heatmaps.

---

## Technical Context

- **Language & Runtime**: Python 3.12, FastAPI 0.116, Uvicorn, psycopg 3.2 (with connection pool).
- **Storage & RLS**: PostgreSQL 15+ with Row-Level Security (`tenant_id`), JSONB indexing, and transactional outbox queues.
- **AI Inference Engine**: Structured JSON generation with Pydantic schema validation; temperature `0.0`; strict input framing (`<student_untrusted_response>`).
- **Testing Suite**: `pytest` (unit & integration), adversarial injection replay tests, Playwright browser captures.
- **Reliability & Performance**:
  - P95 submission latency < 150ms.
  - P95 worker evaluation turnaround < 10s per student.
  - Zero work loss under simulated network drop during 15s auto-save intervals.

---

## Constitution Check

- [x] **Human-in-the-Loop AI Grading**: System mandates teacher review queue and audit log tracking for all score modifications.
- [x] **Multi-Tenant Scoping**: All queries filter by `tenant_id` and verified user identities (`authorize_student`, `authorize_class`).
- [x] **Durable Worker Receipts**: Worker tasks use transactional outbox and commit durable per-submission receipts before completion.
- [x] **Adversarial Input Containment**: Student answers strictly isolated from LLM system instructions.

---

## Execution Phases & Components

### Phase 1: Database Migrations & Domain Persistence
- Migration file `023_student_adaptive_assessments.sql` creating:
  - `questions` & `question_rubrics` (versioned)
  - `assignments`
  - `student_drafts`
  - `student_submissions`
  - `student_evaluations`
  - `student_mastery_states`
  - `outbox_scoring_intents`

### Phase 2: Domain Services (`src/khtn/domain/`)
- `assessment_authoring.py`: Question creation, rubric versioning, and validation.
- `assessment_submissions.py`: Draft synchronization, idempotent submission commit, and outbox intent registration.
- `semantic_evaluator.py`: AI inference prompt preparation, schema parsing, criteria point summation verification, and misconception tagging.
- `knowledge_diagnostics.py`: Bounded BFS traversal of prerequisite graph, Bayesian mastery score aggregation, and root gap detection.
- `instructional_planner.py`: Class-wide mastery heatmap aggregation, student difficulty clustering, and targeted intervention generation.

### Phase 3: Background Worker Engine (`src/khtn/worker.py`)
- Outbox processor polling `outbox_scoring_intents` with row locking (`FOR UPDATE SKIP LOCKED`).
- Reconciler watchdog task (`reconcile_orphaned_scoring_jobs`) recovering stranded jobs.

### Phase 4: REST API Endpoints (`src/khtn/api/`)
- `/api/v1/questions`: Authoring & listing.
- `/api/v1/assignments`: Publishing & class scheduling.
- `/api/v1/assignments/{id}/draft`: 15s idempotent draft sync.
- `/api/v1/assignments/{id}/submit`: Final submission with idempotency key.
- `/api/v1/evaluations/review-queue`: Teacher grading queue & score override.
- `/api/v1/analytics/student/{id}/learning-path`: Prerequisite gap map & recommendations.
- `/api/v1/analytics/class/{id}/instructional-plan`: Class mastery heatmap & intervention cards.

### Phase 5: Web UI Frontend (`web/`)
- Teacher Question Studio & Rubric Builder.
- Student Free-Response Workspace with formula preview and auto-save indicator.
- Teacher Grading & Override Queue.
- Teacher Class Mastery & Instructional Planning Dashboard.
