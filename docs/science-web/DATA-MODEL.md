# DATA-MODEL — Web Science

**Status**: Draft; gauntlet complete
**Database**: PostgreSQL 16
**Companions**: `LLD.md`, `ALGORITHMS.md`, `API.md`
**Migration base**: current `src/khtn/persistence/migrations/` through `056`

This model extends the current KHTN schema. Existing tables are reused where their
semantics already match; new tables are additive. No existing table is dropped in
the first release. Identifiers are UUIDv7. Timestamps are `timestamptz` in UTC.

---

## 1. Schema map

| Schema | Purpose | Tenant scoped |
|---|---|---|
| `identity` | Tenants, users, classes, enrollments, consent | yes |
| `content` | Curriculum, concepts, phenomena, anchors | partly (shared content is owned by the platform tenant) |
| `authoring` | Sources, rights, imports, items, versions, reviews | yes |
| `practice` | Assignments, sessions, responses | yes |
| `learning` | Evidence, mastery, misconceptions, advice | yes |
| `intake` | Photos, questions, moderation | yes |
| `ops` | Jobs, outbox, idempotency, audit, AI usage | yes |

---

## 2. Identity and tenancy

```sql
CREATE TYPE tenant_kind AS ENUM ('school', 'public', 'platform');
CREATE TYPE user_role AS ENUM ('learner', 'guardian', 'teacher', 'reviewer',
                               'curriculum_owner', 'rights_owner', 'tenant_admin',
                               'operator');
CREATE TYPE visibility AS ENUM ('internal', 'cleared', 'revoked');

CREATE TABLE identity.tenants (
  id uuid PRIMARY KEY,
  kind tenant_kind NOT NULL,
  name text NOT NULL,
  locale text NOT NULL DEFAULT 'vi-VN',
  timezone text NOT NULL DEFAULT 'Asia/Ho_Chi_Minh',
  status text NOT NULL DEFAULT 'active'
    CHECK (status IN ('active', 'suspended', 'closed')),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE identity.users (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  display_name text,
  auth_subject text,
  created_at timestamptz NOT NULL DEFAULT now(),
  deleted_at timestamptz,
  UNIQUE (tenant_id, auth_subject),
  UNIQUE (tenant_id, id)
);

CREATE TABLE identity.memberships (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  user_id uuid NOT NULL,
  role user_role NOT NULL,
  status text NOT NULL DEFAULT 'active'
    CHECK (status IN ('active', 'suspended', 'removed')),
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, user_id) REFERENCES identity.users(tenant_id, id),
  UNIQUE (tenant_id, user_id, role)
);

CREATE TABLE identity.classes (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  name text NOT NULL,
  grade int NOT NULL CHECK (grade BETWEEN 1 AND 12),
  join_code_hash text NOT NULL,
  join_code_expires_at timestamptz NOT NULL,
  created_by uuid NOT NULL REFERENCES identity.users(id),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE identity.enrollments (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  class_id uuid NOT NULL REFERENCES identity.classes(id),
  learner_id uuid NOT NULL REFERENCES identity.users(id),
  status text NOT NULL DEFAULT 'active'
    CHECK (status IN ('active', 'left', 'removed')),
  joined_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (class_id, learner_id)
);

CREATE TABLE identity.guest_sessions (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  cookie_hash text NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  merged_into uuid REFERENCES identity.users(id),
  merged_at timestamptz
);

CREATE TABLE identity.consents (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  subject_id uuid NOT NULL,
  kind text NOT NULL CHECK (kind IN ('terms', 'privacy', 'photo', 'public_visibility')),
  granted boolean NOT NULL,
  granted_by uuid NOT NULL,
  evidence text,
  created_at timestamptz NOT NULL DEFAULT now()
);
```

`join_code_hash` stores a keyed hash, never the code. A class code alone does not
authorize teacher actions; staff use OIDC and a role check.

A photo upload requires an active `identity.consents` row of kind `photo` for the
learner or guardian, with evidence and no later withdrawal. The intake service
checks it before creating a media asset; a consent row without evidence is invalid.
The school data-processing agreement is checked at the tenant level, not inferred
from a user consent row.

---

## 3. Curriculum axis

```sql
CREATE TABLE content.programs (
  id uuid PRIMARY KEY,
  owner_tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  name text NOT NULL,
  publisher text,
  edition text,
  subject text NOT NULL DEFAULT 'science',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE content.syllabus_versions (
  id uuid PRIMARY KEY,
  program_id uuid NOT NULL REFERENCES content.programs(id),
  version text NOT NULL,
  effective_from date NOT NULL,
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'approved', 'retired')),
  approved_by uuid REFERENCES identity.users(id),
  approved_at timestamptz,
  UNIQUE (program_id, version)
);

CREATE TABLE content.curriculum_nodes (
  id uuid PRIMARY KEY,
  syllabus_version_id uuid NOT NULL REFERENCES content.syllabus_versions(id),
  parent_id uuid REFERENCES content.curriculum_nodes(id),
  kind text NOT NULL CHECK (kind IN ('grade', 'unit', 'chapter', 'section', 'lesson')),
  code text NOT NULL,
  title text NOT NULL,
  ordinal int NOT NULL,
  UNIQUE (syllabus_version_id, code)
);

CREATE TABLE content.learning_outcomes (
  id uuid PRIMARY KEY,
  curriculum_node_id uuid NOT NULL REFERENCES content.curriculum_nodes(id),
  code text NOT NULL,
  statement text NOT NULL,
  cognitive_demand text NOT NULL
    CHECK (cognitive_demand IN ('remember', 'understand', 'apply', 'analyse',
                                'evaluate', 'create')),
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'approved', 'retired')),
  approved_by uuid REFERENCES identity.users(id),
  approved_at timestamptz
);

CREATE TABLE content.success_evidence (
  id uuid PRIMARY KEY,
  learning_outcome_id uuid NOT NULL REFERENCES content.learning_outcomes(id),
  statement text NOT NULL,
  observable_verb text NOT NULL,
  criterion text NOT NULL,
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'approved', 'retired'))
);
```

A learning outcome without success evidence cannot be used in a blueprint. Success
evidence is written as "Given X, the learner does Y to criterion Z"; it is never a
topic name.

---

## 4. Concept and phenomenon axis

```sql
CREATE TABLE content.domains (
  id uuid PRIMARY KEY,
  code text NOT NULL UNIQUE,
  name text NOT NULL,
  parent_id uuid REFERENCES content.domains(id)
);

CREATE TABLE content.concepts (
  id uuid PRIMARY KEY,
  owner_tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  domain_id uuid NOT NULL REFERENCES content.domains(id),
  code text NOT NULL,
  name text NOT NULL,
  definition text NOT NULL,
  grade_min int NOT NULL CHECK (grade_min BETWEEN 1 AND 12),
  grade_max int NOT NULL CHECK (grade_max BETWEEN grade_min AND 12),
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'published', 'retired')),
  public_visibility visibility NOT NULL DEFAULT 'internal',
  version int NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (owner_tenant_id, code, version)
);

CREATE TABLE content.concept_relations (
  from_concept_id uuid NOT NULL REFERENCES content.concepts(id),
  to_concept_id uuid NOT NULL REFERENCES content.concepts(id),
  kind text NOT NULL CHECK (kind IN ('prerequisite', 'part_of', 'contrasts_with',
                                    'causes', 'represents')),
  weight numeric(4,3) NOT NULL CHECK (weight > 0 AND weight <= 1),
  mandatory boolean NOT NULL DEFAULT false,
  PRIMARY KEY (from_concept_id, to_concept_id, kind),
  CHECK (from_concept_id <> to_concept_id)
);

For `kind = 'prerequisite'`, `from_concept_id` is the prerequisite and
`to_concept_id` is the dependent concept. The database check prevents only a
self-loop; the application MUST reject a cycle before insert and re-check when an
edge is reactivated. `weight` is the strength used by A4.

CREATE TABLE content.facts (
  id uuid PRIMARY KEY,
  concept_id uuid NOT NULL REFERENCES content.concepts(id),
  statement text NOT NULL,
  source_document_id uuid REFERENCES authoring.source_documents(id),
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'verified', 'retired'))
);

CREATE TABLE content.phenomena (
  id uuid PRIMARY KEY,
  owner_tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  code text NOT NULL,
  title text NOT NULL,
  description text NOT NULL,
  observable text NOT NULL,
  mechanism text NOT NULL,
  grade_min int NOT NULL CHECK (grade_min BETWEEN 1 AND 12),
  grade_max int NOT NULL CHECK (grade_max BETWEEN grade_min AND 12),
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'published', 'retired')),
  public_visibility visibility NOT NULL DEFAULT 'internal',
  version int NOT NULL DEFAULT 1,
  UNIQUE (owner_tenant_id, code, version)
);

CREATE TABLE content.misconceptions (
  id uuid PRIMARY KEY,
  concept_id uuid NOT NULL REFERENCES content.concepts(id),
  code text NOT NULL,
  statement text NOT NULL,
  correction text NOT NULL,
  grade_min int NOT NULL CHECK (grade_min BETWEEN 1 AND 12),
  grade_max int NOT NULL CHECK (grade_max BETWEEN grade_min AND 12),
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'published', 'retired')),
  UNIQUE (concept_id, code)
);

CREATE TABLE content.phenomenon_misconceptions (
  phenomenon_id uuid NOT NULL REFERENCES content.phenomena(id),
  misconception_id uuid NOT NULL REFERENCES content.misconceptions(id),
  weight numeric(4,3) NOT NULL CHECK (weight > 0 AND weight <= 1),
  PRIMARY KEY (phenomenon_id, misconception_id)
);

CREATE TABLE content.phenomenon_prompts (
  phenomenon_id uuid NOT NULL REFERENCES content.phenomena(id),
  step text NOT NULL CHECK (step IN ('OBSERVE', 'WONDER', 'EXPLAIN', 'TRANSFER')),
  ordinal int NOT NULL CHECK (ordinal > 0),
  prompt text NOT NULL,
  PRIMARY KEY (phenomenon_id, step, ordinal)
);

CREATE TABLE content.phenomenon_media (
  phenomenon_id uuid NOT NULL REFERENCES content.phenomena(id),
  asset_id uuid NOT NULL,
  role text NOT NULL CHECK (role IN ('anchor', 'support', 'data_table')),
  alt_text text,
  caption text,
  observable_notes text NOT NULL,
  ordinal int NOT NULL CHECK (ordinal > 0),
  PRIMARY KEY (phenomenon_id, asset_id)
);

CREATE TABLE content.phenomenon_concepts (
  phenomenon_id uuid NOT NULL REFERENCES content.phenomena(id),
  concept_id uuid NOT NULL REFERENCES content.concepts(id),
  weight numeric(4,3) NOT NULL CHECK (weight > 0 AND weight <= 1),
  role text NOT NULL CHECK (role IN ('anchor', 'supporting', 'extension')),
  PRIMARY KEY (phenomenon_id, concept_id)
);

CREATE TABLE content.reading_anchors (
  id uuid PRIMARY KEY,
  concept_id uuid NOT NULL REFERENCES content.concepts(id),
  source_document_id uuid NOT NULL REFERENCES authoring.source_documents(id),
  edition text NOT NULL,
  page_start int NOT NULL CHECK (page_start > 0),
  page_end int NOT NULL CHECK (page_end >= page_start),
  excerpt_hash text,
  status text NOT NULL DEFAULT 'unverified'
    CHECK (status IN ('unverified', 'verified', 'retired')),
  verified_by uuid REFERENCES identity.users(id),
  verified_at timestamptz
);
```

A phenomenon requires `observable` and `mechanism`; media alone is not a phenomenon.
A concept cannot be `cleared` unless every anchor used for public advice is
`verified`.

---

## 5. Authoring and item versioning

```sql
CREATE TYPE rights_status AS ENUM ('unverified', 'internal-only', 'cleared', 'revoked');
CREATE TYPE item_status AS ENUM ('candidate', 'in_review', 'published', 'retired');

CREATE TABLE authoring.source_documents (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  title text NOT NULL,
  kind text NOT NULL CHECK (kind IN ('book', 'syllabus', 'notebooklm', 'xlsx',
                                     'form', 'scan', 'original')),
  storage_key text NOT NULL,
  file_hash text NOT NULL,
  page_count int,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, file_hash)
);

CREATE TABLE authoring.rights_records (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  source_document_id uuid NOT NULL REFERENCES authoring.source_documents(id),
  status rights_status NOT NULL DEFAULT 'unverified',
  basis text,
  territory text,
  valid_from date,
  valid_to date,
  evidence_url text,
  decided_by uuid REFERENCES identity.users(id),
  decided_at timestamptz
);

CREATE TABLE authoring.import_batches (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  source_document_id uuid NOT NULL REFERENCES authoring.source_documents(id),
  adapter text NOT NULL,
  status text NOT NULL DEFAULT 'queued'
    CHECK (status IN ('queued', 'parsing', 'parsed', 'failed', 'reviewed')),
  stats jsonb NOT NULL DEFAULT '{}'::jsonb,
  error text,
  created_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz
);

CREATE TABLE authoring.item_candidates (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  batch_id uuid NOT NULL REFERENCES authoring.import_batches(id),
  source_span text,
  stem text NOT NULL,
  options jsonb NOT NULL DEFAULT '[]'::jsonb,
  answer_key jsonb,
  archetype text NOT NULL,
  validation jsonb NOT NULL DEFAULT '{}'::jsonb,
  status text NOT NULL DEFAULT 'new'
    CHECK (status IN ('new', 'needs_fix', 'ready', 'rejected', 'promoted')),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE authoring.items (
  id uuid PRIMARY KEY,
  owner_tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  external_code text,
  created_at timestamptz NOT NULL DEFAULT now(),
  retired_at timestamptz
);

CREATE TABLE authoring.item_versions (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  item_id uuid NOT NULL REFERENCES authoring.items(id),
  version_no int NOT NULL CHECK (version_no > 0),
  stem text NOT NULL,
  stem_search text NOT NULL,
  item_type text NOT NULL CHECK (item_type IN (
    'single_choice', 'multi_choice', 'true_false_cluster', 'matching', 'ordering',
    'numeric_unit', 'short_response', 'cer', 'hotspot', 'table_completion',
    'question_formulation')),
  archetype text NOT NULL CHECK (archetype IN (
    'CONCEPT_CHECK', 'PHENOMENON_RECOGNITION', 'RESEARCH_PRACTICE',
    'PHENOMENON_EXPLANATION')),
  scoring_mode text NOT NULL DEFAULT 'SCORED'
    CHECK (scoring_mode IN ('SCORED', 'UNSCORED_FORMATIVE')),
  response_contract jsonb NOT NULL,
  answer_key jsonb,
  rubric_id uuid REFERENCES authoring.rubrics(id),
  difficulty_prior numeric(4,3) CHECK (difficulty_prior BETWEEN -4 AND 4),
  status item_status NOT NULL DEFAULT 'candidate',
  public_visibility visibility NOT NULL DEFAULT 'internal',
  content_hash text NOT NULL,
  source_document_id uuid REFERENCES authoring.source_documents(id),
  published_at timestamptz,
  retired_at timestamptz,
  supersedes_id uuid REFERENCES authoring.item_versions(id),
  UNIQUE (item_id, version_no)
);

CREATE TABLE authoring.item_options (
  id uuid PRIMARY KEY,
  item_version_id uuid NOT NULL REFERENCES authoring.item_versions(id),
  ordinal int NOT NULL,
  text text NOT NULL,
  is_correct boolean NOT NULL DEFAULT false,
  misconception_id uuid REFERENCES content.misconceptions(id),
  rationale text,
  UNIQUE (item_version_id, ordinal)
);

CREATE TABLE authoring.rubrics (
  id uuid PRIMARY KEY,
  code text NOT NULL,
  version int NOT NULL,
  criteria jsonb NOT NULL,
  max_points numeric(6,2) NOT NULL CHECK (max_points > 0),
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'approved', 'retired')),
  UNIQUE (code, version)
);

CREATE TABLE authoring.item_curriculum_links (
  item_version_id uuid NOT NULL REFERENCES authoring.item_versions(id),
  learning_outcome_id uuid NOT NULL REFERENCES content.learning_outcomes(id),
  weight numeric(4,3) NOT NULL CHECK (weight > 0 AND weight <= 1),
  PRIMARY KEY (item_version_id, learning_outcome_id)
);

CREATE TABLE authoring.item_concept_links (
  item_version_id uuid NOT NULL REFERENCES authoring.item_versions(id),
  concept_id uuid NOT NULL REFERENCES content.concepts(id),
  weight numeric(4,3) NOT NULL CHECK (weight > 0 AND weight <= 1),
  PRIMARY KEY (item_version_id, concept_id)
);

CREATE TABLE authoring.item_phenomenon_links (
  item_version_id uuid NOT NULL REFERENCES authoring.item_versions(id),
  phenomenon_id uuid NOT NULL REFERENCES content.phenomena(id),
  role text NOT NULL CHECK (role IN ('anchor', 'context', 'transfer')),
  PRIMARY KEY (item_version_id, phenomenon_id)
);

CREATE TABLE authoring.item_reviews (
  id uuid PRIMARY KEY,
  item_version_id uuid NOT NULL REFERENCES authoring.item_versions(id),
  reviewer_id uuid NOT NULL REFERENCES identity.users(id),
  decision text NOT NULL CHECK (decision IN ('approve', 'reject', 'changes_requested')),
  reason text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
```

### 5.1 Invariants

1. An item version in `published` status cannot change `stem`, `response_contract`,
   `answer_key`, `rubric_id`, or mappings. A trigger rejects the update.
2. Publication requires at least one curriculum link, one concept link, one review
   approval, and a response contract. A `SCORED` version also requires an answer key
   or scoring rubric. An `UNSCORED_FORMATIVE` version requires a feedback rubric and
   is excluded from evidence and mastery.
3. `public_visibility = 'cleared'` requires a `rights_record.status = 'cleared'` for
   the source document and reviewer approval.
4. Q-weights per item sum to `1.0 ± 0.001` across concept links. A deferred
   constraint checks this at publication.
5. `content_hash` is the SHA-256 of the normalized stem, options, and answer key.
   It is the duplicate-detection key.
6. `stem_search` is maintained by the publish writer as a lowercase, unaccented
   copy of the stem. The GIN index targets it; it is never displayed.

Migration order: `authoring.source_documents` and `authoring.rubrics` are created
before the FK constraints on `content.facts`, `content.reading_anchors`,
`authoring.item_versions`, and `authoring.item_options` are added. The DDL above is
grouped by domain; the migration applies base tables first and constraints in a
second pass.

`authoring.item_options`, `authoring.item_curriculum_links`,
`authoring.item_concept_links`, and `authoring.item_phenomenon_links` inherit tenant
scope through `item_version_id`. Their policies use an `EXISTS` join to
`item_versions`; a direct read without the join returns zero rows. The isolation
test covers each table, not only the parent.

`content.phenomenon_media.asset_id` receives its FK to `intake.media_assets(id)` in
the same second pass, after the intake schema exists. Until then, the application
checks the asset is a published content asset before linking it.

---

## 6. Practice runtime

```sql
CREATE TYPE session_intent AS ENUM ('CLASS_ASSIGNMENT', 'OPEN_DIAGNOSTIC',
                                    'OPEN_TOPIC', 'REVIEW');
CREATE TYPE session_status AS ENUM ('active', 'submitted', 'scored', 'expired');

CREATE TABLE practice.assignments (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  class_id uuid NOT NULL REFERENCES identity.classes(id),
  title text NOT NULL,
  mode text NOT NULL CHECK (mode IN ('formative', 'summative')),
  opens_at timestamptz NOT NULL,
  due_at timestamptz NOT NULL,
  max_attempts int NOT NULL DEFAULT 1 CHECK (max_attempts BETWEEN 1 AND 5),
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'published', 'closed')),
  created_by uuid NOT NULL REFERENCES identity.users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (due_at > opens_at)
);

CREATE TABLE practice.assignment_items (
  assignment_id uuid NOT NULL REFERENCES practice.assignments(id),
  item_version_id uuid NOT NULL REFERENCES authoring.item_versions(id),
  position int NOT NULL,
  points numeric(6,2),
  PRIMARY KEY (assignment_id, item_version_id),
  UNIQUE (assignment_id, position)
);

CREATE TABLE practice.sessions (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  learner_id uuid REFERENCES identity.users(id),
  guest_id uuid REFERENCES identity.guest_sessions(id),
  assignment_id uuid REFERENCES practice.assignments(id),
  intent session_intent NOT NULL,
  status session_status NOT NULL DEFAULT 'active',
  policy_version text NOT NULL,
  seed text NOT NULL,
  started_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  submitted_at timestamptz,
  CHECK ((learner_id IS NOT NULL) <> (guest_id IS NOT NULL)),
  CHECK (intent <> 'CLASS_ASSIGNMENT' OR assignment_id IS NOT NULL)
);

CREATE TABLE practice.session_items (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  session_id uuid NOT NULL REFERENCES practice.sessions(id),
  item_version_id uuid NOT NULL REFERENCES authoring.item_versions(id),
  position int NOT NULL,
  served_at timestamptz NOT NULL DEFAULT now(),
  selection_trace jsonb NOT NULL,
  UNIQUE (session_id, position),
  UNIQUE (session_id, item_version_id)
);

CREATE TABLE practice.responses (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  session_id uuid NOT NULL REFERENCES practice.sessions(id),
  item_version_id uuid NOT NULL REFERENCES authoring.item_versions(id),
  client_response_id uuid NOT NULL,
  answer jsonb NOT NULL,
  status text NOT NULL DEFAULT 'saved'
    CHECK (status IN ('saved', 'submitted', 'scored', 'pending_review')),
  client_sequence bigint NOT NULL CHECK (client_sequence >= 0),
  client_saved_at timestamptz NOT NULL,
  recorded_at timestamptz NOT NULL DEFAULT now(),
  superseded_by uuid REFERENCES practice.responses(id),
  UNIQUE (client_response_id)
);

CREATE UNIQUE INDEX responses_canonical
  ON practice.responses (session_id, item_version_id)
  WHERE superseded_by IS NULL;
```

The unique partial index makes the canonical response unique while preserving
superseded attempts.

---

## 7. Scoring, formative evidence, and assessment evidence

Two tracks share scoring code but not admission:

- **Formative** (`learning.formative_evidence`, `learning.formative_mastery`):
  immediate practice signals for the learner's next action and a labelled
  teacher-facing class aggregate. Never a grade, never a school record, never
  summed with admitted assessment evidence.
- **Assessment** (existing `student_submissions`, `student_evaluations`,
  `evaluation_evidence_events`, `criterion_concept_observations`): teacher-reviewed
  or strictly auto-approved evidence. The new product does not duplicate this
  spine.

A summative assignment writes its responses into the existing assessment tables
through the existing scoring service, or links a practice response to a new
submission. The link is explicit; an evidence row is never silently promoted from
one track to the other.

```sql
CREATE TABLE learning.response_scores (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  response_id uuid NOT NULL REFERENCES practice.responses(id),
  scorer_type text NOT NULL CHECK (scorer_type IN ('deterministic', 'rubric_model', 'teacher')),
  points numeric(6,2) NOT NULL,
  max_points numeric(6,2) NOT NULL,
  confidence numeric(4,3) CHECK (confidence BETWEEN 0 AND 1),
  rubric_result jsonb,
  review_status text NOT NULL DEFAULT 'none'
    CHECK (review_status IN ('none', 'pending', 'approved', 'returned')),
  model_id text,
  prompt_version text,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE learning.formative_evidence (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  learner_id uuid REFERENCES identity.users(id),
  guest_id uuid REFERENCES identity.guest_sessions(id),
  concept_id uuid NOT NULL REFERENCES content.concepts(id),
  response_id uuid NOT NULL REFERENCES practice.responses(id),
  weight numeric(4,3) NOT NULL CHECK (weight > 0 AND weight <= 1),
  correct boolean NOT NULL,
  scorer_type text NOT NULL,
  observed_at timestamptz NOT NULL,
  recorded_at timestamptz NOT NULL DEFAULT now(),
  supersedes_id uuid REFERENCES learning.formative_evidence(id),
  superseded_by uuid REFERENCES learning.formative_evidence(id),
  CHECK ((learner_id IS NOT NULL) <> (guest_id IS NOT NULL))
);

CREATE UNIQUE INDEX formative_evidence_canonical
  ON learning.formative_evidence (response_id, concept_id)
  WHERE superseded_by IS NULL;

CREATE INDEX formative_evidence_actor
  ON learning.formative_evidence
  (tenant_id, coalesce(learner_id, guest_id), concept_id, recorded_at);

CREATE TABLE learning.formative_mastery (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  learner_id uuid REFERENCES identity.users(id),
  guest_id uuid REFERENCES identity.guest_sessions(id),
  concept_id uuid NOT NULL REFERENCES content.concepts(id),
  mastery numeric(5,4) NOT NULL CHECK (mastery BETWEEN 0 AND 1),
  n_items int NOT NULL DEFAULT 0 CHECK (n_items >= 0),
  n_obs numeric(6,3) NOT NULL DEFAULT 0 CHECK (n_obs >= 0),
  ci_low numeric(5,4),
  ci_high numeric(5,4),
  params jsonb NOT NULL DEFAULT '{}'::jsonb,
  updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((learner_id IS NOT NULL) <> (guest_id IS NOT NULL))
);

CREATE UNIQUE INDEX formative_mastery_actor_concept
  ON learning.formative_mastery
  (tenant_id, coalesce(learner_id, guest_id), concept_id);

CREATE TABLE learning.misconception_signals (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  learner_id uuid REFERENCES identity.users(id),
  guest_id uuid REFERENCES identity.guest_sessions(id),
  misconception_id uuid NOT NULL REFERENCES content.misconceptions(id),
  concept_id uuid NOT NULL REFERENCES content.concepts(id),
  confidence numeric(4,3) NOT NULL CHECK (confidence BETWEEN 0 AND 1),
  evidence_refs jsonb NOT NULL,
  status text NOT NULL DEFAULT 'candidate'
    CHECK (status IN ('candidate', 'shown', 'confirmed', 'dismissed')),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((learner_id IS NOT NULL) <> (guest_id IS NOT NULL))
);

CREATE TABLE learning.skill_observations (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  learner_id uuid REFERENCES identity.users(id),
  guest_id uuid REFERENCES identity.guest_sessions(id),
  session_id uuid REFERENCES practice.sessions(id),
  skill text NOT NULL CHECK (skill IN ('OBSERVATION', 'QUESTION_FORMULATION',
                                       'SCIENTIFIC_STATEMENT')),
  activity_ref uuid,
  quality_band text CHECK (quality_band IN ('EMERGING', 'DEVELOPING', 'STRONG')),
  feedback jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((learner_id IS NOT NULL) <> (guest_id IS NOT NULL))
);

CREATE INDEX skill_observations_actor
  ON learning.skill_observations
  (tenant_id, coalesce(learner_id, guest_id), skill, created_at);

CREATE TABLE learning.advice_runs (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  session_id uuid NOT NULL REFERENCES practice.sessions(id),
  policy_version text NOT NULL,
  snapshot_hash text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (session_id, policy_version, snapshot_hash)
);

CREATE TABLE learning.advice_actions (
  id uuid PRIMARY KEY,
  run_id uuid NOT NULL REFERENCES learning.advice_runs(id),
  action_type text NOT NULL CHECK (action_type IN ('RE_READ', 'EXTEND', 'ASK', 'DIAGNOSE')),
  target_type text NOT NULL,
  target_id uuid NOT NULL,
  rank int NOT NULL CHECK (rank BETWEEN 1 AND 3),
  utility numeric(8,6) NOT NULL,
  reason text NOT NULL,
  evidence_refs jsonb NOT NULL,
  expires_at timestamptz NOT NULL,
  UNIQUE (run_id, rank)
);
```

Formative evidence is append-only in its content. A correction inserts a new row
with `supersedes_id` and sets the old row's `superseded_by` pointer; no scored
field is mutated. The old row remains for audit. Formative mastery recomputation
reads only rows with `superseded_by IS NULL`. Assessment evidence keeps its existing
admission and revision rules; it is not written by the formative path.

---

## 8. Intake

```sql
CREATE TABLE intake.media_assets (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  kind text NOT NULL CHECK (kind IN ('image', 'video', 'audio', 'document')),
  purpose text NOT NULL DEFAULT 'CONTENT'
    CHECK (purpose IN ('CONTENT', 'LEARNER_PHOTO')),
  status text NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'quarantined', 'safe', 'rejected', 'published', 'deleted')),
  storage_key text NOT NULL,
  content_hash text NOT NULL,
  mime text NOT NULL,
  width int,
  height int,
  duration_seconds numeric(8,2),
  alt_text text,
  caption text,
  public_visibility visibility NOT NULL DEFAULT 'internal',
  created_at timestamptz NOT NULL DEFAULT now(),
  delete_after timestamptz
);

CREATE TABLE intake.learner_questions (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  learner_id uuid REFERENCES identity.users(id),
  guest_id uuid REFERENCES identity.guest_sessions(id),
  asset_id uuid REFERENCES intake.media_assets(id),
  text text NOT NULL,
  ai_feedback jsonb,
  status text NOT NULL DEFAULT 'saved'
    CHECK (status IN ('saved', 'queued_for_teacher', 'answered', 'closed', 'removed')),
  visibility text NOT NULL DEFAULT 'private'
    CHECK (visibility IN ('private', 'class', 'public')),
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((learner_id IS NOT NULL) <> (guest_id IS NOT NULL))
);

CREATE TABLE intake.learner_question_concepts (
  question_id uuid NOT NULL REFERENCES intake.learner_questions(id),
  concept_id uuid NOT NULL REFERENCES content.concepts(id),
  source text NOT NULL CHECK (source IN ('learner', 'ai', 'teacher')),
  PRIMARY KEY (question_id, concept_id)
);

CREATE TABLE intake.moderation_events (
  id uuid PRIMARY KEY,
  asset_id uuid NOT NULL REFERENCES intake.media_assets(id),
  stage text NOT NULL CHECK (stage IN ('mime', 'malware', 'decode', 'nsfw', 'face',
                                       'pii', 'human')),
  outcome text NOT NULL CHECK (outcome IN ('pass', 'reject', 'crop', 'escalate')),
  score numeric(4,3),
  reviewer_id uuid REFERENCES identity.users(id),
  notes text,
  created_at timestamptz NOT NULL DEFAULT now()
);
```

`learner_questions.visibility` defaults to `private`. A teacher answer changes status
to `answered`; it does not make the question public.

---

## 9. Operations

```sql
CREATE TABLE ops.ai_invocations (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  task text NOT NULL,
  model_id text NOT NULL,
  prompt_version text NOT NULL,
  input_hash text NOT NULL,
  output_hash text,
  tokens_in int,
  tokens_out int,
  cost_vnd numeric(12,2),
  latency_ms int,
  outcome text NOT NULL CHECK (outcome IN ('ok', 'invalid', 'timeout', 'rate_limited',
                                           'budget_exhausted', 'provider_error')),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ops.outbox_events (
  id uuid PRIMARY KEY,
  tenant_id uuid REFERENCES identity.tenants(id),
  aggregate_type text NOT NULL,
  aggregate_id uuid NOT NULL,
  event_type text NOT NULL,
  dedupe_key text NOT NULL,
  payload jsonb NOT NULL,
  status text NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'claimed', 'done', 'dead')),
  attempts int NOT NULL DEFAULT 0,
  available_at timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (dedupe_key)
);

CREATE TABLE ops.audit_events (
  id uuid PRIMARY KEY,
  tenant_id uuid REFERENCES identity.tenants(id),
  actor_id uuid,
  action text NOT NULL,
  object_type text NOT NULL,
  object_id uuid,
  reason text,
  metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ops.deletion_receipts (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES identity.tenants(id),
  subject_id uuid NOT NULL,
  scope jsonb NOT NULL,
  requested_by uuid NOT NULL,
  status text NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'running', 'completed', 'partially_completed', 'failed')),
  requested_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz,
  evidence_hash text,
  UNIQUE (tenant_id, subject_id, requested_at)
);
```

AI invocation rows contain hashes, never prompts or outputs. Audit metadata uses a
closed, allowlisted JSON schema (action, object type, reason code, object ids); free
text is rejected, so it cannot contain learner answers or photo text. A deletion
receipt is the durable proof that the scope was processed; it never contains the
deleted content.

---

## 10. Row-level security

Every tenant-owned table follows the same pattern. Example for `practice.sessions`:

```sql
ALTER TABLE practice.sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE practice.sessions FORCE ROW LEVEL SECURITY;

CREATE POLICY sessions_tenant_read ON practice.sessions
  FOR SELECT USING (
    tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
  );

CREATE POLICY sessions_tenant_write ON practice.sessions
  FOR ALL USING (
    tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
  )
  WITH CHECK (
    tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
  );
```

`nullif(..., true)` is mandatory: a missing setting must return zero rows, not raise
a cast error or inherit a pooled connection's previous tenant. `FORCE ROW LEVEL
SECURITY` applies the policy to the table owner as well.

The public role is a separate database role, not a session flag. Its readable
tables are `authoring.item_versions`, `content.concepts`, `content.phenomena`,
`content.phenomenon_concepts`, `content.phenomenon_media` (via the media asset),
`content.reading_anchors`, and `intake.media_assets` where the asset is a public
content asset. Every public policy requires all of:

- `status = 'published'` (or the asset equivalent);
- `public_visibility = 'cleared'`;
- `current_setting('app.tenant_kind', true) = 'public'`.

The rights record is enforced by the publish transaction and the nightly audit, not
by the RLS predicate: a policy subquery into `authoring.rights_records` would need
its own RLS and could recurse. The policy is necessary but not sufficient; a
`cleared` row without a cleared rights record is a publish defect and an audit
finding.

```sql
CREATE POLICY public_item_read ON authoring.item_versions
  FOR SELECT USING (
    status = 'published'
    AND public_visibility = 'cleared'
    AND current_setting('app.tenant_kind', true) = 'public'
  );
```

Policy matrix:

| Table family | School role | Public role | Learner scope | Staff scope |
|---|---|---|---|---|
| Identity, classes, enrollments | tenant only | no | own enrollment | class or tenant |
| Content and authoring | tenant plus platform grants | only published + cleared + rights | read only | reviewer/curriculum/rights |
| Practice sessions and responses | tenant only | no | own session | class or tenant read |
| Formative evidence and mastery | tenant only | no | own actor | class aggregate only |
| Intake and media | tenant only | public content only | own question/photo | class or safety |
| Ops, audit, AI | tenant or platform | no | no | operator or auditor |

A migration test MUST assert that a school role cannot read another tenant's rows,
that the public role cannot read a school row or an internal item, that a learner
cannot read another learner's responses, and that a missing `app.tenant_id` returns
zero rows.

---

## 11. Index and query plan requirements

| Query | Required plan | Index |
|---|---|---|
| Open path concept list | Index scan, no sequential scan | `(domain_id, status, public_visibility, grade_min, grade_max)`; query `grade_min <= :grade AND grade_max >= :grade` |
| Class assignment items | Nested loop on assignment and item versions | `(assignment_id, position)` |
| Session resume | Index scan by session | `(session_id, position)` |
| Unscored responses | Partial index | `(status, recorded_at)` where `status = 'pending_review'` |
| Advice lookup | Index scan | `(session_id, policy_version)` |
| Photo queue | Partial index | `(status, created_at)` where `status = 'quarantined'` |
| Duplicate check | Hash lookup | `content_hash` btree; MinHash in the application |

A new query that touches more than 10,000 rows must ship with `EXPLAIN (ANALYZE,
BUFFERS)` evidence on a production-shaped dataset.

---

## 12. Retention and deletion

| Data | Retention | Deletion mechanism |
|---|---|---|
| Guest responses and mastery | 12 months after last activity | Scheduled hard delete |
| School responses and evidence | 24 months after class end, or school policy | Scheduled hard delete, export first |
| Photo originals | 30 days | Object lifecycle + DB row tombstone |
| Photo derivatives used in a saved question | 12 months | Delete with question |
| AI invocation metadata | 13 months | Partition drop |
| Audit events | 24 months | Archive then delete |
| Backups | 35 days | Lifecycle |
| Deleted learner | 30 days to complete | Cascade job + receipt |

Deletion is a state transition first (`deleted_at`), then a physical purge job with
a receipt. A deletion request covers responses, evidence, mastery, questions,
photos, and derived text. Aggregate counts may remain only if they cannot identify
a learner.

---

## 13. Migration plan

| Step | Change | Rollback |
|---|---|---|
| M1 | Add `identity.tenants.kind`, create public and platform tenants | Drop column, delete rows by fixed ids |
| M2 | Create content, authoring, practice, learning, intake, ops schemas and tables | Drop new schemas; no existing data touched |
| M3 | Add nullable `session_id`, `item_version_id`, `client_response_id` to existing submission tables | Drop columns |
| M4 | Import each existing `questions` row as a single `v1` version with a frozen snapshot; do not reconstruct an edit history that does not exist. Legacy rows remain read-only unless re-imported. | Keep old tables; switch reads back |
| M5 | Dual-read item resolution; log mismatches | Disable flag |
| M6 | Enable writes to new tables behind `ws_practice_v1`; keep old path | Disable flag |
| M7 | Backfill concept and curriculum links; coverage report | Leave links empty, re-run |
| M8 | Enable RLS on new tables; run isolation tests | Drop policies |
| M9 | Remove old read path after two clean releases | Restore from backup |

Each step is a separate migration with a recorded checksum. M4 and M7 run in
batches of 500 rows with a checkpoint. A mismatch rate above 0.1% stops the
migration.

---

## 14. Data integrity checks

| Check | Frequency | Failure action |
|---|---|---|
| Q-weights sum to 1 per published item | On publish and nightly | Unpublish, alert content lead |
| Published item has review approval | Nightly | Unpublish, incident |
| Public item has cleared rights | On publish and nightly | Set `internal-only`, alert |
| Evidence references a pinned version | Nightly | Quarantine the evidence, alert |
| Mastery `n_obs` matches evidence count | Nightly | Recompute from ledger |
| Orphan media assets | Weekly | Delete after grace period |
| Duplicate `content_hash` among published items | On publish | Block, require override |
| Sessions with no items | Hourly | Expire, alert |

---

## 15. Known model limitations

1. Postgres RLS with PgBouncer in transaction mode requires `SET LOCAL` in the same
   transaction; a pooled connection that leaks a setting is a critical defect.
2. The partial unique index on canonical responses assumes one canonical answer per
   item per session; a multi-attempt session must use a new session, not a second
   response.
3. `n_obs` is fractional because Q-weights are fractional. `n_items` is the count
   used for the display gate; dashboards must not present `n_obs` as a count of
   questions.
4. Shared content owned by the platform tenant still needs a grant table if a school
   licenses it; the first release can treat platform content as globally readable
   to school tenants, with the grant table deferred.
5. The model does not store a full event-sourced history of item edits; it stores
   immutable versions and review events. That is sufficient for evidence lineage,
   not for reconstructing every authoring keystroke.
6. Formative mastery is not psychometrically equivalent to the teacher-approved
   assessment spine. A dashboard that compares them directly would be wrong; the
   two tracks need separate labels and separate aggregation rules.
