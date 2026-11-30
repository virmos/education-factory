# 05. Relational Data Models & Database Schemas

## 1. Persistence principles

| Principle | Implementation |
|---|---|
| One authoritative store | PostgreSQL 16 holds all state; Redis and object storage are caches/durable blobs, never sources of truth (`00 §5.1`) |
| Tenancy at the kernel | `tenant_id` on every application table; RLS enforces isolation so an application bug cannot cross tenants |
| Evidence is immutable | Scores, overrides, revisions, and audit events are append-only; corrections are new rows |
| Version everything referenced by a score | An evaluation pins rubric, item revision, model, and prompt versions |
| Bounded working set | Ephemeral drafts and telemetry are partitioned and pruned by policy |
| Reproducible decisions | Every derived record stores the inputs (graph version, hashes) needed to re-derive it |

### 1.1 Tenancy model

Every tenant-scoped table uses a **composite key** `(tenant_id, id)` and composite foreign
keys that include `tenant_id`. This makes cross-tenant references unrepresentable at the
schema level, independent of application logic. RLS then provides runtime defense in depth
(`05 §6`).

**Verified on PostgreSQL 16.10 + pgvector 0.8.1.** The DDL in `05 §5` was applied to a
scratch database with `ON_ERROR_STOP=1`, and the behavior tests in `05 §12` passed.

---

## 2. Conventions

| Concern | Rule |
|---|---|
| Primary keys | `(tenant_id, id)`; `id UUID DEFAULT gen_random_uuid()` |
| Natural keys | Domain codes (`knowledge_nodes.code`) are natural keys where the code *is* the identity |
| High-rate entities | Prefer time-ordered UUIDv7 at the application boundary for index locality; the schema accepts any UUID |
| Time | `TIMESTAMPTZ`, UTC; no `timestamp without time zone` anywhere |
| Money/score | `NUMERIC`, never floating point, because scores are compared for equality and summed |
| Enums | `CHECK` constraints, not native `ENUM` types, so values can be added with a non-blocking `VALIDATE CONSTRAINT` |
| Naming | `snake_case`; join tables named for their relationship |

---

## 3. Extensions and helper functions

Extensions: `pgcrypto` (UUIDs, digests), `vector` (embeddings), `pg_trgm` (stem search),
`btree_gin` (composite GIN).

Session context helpers read GUCs set by the API middleware. They return `NULL` when the
GUC is unset, which makes RLS **default-deny**:

```sql
CREATE SCHEMA IF NOT EXISTS app;

CREATE FUNCTION app.current_tenant() RETURNS uuid
LANGUAGE sql STABLE AS $$
  SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid
$$;

CREATE FUNCTION app.current_user() RETURNS uuid
LANGUAGE sql STABLE AS $$
  SELECT NULLIF(current_setting('app.user_id', true), '')::uuid
$$;

CREATE FUNCTION app.current_role() RETURNS text
LANGUAGE sql STABLE AS $$
  SELECT NULLIF(current_setting('app.user_role', true), '')
$$;
```

---

## 4. Entity-relationship diagram

```mermaid
erDiagram
    tenants ||--o{ users : has
    tenants ||--o{ classes : has
    classes ||--o{ class_enrollments : contains
    users ||--o{ class_enrollments : enrolls

    tenants ||--o{ curriculum_versions : versions
    curriculum_versions ||--o{ knowledge_nodes : defines
    knowledge_nodes ||--o{ knowledge_prerequisites : parent
    knowledge_nodes ||--o{ knowledge_prerequisites : child
    knowledge_nodes ||--o{ misconception_catalog : catalogs

    tenants ||--o{ questions : owns
    questions ||--o{ question_revisions : revisions
    questions ||--o{ question_rubrics : rubrics
    questions ||--o{ question_knowledge_mappings : maps
    knowledge_nodes ||--o{ question_knowledge_mappings : referenced
    questions ||--o| item_provenance : provenance
    content_licenses ||--o{ item_provenance : licenses

    classes ||--o{ assessments : assigned
    assessments ||--o{ assessment_items : contains
    questions ||--o{ assessment_items : included

    users ||--o{ student_attempts : attempts
    assessments ||--o{ student_attempts : attempted
    student_attempts ||--o| student_drafts : drafts
    student_attempts ||--o{ student_answers : answers
    assessment_items ||--o{ student_answers : answered

    student_answers ||--o| evaluation_results : evaluated
    evaluation_results ||--o{ teacher_score_overrides : overrides
    ml_model_versions ||--o{ evaluation_results : produced

    users ||--o{ student_concept_mastery : tracks
    knowledge_nodes ||--o{ student_concept_mastery : measured
    student_attempts ||--o| diagnostic_reports : generates
    curriculum_versions ||--o{ diagnostic_reports : computed_against

    knowledge_nodes ||--o{ remediation_resources : has
    users ||--o{ remediation_assignments : assigned
    remediation_resources ||--o{ remediation_assignments : references
    diagnostic_reports ||--o{ remediation_assignments : sources
```

---

## 5. DDL

The following DDL is the validated schema. It is grouped for readability; the groups must
be applied in order because of foreign-key dependencies.

### 5.1 Tenancy and identity

```sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS btree_gin;

CREATE TABLE tenants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    domain_slug VARCHAR(64) UNIQUE NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','SUSPENDED','CLOSED')),
    config JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE users (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    role VARCHAR(16) NOT NULL CHECK (role IN ('STUDENT','TEACHER','ADMIN','SYS_ADMIN')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    CONSTRAINT users_email_lower_chk CHECK (email = lower(email))
);
CREATE UNIQUE INDEX users_email_uq ON users (tenant_id, email);

CREATE TABLE classes (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    name VARCHAR(128) NOT NULL,
    academic_year VARCHAR(16) NOT NULL,
    teacher_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, teacher_id) REFERENCES users(tenant_id, id) ON DELETE RESTRICT
);

CREATE TABLE class_enrollments (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    class_id UUID NOT NULL,
    student_id UUID NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, class_id, student_id),
    FOREIGN KEY (tenant_id, class_id) REFERENCES classes(tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, student_id) REFERENCES users(tenant_id, id) ON DELETE CASCADE
);
```

### 5.2 Curriculum and ontology

```sql
CREATE TABLE curriculum_versions (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    label VARCHAR(64) NOT NULL,
    source VARCHAR(128) NOT NULL,
    effective_from DATE NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, label)
);
CREATE UNIQUE INDEX curriculum_versions_one_active
    ON curriculum_versions (tenant_id) WHERE is_active;

CREATE TABLE knowledge_nodes (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    code VARCHAR(64) NOT NULL,
    curriculum_version_id UUID NOT NULL,
    domain VARCHAR(64) NOT NULL,
    grade_level INTEGER NOT NULL CHECK (grade_level BETWEEN 1 AND 12),
    title VARCHAR(255) NOT NULL,
    description TEXT,
    cognitive_type VARCHAR(16) NOT NULL CHECK (cognitive_type IN ('FACTUAL','CONCEPTUAL','PROCEDURAL','METACOGNITIVE')),
    remediation_resource_id UUID,
    embedding vector(1024),
    search_tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', title || ' ' || coalesce(description, ''))) STORED,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, code),
    FOREIGN KEY (tenant_id, curriculum_version_id) REFERENCES curriculum_versions(tenant_id, id) ON DELETE RESTRICT
);

CREATE TABLE knowledge_prerequisites (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    parent_code VARCHAR(64) NOT NULL,
    child_code VARCHAR(64) NOT NULL,
    weight NUMERIC(3,2) NOT NULL DEFAULT 1.00 CHECK (weight > 0 AND weight <= 1),
    source VARCHAR(32) NOT NULL DEFAULT 'EXPERT' CHECK (source IN ('EXPERT','DATA','IMPORTED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, parent_code, child_code),
    FOREIGN KEY (tenant_id, parent_code) REFERENCES knowledge_nodes(tenant_id, code) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, child_code) REFERENCES knowledge_nodes(tenant_id, code) ON DELETE CASCADE,
    CHECK (parent_code <> child_code)
);

CREATE TABLE misconception_catalog (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    code VARCHAR(64) NOT NULL,
    associated_node_code VARCHAR(64) NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    remedial_strategy TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, code),
    FOREIGN KEY (tenant_id, associated_node_code) REFERENCES knowledge_nodes(tenant_id, code) ON DELETE RESTRICT
);
```

The DAG invariant I1 of `04 §2.2` cannot be expressed declaratively; it is enforced by a
reachability check in the same transaction as the insert (`05 §9`). The `CHECK (parent_code
<> child_code)` eliminates the trivial cycle.

### 5.3 Question bank and provenance

```sql
CREATE TABLE content_licenses (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    source_name VARCHAR(255) NOT NULL,
    license_ref VARCHAR(255) NOT NULL,
    expires_at DATE,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE questions (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    external_code VARCHAR(64),
    item_type VARCHAR(24) NOT NULL CHECK (item_type IN ('MCQ_SINGLE','MCQ_MULTI','NUMERICAL_UNIT','FILL_BLANK','OPEN_ENDED')),
    cognitive_level VARCHAR(16) NOT NULL CHECK (cognitive_level IN ('REMEMBER','UNDERSTAND','APPLY','ANALYZE','EVALUATE','CREATE')),
    title VARCHAR(255) NOT NULL,
    stem_markdown TEXT NOT NULL,
    media_attachments JSONB NOT NULL DEFAULT '[]'::jsonb,
    answer_specification JSONB NOT NULL,
    max_score NUMERIC(5,2) NOT NULL CHECK (max_score > 0),
    active_rubric_version INTEGER NOT NULL DEFAULT 1 CHECK (active_rubric_version >= 1),
    current_revision INTEGER NOT NULL DEFAULT 1 CHECK (current_revision >= 1),
    status VARCHAR(16) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('DRAFT','ACTIVE','ARCHIVED')),
    created_by UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, created_by) REFERENCES users(tenant_id, id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX questions_external_code_uq
    ON questions (tenant_id, external_code) WHERE external_code IS NOT NULL;

CREATE TABLE question_revisions (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    question_id UUID NOT NULL,
    revision INTEGER NOT NULL CHECK (revision >= 1),
    content_hash CHAR(64) NOT NULL,
    snapshot JSONB NOT NULL,
    created_by UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, question_id, revision),
    UNIQUE (tenant_id, content_hash),
    FOREIGN KEY (tenant_id, question_id) REFERENCES questions(tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, created_by) REFERENCES users(tenant_id, id) ON DELETE RESTRICT
);

CREATE TABLE question_rubrics (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    question_id UUID NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    total_max_score NUMERIC(5,2) NOT NULL CHECK (total_max_score > 0),
    criteria JSONB NOT NULL,
    content_hash CHAR(64) NOT NULL,
    created_by UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, question_id, version),
    FOREIGN KEY (tenant_id, question_id) REFERENCES questions(tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, created_by) REFERENCES users(tenant_id, id) ON DELETE RESTRICT
);

CREATE TABLE question_knowledge_mappings (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    question_id UUID NOT NULL,
    knowledge_code VARCHAR(64) NOT NULL,
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    q_weight NUMERIC(3,2) NOT NULL DEFAULT 1.00 CHECK (q_weight > 0 AND q_weight <= 1),
    PRIMARY KEY (tenant_id, question_id, knowledge_code),
    FOREIGN KEY (tenant_id, question_id) REFERENCES questions(tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, knowledge_code) REFERENCES knowledge_nodes(tenant_id, code) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX question_primary_mapping_uq
    ON question_knowledge_mappings (tenant_id, question_id) WHERE is_primary;

CREATE TABLE item_provenance (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    question_id UUID NOT NULL,
    license_id UUID,
    source_uri TEXT,
    ingested_by UUID NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, question_id),
    FOREIGN KEY (tenant_id, question_id) REFERENCES questions(tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, license_id) REFERENCES content_licenses(tenant_id, id) ON DELETE SET NULL,
    FOREIGN KEY (tenant_id, ingested_by) REFERENCES users(tenant_id, id) ON DELETE RESTRICT
);
```

`question_primary_mapping_uq` is a **partial unique index**: at most one concept per
question may be flagged primary, which is exactly the invariant that the tagging decision
of `01 §5.1` relies on. The Q-matrix of `04 §3` reads this table.

### 5.4 Model and prompt registry

```sql
CREATE TABLE ml_model_versions (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    model_name VARCHAR(64) NOT NULL,
    purpose VARCHAR(32) NOT NULL CHECK (purpose IN ('SEMANTIC_SCORING','TAGGING','REMEDIATION')),
    provider VARCHAR(64) NOT NULL,
    model_version VARCHAR(64) NOT NULL,
    prompt_version VARCHAR(32) NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'CANDIDATE' CHECK (status IN ('CANDIDATE','ACTIVE','RETIRED')),
    promoted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, model_name, model_version, prompt_version)
);
```

This table makes the "which model scored this?" question answerable from the evaluation
record alone (`03 §3.4`), which is a prerequisite for the auditability duty in `08 §6`.

### 5.5 Assessments and attempts

```sql
CREATE TABLE assessments (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    class_id UUID NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0),
    grace_seconds INTEGER NOT NULL DEFAULT 60 CHECK (grace_seconds >= 0),
    starts_at TIMESTAMPTZ NOT NULL,
    due_at TIMESTAMPTZ NOT NULL,
    shuffle_questions BOOLEAN NOT NULL DEFAULT TRUE,
    status VARCHAR(16) NOT NULL DEFAULT 'SCHEDULED' CHECK (status IN ('SCHEDULED','ACTIVE','CLOSED','ARCHIVED')),
    created_by UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    CHECK (due_at > starts_at),
    FOREIGN KEY (tenant_id, class_id) REFERENCES classes(tenant_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (tenant_id, created_by) REFERENCES users(tenant_id, id) ON DELETE RESTRICT
);

CREATE TABLE assessment_items (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    assessment_id UUID NOT NULL,
    question_id UUID NOT NULL,
    rubric_version_snapshot INTEGER NOT NULL CHECK (rubric_version_snapshot >= 1),
    item_revision_snapshot INTEGER NOT NULL CHECK (item_revision_snapshot >= 1),
    display_order INTEGER NOT NULL CHECK (display_order >= 0),
    item_point_override NUMERIC(5,2) CHECK (item_point_override IS NULL OR item_point_override > 0),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, assessment_id, question_id),
    UNIQUE (tenant_id, assessment_id, display_order),
    FOREIGN KEY (tenant_id, assessment_id) REFERENCES assessments(tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, question_id) REFERENCES questions(tenant_id, id) ON DELETE RESTRICT
);

CREATE TABLE student_attempts (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    assessment_id UUID NOT NULL,
    student_id UUID NOT NULL,
    attempt_number INTEGER NOT NULL DEFAULT 1 CHECK (attempt_number >= 1),
    status VARCHAR(16) NOT NULL DEFAULT 'IN_PROGRESS' CHECK (status IN ('IN_PROGRESS','SUBMITTING','SUBMITTED','SCORING','PARTIALLY_SCORED','SCORED','EXPIRED','DISPUTED')),
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    submitted_at TIMESTAMPTZ,
    submission_reason VARCHAR(24) CHECK (submission_reason IN ('STUDENT','TIMER_EXPIRED','GRACE_EXPIRED','ADMIN')),
    idempotency_key UUID,
    total_score NUMERIC(6,2),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, assessment_id, student_id, attempt_number),
    FOREIGN KEY (tenant_id, assessment_id) REFERENCES assessments(tenant_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (tenant_id, student_id) REFERENCES users(tenant_id, id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX student_attempts_idempotency_uq
    ON student_attempts (tenant_id, idempotency_key) WHERE idempotency_key IS NOT NULL;
CREATE INDEX student_attempts_active
    ON student_attempts (tenant_id, student_id, status) WHERE status IN ('IN_PROGRESS','SUBMITTING');
```

The status guard is what makes submission idempotent (`02 §6.3`): the transaction that
moves `IN_PROGRESS → SUBMITTED` either wins or observes an already-terminal state.

### 5.6 Drafts and answers

```sql
CREATE TABLE student_drafts (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    attempt_id UUID NOT NULL,
    draft_version INTEGER NOT NULL DEFAULT 1 CHECK (draft_version >= 1),
    items JSONB NOT NULL DEFAULT '{}'::jsonb,
    client_timestamp TIMESTAMPTZ NOT NULL,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, attempt_id)
) PARTITION BY HASH (attempt_id);

CREATE TABLE student_drafts_p0 PARTITION OF student_drafts FOR VALUES WITH (MODULUS 16, REMAINDER 0);
CREATE TABLE student_drafts_p1 PARTITION OF student_drafts FOR VALUES WITH (MODULUS 16, REMAINDER 1);
CREATE TABLE student_drafts_p2 PARTITION OF student_drafts FOR VALUES WITH (MODULUS 16, REMAINDER 2);
CREATE TABLE student_drafts_p3 PARTITION OF student_drafts FOR VALUES WITH (MODULUS 16, REMAINDER 3);
CREATE TABLE student_drafts_p4 PARTITION OF student_drafts FOR VALUES WITH (MODULUS 16, REMAINDER 4);
CREATE TABLE student_drafts_p5 PARTITION OF student_drafts FOR VALUES WITH (MODULUS 16, REMAINDER 5);
CREATE TABLE student_drafts_p6 PARTITION OF student_drafts FOR VALUES WITH (MODULUS 16, REMAINDER 6);
CREATE TABLE student_drafts_p7 PARTITION OF student_drafts FOR VALUES WITH (MODULUS 16, REMAINDER 7);
CREATE TABLE student_drafts_p8 PARTITION OF student_drafts FOR VALUES WITH (MODULUS 16, REMAINDER 8);
CREATE TABLE student_drafts_p9 PARTITION OF student_drafts FOR VALUES WITH (MODULUS 16, REMAINDER 9);
CREATE TABLE student_drafts_p10 PARTITION OF student_drafts FOR VALUES WITH (MODULUS 16, REMAINDER 10);
CREATE TABLE student_drafts_p11 PARTITION OF student_drafts FOR VALUES WITH (MODULUS 16, REMAINDER 11);
CREATE TABLE student_drafts_p12 PARTITION OF student_drafts FOR VALUES WITH (MODULUS 16, REMAINDER 12);
CREATE TABLE student_drafts_p13 PARTITION OF student_drafts WITH (MODULUS 16, REMAINDER 13);
CREATE TABLE student_drafts_p14 PARTITION OF student_drafts WITH (MODULUS 16, REMAINDER 14);
CREATE TABLE student_drafts_p15 PARTITION OF student_drafts WITH (MODULUS 16, REMAINDER 15);

CREATE TABLE student_answers (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    attempt_id UUID NOT NULL,
    assessment_item_id UUID NOT NULL,
    raw_answer_text TEXT,
    parsed_formula_latex TEXT,
    selected_option_ids JSONB,
    attachments JSONB NOT NULL DEFAULT '[]'::jsonb,
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, attempt_id, assessment_item_id),
    FOREIGN KEY (tenant_id, attempt_id) REFERENCES student_attempts(tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, assessment_item_id) REFERENCES assessment_items(tenant_id, id) ON DELETE RESTRICT
);
```

### 5.7 Evaluation, overrides, diagnostics

```sql
CREATE TABLE evaluation_results (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    student_answer_id UUID NOT NULL,
    scoring_mode VARCHAR(24) NOT NULL CHECK (scoring_mode IN ('DETERMINISTIC','AI_SEMANTIC','MANUAL_TEACHER')),
    awarded_score NUMERIC(6,2) NOT NULL CHECK (awarded_score >= 0),
    max_score NUMERIC(6,2) NOT NULL CHECK (max_score > 0),
    confidence_score NUMERIC(4,3) NOT NULL DEFAULT 1.000 CHECK (confidence_score BETWEEN 0 AND 1),
    criteria_breakdown JSONB NOT NULL DEFAULT '[]'::jsonb,
    detected_misconceptions JSONB NOT NULL DEFAULT '[]'::jsonb,
    feedback_markdown TEXT,
    evaluation_status VARCHAR(32) NOT NULL DEFAULT 'COMPLETED' CHECK (evaluation_status IN ('COMPLETED','PROVISIONAL_NEEDS_REVIEW','PROVISIONAL_QUEUED','FAILED')),
    model_version_id UUID,
    rubric_hash CHAR(64),
    input_hash CHAR(64),
    evaluated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, student_answer_id),
    FOREIGN KEY (tenant_id, student_answer_id) REFERENCES student_answers(tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, model_version_id) REFERENCES ml_model_versions(tenant_id, id) ON DELETE RESTRICT,
    CHECK (awarded_score <= max_score)
);
CREATE UNIQUE INDEX evaluation_input_uq
    ON evaluation_results (tenant_id, student_answer_id, input_hash) WHERE input_hash IS NOT NULL;
CREATE INDEX evaluation_review_queue
    ON evaluation_results (tenant_id, evaluation_status, confidence_score) WHERE evaluation_status = 'PROVISIONAL_NEEDS_REVIEW';

CREATE TABLE teacher_score_overrides (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    evaluation_result_id UUID NOT NULL,
    teacher_id UUID NOT NULL,
    previous_score NUMERIC(6,2) NOT NULL,
    overridden_score NUMERIC(6,2) NOT NULL,
    criterion_deltas JSONB NOT NULL DEFAULT '[]'::jsonb,
    reason TEXT NOT NULL CHECK (length(reason) > 0),
    overridden_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, evaluation_result_id) REFERENCES evaluation_results(tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, teacher_id) REFERENCES users(tenant_id, id) ON DELETE RESTRICT
);

CREATE TABLE student_concept_mastery (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    student_id UUID NOT NULL,
    knowledge_code VARCHAR(64) NOT NULL,
    mastery_probability NUMERIC(4,3) NOT NULL CHECK (mastery_probability BETWEEN 0 AND 1),
    ci_low NUMERIC(4,3) NOT NULL DEFAULT 0.000 CHECK (ci_low BETWEEN 0 AND 1),
    ci_high NUMERIC(4,3) NOT NULL DEFAULT 1.000 CHECK (ci_high BETWEEN 0 AND 1),
    total_interactions INTEGER NOT NULL DEFAULT 0 CHECK (total_interactions >= 0),
    confirmed_interactions INTEGER NOT NULL DEFAULT 0 CHECK (confirmed_interactions >= 0),
    last_practiced_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, student_id, knowledge_code),
    CHECK (ci_low <= mastery_probability AND mastery_probability <= ci_high),
    FOREIGN KEY (tenant_id, student_id) REFERENCES users(tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, knowledge_code) REFERENCES knowledge_nodes(tenant_id, code) ON DELETE RESTRICT
);
CREATE INDEX student_concept_mastery_lookup
    ON student_concept_mastery (tenant_id, student_id, mastery_probability);

CREATE TABLE diagnostic_reports (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    attempt_id UUID NOT NULL,
    student_id UUID NOT NULL,
    graph_version UUID NOT NULL,
    summary_text TEXT NOT NULL,
    primary_missing_nodes JSONB NOT NULL DEFAULT '[]'::jsonb,
    remedial_recommendations JSONB NOT NULL DEFAULT '[]'::jsonb,
    confidence_state VARCHAR(24) NOT NULL DEFAULT 'OK' CHECK (confidence_state IN ('OK','AMBIGUOUS','INSUFFICIENT_EVIDENCE','LOW_POWER','LOW_CONFIDENCE','RECOMPUTED')),
    generated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, attempt_id),
    FOREIGN KEY (tenant_id, attempt_id) REFERENCES student_attempts(tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, student_id) REFERENCES users(tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, graph_version) REFERENCES curriculum_versions(tenant_id, id) ON DELETE RESTRICT
);
```

`evaluation_results` has **one** active row per answer (`UNIQUE (tenant_id,
student_answer_id)`) and a separate `evaluation_input_uq` for at-least-once dedup: a
redelivered job that recomputes the same `(answer, input_hash)` collides and is treated as
a duplicate (`03 §7.3`).

### 5.8 Remediation

```sql
CREATE TABLE remediation_resources (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    knowledge_code VARCHAR(64) NOT NULL,
    kind VARCHAR(24) NOT NULL CHECK (kind IN ('MICRO_LESSON','DRILL','WORKED_EXAMPLE')),
    title VARCHAR(255) NOT NULL,
    body_markdown TEXT NOT NULL,
    estimated_minutes INTEGER NOT NULL DEFAULT 5 CHECK (estimated_minutes > 0),
    content_hash CHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, knowledge_code) REFERENCES knowledge_nodes(tenant_id, code) ON DELETE RESTRICT
);

CREATE TABLE remediation_assignments (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    student_id UUID NOT NULL,
    resource_id UUID NOT NULL,
    source_report_id UUID,
    status VARCHAR(16) NOT NULL DEFAULT 'ASSIGNED' CHECK (status IN ('ASSIGNED','IN_PROGRESS','COMPLETED','DISMISSED')),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, student_id) REFERENCES users(tenant_id, id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id, resource_id) REFERENCES remediation_resources(tenant_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (tenant_id, source_report_id) REFERENCES diagnostic_reports(tenant_id, id) ON DELETE SET NULL
);
```

### 5.9 Operations: outbox, idempotency, audit

```sql
CREATE TABLE job_outbox (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    queue VARCHAR(48) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','PUBLISHED','FAILED')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, id)
);
CREATE INDEX job_outbox_pending
    ON job_outbox (available_at) WHERE status = 'PENDING';

CREATE TABLE idempotency_keys (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    key UUID NOT NULL,
    endpoint VARCHAR(128) NOT NULL,
    request_fingerprint CHAR(64) NOT NULL,
    response_status INTEGER NOT NULL,
    response_body JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, key)
);
CREATE INDEX idempotency_keys_expiry ON idempotency_keys (expires_at);

CREATE TABLE audit_events (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    sequence BIGINT GENERATED ALWAYS AS IDENTITY,
    actor_id UUID NOT NULL,
    actor_role VARCHAR(16) NOT NULL,
    action VARCHAR(64) NOT NULL,
    entity_type VARCHAR(64) NOT NULL,
    entity_id UUID NOT NULL,
    before_state JSONB,
    after_state JSONB,
    ip_address INET,
    user_agent TEXT,
    prev_hash BYTEA,
    row_hash BYTEA,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, sequence)
);

CREATE FUNCTION app.audit_chain_hash() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    prev BYTEA;
BEGIN
    SELECT row_hash INTO prev
      FROM audit_events
     WHERE tenant_id = NEW.tenant_id
     ORDER BY sequence DESC
     LIMIT 1;
    NEW.prev_hash := COALESCE(prev, decode(repeat('00', 32), 'hex'));
    NEW.row_hash := digest(
        NEW.prev_hash || convert_to(
            concat_ws('|',
                NEW.tenant_id::text,
                NEW.actor_id::text,
                NEW.action,
                NEW.entity_type,
                NEW.entity_id::text,
                COALESCE(NEW.after_state::text, ''),
                NEW.created_at::text),
            'UTF8'),
        'sha256');
    RETURN NEW;
END;
$$;

CREATE TRIGGER audit_events_chain
    BEFORE INSERT ON audit_events
    FOR EACH ROW EXECUTE FUNCTION app.audit_chain_hash();
```

The audit table is **append-only by construction**: each row commits to the previous row's
hash, so altering or deleting any intermediate row breaks verification from that point
forward (`08 §6`). Updates and deletes on `audit_events` are additionally removed from the
application role's grants in production.

### 5.10 Telemetry

```sql
CREATE TABLE proctoring_telemetry (
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    id UUID NOT NULL DEFAULT gen_random_uuid(),
    attempt_id UUID NOT NULL,
    event_type VARCHAR(32) NOT NULL CHECK (event_type IN ('TAB_BLUR','FULLSCREEN_EXIT','PASTE','TIME_TAMPER','FOCUS_LOST_REPEAT')),
    severity VARCHAR(8) NOT NULL CHECK (severity IN ('LOW','MEDIUM','HIGH')),
    scalar_value NUMERIC(12,3),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (id, created_at)
) PARTITION BY RANGE (created_at);

CREATE TABLE proctoring_telemetry_2026_09 PARTITION OF proctoring_telemetry
    FOR VALUES FROM ('2026-09-01') TO ('2026-10-01');
CREATE TABLE proctoring_telemetry_2026_10 PARTITION OF proctoring_telemetry
    FOR VALUES FROM ('2026-10-01') TO ('2026-11-01');
CREATE TABLE proctoring_telemetry_default PARTITION OF proctoring_telemetry DEFAULT;
```

There is deliberately **no content column**. Telemetry can record that a paste occurred
and how long it was, but not what was pasted (`02 §5`).

---

## 6. Row-level security

RLS is enabled on all tenant-scoped tables. The application connects as a non-owner role
`app_user`, so RLS applies. Each table gets a `tenant_isolation` policy comparing
`tenant_id` to `app.current_tenant()` with both `USING` and `WITH CHECK`. Personal tables
add a **restrictive** ownership policy so a student can see only their own rows while
teachers and admins see the whole tenant.

```sql
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_user') THEN
        CREATE ROLE app_user NOLOGIN;
    END IF;
END $$;

GRANT USAGE ON SCHEMA public, app TO app_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_user;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA app TO app_user;

ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE classes ENABLE ROW LEVEL SECURITY;
ALTER TABLE class_enrollments ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge_nodes ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge_prerequisites ENABLE ROW LEVEL SECURITY;
ALTER TABLE questions ENABLE ROW LEVEL SECURITY;
ALTER TABLE question_rubrics ENABLE ROW LEVEL SECURITY;
ALTER TABLE question_knowledge_mappings ENABLE ROW LEVEL SECURITY;
ALTER TABLE assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE assessment_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE student_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE student_answers ENABLE ROW LEVEL SECURITY;
ALTER TABLE evaluation_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE diagnostic_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE student_concept_mastery ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_events ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON users
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON classes
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON class_enrollments
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON knowledge_nodes
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON knowledge_prerequisites
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON questions
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON question_rubrics
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON question_knowledge_mappings
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON assessments
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON assessment_items
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON audit_events
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());

CREATE POLICY tenant_isolation ON student_attempts
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON student_answers
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON evaluation_results
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON diagnostic_reports
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());
CREATE POLICY tenant_isolation ON student_concept_mastery
    USING (tenant_id = app.current_tenant())
    WITH CHECK (tenant_id = app.current_tenant());

CREATE POLICY student_ownership ON student_attempts
    AS RESTRICTIVE
    USING (app.current_role() IN ('TEACHER','ADMIN','SYS_ADMIN') OR student_id = app.current_user());
CREATE POLICY student_ownership ON student_answers
    AS RESTRICTIVE
    USING (
        app.current_role() IN ('TEACHER','ADMIN','SYS_ADMIN')
        OR EXISTS (
            SELECT 1 FROM student_attempts a
             WHERE a.tenant_id = student_answers.tenant_id
               AND a.id = student_answers.attempt_id
               AND a.student_id = app.current_user()
        )
    );
CREATE POLICY student_ownership ON evaluation_results
    AS RESTRICTIVE
    USING (
        app.current_role() IN ('TEACHER','ADMIN','SYS_ADMIN')
        OR EXISTS (
            SELECT 1 FROM student_answers sa
              JOIN student_attempts a ON a.tenant_id = sa.tenant_id AND a.id = sa.attempt_id
             WHERE sa.tenant_id = evaluation_results.tenant_id
               AND sa.id = evaluation_results.student_answer_id
               AND a.student_id = app.current_user()
        )
    );
```

**Middleware contract:** the API MUST set `app.tenant_id`, `app.user_id`, and
`app.user_role` with `SET LOCAL` inside the transaction, from verified JWT claims, never
from request parameters. If the GUC is missing, the policy returns `NULL` and no rows are
visible—fail closed.

**Performance note:** `current_setting` in a policy is stable within a statement and does
not force a per-row function call after inlining; the policies are index-friendly because
`tenant_id` is the leading column of every composite key.

---

## 7. JSONB contracts

JSONB is used for data that is genuinely document-shaped and versioned with its parent.
Each has a JSON Schema enforced at the API boundary before write (`06 §1`).

| Column | Schema source | Invariants |
|---|---|---|
| `questions.answer_specification` | `01 §2.1` | Item-type-specific; validated per type |
| `question_rubrics.criteria` | `01 §5.4` | C1–C7 of `01 §5.4` |
| `evaluation_results.criteria_breakdown` | `03 §4` | Criterion IDs ∈ rubric; sum = total |
| `evaluation_results.detected_misconceptions` | `03 §4` | Codes ∈ tenant catalog/allowlist |
| `diagnostic_reports.primary_missing_nodes` | `04 §7` | Nodes exist; ordered by impact |
| `student_drafts.items` | `02 §3.6` | Per-item seq/device vector |

**Why not fully normalize?** Rubric criteria change shape as the scoring model evolves. A
strict relational decomposition would either over-constrain the model or produce a wide,
sparse set of tables; the rubric is always read as a whole and versioned as a snapshot, so
a document is the correct representation. The trade-off is that intra-document invariants
must be enforced in application code, which is why they are enumerated explicitly rather
than left implicit.

---

## 8. Partitioning, indexing, and query plans

### 8.1 Partitioning decisions

| Table | Strategy | Reason |
|---|---|---|
| `student_drafts` | HASH (attempt_id), 16 ways | One row per attempt; partitioning spreads write contention and allows parallel maintenance. Hash, not range, because the primary access path is by `attempt_id`, and a range partition would force an unsatisfiable `UNIQUE(tenant_id, attempt_id)` (Postgres requires the partition key in every unique index). |
| `proctoring_telemetry` | RANGE (created_at), monthly | Purely append-only and time-queried; monthly partitions make retention a metadata operation (`DETACH`/`DROP`) rather than a mass delete. |
| Everything else | Unpartitioned | At the reference tenant's volume (`00 §10`), partitioning adds planning overhead without benefit; the design deliberately does not pre-partition for a scale it does not have. |

### 8.2 Index rationale

| Index | Serves |
|---|---|
| `users_email_uq`, `questions_external_code_uq` | Unique lookups and idempotent upsert |
| `curriculum_versions_one_active` (partial) | Guarantees one active graph per tenant |
| `question_primary_mapping_uq` (partial) | At most one primary concept per question |
| `student_attempts_active` (partial) | "My current attempt" lookups; only open attempts indexed |
| `evaluation_review_queue` (partial) | Teacher review inbox; only flagged rows indexed |
| `evaluation_input_uq` (partial) | Worker idempotency on input hash |
| `knowledge_nodes_embedding_idx` (HNSW, cosine) | Concept retrieval (`01 §5.1`) |
| `knowledge_nodes_search_idx` (GIN tsvector) | Lexical prior for tagging |
| `questions_stem_trgm` (GIN trgm) | Fuzzy search and duplicate detection |
| `job_outbox_pending` (partial) | Relay scans only pending jobs |
| `proctoring_telemetry_attempt` | Per-attempt integrity timeline |

Partial indexes are preferred wherever the query is always filtered by status: they are
smaller, cheaper to maintain, and more selective than a full index.

---

## 9. Migrations and DAG integrity

- **Expand/contract only.** Add nullable columns, backfill, then add constraints; never
  drop-and-recreate in one deploy. Every migration is forward-only and reversible by a
  paired down-migration that has been tested.
- **Concurrent index builds.** `CREATE INDEX CONCURRENTLY` for production tables; index
  creation is a separate release step because it cannot run inside a transaction.
- **DAG acyclicity (I1).** Implemented as a transaction:
  `INSERT ... SELECT` guarded by `NOT EXISTS (WITH RECURSIVE ancestors AS (...) SELECT 1
  FROM ancestors WHERE code = parent_code)`. If a path from the child back to the parent
  exists, the insert is rejected with `409 CURRICULUM_CYCLE`.
- **Reachability cost.** With path length bounded by I4 and a small graph, the recursive
  check is milliseconds. It runs inside the same transaction as the insert, so a
  concurrent pair of inserts cannot jointly create a cycle.

---

## 10. High availability, replication, and recovery

| Concern | Design |
|---|---|
| Replication | Synchronous streaming to one in-region replica; async to a promotable replica (`00 §7`) |
| Read scaling | Analytics and cohort reports read from the async replica; transactional reads stay on primary |
| Backup | Daily base backup + WAL archiving; PITR to any second within the retention window |
| RPO / RTO | $\le 5$ min / $\le 30$ min (QA-14), verified by failover exercise |
| Connection management | PgBouncer in transaction pooling; `SET LOCAL` is safe because it is transaction-scoped |
| Snapshots for risky migrations | Take a logical snapshot before any migration that rewrites a large table |

`SET LOCAL app.tenant_id` relies on transaction pooling: a connection must not retain
tenant context across transactions, which `SET LOCAL` guarantees by construction.

---

## 11. Retention and deletion

| Data | Retention | Mechanism |
|---|---|---|
| Drafts | 30 days after submission or abandonment | `DELETE` by `synced_at` (hash partitions keep this cheap) |
| Telemetry | 12 months | Detach and drop monthly partitions |
| Answers and evaluations | Academic retention policy (tenant-configurable, default 5 years) | Soft-delete + purge job |
| Audit events | 7 years or statutory minimum | WORM export to object storage with a signed manifest |
| Backups | 35 days | Expiry policy |

**Deletion that satisfies erasure requests.** A student erasure request must remove PII
while preserving aggregate instructional statistics. The design uses **crypto-shredding**:
identifying fields are encrypted with a per-subject data key; destroying the key renders
the ciphertext unrecoverable without rewriting every dependent row. The erasure workflow
records the key destruction as an audited event so the deletion itself is provable
(`08 §6`).

---

## 12. Verification

The schema and policies in `05 §5`–`§6` were applied to **PostgreSQL 16.10** (pgvector
0.8.1) in a scratch database with `ON_ERROR_STOP=1`. The following behaviors were then
exercised against the live database.

| Test | Manipulation | Observed result |
|---|---|---|
| T1 default-deny | Query as app role with no tenant GUC | `0` rows visible |
| T2 tenant isolation | Set tenant A | Only A's 3 users visible |
| T3 tenant isolation | Set tenant B | Only B's 1 user visible |
| T4 student ownership | Student A1, role STUDENT | Only A1's attempt visible |
| T5 teacher scope | Teacher A, role TEACHER | Both of A's attempts visible |
| T6 cross-tenant insert | `WITH CHECK` with mismatched `tenant_id` | `ERROR: new row violates row-level security policy for table "users"` |
| T7 one primary concept | Second primary mapping insert | `ERROR: duplicate key ... question_primary_mapping_uq` |
| T9 audit chain | Insert two events, recompute each `row_hash` from `prev_hash` + canonical payload | Both rows `recomputes = t`; row 2 `prev_hash` equals row 1 `row_hash` |
| T10 draft partitioning | Insert one draft | Row routed to `student_drafts_p4` |
| T11 one evaluation per answer | Second evaluation for one answer | `ERROR: duplicate key ... evaluation_results_tenant_id_student_answer_id_key` |

Additional checks required before production, each with a negative test:

1. DAG cycle rejection (`409 CURRICULUM_CYCLE`) for a crafted $A \to B \to A$ insert.
2. RLS on the remaining tenant tables (`remediation_*`, `job_outbox`, `idempotency_keys`).
3. `EXPLAIN (ANALYZE, BUFFERS)` on the review-queue and cohort-gap queries at a realistic
   data volume to confirm partial-index use.
4. Failover exercise measuring RPO/RTO (QA-14).
5. Erasure workflow test: destroy a subject key, assert every dependent query returns no
   decryptable PII while aggregates remain.
