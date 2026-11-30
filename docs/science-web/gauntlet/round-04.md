# Round 04 — Data model and domain integrity

**Verdict**: PASS after fixes
**Lens**: Can the schema represent every P1 flow, enforce tenant isolation, and
survive an append-only audit without contradictions?
**Scope**: `DATA-MODEL` §2–15; `LLD` §2/§4.9; `spec.md` FR-001–037/100–104;
`TRACEABILITY`; contract schemas.

---

## Findings

### R4-01 — Guest learners could not store evidence

**Severity**: P0
**Location**: `DATA-MODEL` §7; `spec.md` FR-101/102; `LLD` §4.9
**Claim**: `learning.formative_evidence.learner_id` and
`learning.formative_mastery.learner_id` were `uuid NOT NULL`, with no guest column.
The Open Path creates a `guest_sessions` row, not a `users` row. There was no place
to write a guest's mastery or evidence, so the anonymous diagnostic could not
produce the concept map or merge that S3 promises.

**Evidence**: `practice.sessions` allowed `learner_id` or `guest_id`, but
`formative_evidence` and `formative_mastery` did not; `identity.guest_sessions` is a
separate table from `identity.users`.

**Why it matters**: The "one web, two populations" claim is impossible without
guest evidence. The merge endpoint would have nothing to merge.

**Disposition**: **Fixed.** `formative_evidence`, `formative_mastery`,
`misconception_signals`, `skill_observations`, and `learner_questions` now carry
nullable `learner_id` and `guest_id` with an exactly-one check and FKs. Added
`LLD` §4.9 guest merge: new learner evidence rows supersede guest rows, mastery is
recomputed, guest rows remain for audit, and a receipt is written.

### R4-02 — Misconceptions were referenced but never defined

**Severity**: P0
**Location**: `DATA-MODEL` §4/§5/§7; `ALGORITHMS` A5; `02` Q8
**Claim**: `item_options.misconception_id` and
`learning.misconception_signals.misconception_id` were UUIDs with no table, and the
phenomenon object required a "misconception set" that the schema could not store.
A5's distractor signal had no referent.

**Evidence**: No `content.misconceptions` table; `content.phenomena` had no
misconception column; `payload` docs referred to misconception codes.

**Why it matters**: Misconception hypotheses are a core teacher/learner output. A
free UUID or a JSON blob would make them unqueryable and unmergeable.

**Disposition**: **Fixed.** Added `content.misconceptions` (concept, code,
statement, correction, grade range, status), `content.phenomenon_misconceptions`,
and FKs from `item_options` and `misconception_signals`. A5 now has a real
identifier to count.

### R4-03 — The two-track rule forbade the teacher view the product requires

**Severity**: P0
**Location**: `HLD` §10.1; `spec.md` FR-036/FR-091/D-009; `UX-FLOWS` §2.2;
`API` insights
**Claim**: HLD said the practice signal audience was "Learner, own progress only"
and "never a teacher report". The same package required a teacher class view of
concept bands and misconception hypotheses (FR-091, UX §2.2), and the class
assignment is formative by default. The teacher could not see the class without
violating the rule.

**Evidence**: `HLD` §10.1 table; `spec.md` FR-091; `UX-FLOWS` §2.2; `API`
`GET /teach/classes/{id}/insights`.

**Why it matters**: This is a product contradiction, not a wording issue. Either
the teacher loses the core insight or the formative track is silently admitted.

**Disposition**: **Fixed.** The teacher may see a **class aggregate** labelled
"Tín hiệu luyện tập — không phải điểm", never a per-learner rank, grade, or school
record. Summative reporting still reads only admitted evidence. Updated HLD §10.1,
FR-036, D-009, UX §2.2, and the insights payload.

### R4-04 — The evidence uniqueness rule did not make the latest row canonical

**Severity**: P1
**Location**: `DATA-MODEL` §7
**Claim**: The partial unique index was `WHERE supersedes_id IS NULL`. A correction
row has a non-null `supersedes_id`, so the newest row is excluded from the
uniqueness predicate; two corrections could both be "latest".

**Evidence**: `formative_evidence` had only `supersedes_id`, no `superseded_by`.

**Why it matters**: Mastery recomputation would read two canonical rows or pick the
wrong one, and the audit chain would be ambiguous.

**Disposition**: **Fixed.** Added `superseded_by`; the partial unique index is now
`(response_id, concept_id) WHERE superseded_by IS NULL`. A correction inserts a new
row and sets the old row's pointer; content fields stay immutable.

### R4-05 — Grade was stored as a text band but queried as a number

**Severity**: P1
**Location**: `DATA-MODEL` §4/§11; `API` catalogue; `ARCHITECTURE` index
**Claim**: Concepts and phenomena stored `grade_band text` (e.g. `"6-8"`), while
the public API filtered `grade=8` and the index was `(grade_band, ...)`. Equality
cannot use a band string; a range needs a range predicate.

**Evidence**: `content.concepts.grade_band`; `API` `GET /public/catalogue?grade=8`;
`ARCHITECTURE` index table.

**Why it matters**: The open path would either miss concepts or scan the table, and
the displayed band could disagree with the query.

**Disposition**: **Fixed.** Concepts, phenomena, classes, and misconceptions now use
`grade_min`/`grade_max` integers with a check; the public query is
`grade_min <= :grade AND grade_max >= :grade`; the index starts with domain,
status, visibility, then the range. The API returns both bounds, not a band string.

### R4-06 — Several tenant-owned tables had no tenant key

**Severity**: P1
**Location**: `DATA-MODEL` §6/§7
**Claim**: `practice.session_items`, `practice.responses`, and
`learning.response_scores` had no `tenant_id`; RLS would need a join through the
session or response on every read. `authoring.item_versions`,
`import_batches`, and `item_candidates` also lacked a tenant key.

**Evidence**: Table definitions in §5–§7.

**Why it matters**: A missing tenant key is one join away from a cross-tenant leak,
and it makes the isolation test harder to write.

**Disposition**: **Fixed.** Added `tenant_id` to those tables. Version-owned child
tables (`item_options`, links) use an `EXISTS` join to `item_versions`; the note in
§5.1 requires an isolation test per table, not only the parent.

### R4-07 — Learner-question concepts were a JSONB list

**Severity**: P1
**Location**: `DATA-MODEL` §8; `spec.md` FR-005
**Claim**: `learner_questions.concepts` was `jsonb`, so a question could not be
joined to a concept, counted, or used in the content graph. FR-005 explicitly
forbids free-text tags.

**Evidence**: `intake.learner_questions` definition; FR-005.

**Why it matters**: The "ask a question" loop is supposed to connect to concepts for
advice and teacher review. A JSONB list breaks that link.

**Disposition**: **Fixed.** Removed the JSONB list; added
`intake.learner_question_concepts(question_id, concept_id, source)` with a source
enum. AI candidate concepts remain in `ai_feedback` until the learner confirms.

### R4-08 — The outbox could duplicate an event

**Severity**: P1
**Location**: `DATA-MODEL` §9
**Claim**: `ops.outbox_events` had no dedupe key; a retried transaction or a
re-enqueue could create two identical events. LLD relies on the outbox for
idempotent publication, scoring, and advice.

**Evidence**: `ops.outbox_events` definition; LLD §4.4/§4.5.

**Why it matters**: Duplicate `score.session` or `advice.generate` events can
double-count or create duplicate runs if the handler is not perfectly idempotent.

**Disposition**: **Fixed.** Added `dedupe_key text NOT NULL UNIQUE`; the
application sets it from `(aggregate_type, aggregate_id, event_type, snapshot_hash)`.

### R4-09 — The RLS example could fail open or inherit a pooled setting

**Severity**: P1
**Location**: `DATA-MODEL` §10
**Claim**: The policy cast `current_setting('app.tenant_id')` without `true` or
`nullif`; a missing setting raises an error, and a pooled connection that retained
the previous setting could return another tenant's rows. The example also lacked
`FORCE ROW LEVEL SECURITY` and policies for concepts/phenomena/media.

**Evidence**: RLS example; `persistence/db.py` uses `SET LOCAL` and non-owner roles
in the current system.

**Why it matters**: This is the highest-severity failure mode in the product.

**Disposition**: **Fixed.** Policies use
`nullif(current_setting('app.tenant_id', true), '')::uuid`; tables use `ENABLE` and
`FORCE` RLS; added a policy matrix for identity, content, practice, learning,
intake, and ops. The public role is a separate DB role, not a session flag. Added
T-22 for a missing setting.

### R4-10 — One user could hold only one role

**Severity**: P1
**Location**: `DATA-MODEL` §2; `API` authorization matrix
**Claim**: `identity.users` had a single `role`; the product needs a teacher who is
also a reviewer, or a curriculum owner who is also a rights owner. The API matrix
implied one role per actor.

**Evidence**: `identity.users.role`; `CONTENT-PIPELINE` §11 roles; `API` §2.

**Why it matters**: A single-role model forces account duplication or silent
privilege escalation when a teacher is also a reviewer.

**Disposition**: **Fixed.** Removed `role` from `users`; added
`identity.memberships(tenant_id, user_id, role, status)` with a composite FK. The
actor carries a set of active roles; routes check the required role. Added
`rights_owner` to the enum and clarified that it writes rights decisions.

### R4-11 — Phenomena had no prompts or media rows

**Severity**: P1
**Location**: `DATA-MODEL` §4; `CONTENT-PIPELINE` §8
**Claim**: CONTENT-PIPELINE required observe/wonder/explain/transfer prompts and
media with `observable_notes`, but the schema had no `phenomenon_prompts` or
`phenomenon_media` table. The player had nothing to render from the database.

**Evidence**: `content.phenomena` fields; CONTENT-PIPELINE §8.

**Why it matters**: The phenomenon player is S4's main deliverable; it would have to
hardcode prompts or parse a JSON blob.

**Disposition**: **Fixed.** Added `content.phenomenon_prompts` and
`content.phenomenon_media` with `observable_notes`, alt text, caption, role, and
ordinal. `asset_id` receives its FK in the second migration pass.

### R4-12 — The migration plan claimed to reconstruct version history

**Severity**: P1
**Location**: `DATA-MODEL` §13 (M4)
**Claim**: M4 said "backfill item versions from `questions` and
`content_snapshots`". The current `questions` table has no edit history; it cannot
yield a version chain.

**Evidence**: `src/khtn/persistence/migrations/023_student_adaptive_assessments.sql`
`questions` columns; no item version table.

**Why it matters**: The migration would either fabricate a `v1` for every row
without saying so, or fail on a missing field.

**Disposition**: **Fixed.** M4 now imports each existing question as a single `v1`
with a frozen snapshot, and explicitly does not reconstruct an edit history. Legacy
rows remain read-only unless re-imported.

### R4-13 — Client sequence was used but not stored

**Severity**: P2
**Location**: `DATA-MODEL` §6; `LLD` §6
**Claim**: The save protocol and API use `client_sequence`, but `practice.responses`
had no column for it.

**Disposition**: **Fixed.** Added `client_sequence bigint NOT NULL CHECK (>=0)`.

### R4-14 — Prerequisite direction was ambiguous

**Severity**: P2
**Location**: `DATA-MODEL` §4; `ALGORITHMS` A4
**Claim**: `concept_relations(from_concept_id, to_concept_id, kind='prerequisite')`
did not say which side is the prerequisite.

**Disposition**: **Fixed.** `from_concept_id` is the prerequisite; `to_concept_id`
is the dependent concept. The application rejects cycles before insert; the DB check
only prevents self-loops.

### R4-15 — Visibility and rights used one enum

**Severity**: P2
**Location**: `DATA-MODEL` §4/§5
**Claim**: `item_versions.public_visibility` used the `rights_status` enum, so a
visibility field could be `unverified`. Those are different decisions.

**Disposition**: **Fixed.** Added `visibility` (`internal`, `cleared`, `revoked`)
for content; `rights_status` remains on `rights_records`. Updated the item-version
contract schema.

---

## Residual risks

1. The new tables need a real migration and isolation suite; this round changes the
   design, not a database.
2. The `EXISTS` policies on version-owned child tables need an index on
   `item_version_id`; the migration must add it.
3. The merge algorithm is specified but not implemented; T404/T-21 must prove it
   with guest and account rows.

## Round decision

No open P0. The schema can now represent every P1 flow, including guest evidence
and the teacher's labelled formative view, and the isolation pattern fails closed.
