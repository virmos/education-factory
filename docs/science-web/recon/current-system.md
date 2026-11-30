# Current System Map — Web Science Reconnaissance

Status: read-only reconnaissance report. No application code was modified.
Repository inspected: `/home/ubuntu/Documents/education`, working tree at commit
`af45508` (2026-09-27). Evidence collected 2026-11-21.

This document separates **Observation** (directly visible in a cited file) from
**Inference** (a judgement drawn from that evidence). It does not assert learning
efficacy, teacher-time savings, legal permission, content rights, or school
acceptance. The repository itself states that the current build is synthetic and
not accepted for school use (`README.md:3-8`).

Citation convention: full paths are used at first mention and wherever
ambiguity matters. For compactness, migration files are then abbreviated by
number (for example `023` means
`src/khtn/persistence/migrations/023_student_adaptive_assessments.sql`), and
module names are abbreviated after their directory has been established (for
example `src/khtn/domain/assessment_authoring.py`,
`src/khtn/library/service.py`, and `src/khtn/api/auth.py`).

Companion reconnaissance documents in this directory: `docs/science-web/recon/content-assets.md`
(content and pedagogy assets), `docs/science-web/recon/ux-audit.md` (surfaces and accessibility), and
`docs/science-web/recon/domain-market.md` (domain and market). This document is the runtime, data-model
and reuse cartography; it does not duplicate their asset-level or UX findings.

---

## 0. What kind of system this actually is

**Observation.** The repository contains two applications:

1. A preserved legacy SQLite prototype, `server.py` (standard-library
   `ThreadingHTTPServer`, SQLite, `data/demo.db`) with `index.html`, `app.js` and
   `styles.css` at the repository root (`server.py:1-34`, `index.html:10-133`).
2. The current application under `src/khtn`: a FastAPI modular monolith over
   PostgreSQL, with static ES-module front ends under `web/` and CLI workers
   (`src/khtn/main.py:76-192`, `src/khtn/worker.py:289-353`).

**Observation.** `docs/system-design/README.md:7-9` explicitly says the design
suite `00`–`09` is "speculative and aspirational with respect to the current
repository: it describes the target platform, not a line-by-line map of the code
that exists today." Several claims in that suite are therefore not evidence of
current behaviour: Redis queues, pgvector, SSE, a PWA with IndexedDB, JWT access
tokens, and a SymPy-based symbolic scorer. The actual stack is Postgres, CLI
workers, server-held draft rows, opaque sessions, and a custom deterministic
scorer.

**Observation.** The current application is explicitly teacher-in-the-loop:
assessment evaluations are drafts until a teacher approves them
(`.specify/memory/constitution.md:7-11`; `src/khtn/domain/evidence_admission.py:13-36`).
That is not a UI convention. It is the admission condition for mastery,
recommendations and class aggregates.

**Inference.** The current system is best understood as a **school-scoped,
teacher-mediated assessment and evidence platform**, not a self-serve learning
product. The parts most reusable for Web Science are the content-versioning
spine, the item/rubric model, the immutable evaluation lineage, and the source
library pipeline. The parts least reusable are the class/enrollment authorization
model, the teacher-approval gate on learner evidence, and the absence of any
textbook, phenomenon, media, or open-learner domain.

---

## 1. Runtime and stack

### 1.1 Language and library versions

| Item | Current value | Evidence |
|---|---|---|
| Python | `>=3.11,<3.13`; local venv is CPython 3.12.0 | `pyproject.toml:8`; `.venv/bin/python --version` |
| Web framework | FastAPI `0.116.1` | `pyproject.toml:10` |
| ASGI server | Uvicorn `0.35.0` | `pyproject.toml:11` |
| Database driver | psycopg `3.2.9` with binary and pool extras | `pyproject.toml:12` |
| Settings and validation | pydantic-settings `2.10.1` | `pyproject.toml:13` |
| OIDC | authlib `1.6.7` | `pyproject.toml:14` |
| HTTP client | httpx `0.28.1` | `pyproject.toml:15` |
| Object storage client | boto3 `1.40.18` (optional S3 backend) | `pyproject.toml:16` |
| Documents | pymupdf `1.28.2`, reportlab `5.0.1`, Pillow `12.3.0`, python-docx `1.2.0` | `pyproject.toml:18-21` |
| ML extra | torch `2.8.0`, transformers `4.56.2`, numpy, sentencepiece, safetensors | `pyproject.toml:25-26` |
| Front end | No framework and no build step; plain HTML, CSS and ES modules | `web/index.html:1-62`, `web/assessment.js:1-28` |
| Tests and lint | pytest `8.4.2`, ruff `0.12.12` | `pyproject.toml:33-34` |

**Observation.** There is no Node package manifest and no bundler configuration in
the repository root. Browser modules are served directly as static files by
explicit route allowlists (`src/khtn/main.py:150-191`).

### 1.2 Process model

**Observation.** The web process is a single Uvicorn application created by
`create_app`; in synthetic mode it binds to loopback only (`src/khtn/__main__.py:14-18`).
The application opens one runtime connection pool (1–6 connections) and one
identity pool (1–3) (`src/khtn/persistence/db.py:8-13`).

**Observation.** Asynchronous work is performed by separately started CLI worker
loops, one tenant at a time:

- `python -m khtn.worker --tenant <uuid>` handles exports, paper extraction,
  scoring outbox jobs, proposal scoring, lesson jobs and vendor delivery
  (`src/khtn/worker.py:289-353`).
- `python -m khtn.library.worker --tenant <uuid> --kind extract|generate|map|graph|cleanup`
  handles source ingestion, question generation, graph proposals and object
  cleanup (`src/khtn/library/worker.py:227-256`).
- `scripts/migrate.py` runs schema migrations as an owner role, not the runtime
  role (`scripts/migrate.py:26-83`).

**Observation.** There is no Redis, Kafka, Celery, RabbitMQ, scheduler daemon, or
SSE endpoint in `src/khtn`. Durable coordination is built from PostgreSQL tables:
`durable_jobs`, `outbox_scoring_intents`, `evaluation_projection_outbox`,
`library_provider_permits`, and `library_provider_waiters`
(`src/khtn/persistence/migrations/006_durable_jobs.sql:1-19`,
`src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:122-131`,
`src/khtn/persistence/migrations/030_evaluation_evidence_lineage.sql:45-57`,
`src/khtn/persistence/migrations/021_library_provider_admission.sql:1-23`).

**Inference.** The operational unit is "one web process plus N worker processes
sharing one PostgreSQL database." Scaling is by adding worker processes and
database capacity, not by adding a broker. A Web Science deployment that assumes
Redis, a vector database, or serverless queues would be adding new infrastructure,
not reusing this one.

### 1.3 Database, roles and tenancy

**Observation.** PostgreSQL is mandatory. Settings reject any DSN that does not
start with `postgresql://` (`src/khtn/config.py:147-149`). There are two database
roles:

- `khtn_runtime` for request and worker access.
- `khtn_identity` for accounts and sessions.

The runtime role is rejected at startup if it is a superuser, has `BYPASSRLS`, or
owns public tables (`src/khtn/persistence/db.py:18-23`). `khtn_identity` can read
account mappings and manage sessions but cannot read learner tables
(`src/khtn/persistence/migrations/001_foundation.sql:38-55`;
`docs/implementation/local-operations.md:30-36`).

**Observation.** Every scoped transaction sets transaction-local
`app.tenant_id` and `app.actor_id` before any query, then applies a 5-second
statement timeout and 2-second lock timeout
(`src/khtn/persistence/db.py:29-36`). Row-level security policies use
`NULLIF(current_setting('app.tenant_id', true), '')::uuid`, so an unset context is
default-deny (`src/khtn/persistence/migrations/002_authorization.sql:13-17`).

**Observation.** The schema is applied by 56 checksummed SQL files
(`001`–`056`). The migration runner records each file's SHA-256 and refuses to
continue if an applied file changes (`scripts/migrate.py:35-50`). A grep of the
migration directory finds 117 `CREATE TABLE` statements and 47 `CREATE TRIGGER`
statements. RLS is enabled and forced both by explicit statements and by
`DO` loops over table arrays (for example
`src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:148-157`).

**Observation.** The migration set contains tables for identity, evidence,
imports, reporting, durable jobs, instructional workflows, vendor delivery,
telemetry, teacher library, adaptive assessment, lesson planning, pedagogical
recommendations, evaluation lineage, paper imports, blueprints, variants,
feedback bundles, data review, curriculum graph guards, equations, criterion
observations, taxonomy crosswalks, book-graph imports, and AI scoring packets.

### 1.4 Storage

**Observation.** There are three storage modes:

1. **PostgreSQL bytea (default).** Library originals are stored in
   `library_objects.content` (`src/khtn/library/objects.py:118-123`;
   `src/khtn/persistence/migrations/015_teacher_library.sql:36-39`).
2. **S3-compatible object storage (optional).** If `library_object_backend` is
   `s3`, bytes are staged in PostgreSQL, then promoted to S3 with a SHA-256
   checksum and a read-back verification (`src/khtn/config.py:60-65`;
   `src/khtn/library/objects.py:13-51, 95-151`). The active bucket must be
   unversioned; deletion is repaired through `library_object_cleanup`
   (`src/khtn/persistence/migrations/019_library_objects.sql:5-7`).
3. **Database bytea for generated artifacts.** Report exports are stored as
   `csv_bytes` and `xlsx_bytes` in `export_manifests`
   (`src/khtn/persistence/migrations/005_reporting.sql:23-30`); feedback bundles store `content` bytea
   (`src/khtn/persistence/migrations/034_remediation_integration.sql:185-208`); lesson exports store `bytes`
   (`src/khtn/persistence/migrations/024_lesson_plan_generator.sql:101-111`).

**Observation.** Paper scans are stored as original bytes in
`paper_import_objects.content` (`src/khtn/persistence/migrations/034_remediation_integration.sql:1-13`).
There is no EXIF-stripping step on that original blob; the image decoder is used
for analysis, not for rewriting the stored file (`src/khtn/application/paper_assessments.py:150-179, 323-337`).

**Inference.** Media storage exists, but it is document storage plus scan
storage. There is no asset model for phenomenon images/video, no derivative
pipeline, no CDN, and no media-specific retention or moderation layer.

### 1.5 Authentication and authorization

**Observation.** Browser authentication is an opaque server-side session:

- Cookie name `khtn_session`, SHA-256 token hash stored in `auth_sessions`.
- Non-GET requests require an `X-CSRF-Token` header matching the stored CSRF
  token.
- Sessions rotate on login and are revoked on logout.
- Synthetic accounts are rejected outside synthetic mode.
  (`src/khtn/api/auth.py:15-50, 68-75`)

**Observation.** Production OIDC is authorization-code + PKCE + nonce, with
issuer discovery, RS256/ES256 ID-token validation, one-use state, and
pre-provisioned account mapping. There is no auto-enrollment. Administrator and
lead roles require an ACR value from configured privileged ACRs
(`src/khtn/api/oidc.py:24-108`).

**Observation.** Roles are `teacher`, `lead`, `administrator`, and `student`
(`src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:2-3`). Class access is granted through
`memberships.actions` arrays such as `read`, `assign`, `instruct`, `comment`,
`export`, `import`, `evidence`, `lesson_author`, `lesson_review`, and
`classroom_profile_manage` (`src/khtn/persistence/migrations/001_foundation.sql:28-36`;
`src/khtn/domain/scope.py:23-48`). Students additionally need a
`students.user_id` mapping and a current enrollment
(`src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:4-6`;
`src/khtn/domain/assessment_common.py:36-57`).

**Observation.** There is no JWT access-token flow, refresh-token family, API key
authentication, parent role, or public guest identity. The OIDC flow ends in the
same opaque session cookie (`src/khtn/api/oidc.py:102-107`).

### 1.6 Front end

**Observation.** The UI is server-hosted static HTML with ES modules:

- Teacher workspace: `web/index.html`, `web/workspace.js`, `web/workflows.js`,
  `web/reporting.js`, `web/team.js`.
- Question studio and blueprint/variant authoring: `web/question_studio.html`,
  `web/question_studio.js`.
- Student exam: `web/student_exam.html`, `web/student_exam.js`.
- Teacher review: `web/teacher_review.html`, `web/teacher_review.js`.
- Library: `web/library.html`, `web/library.js`.
- Paper review: `web/paper_review.html`, `web/paper_review.js`.
- Lesson plans and instructional planner: `web/lesson-plans.html`,
  `web/instructional_planner.html`.
- Algorithm observatory (synthetic only): `web/algorithm-lab.html`
  (`src/khtn/main.py:182-185`).

**Observation.** The student runtime autosaves every 15 seconds to
`localStorage` and to `/assignments/{id}/draft`, restores drafts on load, and keeps
an idempotency key per assignment/question (`web/student_exam.js:10, 22-37, 116-128, 272-287`).
It does not register a service worker, does not use IndexedDB, and does not queue
submissions for later delivery.

**Observation.** The UI is Vietnamese-first (`<html lang="vi">` in
`web/index.html:2`), with Vietnamese labels and messages throughout. The only
English option is a generation-language setting for library content
(`src/khtn/library/contracts.py:63`; `web/library.html:13`). There is no locale
selection stored on users or tenants, and no translated UI catalogue.

**Observation.** The request boundary enforces same-origin for non-GET requests,
JSON content type, body-size caps, request IDs, `Cache-Control: no-store`,
`X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and a
self-only CSP with no inline scripts, no third-party scripts, and `frame-ancestors
'none'` (`src/khtn/main.py:18-73`).

---

## 2. Component inventory

| Module path | Responsibility | Key entry points |
|---|---|---|
| `src/khtn/main.py` | App factory, middleware, exception envelope, router registration, static allowlist | `create_app` (`76-192`), `RequestBoundary` (`18-73`), `/api/v1/health` (`147-149`) |
| `src/khtn/config.py` | Environment settings, mode validation, local synthetic helper | `Settings` (`22-150`), `local_settings` (`153-177`) |
| `src/khtn/__main__.py` | Uvicorn launcher, loopback enforcement in synthetic mode | `main` (`8-18`) |
| `src/khtn/persistence/db.py` | Connection pools, role guard, tenant/actor transaction context, timeouts | `Database.open` (`15-23`), `Database.transaction` (`29-36`) |
| `src/khtn/persistence/jobs.py` | Durable jobs: enqueue, lease, cancel, restore, fence, finish | `enqueue` (`12-18`), `claim` (`21-42`), `fence` (`72-85`), `finish` (`88-94`) |
| `src/khtn/persistence/commands.py` | One-transaction idempotency record + audit event + response replay | `execute_command` (`8-29`) |
| `src/khtn/domain/assessment_authoring.py` | Teacher question/rubric authoring and rubric import/export helpers | `create_question` (`218-238`), `update_question` (`241-266`), `validate_rubric` (`52-174`), `learner_question_view` (`340-348`) |
| `src/khtn/domain/assignments.py` | Assignment creation, publication snapshot, learner availability, per-learner attempt deadlines | `create_assignment` (`47-71`), `freeze_publication` (`158-188`), `authorize_learner` (`191-203`), `require_available` (`206-229`) |
| `src/khtn/domain/student_drafts.py` | 15-second draft upsert/read, bounded to the assignment and learner | `upsert_draft` (`25-39`), `get_draft` (`42-53`) |
| `src/khtn/domain/student_submissions.py` | Idempotent submission, frozen question/rubric snapshots, scoring outbox, paper revision submission | `submit_answer` (`105-164`), `submission_status` (`167-205`), `submit_paper_revision` (`230-290`) |
| `src/khtn/domain/scoring_contract.py` | Canonicalization, hashes, tick arithmetic, unit conversion, Vietnamese number words, anchor validation, trusted mastery | `validate_persisted_criterion` (`124-175`), `evaluate_numeric` (`303-316`), `trusted_mastery` (`366-395`) |
| `src/khtn/domain/scoring_quality.py` | Deterministic criterion proposals for Vietnamese science text; numeric, symbolic, polarity, relation, and chemical rules | `propose_criterion` (`911-1004`), `numeric_proposal` (`840-901`) |
| `src/khtn/domain/semantic_evaluator.py` | Prompt construction, injection detection, deterministic inference, provider fallback, auto-approval predicate | `build_scoring_prompt` (`81-92`), `deterministic_infer` (`114-150`), `evaluate_submission` (`182-202`), `auto_approve` (`205-209`) |
| `src/khtn/application/assessment_scoring.py` | Provider/model/deterministic dispatch | `scoring_dispatch` (`74-94`), `provider_infer` (`15-46`) |
| `src/khtn/domain/evaluation_review.py` | Teacher review queue, override, correction, approval, batch approval, learner feedback | `review_queue` (`138-189`), `override` (`283-292`), `correct` (`295-310`), `approve` (`313-341`), `batch_approve` (`344-355`) |
| `src/khtn/domain/evidence_events.py` | Append-only authority events, per-evaluation heads, projection outbox, concept observations, paged lineage | `append_authority` (`162-187`), `retract` (`197-222`), `publish_projection` (`232-265`), `run_projection_once` (`291-313`), `lineage` (`404-436`), `emit_concept_observations` (`439-472`) |
| `src/khtn/domain/knowledge_diagnostics.py` | Weighted recent mastery, prerequisite graph traversal, gap diagnosis, learning path | `recompute_mastery` (`71-105`), `diagnose_gaps` (`245-298`), `learning_path` (`301-328`) |
| `src/khtn/domain/adaptive_recommender.py` | Deterministic 2-item recommendation from active bank, with watermark record | `recommend` (`98-143`) |
| `src/khtn/domain/curriculum_graph.py` | Bounded cycle reporting and graph validation | `cycle_report` (`8-82`), `validate_graph` (`85-89`) |
| `src/khtn/domain/curriculum.py` | Deterministic candidate reasoning over reviewed legacy and criterion evidence, with graph/path versioning | `create_run` (`173-231`), `get_run` (`234-248`), `decide` (`251-267`), `candidate_current` (`270-311`) |
| `src/khtn/domain/book_graph.py` | Staged book-graph proposals, relation types, source locators, owner review | `normalize` (`68-107`), `stage` (`150-190`), `review` (`206-267`) |
| `src/khtn/domain/taxonomy_crosswalk.py` | Versioned source-taxonomy to KHTN-concept mapping with owner activation/retirement | `propose` (`54-74`), `review` (`77-131`), `resolve` (`153-162`) |
| `src/khtn/domain/claims.py` | Typed, evidence-bound report clauses; deterministic sentence compilation | `compile_clauses` (`44-95`), `propose` (`97-122`) |
| `src/khtn/domain/reporting.py` | Comment draft, revision, stale check, approval | `draft` (`26-32`), `revise` (`45-48`), `approve` (`51-55`) |
| `src/khtn/domain/aggregate_snapshot.py` | Class mastery snapshot with minimum-population and recency gates | `build_snapshot`; constants (`11-17`), evidence queries (`60-96`) |
| `src/khtn/domain/instructional_planner.py` | Class-wide mastery heatmap and remedial action mapping | `class_plan` (`23-124`), severity/action maps (`9-21`) |
| `src/khtn/domain/trends.py` | Concept trend projection from approved legacy results | `project` (`11-33`) |
| `src/khtn/application/assessment_blueprints.py` | Item-bank query, blueprint cells, deterministic fill, publish/clone | `query_bank` (`115-130`), `load_bank` (`133-151`), `create_blueprint` (`256-291`), `publish_blueprint` (`300-346`) |
| `src/khtn/domain/blueprint_selection.py` | Deterministic blueprint inventory fill with duplicate suppression | `build_blueprint` (`16-54`) |
| `src/khtn/application/assessment_variants.py` | Three-level differentiated variants, accommodations, assignment, student variant view | `preview_variants` (`227-237`), `create_variant` (`238-264`), `assign_variant` (`343-417`), `student_variant_view` (`431-442`) |
| `src/khtn/application/pedagogical_recommendations.py` | Classroom profile publication, deterministic pedagogical recommendation, 15-minute TTL, consume/bind | `publish_profile` (`136-192`), `recommend` (`299-346`), `assert_consumable` (`415-422`) |
| `src/khtn/application/paper_assessments.py` | Teacher-scanned OMR/paper import, image analysis, transcription revisions, submission binding | `store_object` (`323-343`), `extract_marks` (`227-290`), `admit_import` (`402-447`), `patch_transcription` (`453-491`) |
| `src/khtn/application/exports.py` | Report export preparation, rendering, feedback bundles, download manifests | `prepare_export` (`127-179`), `render_feedback_bundle` (`422-431`), `prepare_feedback_bundle` (`646-681`) |
| `src/khtn/library/service.py` | Source library: upload, versions, passages, visibility, quotas, FTS search | `upload` (`118-195`), `list_documents` (`198-213`), `search` (`345-387`) |
| `src/khtn/library/questions.py` | Durable draft generation/mapping and teacher approval of library questions | `enqueue` (`12-51`), `revise` (`128-188`), `decide` (`191-228`), `process_job` (`231-470`) |
| `src/khtn/library/grounding.py` | Conservative cloze generation, exact citation validation, claim/binding checks | `validate` (`66-103`), `generate` (`106-161`), `evaluate_grounding` (`269-339`) |
| `src/khtn/library/provider.py` | Fixed external generation/verifier protocol, bounded transport, cost accounting | `generate_external` (`27-75`), `exchange` (`78-134`), `verify_external` (`156-236`) |
| `src/khtn/library/extraction.py` | Sandboxed PDF/DOCX/TXT extraction to bounded passages | `extract` (`37-117`), `main` (`120-134`) |
| `src/khtn/library/worker.py` | Library job worker, bwrap extraction sandbox, lease/fence handling | `extract_isolated` (`24-80`), `run_once` (`83-224`), CLI (`227-256`) |
| `src/khtn/library/objects.py` | Staging, S3 promotion, hash verification, deletion repair | `stage` (`118-123`), `read` (`126-151`), `cleanup_once` (`174-218`) |
| `src/khtn/ai/scope_gate.py` | Deterministic Vietnamese scope gate before semantic retrieval | `classify_scope` (`146-169`), `allowed_for_ranking` (`172-177`) |
| `src/khtn/ai/concept_ranker.py` | Bounded call to the experimental local ranker, strict provenance checks, manual fallback | `suggest` (`9-89`) |
| `src/khtn/ai/demo_retrieval.py` | Local-only E5 + BM25 + RRF demonstration over `demo/algorithms/corpus.json` | `DemoRetriever.search` (`20-98`) |
| `src/khtn/rendering/lesson_plan.py` | Lesson-plan DOCX/PDF rendering and projection hashes | `render_artifact`; `projection_sha256` |
| `src/khtn/api/` | HTTP surfaces: auth, OIDC, questions, submissions, evaluations, library, curriculum graph, paper imports, variants, lesson plans, recommendations, reporting, exports, results, trends, analytics, vendor, telemetry, data reviews, algorithm lab | 171 route decorators across the API package |
| `web/`, `web/` | Static teacher/student surfaces, no build step | `index.html`, `web/question_studio.html`, `web/student_exam.html`, `web/teacher_review.html`, `web/library.html`, `web/paper_review.html` |
| `scripts/migrate.py` | Checksummed owner-role migration runner and role provisioning | `migrate` (`26-83`) |
| `scripts/seed_mvc.py` | Synthetic tenants, roster, eight concepts, prerequisite edges, curriculum packet | `seed` (`61-200`) |
| `scripts/verify_mvc.py` | Routed harness that reports partial routes as `BLOCKED` | `run` (`66-120`) |
| `tests/unit`, `tests/integration` | About 60 unit modules and 141 integration modules; per-test disposable PostgreSQL databases | `tests/integration/conftest.py:24-51` |

**Observation.** Router registration is explicit in `create_app`; only registered
routers are reachable (`src/khtn/main.py:109-146`). A grep of the codebase shows
that `src/khtn/application/library_assessments.py` exists and is exercised by integration
tests, but its `promote` function is not registered by any API router.

---

## 3. Data model reality

### 3.1 Table families

| Family | Tables | What it actually stores |
|---|---|---|
| Identity and tenancy | `tenants`, `users`, `students`, `classes`, `enrollments`, `memberships`, `accounts`, `auth_sessions`, `oidc_transactions`, `idempotency_records`, `audit_events` | School tenant, user roles, learner roster, class membership and time-bounded action grants, OIDC account mapping, opaque sessions, replay records, audit |
| Legacy content and evidence | `content_snapshots`, `assessment_attempts`, `evidence_events`, `evidence_revisions`, `evidence_dependencies`, `import_previews`, `result_keys`, `result_revisions`, `comments`, `comment_revisions`, `export_manifests` | Published content snapshots, imported teacher-scored assessments, immutable teacher observations, result revisions, narrative comments, report exports |
| Adaptive assessment | `curriculum_concepts`, `curriculum_prerequisites`, `questions`, `question_rubrics`, `assignments`, `student_drafts`, `student_submissions`, `student_evaluations`, `student_mastery_states`, `outbox_scoring_intents`, `scoring_audit_logs`, `instructional_interventions` | Concept DAG, item bank, versioned analytic rubrics, assignments, drafts, submissions, evaluations, legacy mastery rollup, scoring outbox |
| Evaluation lineage | `evaluation_evidence_events`, `evaluation_evidence_heads`, `evaluation_projection_outbox`, `trusted_mastery_projections`, `criterion_concept_observations` | Append-only per-evaluation authority events, current head per evaluation, projection queue, trusted mastery projection, criterion-level concept observations |
| Curriculum metadata | `curriculum_graph_guards`, `curriculum_graph_revisions`, `curriculum_concept_versions`, `curriculum_taxonomy_crosswalks`, `curriculum_graph_imports`, `curriculum_graph_import_edges`, `curriculum_equations`, `curriculum_equation_participants`, `boundary_feature_activation` | Graph revision/guard state, versioned concept labels, source-taxonomy crosswalks, staged book-graph proposals, equations, feature switches |
| Library and source ingestion | `library_documents`, `library_versions`, `library_passages`, `library_objects`, `library_policy`, `library_questions`, `library_question_revisions`, `library_presets`, `library_provider_calls`, `library_provider_pools`, `library_provider_permits`, `library_provider_waiters`, `library_object_cleanup`, `library_deletions`, `library_recovery_identity`, `library_assessment_bridges` | Teacher documents, immutable versions, extracted passages with page/section locators, original bytes, school AI policy, generated draft questions, provider admission and cost records, deletion repair |
| Paper and differentiation | `paper_import_objects`, `paper_imports`, `paper_import_pages`, `paper_transcription_revisions`, `paper_submission_bindings`, `assessment_blueprints`, `assessment_blueprint_items`, `assessment_variants`, `assessment_variant_assignments`, `feedback_bundles` | Scanned OMR forms, page regions, teacher-corrected transcription, submission bindings, blueprint cells, variant content, per-learner variant assignment, downloadable feedback bundles |
| Lesson and pedagogical planning | `lesson_curriculum_packets`, `lesson_curriculum_concepts`, `lesson_plans`, `lesson_plan_revisions`, `learning_activities`, `lesson_plan_reviews`, `lesson_job_inputs`, `lesson_provider_calls`, `lesson_export_manifests`, `lesson_admission`, `lesson_assessment_links`, `classroom_profiles`, `classroom_profile_revisions`, `pedagogical_recommendations`, `recommendation_query_watermarks` | Published curriculum packets, lesson revisions, activities, review state, frozen provider inputs, classroom context profiles, 15-minute pedagogical recommendation cards |
| Instructional workflows | `candidate_runs`, `candidate_items`, `instructional_checks`, `instructional_check_attendance`, `instructional_item_reviews`, `instructional_exit_tickets` | Prerequisite candidate runs, teacher decisions, administered checks, attendance, item outcomes, exit tickets |
| Data review | `data_review_rounds`, `data_review_items`, `data_review_assignments`, `data_review_drafts`, `data_review_votes`, `data_review_label_revisions`, `data_review_adjudications`, `data_review_invalidations` | Training-label review rounds, assignments, votes, adjudications, withdrawals; not learner-facing moderation |
| Vendor and telemetry | `vendor_connections`, `vendor_deliveries`, `vendor_delivery_events`, `vendor_id_mappings`, `product_events` | Synthetic vendor outbox and receipt readback, external ID mappings, content-free product telemetry |
| AI proposal custody | `ai_scoring_packets`, `ai_scoring_attempts`, `ai_scoring_attempt_results`, `ai_scoring_validations`, `ai_scoring_job_inputs` | Frozen packet, attempt-before-transport, outcome/usage, validated composition, one job per actor/packet |

Family sources: identity `001:1-67`; legacy evidence `003:1-58`,
`004:1-41`, `005:1-39`; adaptive assessment `023:1-157`, `027:1-8`, `038:1-31`;
lineage `030:1-83`, `041:1-17`; curriculum metadata `037:1-105`, `040:1-22`,
`044:1-40`, `046:1-20`, `048:1-37`, `049:1-38`, `050:1-59`; library
`015:1-73`, `016:1-12`, `018:1-19`, `019:1-19`, `020:1-32`, `021:1-101`;
paper and differentiation `034:1-240`; lesson and pedagogical planning
`024:1-230`, `026:1-124`; instructional workflows `010:1-72`; data review
`035:1-137`; vendor and telemetry `011:1-34`, `012:1-20`, `013:1-25`; AI custody
`052:1-59`, `053:1-20`, `054:1-24`, `055:1-3`, `056:1-6`.

### 3.2 Item lifecycle states, as implemented

**Observation.** The item model is `questions` plus `question_rubrics`. There is no
separate `items` or `item_versions` table.

| Entity | States / versioning | Evidence |
|---|---|---|
| `questions` | `status IN ('DRAFT','ACTIVE','ARCHIVED')`, default `ACTIVE` | `src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:22-33` |
| `question_rubrics` | `version` integer, `is_active` boolean; update inserts a new version; trigger rejects `UPDATE` or `DELETE` | `src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:35-47` |
| `assignments` | `status IN ('DRAFT','PUBLISHED','CLOSED')`; creation inserts `PUBLISHED` | `src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:49-59`; `src/khtn/domain/assignments.py:62-70` |
| Assignment publication | `published_snapshot`, `selected_learner_ids`; after snapshot is set, snapshot/question IDs/learner IDs cannot change | `src/khtn/persistence/migrations/038_boundary_publications.sql:2-3, 17-26` |
| `student_submissions` | `QUEUED`, `SCORING`, `SCORED`, `SCORING_FAILED`, `SCORING_DELAYED` | `src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:70-88` |
| `student_evaluations` | `PENDING_REVIEW`, `AUTO_VERIFIED`, `TEACHER_APPROVED`, `FLAGGED`, `RETRACTED` | `src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:90-107`; `src/khtn/persistence/migrations/027_trusted_evidence.sql:6-8` |
| `evaluation_evidence_events.kind` | `PENDING`, `CONFIRMED`, `REJECTED`, `CORRECTED`, `RETRACTED` | `src/khtn/persistence/migrations/030_evaluation_evidence_lineage.sql:9` |
| `student_mastery_states.evidence_band` | `UNKNOWN`, `INSUFFICIENT`, `PRELIMINARY`, `CORROBORATED`, `CONFLICTED`; `mastery_score` nullable | `src/khtn/persistence/migrations/027_trusted_evidence.sql:1-5` |
| `library_questions.state` | `DRAFT`, `APPROVED`, `STALE` | `src/khtn/persistence/migrations/015_teacher_library.sql:45-53` |
| `paper_imports.status` | `QUEUED`, `EXTRACTING`, `NEEDS_REVIEW`, `REVIEWABLE`, `FAILED` | `src/khtn/persistence/migrations/034_remediation_integration.sql:15-44` |
| `ai_scoring_attempt_results.outcome` | `SUCCESS`, `REFUSED`, `TIMEOUT`, `INVALID_OUTPUT`, `UNAVAILABLE`, `SOURCE_UNAVAILABLE`, `CANCELLED`, `UNKNOWN_EXECUTION` | `src/khtn/persistence/migrations/052_ai_scoring_packets.sql:31-44` |

**Observation.** Despite the declared state values, the API does not expose a
question-archive or assignment-close command. `create_question` always inserts
`ACTIVE` unless called internally with another status
(`src/khtn/domain/assessment_authoring.py:218-238`), and `create_assignment`
always inserts `PUBLISHED` (`src/khtn/domain/assignments.py:62-70`). A grep for
`UPDATE questions SET status` or `UPDATE assignments SET status` finds no writer.
So `DRAFT`, `ARCHIVED`, and `CLOSED` are schema affordances, not reachable
lifecycle transitions through the HTTP API.

**Observation.** A learner submission is unique per
`(tenant_id, assignment_id, student_id, question_id)`
(`src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:80-81`). A learner therefore cannot submit
a second attempt for the same item in the same assignment. There is also one
`assignment_attempts` row per learner/assignment
(`src/khtn/persistence/migrations/038_boundary_publications.sql:7-9`).

**Inference.** The current item lifecycle is effectively
"author → ACTIVE → snapshot into a PUBLISHED assignment → one submission per
learner per item → evaluate → teacher decision." It has no practice retry,
no item retirement path, no item replacement inside a live assignment, and no
per-question attempt history. A Web Science practice product needs all four.

### 3.3 Two evidence spines

This is the most important data-model distinction in the repository.

| Dimension | Legacy evidence spine | Adaptive-assessment spine |
|---|---|---|
| Primary tables | `assessment_attempts`, `content_snapshots`, `evidence_events`, `evidence_revisions`, `result_keys`, `result_revisions` | `assignments`, `student_submissions`, `student_evaluations`, `evaluation_evidence_events`, `evaluation_evidence_heads` |
| Input | Imported teacher-scored CSV results, teacher observations, or legacy content assessment | Teacher-authored open/MCQ/true-false items answered in the student runtime |
| Immutability | Revision rows are append-only; updates are rejected by trigger (`src/khtn/persistence/migrations/003_evidence_content.sql:46-49`) | Evaluations are delete-prohibited but updateable (`023:104-107`); authority events are append-only (`030:29-32`) |
| Mastery projection | `student_mastery_states` via `recompute_mastery` (`src/khtn/domain/knowledge_diagnostics.py:71-105`) | `trusted_mastery_projections` via canonical replay (`src/khtn/domain/evidence_events.py:232-265`) |
| Admission rule | Approved evidence revisions with `teacher_confirmed` assertions (`src/khtn/domain/claims.py:58-69`) | `e.state='TEACHER_APPROVED'`, valid score bounds, no fallback, no suspicious content (`src/khtn/domain/evidence_admission.py:13-36`) |
| Main consumers | Narrative comments (`src/khtn/domain/claims.py`), result trends, legacy class aggregates | Learning path, instructional planner, aggregate snapshot, variants, candidate runs |
| Criterion bridge | None | `criterion_concept_observations` (`src/khtn/persistence/migrations/041_boundary_concept_observations.sql:1-17`) |

**Observation.** The two spines are not unified. `src/khtn/domain/claims.py`
reads only `evidence_events`/`evidence_revisions` when compiling narrative
comments (`src/khtn/domain/claims.py:58-69`). It does not read
`criterion_concept_observations` or `student_evaluations`. Conversely,
`src/khtn/domain/aggregate_snapshot.py` and
`src/khtn/domain/instructional_planner.py` read both the legacy
`student_mastery_states` and the criterion observations
(`src/khtn/domain/aggregate_snapshot.py:60-96`; `src/khtn/domain/instructional_planner.py:44-95`).

**Observation.** `trusted_mastery_projections` is written and read by the
projection/lineage code (`src/khtn/domain/evidence_events.py:232-265, 369-382`), but
`learning_path`, `instructional_planner`, and `assessment_variants` do not query
it; they query `student_mastery_states` and/or criterion observations
(`src/khtn/domain/knowledge_diagnostics.py:168-174, 314-321`;
`src/khtn/domain/instructional_planner.py:44-95`; `src/khtn/application/assessment_variants.py:198-207`).

**Inference.** A designer must choose one evidence spine for Web Science. Reusing
both and treating `trusted_mastery_projections` as the authoritative mastery
store would be wrong today: it is a lineage projection, not the store that
learner-facing recommendations read.

### 3.4 Evidence and outbox mechanics

**Observation: submission-to-scoring outbox.** The submission transaction
inserts `student_submissions` and `outbox_scoring_intents` together
(`src/khtn/domain/student_submissions.py:147-164`). The worker claims a pending
intent with `FOR UPDATE SKIP LOCKED`, sets a 180-second lease, and increments
attempts (`src/khtn/worker.py:123-141`). It may retry up to 3 times with
exponential backoff (`src/khtn/worker.py:24-25, 238-262`). A reconciler requeues
expired `PROCESSING` intents and marks orphaned `SCORING` submissions
`SCORING_DELAYED` (`src/khtn/worker.py:265-281`).

**Observation: teacher-authority outbox.** Approval, override, correction, and
retraction write an append-only `evaluation_evidence_events` row, advance the
per-evaluation head with a compare-and-set on the previous event ID, and enqueue
an `evaluation_projection_outbox` row in the same transaction
(`src/khtn/domain/evidence_events.py:162-187, 131-159`). The projection worker
leases the outbox row and publishes only if the outbox input watermark equals
the current source watermark (`src/khtn/domain/evidence_events.py:232-245, 291-313`).

**Observation: canonical replay.** The published mastery projection is computed
by replaying all events for a student/concept, keeping the latest event per
evaluation (lineage head), excluding retracted and inadmissible events, and
weighting the most recent five attempts with a 0.8 decay factor
(`src/khtn/domain/canonical_replay.py:28-101`).

**Observation: second queue family.** `durable_jobs` uses the same lease/fence
pattern for exports, paper extraction, library ingestion/generation, lesson
generation/export, feedback exports, graph imports, and scoring proposals
(`src/khtn/persistence/jobs.py:21-94`;
`src/khtn/persistence/migrations/006_durable_jobs.sql:1-19`;
`src/khtn/persistence/migrations/054_ai_proposal_jobs.sql:1-4`).

**Observation: three independent queue surfaces.** The system has

1. `outbox_scoring_intents` for legacy assessment scoring,
2. `evaluation_projection_outbox` for authority-event projection, and
3. `durable_jobs` for all other long-running work.

They share the lease/fence idea but not one table or one worker. The main worker
CLI dispatches them separately (`src/khtn/worker.py:313-348`).

**Inference.** "Exactly-once" is approximated by lease fencing plus idempotent
state writes, not by a broker. A Web Science pipeline that needs at-least-once
photo processing or AI generation must adopt the same pattern or accept duplicate
work.

### 3.5 When evidence becomes mastery or advice

**Observation.** The admission predicate is strict:

- Evaluation state must be `TEACHER_APPROVED`.
- `max_score > 0` and `0 <= total_score <= max_score`.
- `detected_misconceptions` must not contain `SUSPICIOUS_CONTENT`.
- A fallback score is inadmissible unless the evaluation is explicitly
  `human_regraded`.
  (`src/khtn/domain/evidence_admission.py:13-36`)

**Observation.** `auto_approve` requires all of:

- the assignment's `allow_auto_approval` is true,
- the evaluation's `scoring_source` is `MODEL_DRAFT`,
- `requires_review` is false,
- confidence is at least `0.92`,
- no detected misconceptions.
  (`src/khtn/domain/semantic_evaluator.py:205-209`;
  `src/khtn/domain/assessment_common.py:14`)

**Observation.** The default configuration disables auto-approval, model scoring,
semantic scoring and proposal scoring (`src/khtn/config.py:27-32`), and the
assignment default is `allow_auto_approval = false`
(`src/khtn/domain/assignments.py:68`). Deterministic rule scores have source
`DETERMINISTIC_RULE`, so they cannot auto-approve even if the feature flags are
on (`src/khtn/domain/scoring_contract.py:28-31`;
`src/khtn/domain/semantic_evaluator.py:205-209`). `AUTO_VERIFIED` is also not
admitted: the admission predicate names only `TEACHER_APPROVED`
(`src/khtn/domain/evidence_admission.py:13-20`).

**Inference.** In the default build, **no learner work becomes mastery evidence
until a teacher approves it**. This is the single biggest constraint for a
practice product whose value proposition is immediate personalized advice.

### 3.6 Immutability inventory

**Observation.** The following are protected by database triggers or grants:

| Protected object | Mechanism | Evidence |
|---|---|---|
| Evidence revisions | `BEFORE UPDATE OR DELETE` trigger raises | `src/khtn/persistence/migrations/003_evidence_content.sql:46-49` |
| Content snapshots | `protect_content_snapshot` trigger | `src/khtn/persistence/migrations/009_content_immutability.sql:1-13` |
| Result revisions | `BEFORE UPDATE OR DELETE` trigger | `src/khtn/persistence/migrations/004_imports.sql:30-31` |
| Comment revisions | `BEFORE UPDATE OR DELETE` trigger | `src/khtn/persistence/migrations/005_reporting.sql:21-22` |
| Export manifests | `BEFORE UPDATE OR DELETE` trigger | `src/khtn/persistence/migrations/006_durable_jobs.sql:18-19` |
| Question rubrics | `BEFORE UPDATE OR DELETE` trigger | `src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:44-47` |
| Student evaluations | `BEFORE DELETE` trigger; updates still allowed | `src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:104-107` |
| Evaluation evidence events | `BEFORE UPDATE OR DELETE` trigger | `src/khtn/persistence/migrations/030_evaluation_evidence_lineage.sql:29-32` |
| Assignment publication | Trigger blocks changes to frozen snapshot/question/learner IDs | `src/khtn/persistence/migrations/038_boundary_publications.sql:17-26` |
| Paper objects/pages/revisions/bindings | `BEFORE UPDATE OR DELETE` triggers | `src/khtn/persistence/migrations/034_remediation_integration.sql:230-236` |
| Blueprint items and variant assignments | `BEFORE UPDATE OR DELETE` triggers | `src/khtn/persistence/migrations/034_remediation_integration.sql:238-240` |
| Classroom profile revisions | `BEFORE UPDATE OR DELETE` trigger | `src/khtn/persistence/migrations/026_pedagogical_recommendations.sql:76-79` |
| Library versions | Identity/content columns immutable; state and counts may change | `src/khtn/persistence/migrations/016_library_job_controls.sql:3-12` |
| AI scoring packets/attempts/results | `BEFORE UPDATE` trigger; rows may be deleted by cascade | `src/khtn/persistence/migrations/052_ai_scoring_packets.sql:46-58` |

**Inference.** "Immutable evidence" in this system means the **event/revision
history** is append-only. It does not mean every current-state row is immutable:
`student_evaluations`, `student_mastery_states`, `assignments`, `library_versions`,
and job rows are updated in place. A designer who equates the two will build the
wrong correction model.

### 3.7 Tenancy and cross-tenant guarantees

**Observation.** Tenant-owned tables use composite keys `(tenant_id, id)` and
composite foreign keys that include `tenant_id`
(`src/khtn/persistence/migrations/001_foundation.sql:1-36`; `src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:22-119`).
RLS is enabled and forced on tenant-scoped tables, with policies based on the
transaction-local `app.tenant_id` (`src/khtn/persistence/migrations/002_authorization.sql:13-17`;
`023:148-157`). The runtime role is not a table owner and cannot bypass RLS
(`src/khtn/persistence/db.py:18-23`).

**Observation.** Concept identity is also tenant-scoped.
`boundary_concept_exists_other_tenant` checks whether a concept ID exists in
another tenant and is used to reject cross-tenant concept references
(`src/khtn/persistence/migrations/046_boundary_concept_scope.sql:4-20`;
`src/khtn/domain/assessment_authoring.py:359-369`). A book-graph import must pass
the same concept scope check for every node (`src/khtn/domain/book_graph.py:156-157`).

**Inference.** There is no shared public catalogue and no cross-tenant content
namespace. A Web Science product that wants one public bank across schools
cannot reuse the current tenant-local concept and item keys unchanged; it needs a
new global-content or publisher-tenant layer.

---

## 4. Capabilities that exist today

### 4.1 Authoring and ingestion

**Observation.** Teachers can create open-response, MCQ, and true/false items
through `POST /api/v1/questions`; the request carries a concept ID, title, prompt,
expected outcome, difficulty, and an analytic rubric with one or more criteria
(`src/khtn/api/questions.py:94-171`). Each criterion can carry a maximum point
value, benchmark exemplars, misconception codes, an evaluator kind, optional
choice lists, and optional concept/mapping metadata
(`src/khtn/api/questions.py:56-91`).

**Observation.** Updating a question validates the full payload again and
inserts a new `question_rubrics` version; existing versions are retained
(`src/khtn/domain/assessment_authoring.py:241-266`). Rubric criteria are
validated for point bounds, unique IDs, exemplar presence, choice uniqueness,
tick-scale consistency, and semantic-policy routing
(`src/khtn/domain/assessment_authoring.py:52-174`).

**Observation.** A deterministic blueprint authoring path exists: teachers choose
cells by item type, concept, count, and optional demand; the bank is queried,
deduplicated by item ID and content hash, filled deterministically, and published
as an assignment (`src/khtn/application/assessment_blueprints.py:20-42, 93-163, 234-255`;
`src/khtn/domain/blueprint_selection.py:16-54`).

**Observation.** A source-library ingestion path exists for teacher PDF, DOCX,
and TXT files:

- 25 MiB cap, extension allowlist, and file-signature checks
  (`src/khtn/library/service.py:118-133`).
- Extraction runs in a `bwrap` sandbox with no inherited environment and resource
  limits (`src/khtn/library/worker.py:24-80`;
  `src/khtn/library/extraction.py:120-134`).
- PDFs require selectable text; an OCR requirement is an error, not an automatic
  OCR step (`src/khtn/library/extraction.py:94-99`).
- Passages are stored with page/paragraph/section locators and a SHA-256
  (`src/khtn/library/worker.py:138-163`).

**Observation.** A teacher can ask the library to generate draft questions from
selected passages. The local extractive path only produces cloze/recall or
understanding items (`src/khtn/library/grounding.py:106-161`). The external
provider path can request short answer, MCQ, or true/false at recall,
understanding, apply, or analyze depth, but only under school policy and with a
second verifier call (`src/khtn/library/contracts.py:55-67`;
`src/khtn/library/provider.py:27-75, 156-236`).

**Observation.** Generated library questions must pass exact citation validation
and, for external generation, a separate model support verdict before a teacher
can approve them (`src/khtn/library/grounding.py:32-103`;
`src/khtn/library/questions.py:191-228`). Approval is explicit; `APPROVE`
requires prior `mapping_decision = 'ACCEPT'`
(`src/khtn/library/questions.py:207-213`).

**Observation.** A paper-form ingestion path exists for teacher-scanned OMR
sheets. It supports PNG, JPEG, WebP, TIFF, and PDF; a 4 MiB cap; template
geometry; anchor alignment; bubble fill ratios; and a review-required state for
uncertain marks (`src/khtn/application/paper_assessments.py:28-46, 227-290`;
`src/khtn/api/paper_imports.py:20-67`).

**Observation.** A teacher-scored CSV result import path exists: an authenticated
teacher selects an assessment attempt, previews rows and errors, applies bounded
corrections with reasons, and commits only with a source SHA-256 and explicit
teacher confirmation. Vietnamese and English headers are supported
(`src/khtn/api/imports.py:38-90`; `src/khtn/domain/imports.py:1-40`).

**Observation.** A book-graph proposal path exists: a caller submits nodes and
typed edges with source page/paragraph/region locators; high-confidence accepted
`LEARNING_PREREQUISITE` edges may enter the active prerequisite DAG only after an
owner review (`src/khtn/domain/book_graph.py:21-24, 110-141, 206-267`).

**Observation.** A versioned taxonomy crosswalk exists: an external namespace and
source concept can be mapped to a KHTN concept version, activated, and retired,
with owner-only review and audit rows (`src/khtn/domain/taxonomy_crosswalk.py:54-131`).

**Observation.** A library-to-assessment promotion function exists that can turn
an approved library question into an assessment question plus rubric, with a
source binding and content hash (`src/khtn/application/library_assessments.py:305-341`).
It is not exposed by a registered router.

**Limits observed.** There is no Word/NotebookLM question-bank parser, no
structured spreadsheet question importer, no syllabus/learning-outcome import,
no bulk item import, and no editorial API for curriculum concepts. Concepts are
seeded by `scripts/seed_mvc.py` or direct database work
(`scripts/seed_mvc.py:144-186`; `src/khtn/persistence/migrations/044_boundary_taxonomy_versions.sql:19-33`).
The library can extract *text*, not *question structure*.

### 4.2 Item bank

**Observation.** The item bank is the join of `questions` and the current
`question_rubrics` row. Query filters are concept ID, item type, and demand
(`src/khtn/application/assessment_blueprints.py:100-130`). Pagination is 40 items
per page (`src/khtn/application/assessment_blueprints.py:14`). Bank results include a content digest
and rubric identity (`src/khtn/application/assessment_blueprints.py:78-97`).

**Observation.** The runtime seed creates tenants, users, classes, students,
enrollments, eight concepts, prerequisite edges and a curriculum packet, but no
`questions` or `question_rubrics` rows (`scripts/seed_mvc.py:61-200`). A fresh
PostgreSQL database therefore has an empty assessment bank. The legacy SQLite
demo is a separate, untracked artifact and is not the current bank.

**Observation.** Item type is not a column on `questions`. It is read from the
first criterion's `item_type` field in rubric JSON
(`src/khtn/application/assessment_blueprints.py:57-62`). The bank therefore cannot be indexed or
constrained by item type at the table level.

**Observation.** `list_questions` filters by tenant, optional concept, optional
status, and pagination; it does not filter by owner, school, visibility, tag,
text search, or publication state
(`src/khtn/domain/assessment_authoring.py:283-301`). Any teacher in the tenant can
list any tenant question.

**Observation.** The blueprint loader deduplicates by question ID and content
digest, but the bank itself has no duplicate detection or merge workflow
(`src/khtn/application/assessment_blueprints.py:133-151`).

**Limits observed.** There is no item retirement API, no item search by text, no
tag/facet index, no item-level visibility, no cross-tenant bank, and no
bulk-export/bulk-import of items. `questions.status` has `DRAFT` and `ARCHIVED`
values but no writer in the API (see §3.2).

### 4.3 Practice and exam runtime

**Observation.** Assignment creation takes a class, question IDs, optional start
and due dates, optional time limit, late-submission and auto-approval flags. It
publishes immediately and freezes the question/rubric snapshots
(`src/khtn/domain/assignments.py:47-71, 158-188`).

**Observation.** A learner can see an assignment only if:

- the learner is the authenticated `students.user_id`,
- there is a current enrollment in the assignment's class,
- the assignment is `PUBLISHED`,
- the assignment is inside its start/due window,
- the learner is in `selected_learner_ids` if that list is set,
- and any variant assignment includes the learner.
  (`src/khtn/domain/assignments.py:191-229`)

**Observation.** Opening an assignment creates or reuses one
`assignment_attempts` row with a server-computed deadline. The deadline is the
earlier of the time limit and the due date
(`src/khtn/domain/assignments.py:206-229`).

**Observation.** The student UI renders a question per card, supports MCQ,
true/false and free text, previews simple formula markup, autosaves drafts every
15 seconds, stores a local copy, submits with an idempotency key and a measured
response duration, and polls status (`web/student_exam.js:48-155, 272-287`).

**Observation.** Server-side submission stores frozen question and rubric
snapshots, an answer hash, a normalization version, anomaly flags, and the
submission outbox intent (`src/khtn/domain/student_submissions.py:26-47, 147-164`).
A response under 5 seconds is flagged `ANOMALOUS_VELOCITY`
(`src/khtn/domain/assessment_common.py:19`;
`src/khtn/domain/student_submissions.py:145`).

**Observation.** A differentiation layer exists: three levels
(`EASY`, `STANDARD`, `STRETCH`) change scaffold type, hint count, practice-item
count, time allowance, and reading mode; objective, source revision, maximum
ticks and answer key are immutable; accommodations are bounded; and variants are
assigned per learner (`src/khtn/domain/pedagogical_recommendations.py:8-26,
57-177`; `src/khtn/application/assessment_variants.py:238-264, 343-417`).

**Limits observed.** The runtime is assignment-and-class based, not open
practice. There is one attempt per learner/assignment and one submission per
question, so a learner cannot retry an item or start a self-directed session.
There is no offline submission queue, no service worker, no IndexedDB, and no
draft retention job; drafts are deleted on submit
(`src/khtn/domain/student_submissions.py:162-163`) and otherwise persist
indefinitely.

### 4.4 Scoring

**Observation: objective items.** MCQ and true/false answers are validated
against the published choice IDs (`src/khtn/domain/student_submissions.py:96-102`).
The deterministic criterion evaluator compares the submitted choice to the
criterion `target` and awards full or zero marks
(`src/khtn/domain/scoring_quality.py:928-941`). There is no distractor-level
analysis; an incorrect choice is simply `CONTRADICTED` with zero.

**Observation: open response.** The default scorer is a deterministic Vietnamese
science rule engine. It handles numeric values and units, unit conversion,
Vietnamese number words, chemical formulas and names, polarity/negation,
relation direction, conservation statements, definitions, list coverage, and
partial component coverage (`src/khtn/domain/scoring_quality.py:27-176, 911-1004`;
`src/khtn/domain/scoring_contract.py:33-89, 303-316`).

**Observation: injection handling.** Student text is wrapped in
`<student_untrusted_response>` delimiters; a fixed phrase list detects common
Vietnamese and English injection attempts; detected content receives zero marks,
`SUSPICIOUS_CONTENT`, confidence `0.1`, and `requires_review = true`
(`src/khtn/domain/semantic_evaluator.py:25-78, 114-128`).

**Observation: validation and fallback.** Model output is validated for finite
scores, criterion bounds, sum equality, and evidence anchors
(`src/khtn/domain/semantic_evaluator.py:182-202`). Any validation `DomainError`
falls back to zero-valued criteria, `SCORING_FALLBACK_REVIEW`, confidence `0.0`,
and `requires_review = true` (`src/khtn/domain/semantic_evaluator.py:153-167, 201-202`).
A fallback score is inadmissible for mastery (`src/khtn/domain/evidence_admission.py:5-10`).

**Observation: external model scoring.** The external path is off by default. It
requires `assessment_model_scoring_enabled`, a configured provider URL, and a
non-synthetic mode; otherwise it uses deterministic inference
(`src/khtn/application/assessment_scoring.py:15-60, 74-94`;
`src/khtn/config.py:27-32`). The external request uses temperature `0.0` and a
JSON-object response format (`src/khtn/application/assessment_scoring.py:23-27`;
`src/khtn/domain/assessment_common.py:13`).

**Observation: proposal path.** A newer versioned proposal path exists for
semantic and hybrid criteria. It stores an immutable packet, commits an attempt
before transport, validates exact ticks and evidence anchors, and exposes a v2
run/read/decision API. It is behind `assessment_proposal_scoring_enabled`, which
defaults off (`src/khtn/domain/scoring_proposals.py:19-171`;
`src/khtn/persistence/migrations/052_ai_scoring_packets.sql:1-58`;
`src/khtn/api/scoring_proposals.py:20-179`;
`src/khtn/config.py:28`).

**Limits observed.** The deterministic scorer is a rule system, not a calibrated
psychometric model. Its decisions are explicitly reviewable proposals; it does
not produce a calibrated probability. The external model path is optional and
unqualified; the repository's own implementation status says no new scoring
route is enabled and model quality/serving are not established
(`specs/009-evidence-grounded-ai-upgrade/implementation-status.md:1-29`).

### 4.5 Teacher review

**Observation.** A class-scoped review queue lists evaluations with student
answer text, scores, confidence, misconceptions, anomaly flags, and evidence
revision (`src/khtn/domain/evaluation_review.py:138-189`). `needs_review` is true
when state is `PENDING_REVIEW`, confidence is below `0.85`, misconceptions are
present, or the submission has anomaly flags (`src/khtn/domain/evaluation_review.py:121-124`).

**Observation.** Teachers can override total and criterion scores, require
criterion allocation that sums to the total, attach evidence quotes and
reasoning, edit feedback, approve, correct an already-approved evaluation with an
expected evidence revision, retract with a reason code, and batch approve
(`src/khtn/domain/evaluation_review.py:192-355`; `src/khtn/api/evaluations.py:33-142`).

**Observation.** Every review mutation also writes an `audit_events` row, and
authority changes write an append-only evaluation evidence event
(`src/khtn/domain/evaluation_review.py:272-280, 290-291, 307-309, 337-341`).

**Observation.** Paged lineage exposes event kind, revision, criteria, reason
code, projection state, and reviewer audit data to teachers; learners can see
their own lineage without reviewer audit
(`src/khtn/domain/evidence_events.py:404-436`).

**Limits observed.** The review surface is class-based and requires `instruct`
membership. There is no reviewer role outside a class, no cross-class queue, and
no moderation workflow for learner-authored content.

### 4.6 Mastery, diagnosis, and recommendations

**Observation.** The current mastery calculation is a weighted average of the
most recent five admissible observations, with weights `0.8^i`; it does not
implement BKT, DINA, DINO, IRT, or a latent trait model
(`src/khtn/domain/knowledge_diagnostics.py:42-62, 71-105`;
`src/khtn/domain/canonical_replay.py:75-101`). The design suite describes those
models as targets, not current code (`docs/system-design/README.md:7-9`;
`docs/system-design/04-knowledge-gap-diagnostic-engine.md:93-233`).

**Observation.** Evidence bands are `UNKNOWN`, `INSUFFICIENT`, `PRELIMINARY`,
`CORROBORATED`, and `CONFLICTED`; `CONFLICTED` is assigned when the overall
success ratio is between 0.4 and 0.6 (`src/khtn/domain/knowledge_diagnostics.py:56-62`;
`src/khtn/persistence/migrations/027_trusted_evidence.sql:1-5`). `MIN_EVIDENCE_FOR_CORROBORATION` is 2
(`src/khtn/domain/assessment_common.py:15`).

**Observation.** Gap diagnosis performs a bounded reverse traversal of
`curriculum_prerequisites`:

- maximum depth 4,
- maximum 2,000 visited nodes,
- maximum 10,000 traversed edges,
- deterministic path ordering,
- explicit truncation flags,
- graph guard must be `VALID`,
- diagnostics feature switch must be enabled.
  (`src/khtn/domain/knowledge_diagnostics.py:17-21, 177-298`;
  `src/khtn/domain/boundary_activation.py:8-33`)

**Observation.** Recommendations are deterministic: at most two active questions,
ordered by gap priority, difficulty distance, last completion, and stable item ID;
unseen items are preferred over completed items; the query watermark and selected
IDs are recorded (`src/khtn/domain/adaptive_recommender.py:28-143`;
`src/khtn/domain/assessment_common.py:16`).

**Observation.** A learning path returns an overall progress value, diagnosed
gaps, the two recommended questions, recommendation status, and reason counts
(`src/khtn/domain/knowledge_diagnostics.py:301-328`).

**Observation.** Class-level aggregation has explicit population and recency
gates: at least 10 enrolled learners, at least 80% coverage, and a 30-day window;
otherwise the result is `UNKNOWN` with a reason
(`src/khtn/domain/aggregate_snapshot.py:11-17, 60-96`).

**Inference.** The diagnosis is a deterministic prerequisite heuristic, not a
causal or probabilistic diagnostic model. The repository is careful about this
in code and docs, but a product surface that labels it "mastery" or "learning
level" would overstate it.

### 4.7 Reporting and exports

**Observation.** Narrative comments are built from typed claims, not free text.
A claim has a predicate (`demonstrated`, `needs-practice`, `improved`), a concept,
one or two evidence references, and a fixed variant
(`src/khtn/domain/claims.py:14-43`). The compiler checks that the referenced
evidence is current, approved, in-period, teacher-confirmed, and directionally
consistent; it then emits a fixed Vietnamese sentence
(`src/khtn/domain/claims.py:44-95`).

**Observation.** Comments are versioned, have `DRAFT`, `APPROVED`, or
`INSUFFICIENT` status, and become stale when their evidence dependencies change
(`src/khtn/persistence/migrations/005_reporting.sql:1-22`; `src/khtn/domain/reporting.py:26-55`).

**Observation.** Exports support CSV and XLSX for result manifests, and feedback
bundles support CSV, XLSX, PDF, and DOCX (`src/khtn/persistence/migrations/005_reporting.sql:23-30`;
`src/khtn/application/exports.py:47, 407-458`). The export worker renders outside
a transaction and publishes bytes and a manifest atomically
(`src/khtn/worker.py:32-66`).

**Observation.** Feedback bundles are pinned to a revision watermark and are
invalidated when the underlying evaluation changes
(`src/khtn/persistence/migrations/034_remediation_integration.sql:185-208`;
`src/khtn/application/exports.py:646-728`).

**Limits observed.** The reporting pipeline is class/teacher-centric. It emits
teacher-approved report sentences and files; it does not emit a learner-facing
"what to do next" advice object. `learning_path` returns recommendations, but
there is no natural-language advice composer for learners, and the comment
pipeline does not read the adaptive-assessment criterion stream.

### 4.8 Curriculum graph

**Observation.** The curriculum graph is a tenant-scoped DAG of
`curriculum_concepts` and `curriculum_prerequisites`
(`src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:8-20`). Concepts have a subject and grade
but no textbook, unit, chapter, learning-outcome, or success-evidence columns
(`023:8-12`). Learning outcomes exist only inside the JSONB payload of
`lesson_curriculum_packets` (`scripts/seed_mvc.py:22-59`;
`src/khtn/persistence/migrations/024_lesson_plan_generator.sql:2-15`) and inside lesson content, not as a
normalized, item-linked model.

**Observation.** The synthetic seed creates eight chemistry/physics/biology
concepts (`scripts/seed_mvc.py:135-150`). A separate 30-concept draft KHTN-8
source dataset exists at `ml/khtn8-content-source-v1.json`, but it is a dataset
artifact used by offline scripts, not the runtime concept table.

**Observation.** Graph integrity is enforced at multiple layers:

- API-level cycle reporting and validation (`src/khtn/domain/curriculum_graph.py:8-89`).
- Database trigger requiring `serializable` isolation for edge changes
  (`src/khtn/persistence/migrations/037_boundary_graph_guard.sql:38-46`).
- Database trigger rejecting cycles and quarantine states
  (`037:48-74`).
- Graph revisions and guard state recorded on every edge change
  (`037:76-105`).
- Concept versioning with `ACTIVE`/`RETIRED` states
  (`src/khtn/persistence/migrations/044_boundary_taxonomy_versions.sql:2-33`).
- Cross-tenant concept scope checks (`src/khtn/persistence/migrations/046_boundary_concept_scope.sql`).
- Feature activation switch for graph imports
  (`src/khtn/persistence/migrations/048_boundary_feature_activation.sql:4-15`).

**Observation.** The book-graph import path stages proposals, requires source
locators, and only activates accepted high-confidence learning-prerequisite
edges (`src/khtn/domain/book_graph.py:21-24, 110-141, 206-267`).

**Observation.** Equations and equation participants are stored separately
(`src/khtn/persistence/migrations/040_boundary_equations.sql:1-22`; `src/khtn/api/curriculum_graph.py:201-224`).

**Limits observed.** There is no editorial API to create or retire a concept, no
concept hierarchy above prerequisites, no textbook edition/unit model, no
normalized learning-outcome or success-evidence table, and no bulk curriculum
import API. Outcomes are carried in lesson-packet JSONB, not linked to items.
The graph is tenant-local and seeded by operator scripts.

### 4.9 Retrieval

**Observation.** Production library retrieval is PostgreSQL full-text search, not
vector search. `library_passages.search_vector` is a generated
`to_tsvector('simple', text)` column with a GIN index
(`src/khtn/persistence/migrations/015_teacher_library.sql:25-33`). Search uses
`ts_rank_cd(search_vector, plainto_tsquery('simple', query))`
(`src/khtn/library/service.py:368-375`).

**Observation.** A Python lexical ranker is used for local cloze generation; it
tokenizes, removes stopwords, and scores passages by token overlap
(`src/khtn/library/grounding.py:19-29`).

**Observation.** External generation has a strict citation and verification
pipeline: citations must match passage/version/document/location/hash and the
excerpt must be in the passage; local generation requires exact cloze
reconstruction (`src/khtn/library/grounding.py:32-103`). External generation is followed by a
separate verifier model call whose evidence must quote the supplied citations
(`src/khtn/library/provider.py:156-236`).

**Observation.** The only embedding/BM25/RRF path is a local demonstration over
`demo/algorithms/corpus.json` with seven documents; it is not wired to the
library tables (`src/khtn/ai/demo_retrieval.py:33-67`). There is no pgvector
extension in the migrations.

**Inference.** Retrieval is suitable for a curated, small teacher library. It is
not a web-scale semantic retrieval layer, and the `simple` text-search
configuration does not fold Vietnamese diacritics; passage search is exact on
the stored diacritics. Title/metadata search does apply a Vietnamese accent
folding function (`src/khtn/api/library.py:19-32, 102-109`), but passage search
does not.

### 4.10 Media handling

**Observation.** Media support consists of:

- Teacher library documents: PDF, DOCX, TXT; 25 MiB; 500 PDF pages
  (`src/khtn/library/service.py:118-133`;
  `src/khtn/library/extraction.py:15-17, 70-99`).
- Paper scans: PNG, JPEG, WebP, TIFF, PDF; 4 MiB; OMR templates; page and region
  image endpoints (`src/khtn/application/paper_assessments.py:28-46`;
  `src/khtn/api/paper_imports.py:49-90`).
- PPTX text extraction exists in an unwired library-to-assessment application
  module (`src/khtn/application/library_assessments.py:98-128`).
- Object storage with SHA-256 verification and deletion repair
  (`src/khtn/library/objects.py:95-218`).

**Limits observed.** There is no phenomenon entity, no media-asset table, no
image/video reference on questions, no alt-text or caption field, no video
transcoding or streaming, no content moderation model, and no per-learner image
upload. The paper path is teacher-only and OMR-template-bound.

### 4.11 Verification and operational evidence

**Observation.** The repository has about 60 unit test modules and 141
integration test modules. Integration tests create a uniquely named disposable
PostgreSQL database, run all migrations, seed synthetic data, and drop only that
database (`tests/integration/conftest.py:24-51`). Missing PostgreSQL is a test
failure, not a skip.

**Observation.** `scripts/verify_mvc.py` routes checks from `feature_list.json`,
records source hashes, executes argv arrays without shell expansion, and marks a
route `BLOCKED` when it passes tests but the route's implementation status is not
`IMPLEMENTED` (`scripts/verify_mvc.py:66-120`). Its result includes
`mvc_acceptance: "UNMET"` (`scripts/verify_mvc.py:112-116`).

**Observation.** Browser rehearsals are standalone Python scripts under
`scripts/` (for example `scripts/rehearse_ai_upgrade_studio.py`,
`scripts/rehearse_ai_proposal_review.py`, `scripts/rehearse_library_browser.py`), not a Playwright
test directory in `tests/`. `tests/e2e` and `tests/contracts` contain no test
files.

**Observation.** Specs 003 and 004 formalize correctness/performance and
scoring-qualification gates. Spec 004 explicitly separates a trustworthy offline
regression result from permission to serve or auto-approve: "No offline verdict
enables serving or auto-approval"
(`specs/004-scoring-competitiveness/spec.md:9-13`). Spec 009 records the proposal
path as partially implemented, with no new scoring route enabled
(`specs/009-evidence-grounded-ai-upgrade/implementation-status.md:1-29`).

**Inference.** Engineering evidence is strong for synthetic mechanics and API
integration, but it is not field evidence, model-quality evidence, or school
acceptance. The repository says this repeatedly and consistently.

### 4.12 Telemetry

**Observation.** `product_events` is a content-free event table with a fixed
event-type allowlist, class scope, optional hashed entity key, active/elapsed
milliseconds, outcome, and metadata (`src/khtn/persistence/migrations/013_product_telemetry.sql:1-24`).
`POST /api/v1/telemetry/events` accepts teacher workflow events and
`GET /api/v1/evaluation/metrics` returns scoped aggregates
(`src/khtn/api/telemetry.py:10-58`). The event types describe teacher workflow
(`TASK_STARTED`, `TASK_APPROVED`, `EXPORT_RECONCILED`, etc.), not learner
practice or learning gains.

**Inference.** The telemetry model is suitable for operational and teacher-time
instrumentation. It is not a learning-analytics event model; a Web Science
practice loop would need new event types and a separate learner-safe analytics
contract.

---

## 5. Reuse / extend / replace for Web Science

This section is **inference** (design judgement), grounded in the observations
above. "Reuse" means the existing code can serve the new product with
configuration or small additions. "Extend" means the code is the right base but
needs new schema or workflows. "Replace" means the existing surface is a poor
fit and should not be the primary path.

| Capability | Decision | One-line justification | Main risk |
|---|---|---|---|
| Tenant/RLS/identity core | **Reuse, extend** | The composite-key + RLS + non-owner-runtime pattern is enforced by schema and covered by unit/integration tests (`src/khtn/persistence/migrations/001_foundation.sql`, `src/khtn/persistence/db.py:18-36`). | Class/enrollment membership is the authorization atom; an open learner has no place in it. Adding a global tenant or public bank weakens the current isolation assumptions. |
| Teacher OIDC and session security | **Reuse** | Opaque sessions, CSRF, PKCE/nonce, pre-provisioned accounts and MFA for privileged roles are implemented (`src/khtn/api/auth.py:15-50`, `src/khtn/api/oidc.py:24-108`). | OIDC provisioning assumes a school IdP; self-serve users need a different account lifecycle and consent model. |
| Item and rubric authoring | **Extend** | The versioned rubric, tick arithmetic, criterion mapping and validation are directly useful (`src/khtn/domain/assessment_authoring.py:52-266`). | One primary `concept_id` per item and item type embedded in rubric JSON are too weak for "one item, many axes"; no item retirement; all tenant teachers can see all items. |
| Item bank query/blueprint | **Extend** | Deterministic bank query and blueprint fill exist and are tested (`src/khtn/application/assessment_blueprints.py:100-151`; `src/khtn/domain/blueprint_selection.py:16-54`). | No full-text search, tags, visibility, cross-tenant bank, duplicate merge, or psychometric balancing; bank scale is untested beyond synthetic fixtures. |
| Assignment/exam runtime | **Extend** | Snapshot publication, per-learner deadlines, drafts, idempotent submit and status polling are working (`src/khtn/domain/assignments.py:158-229`; `src/khtn/domain/student_submissions.py:105-164`; `web/student_exam.js`). | One attempt and one submission per item; no self-start; no retry; no per-question practice session; no offline submit queue. |
| Draft autosave and recovery | **Reuse, extend** | 15-second server draft plus `localStorage` is simple and already implemented (`src/khtn/domain/student_drafts.py:25-53`; `web/student_exam.js:116-128`). | No service worker, IndexedDB, draft TTL, or offline submission queue. A dropped connection can lose the final submit, though not the text. |
| Objective scoring (MCQ/TF) | **Reuse** | Exact choice comparison is deterministic and cheap (`src/khtn/domain/scoring_quality.py:928-941`). | No distractor analysis, no per-option misconception mapping, no confidence model. Item types are limited to MCQ/TF/short answer. |
| Open-response deterministic scoring | **Extend, do not replace blindly** | The Vietnamese science rule engine is large and returns an explicit evidence quote per criterion (`src/khtn/domain/scoring_quality.py`, `src/khtn/domain/scoring_contract.py`). | It is heuristic and tuned to KHTN language; it cannot be treated as a calibrated grade. It requires teacher review for mastery and cannot auto-approve (`src/khtn/domain/semantic_evaluator.py:205-209`). |
| External/LLM scoring | **Extend with governance** | Frozen packets, attempt-before-transport, exact ticks, verifier and teacher decision are already designed and partly implemented (`src/khtn/domain/scoring_proposals.py`, `052`–`056`, `src/khtn/api/scoring_proposals.py`). | Default off; no model qualification; no vision; provider costs/rate limits are a school-policy concern. It is not a general-purpose assessment engine. |
| Teacher review queue | **Reuse** | Queue, override, correction, retraction, lineage and audit are implemented (`src/khtn/domain/evaluation_review.py:138-355`; `src/khtn/domain/evidence_events.py:404-436`). | Requires class membership and `instruct` grant; no reviewer role outside a class; no moderation queue for learner content. |
| Mastery/diagnosis | **Extend** | Weighted recent evidence, bounded prerequisite traversal, evidence bands and explicit insufficient-evidence states are implemented (`src/khtn/domain/knowledge_diagnostics.py`, `src/khtn/domain/canonical_replay.py`). | Admission requires teacher approval; no BKT/IRT; graph depth 4; mastery is a heuristic, not a latent ability estimate; two mastery stores complicate the truth. |
| Recommendations | **Extend** | Deterministic 2-item selection with gap priority, unseen preference and watermark exists (`src/khtn/domain/adaptive_recommender.py:98-143`). | Only two items, only ACTIVE bank, no difficulty targeting or spaced repetition, and it depends on teacher-approved gaps. It is not personalized advice. |
| Reporting and narrative comments | **Extend for teacher, replace for learner advice** | Typed evidence-bound claims and versioned approved comments are a strong reporting base (`src/khtn/domain/claims.py:44-95`; `src/khtn/domain/reporting.py`). | Class/teacher-centric; comments do not read the adaptive-assessment criterion stream; fixed sentence templates are not learner coaching. |
| Curriculum graph | **Extend** | Cycle guards, revisions, concept versions, crosswalks and owner review are implemented (`037`, `044`, `049`, `src/khtn/domain/book_graph.py`). | No textbook/unit/LO/SE hierarchy; no concept CRUD API; seeded by scripts; tenant-local; graph changes invalidate candidate runs. |
| Book/textbook mapping | **Extend, mostly new** | The crosswalk and book-graph source-locator patterns are reusable (`src/khtn/domain/taxonomy_crosswalk.py`, `src/khtn/domain/book_graph.py`). | Current graph models prerequisites, not a book's table of contents; library metadata `book/chapter` are free-text strings (`src/khtn/library/contracts.py:10-18`). |
| Retrieval | **Reuse for teacher library, replace for web-scale search** | FTS + exact citation validation is appropriate for a bounded, rights-reviewed source library (`015`, `src/khtn/library/grounding.py`, `src/khtn/library/provider.py`). | No pgvector/embeddings; `simple` FTS does not fold Vietnamese diacritics; local generation is cloze-only; external generation is provider-dependent. |
| Media/object storage | **Extend** | SHA-verified object staging, optional S3, library originals and paper scans exist (`src/khtn/library/objects.py`, `034`). | No phenomenon/media asset model, no image/video derivatives, no EXIF stripping on stored originals, no moderation, no student upload path. |
| AI question generation | **Extend with review gates** | Library generation has a fixed provider contract, citation checks, verifier and teacher approval (`src/khtn/library/provider.py`, `src/khtn/library/questions.py`). | Local path only cloze; no Word/NotebookLM parser; no vision; no bulk generation; provider policy default off. |
| Data review/training workflow | **Do not reuse for learner moderation** | It is a training-label review workbench, not a content moderation system (`src/khtn/persistence/migrations/035_data_review_workbench.sql:1-137`; `src/khtn/application/data_reviews.py:1-20`). | Reusing it for student-generated questions would conflate model-label adjudication with child-safety moderation. |

---

## 6. Hard constraints discovered in code and constitution

### 6.1 Tenant isolation is structural, not advisory

**Observation.** Composite tenant keys, composite foreign keys, forced RLS,
transaction-local tenant context, and a non-owner runtime role make cross-tenant
reads/writes unrepresentable under normal operation
(`src/khtn/persistence/migrations/001_foundation.sql:1-36`; `023:148-157`; `src/khtn/persistence/db.py:18-36`).

**Inference.** Any new table that lacks `tenant_id`, or any query that accepts a
tenant ID from a request parameter, violates the system's core invariant. A
public bank or cross-school catalogue needs an explicit, separately reviewed
trust boundary; it cannot be bolted onto the existing tenant tables.

### 6.2 Evidence history is append-only

**Observation.** Evidence revisions, evaluation evidence events, comment
revisions, result revisions, content snapshots, question rubrics, assignment
publications, paper revisions and AI records are protected by triggers or
grants (`003:46-49`; `030:29-32`; `005:21-22`; `023:44-47`; `038:17-26`;
`034:230-240`; `052:46-58`).

**Inference.** Corrections must be modeled as new rows with a pointer to the old
row, not as in-place rewrites of the historical record. Current-state rows may
still be updated (evaluation state, mastery state, job state), so the design must
distinguish "history" from "projection."

### 6.3 Fail-closed gates

**Observation.** The system fails closed in several places:

- Runtime startup rejects a superuser/`BYPASSRLS`/table-owner role
  (`src/khtn/persistence/db.py:18-23`).
- Production settings require HTTPS, an OIDC issuer and client ID
  (`src/khtn/config.py:74-80`).
- Processing authorization requires exactly one effective gate matching
  deployment, build, config, model, content, region, purpose, recipient and
  cohort (`src/khtn/governance/authorization.py:9-27`; `src/khtn/persistence/migrations/002_authorization.sql:1-17`).
- Boundary features default off and require a release manifest hash to enable
  (`src/khtn/persistence/migrations/048_boundary_feature_activation.sql:4-15`;
  `src/khtn/domain/boundary_activation.py:27-33`).
- Curriculum graph writes require `serializable` isolation and reject cycles or
  a quarantined graph (`037:38-74`).
- Scoring fallbacks and suspicious content are inadmissible for mastery
  (`src/khtn/domain/evidence_admission.py:5-36`).
- A graph import with a cycle is rejected synchronously; a queued worker may
  persist `FAILED_VALIDATION` but cannot activate the graph
  (`src/khtn/domain/book_graph.py:124-190`).

**Inference.** These are intentional product constraints, not incidental code.
A new Web Science workflow that bypasses them (for example, auto-publishing
AI-generated items or auto-admitting photo interpretations) would be outside the
current safety model.

### 6.4 Human-in-the-loop is the default

**Observation.** The constitution classifies automated learner evaluation as
high-risk and requires teacher confirmation or a strict teacher-authorized
confidence threshold
(`.specify/memory/constitution.md:7-11`). The code defaults auto-approval off,
and deterministic scores cannot auto-approve even when the flag is on
(`src/khtn/config.py:27-32`; `src/khtn/domain/semantic_evaluator.py:205-209`).

**Inference.** "Practice" can be low-stakes and immediate, but "assessment
evidence" cannot. The design must separate a formative practice signal from
evidence-bearing assessment if it wants instant advice without violating the
constitution.

### 6.5 Feature flags and experimental boundaries

**Observation.** The main flags are:

- `assessment_model_scoring_enabled` (default false)
- `assessment_proposal_scoring_enabled` (default false)
- `assessment_semantic_scoring_enabled` (default false)
- `assessment_auto_approval_enabled` (default false)
  (`src/khtn/config.py:27-32`)

**Observation.** Tenant-level release switches are
`diagnostics_enabled`, `recommendation_enabled`, and `graph_imports_enabled`,
all default false (`048:4-15`; `src/khtn/domain/boundary_activation.py:8-12`).

**Observation.** The algorithm laboratory is served only in synthetic mode
(`src/khtn/main.py:182-185`). Experimental trained inference is opt-in, loopback-only,
requires a pinned checkpoint hash and token, and is not promotable to production
without an operator registry that does not exist in the workspace
(`docs/implementation/local-operations.md:114-146`;
`src/khtn/config.py:90-103`).

**Inference.** Experimental capabilities are deliberately quarantined. A Web
Science launch that requires AI generation, semantic scoring, diagnostics or a
recommendation feed must plan a release-gate process, not just flip a setting.

### 6.6 Request-boundary and browser constraints

**Observation.** Non-GET requests must have the configured `public_origin` and
`application/json`; body size is capped at 6 MiB except the library upload route,
which allows 35 MB (`src/khtn/main.py:32-45`; `src/khtn/config.py:50`). Responses get a self-only
CSP with no inline script/style and no framing (`src/khtn/main.py:63-69`). Static files
are served by an explicit allowlist, not a directory mount (`src/khtn/main.py:150-191`).

**Inference.** Adding third-party analytics, a CDN-hosted font, an embedded video
player, or an external AI widget will fail the current CSP or origin model without
an explicit change. A phenomenon/media player must be designed for this boundary.

### 6.7 Migration and schema discipline

**Observation.** Migrations are ordered, checksummed, serializable, advisory-locked,
and additive; changing an applied migration is an error
(`scripts/migrate.py:26-83`). Applied migrations are never edited to hide drift
(`docs/implementation/local-operations.md:44-49`).

**Inference.** New Web Science tables must arrive as new migration files with
their own RLS, grants and triggers. A "quick schema tweak" to an existing
migration is not an option.

### 6.8 No-comments authoring rule

**Observation.** The engagement's master prompt states: "No code comments. All
authored code-like material, schemas, and snippets obey the repository rule: no
comments, docstrings, or explanatory inline notes. Prose carries the
explanation." (`docs/science-web/MASTER-PROMPT.md:209-212`). The global agent
instruction repeats the rule for all files.

**Observation.** This rule is not part of `.specify/memory/constitution.md` and is
not mechanically enforced by the Python linter; `pyproject.toml` configures ruff
only with `line-length = 110` (`pyproject.toml:40-41`). Existing source files do
contain comments and docstrings, so the rule applies to new authored material,
not retroactively to the repository.

**Inference.** A design package may contain prose, tables and diagrams; it should
not introduce commented code snippets. If implementation follows, the team needs
a review check for this rule because the linter will not catch it.

### 6.9 What is not constrained

**Observation.** There is no global API rate limiter, no per-user request quota on
general endpoints, no WAF, no CSRF rotation per request, no content moderation
service, no malware scanner, and no public/anonymous access tier. Library quotas
exist only for library jobs (`src/khtn/library/service.py:72-115`;
`src/khtn/persistence/migrations/021_library_provider_admission.sql:1-23`).

**Inference.** Public or child-facing photo upload would require new abuse,
quota, malware, moderation and retention controls. The current system provides
none of them.

---

## 7. What the system does not have, relative to Web Science

| Gap | Evidence of absence | What must be new | Risk if assumed to exist |
|---|---|---|---|
| Dual textbook/domain navigation | No textbook, unit, chapter, learning-outcome, or success-evidence table in the 117-table schema. Concepts have only `subject` and `grade` (`023:8-12`); learning outcomes appear only inside lesson-curriculum packet JSON (`scripts/seed_mvc.py:22-59`) and lesson content. Library `book`/`chapter` fields are bounded strings in JSONB (`src/khtn/library/contracts.py:10-18`). | A normalized book/edition/unit/outcome model; item-to-outcome and item-to-concept joins; two independent navigation projections over one item set; rights/edition metadata. | Treating `curriculum_concepts` plus free-text library metadata as a textbook index will duplicate content and break when a book edition changes. |
| Phenomenon objects with media | No phenomenon table, no media-asset table, no question media columns (`023:22-31`). Image handling is paper scans/page crops plus an unwired image-ingest helper (`034:46-60`; `src/khtn/api/paper_imports.py:77-90`; `src/khtn/application/library_assessments.py:147-165`). | Phenomenon entity, media asset/derivative model, image/video references, captions/alt text, licensing, moderation, rendering and low-bandwidth fallback. | Building a "phenomenon player" on the library passage model would force page images into a text-search schema and lose media semantics. |
| Student photo upload | Upload routes are teacher-gated: library upload calls `service.teacher` (`src/khtn/library/service.py:14-19, 118-119`); paper upload calls `store_object`, which calls `require_teacher` (`src/khtn/application/paper_assessments.py:323-327`). No student upload route exists. | Student capture/upload endpoint, per-learner quota, EXIF stripping, malware/MIME checks, image moderation before any model call, consent/retention, vision model contract, teacher review. | Reusing the paper-import object store for student photos would store untrusted child images with teacher-only access controls and no moderation. |
| Student-generated questions | Question creation requires a teacher (`assessment_authoring.create_question` calls `require_teacher` at `src/khtn/domain/assessment_authoring.py:218-219`). Library generation is teacher-only (`src/khtn/library/service.py:14-19`). There is no student question route. | Student authoring/submission object, moderation queue, quality/duplicate checks, consent, anonymity/attribution policy, teacher or automated triage, publication lifecycle. | Treating `library_questions` as a student question table would expose teacher-only generation and approval semantics to children. |
| Open self-serve users | Authentication requires a provisioned account; learner access requires `students.user_id` and a current `enrollments` row (`src/khtn/domain/assessment_common.py:36-57`; `src/khtn/domain/assignments.py:99-135, 191-203`). There is no self-registration, invitation, or open learner tenant. | Open registration/invitation, age/consent handling, a tenant or global learner identity, non-class assignment, abuse controls, billing/school linkage. | A self-serve learner cannot see an assignment without a class enrollment; the current API will return `FORBIDDEN` or `NOT_FOUND`. |
| Bilingual/self-serve UI | UI is Vietnamese-first (`web/index.html:2`), with no locale layer or translated catalogue. Only library-generated content has a `vi`/`en` setting (`src/khtn/library/contracts.py:63`). | UI i18n, locale per user/tenant, bilingual content fields, translated error/empty states, RTL readiness if needed. | Adding English strings ad hoc will fragment the UI and the generated-content contract. |
| Public/anonymous access | Almost every API route calls `principal(request)` (`src/khtn/api/auth.py:19-33`). The unauthenticated exceptions are `/api/v1/health`, OIDC login/callback, and the synthetic-only `/api/v1/demo/algorithm-report` (`src/khtn/api/algorithm_lab.py:36-39`). There is no guest session, public catalogue, SEO route, or anonymous read model. | Public read model, caching/CDN, rate limits, abuse controls, separate content rights, no learner data exposure, consent. | Serving the current API publicly would expose tenant data or fail every request with `UNAUTHENTICATED`. |
| Item retirement and content operations | No writer for `questions.status` or `assignments.status` (see §3.2). No concept CRUD API. Content publication is an operator script (`scripts/publish_content.py`). | Editorial lifecycle: draft/review/publish/retire, ownership, four-eyes review, bulk operations, audit. | The bank will grow without a safe retire path; old items remain ACTIVE and eligible for blueprints/recommendations forever. |
| Item search/tagging/dedupe | Bank filters are concept/item type/demand only (`src/khtn/application/assessment_blueprints.py:100-130`). No text search, tags, or duplicate merge. | Search index, tags/facets, duplicate detection and merge, canonical item identity. | Teachers will not find existing items and will create duplicates; `content_digest` only dedupes inside a blueprint. |
| Multiple practice attempts and retries | Unique submission per assignment/student/question (`023:80-81`); one `assignment_attempts` row (`038:7-9`). | Practice session model, per-item attempt history, retry policy, mastery update from practice (separate from assessment). | A practice product cannot implement "try again" or spaced repetition on the current submission model. |
| Learner-facing advice | `learning_path` returns gaps and two items (`src/khtn/domain/knowledge_diagnostics.py:301-328`). Narrative comments are teacher-approved report sentences (`src/khtn/domain/claims.py`). No advice object or learner message composer. | Advice policy, reason codes, reading anchors, next-action objects, student-facing copy, fallback when evidence is insufficient. | Reusing report comments as advice would expose teacher-only language and require teacher approval for every learner message. |
| Phenomenon/media moderation | No image/video moderation, EXIF policy, face detection, or content-safety classifier. `src/khtn/ai/scope_gate.py` is text-only (`src/khtn/ai/scope_gate.py:146-169`). | Moderation pipeline, safety taxonomy, human review, retention/deletion, incident handling. | A child photo could reach a model or another user without a safety gate. |
| Public content rights | Library source ingestion has no rights field; metadata has no license/rights record (`src/khtn/library/contracts.py:10-18`). README says textbook rights are unverified (`README.md:52-61`). | Rights register, license/edition metadata, takedown workflow, per-item rights status. | Scaling the bank from textbooks without rights records creates legal exposure. |
| Cross-tenant/public bank | Items and concepts are tenant-scoped; no global catalogue. | Publisher tenant or global content namespace, moderation, provenance, licensing, ranking. | A "shared bank" implemented by copying rows across tenants will fragment identity and break mastery joins. |

**Adjacent gaps that block the six above.** No service worker/offline submit
queue; no draft retention; no global rate limit; no child-safety/consent model;
no media derivatives; no content moderation; no billing/entitlement; no
notification channel; no per-user locale; no public SEO/read model; no bulk item
import from Word/NotebookLM; no item retirement.

---

## 8. Five architectural facts a designer must not get wrong

### Fact 1. Teacher approval is the admission gate for learning evidence

**Observation.** `src/khtn/domain/evidence_admission.py:13-36` admits an evaluation only when it
is `TEACHER_APPROVED`, has valid score bounds, and is not a fallback or
suspicious. `auto_approve` requires a model-sourced score, confidence ≥ 0.92, no
misconceptions, and both the global and assignment flags
(`src/khtn/domain/semantic_evaluator.py:205-209`). Defaults are off
(`src/khtn/config.py:27-32`; `src/khtn/domain/assignments.py:68`).

**Why it matters.** A practice product that wants immediate mastery updates or
recommendations cannot reuse this path as-is. It must either (a) introduce a
separate low-stakes practice signal that is explicitly not assessment evidence,
or (b) change the constitution-level admission rule. Option (b) is not a schema
tweak; it changes the product's safety claim.

### Fact 2. There are two evidence spines and two mastery stores

**Observation.** The legacy `evidence_events`/`evidence_revisions`/
`student_mastery_states` spine serves imported results, teacher observations,
narrative comments and trends. The adaptive `student_submissions`/
`student_evaluations`/`evaluation_evidence_events`/
`criterion_concept_observations` spine serves the newer assessment runtime,
learning path, instructional planner, variants and aggregate snapshot
(§3.3). `trusted_mastery_projections` is a lineage projection, not the store read
by learner-facing recommendations (`src/khtn/domain/evidence_events.py:232-265`;
`src/khtn/domain/knowledge_diagnostics.py:168-174, 314-321`).

**Why it matters.** "Use the mastery table" is ambiguous. A designer must name
which spine, which admission rule, and which projection. Mixing them will produce
double counting, stale recommendations, or a correction that updates one store
but not the other.

### Fact 3. Content is frozen by snapshot and hash, not by live joins

**Observation.** Assignments freeze a full question/rubric snapshot at
publication (`src/khtn/domain/assignments.py:158-188`); submissions freeze question and rubric
again (`src/khtn/domain/student_submissions.py:26-47, 136-138`); evaluations bind answer hash,
rubric hash and evidence revisions (`030:1-28`); exports and feedback bundles pin
revision watermarks (`034:185-208`; `src/khtn/application/exports.py:646-728`). Rubric versions are
immutable (`023:44-47`).

**Why it matters.** Web Science's "one item, many axes" requirement must not be
implemented as a live join from a mutable item to changing book/domain metadata.
The system's correctness model depends on the exact published snapshot being
reproducible. Any new axis (book, unit, outcome, phenomenon) must be frozen into
the publication or versioned alongside the item.

### Fact 4. There is no textbook, phenomenon, media, or learning-outcome domain

**Observation.** The schema has concepts with `subject`/`grade` only
(`023:8-12`); prerequisite edges (`023:13-20`); source documents and passages
with page locators (`015:25-33`); paper scans with regions (`034:46-60`); and
library metadata strings for `book`, `chapter`, `topic` (`src/khtn/library/contracts.py:10-18`).
It has no textbook edition, unit, chapter, learning-outcome, success-evidence,
phenomenon, or media-asset table.

**Why it matters.** Dual navigation and phenomenon-centered practice are not
"views" over the current schema. They require a new content domain. The existing
crosswalk and book-graph mechanisms are reusable *patterns* (versioned mapping,
source locators, owner review), but they do not supply the entities. A designer
who assumes the hard part is UI will under-scope the data model.

### Fact 5. The runtime is a Postgres-backed modular monolith with CLI lease workers

**Observation.** FastAPI, psycopg pool, transaction-local RLS, no Redis, no
pgvector, no SSE, no service worker, no front-end framework, no build step
(`src/khtn/main.py`, `src/khtn/persistence/db.py`, `015:25-33`, `web/student_exam.js`). Async work is
`durable_jobs` plus two outbox tables, claimed by separate CLI worker loops with
lease fencing (`src/khtn/persistence/jobs.py:21-94`; `src/khtn/worker.py:123-281`).

**Why it matters.** Web Science features that assume a broker, vector database,
CDN, mobile app shell, real-time push, or horizontally scaled stateless web tier
are new infrastructure. The smallest correct architecture is to extend this
monolith with new Postgres tables, new worker kinds, and new static modules; the
largest risk is adding a second queue/storage/identity system that bypasses the
existing tenant, immutability and release gates.

---

## Appendix A. Evidence index

Primary runtime and schema:

- `README.md:3-8, 52-61`
- `pyproject.toml:5-41`
- `src/khtn/main.py:18-192`
- `src/khtn/config.py:22-177`
- `src/khtn/__main__.py:8-18`
- `src/khtn/persistence/db.py:8-36`
- `src/khtn/persistence/jobs.py:1-94`
- `src/khtn/persistence/commands.py:1-29`
- `src/khtn/persistence/migrations/001_foundation.sql:1-67`
- `src/khtn/persistence/migrations/003_evidence_content.sql:1-58`
- `src/khtn/persistence/migrations/006_durable_jobs.sql:1-19`
- `src/khtn/persistence/migrations/015_teacher_library.sql:1-73`
- `src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:1-157`
- `src/khtn/persistence/migrations/026_pedagogical_recommendations.sql:1-124`
- `src/khtn/persistence/migrations/030_evaluation_evidence_lineage.sql:1-83`
- `src/khtn/persistence/migrations/034_remediation_integration.sql:1-240`
- `src/khtn/persistence/migrations/037_boundary_graph_guard.sql:1-105`
- `src/khtn/persistence/migrations/041_boundary_concept_observations.sql:1-17`
- `src/khtn/persistence/migrations/044_boundary_taxonomy_versions.sql:1-40`
- `src/khtn/persistence/migrations/048_boundary_feature_activation.sql:1-37`
- `src/khtn/persistence/migrations/052_ai_scoring_packets.sql:1-59`
- `src/khtn/persistence/migrations/054_ai_proposal_jobs.sql:1-24`

Domain and application:

- `src/khtn/domain/assessment_common.py:1-85`
- `src/khtn/domain/assessment_authoring.py:1-388`
- `src/khtn/domain/assignments.py:1-235`
- `src/khtn/domain/student_drafts.py:1-53`
- `src/khtn/domain/student_submissions.py:1-290`
- `src/khtn/domain/scoring_contract.py:1-395`
- `src/khtn/domain/scoring_quality.py:1-1004`
- `src/khtn/domain/semantic_evaluator.py:1-209`
- `src/khtn/domain/evaluation_review.py:1-355`
- `src/khtn/domain/evidence_events.py:1-494`
- `src/khtn/domain/evidence_admission.py:1-36`
- `src/khtn/domain/canonical_replay.py:1-110`
- `src/khtn/domain/recent_evidence.py:1-42`
- `src/khtn/domain/knowledge_diagnostics.py:1-328`
- `src/khtn/domain/adaptive_recommender.py:1-143`
- `src/khtn/domain/curriculum_graph.py:1-89`
- `src/khtn/domain/book_graph.py:1-268`
- `src/khtn/domain/taxonomy_crosswalk.py:1-184`
- `src/khtn/domain/claims.py:1-122`
- `src/khtn/domain/reporting.py:1-55`
- `src/khtn/domain/aggregate_snapshot.py:1-290`
- `src/khtn/domain/instructional_planner.py:1-124`
- `src/khtn/domain/trends.py:1-33`
- `src/khtn/application/assessment_blueprints.py:1-381`
- `src/khtn/application/assessment_variants.py:1-454`
- `src/khtn/application/paper_assessments.py:1-584`
- `src/khtn/application/pedagogical_recommendations.py:1-503`
- `src/khtn/application/exports.py:1-889`
- `src/khtn/application/library_assessments.py:1-341`

Library, AI and UI:

- `src/khtn/library/service.py:1-387`
- `src/khtn/library/questions.py:1-470`
- `src/khtn/library/grounding.py:1-339`
- `src/khtn/library/provider.py:1-297`
- `src/khtn/library/extraction.py:1-138`
- `src/khtn/library/worker.py:1-256`
- `src/khtn/library/objects.py:1-218`
- `src/khtn/library/contracts.py:1-122`
- `src/khtn/ai/scope_gate.py:1-186`
- `src/khtn/ai/concept_ranker.py:1-89`
- `src/khtn/ai/demo_retrieval.py:1-98`
- `web/index.html:1-62`
- `web/student_exam.html:1-17`
- `web/student_exam.js:1-289`
- `web/question_studio.html:1-77`
- `web/library.html:1-19`
- `web/assessment.js:1-96`
- `web/reporting.js:1-30`

Specs, constitution, standards, operations:

- `.specify/memory/constitution.md:1-45`
- `docs/system-design/README.md:7-9`
- `docs/system-design/00-system-overview.md:119-191`
- `docs/system-design/04-knowledge-gap-diagnostic-engine.md:93-233`
- `docs/standards/README.md:1-191`
- `specs/001-student-adaptive-assessment/spec.md:1-254`
- `specs/003-system-correctness-performance/spec.md:1-120`
- `specs/004-scoring-competitiveness/spec.md:1-81`
- `specs/009-evidence-grounded-ai-upgrade/spec.md:1-121`
- `specs/009-evidence-grounded-ai-upgrade/implementation-status.md:1-240`
- `docs/implementation/local-operations.md:1-265`
- `docs/science-web/MASTER-PROMPT.md:86-107, 180-212`

Tests and harness:

- `tests/integration/conftest.py:1-51`
- `scripts/migrate.py:26-83`
- `scripts/seed_mvc.py:61-200`
- `scripts/verify_mvc.py:66-120`

## Appendix B. Claims this report does not make

This report does not establish:

1. That the deterministic scorer agrees with expert teachers.
2. That the external model path is available, affordable, or qualified.
3. That the curriculum concepts or prerequisite edges are curriculum-approved.
4. That any textbook or library content has clear rights.
5. That the system is accessible to WCAG 2.2 AA; no accessibility audit was run.
6. That the system is production-secure; only repository-level controls were read.
7. That a school has accepted the build; `README.md` and `scripts/verify_mvc.py`
   both report acceptance as unmet.
8. That a "mastery" or "learning path" output is a psychometric estimate; the
   code implements a bounded heuristic.

These are exactly the claims that a Web Science design must separately
substantiate before it can reuse the current system as evidence.
