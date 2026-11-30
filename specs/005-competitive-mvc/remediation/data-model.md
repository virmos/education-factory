# Remediation data model and migration contract

All additions are proposed. Select next available migration number at implementation start; preserve migration033 and historical sources.

| Entity | Fields / identities | State and validation |
|---|---|---|
| EvidenceProfile | version, parent+child IDs, boundary types, required artifacts/correlation fields, evaluator identity |Frozen before execution; no downgrade after results; profile absence blocks|
| RunManifest | manifest ID, canonical path inventory, content hashes, versions, runtime/config/model IDs, migrations, fixtures, freeze/start/end |Discovery precedes freeze; undeclared addition/change→STALE; include untracked source|
| BoundaryTrace | run, process/actor, tenant/class/learner/assignment/question/job/evaluation IDs, revision, input/output hashes, ordered events |Artifact exists and hashes match; events correlate to real process/browser/DB; declared order enforced|
| TaskSupersession | old task/receipt hash, reason, narrower retained scope, current status, repair IDs |Append-only; no rewriting old evidence; old component success remains historical|
| PaperImport/Page | tenant+actor+request key, raw object digest/template version, expected page/item inventory, extraction job, ownership |QUEUED→EXTRACTING→NEEDS_REVIEW/REVIEWABLE/FAILED; no grades|
| TranscriptionRevision | import/page regions, original text/alternatives, corrected text, learner mapping, expected revision, reviewer actor |Immutable revision; stale confirmation409; identity ambiguity blocks; synthetic origin retained|
| PaperSubmissionBinding | import revision, assignment/question/rubric/source revisions, actual submission ID/outbox intent |Unique scoped idempotency identity; transaction writes both binding/intent; ordinary scoring/teacher authority|
| BlueprintRevision | tenant, bank query/source versions, selected question/rubric revisions, cell definitions, counts, content digest |DRAFT→INCOMPLETE/REVIEWABLE→PUBLISHED; exact5/5/10 selection; publish pins all content|
| VariantAssignmentBinding | objective/base revision, actual materials/items, accommodations, membership snapshot, approved actor, assignment IDs |Bounds validated; publish→actual learner path; later membership edits do not change history|
| FeedbackBundle | tenant/class/selection/evaluation revisions, format, job lease, per-file identity/hash, publication state |QUEUED→RENDERING→READY/FAILED/STALE; ordinary access checks apply at status/download|

Feedback identity is at least tenant+learner+evaluation+question+revision, not learner alone. Preserve multiple responses and feedback text; total aggregation is a separately named derived view. For current authoritative output select approved, nonretracted eligible revisions under the same predicate as student/class consumers. Historical exports are outside this remediation release.

```sql
-- Conceptual identity contract, adapt actual table columns during implementation.
SELECT learner_id, question_id, evaluation_id, revision_id, confirmed_ticks, feedback_text
FROM approved_feedback_projection
WHERE tenant_id = :tenant AND class_id = :authorized_class
ORDER BY learner_id, question_id, evaluation_id, revision_id;
```

This is a proposed projection contract, not an existing table. Query filters precede pagination; independent expected fixture identities verify the query. Legacy absent/null concept snapshots remain explicitly unbound/live fallback unless immutable historical evidence supports migration. No invented backfill.

Migration: add tables/constraints/indexes and compatible reads first; enable new paths behind local feature flags after real boundary checks. Erasure/retention applies to raw scans, intermediate pages and cached artifacts; replay deletion journal before exposing restored data. Rollback disables new writes/dispatch and preserves historical reads; no destructive downgrade of populated tables.


Current-use export contract: correction or retraction during queueing or after READY makes the old bundle unavailable with HTTP 409 `EXPORT_STALE`; regenerate against current approved revisions. Historical audit exports are outside this remediation release. School scope is LOCAL + CM28–CM33; competitive scope is LOCAL + CM25.
