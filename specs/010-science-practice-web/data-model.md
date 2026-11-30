# Data Model: Web Science Practice Platform

**Companion**: `docs/science-web/DATA-MODEL.md` (full DDL-level specification)
**Status**: Draft

---

## 1. Entity groups

| Group | Entities | Owner |
|---|---|---|
| Identity | Tenant, User, Account, Class, Enrollment, GuestSession, Consent | Identity context |
| Curriculum | Program, SyllabusVersion, CurriculumNode, LearningOutcome, SuccessEvidence | Content |
| Concept | Domain, Concept, ConceptRelation, Fact, Phenomenon, PhenomenonMedia, ReadingAnchor | Content |
| Authoring | SourceDocument, RightsRecord, ImportBatch, ItemCandidate, Item, ItemVersion, ItemOption, Rubric, ItemReview | Authoring |
| Practice | Assignment, AssignmentItem, PracticeSession, SessionItem, Response | Practice |
| Learning | FormativeEvidence, FormativeMastery, MisconceptionSignal, AdviceRun, AdviceAction | Learning |
| Intake | MediaAsset, LearnerQuestion, ModerationEvent | Intake |
| Ops | AiInvocation, OutboxEvent, AuditEvent, IdempotencyRecord, DurableJob | Platform |

---

## 2. Relationships

```mermaid
erDiagram
  TENANT ||--o{ USER : has
  TENANT ||--o{ CLASS : has
  CLASS ||--o{ ENROLLMENT : has
  USER ||--o{ ENROLLMENT : joins

  PROGRAM ||--o{ SYLLABUS_VERSION : versions
  SYLLABUS_VERSION ||--o{ CURRICULUM_NODE : contains
  CURRICULUM_NODE ||--o{ LEARNING_OUTCOME : states
  LEARNING_OUTCOME ||--o{ SUCCESS_EVIDENCE : evidenced_by

  DOMAIN ||--o{ CONCEPT : contains
  CONCEPT ||--o{ CONCEPT_RELATION : relates
  PHENOMENON ||--o{ PHENOMENON_MEDIA : shows
  PHENOMENON }o--o{ CONCEPT : illustrates

  ITEM ||--o{ ITEM_VERSION : versions
  ITEM_VERSION }o--o{ CURRICULUM_NODE : aligned_to
  ITEM_VERSION }o--o{ CONCEPT : assesses
  ITEM_VERSION }o--o{ PHENOMENON : uses
  ITEM_VERSION ||--o{ READING_ANCHOR : supported_by

  ASSIGNMENT ||--o{ ASSIGNMENT_ITEM : pins
  ASSIGNMENT_ITEM }o--|| ITEM_VERSION : references
  PRACTICE_SESSION ||--o{ RESPONSE : records
  RESPONSE ||--o{ FORMATIVE_EVIDENCE : yields
  FORMATIVE_EVIDENCE }o--o{ CONCEPT : updates
  FORMATIVE_MASTERY }o--|| CONCEPT : estimates
  ADVICE_ACTION }o--|| FORMATIVE_EVIDENCE : cites

  LEARNER_QUESTION }o--o{ CONCEPT : asks_about
  LEARNER_QUESTION ||--o{ MODERATION_EVENT : screened
```

**Caption**: Curriculum and concept are independent axes over one item version. The
formative evidence chain is separate from the admitted assessment spine.

---

## 3. Invariants

| ID | Invariant | Enforcement |
|---|---|---|
| DM-01 | One item identity, many immutable versions | Unique `(item_id, version_no)`; trigger rejects content edits after publish |
| DM-02 | A published item has at least one curriculum link, one concept link, one review, and a key or rubric | Publish transaction + deferred constraint |
| DM-03 | Q-weights per item sum to 1.0 ± 0.001 | Deferred constraint at publish |
| DM-04 | A public item has `public_visibility = cleared` and a cleared rights record | Publish check + nightly audit |
| DM-05 | One canonical response per `(session, item_version)` | Partial unique index |
| DM-06 | Evidence is append-only | Trigger rejects update/delete; corrections add a superseding row |
| DM-07 | A formative signal is never admitted as assessment evidence | Separate tables; no promotion path |
| DM-08 | Mastery is clamped to `[0.02, 0.98]` and requires 3 observations to display | Domain + read model |
| DM-09 | A photo has no public URL until moderation passes | Quarantine bucket policy |
| DM-10 | Every tenant-owned row carries `tenant_id` and RLS | Migration review + isolation test |
| DM-11 | Every async action has an outbox row in the same transaction | Application service |
| DM-12 | Every published version pins its links; a later mapping change creates a new version | Immutable version + publish rule |

---

## 4. Lifecycles

### 4.1 Item version

`candidate → in_review → changes_requested → in_review → published → retired`

- Only `published` is deliverable.
- `retired` is not selectable for new sessions but remains readable for evidence.
- A correction creates a new version with `supersedes_id`.

### 4.2 Session

`active → submitted → scored | pending_review → scored`

- `submitted` is idempotent.
- `expired` is read-only.
- A teacher reopens a response, not the session.

### 4.3 Response

`saved → submitted → scored | pending_review → scored`

- `superseded_by` retains the losing attempt.
- A teacher decision writes a new score and, for summative, a new admitted event.

### 4.4 Media asset

`pending → quarantined → safe | rejected → interpreted → saved → deleted`

- No model call before `safe`.
- Rejected assets show a neutral message.
- Deletion removes the object and keeps a tombstone.

---

## 5. Key table contracts

| Table | Key fields | Notes |
|---|---|---|
| `authoring.item_versions` | stem, item_type, archetype, response_contract, answer_key, rubric_id, status, public_visibility, content_hash | Immutable after publish |
| `authoring.item_concept_links` | item_version_id, concept_id, weight | Sum to 1 |
| `authoring.item_curriculum_links` | item_version_id, learning_outcome_id, weight | At least one |
| `practice.sessions` | tenant, learner or guest, assignment, intent, policy, seed, status, expiry | Exactly one identity |
| `practice.responses` | session, item_version, client_response_id, answer, client_saved_at, superseded_by | One canonical |
| `learning.formative_evidence` | response, concept, weight, correct, scorer, supersedes | Append-only |
| `learning.formative_mastery` | tenant, learner, concept, mastery, n_obs, ci | Derived |
| `learning.advice_actions` | run, type, target, rank, utility, reason, expires | Max 3 |
| `intake.media_assets` | kind, status, storage_key, hash, alt_text, visibility, delete_after | Quarantine |
| `intake.learner_questions` | learner, asset, text, concepts, status, visibility | Private default |

The full DDL, indexes, RLS policies, and retention rules are in
`docs/science-web/DATA-MODEL.md`.

---

## 6. Assessment spine compatibility

The existing tables remain authoritative for summative evidence:

- `questions`, `question_rubrics` — legacy item/rubric shell.
- `assignments`, `student_submissions`, `student_evaluations` — assessment runtime.
- `evaluation_evidence_events`, `criterion_concept_observations` — admitted evidence.
- `student_mastery_states` — existing mastery projection.

A summative practice response is linked to a new `student_submissions` row through
`practice.responses.assessment_submission_id` (added in migration M3). The link is
one-way; a formative response cannot become summative without a new submission and
teacher review.

---

## 7. Retention

| Data | Retention | Basis |
|---|---|---|
| Guest responses/formative evidence | 12 months after last activity | Public path policy |
| School responses/formative evidence | 24 months after class end | School policy |
| Admitted assessment evidence | Per school record policy | Existing |
| Photo originals | 30 days | Minimisation |
| Photo derivatives with a saved question | 12 months | Minimisation |
| AI invocation metadata | 13 months | Cost and audit |
| Audit events | 24 months | Accountability |
| Backups | 35 days | Recovery |

Deletion is a job with a receipt. A deletion request covers responses, formative
evidence, mastery, questions, photos, and derived text.

---

## 8. Migration notes

1. New schemas are additive; no existing table is dropped.
2. `practice.responses` gets `assessment_submission_id` nullable after M3.
3. `questions` gains a nullable `current_item_version_id` for dual-read; it is not
   the source of truth.
4. `curriculum_concepts` gains `domain_id` and a publication status; existing rows
   are backfilled as `legacy`.
5. `assessment_blueprints.cells` accepts the extended axes; old cells remain valid
   with defaults.
6. RLS is enabled on every new table in the same migration, with isolation tests.
