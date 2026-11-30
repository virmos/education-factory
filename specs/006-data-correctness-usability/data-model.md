# Proposed data model and lifecycle

Reuse existing rubric, evaluation, source and custody records. Add tables only after checking existing uniqueness/RLS conventions; choose the next available migration number at implementation time, not by assuming 035 is free. All proposed learner-related records carry tenant scope and immutable revision IDs.

| Entity | Required fields and constraints | Lifecycle / consumers |
|---|---|---|
| DatasetManifest | id/version, origin enum, purpose, source_inventory_hash, rubric_inventory_hash, family_registry_hash, row counts by split/slice, rights/retention references, admission receipt, created_at | DRAFT → VALIDATED → SEALED → CONSUMED; RETIRED/INVALIDATED on withdrawal or dependency change; trainer/calibrator/comparator pin exact version |
| ExampleRevision | stable example_id, revision, question/rubric revision, minimized answer, content_hash, canonical_source_family, ancestor IDs, origin, permitted_purposes, slice labels, sensitivity/retention | Never update a sealed row; correction creates successor and invalidates dependent future uses; evaluation payload access logged |
| LabelRevision | example revision, criterion_id, integer ticks and max_ticks, tick_scale, allowed_ticks and rounding policy, evidence spans with Unicode coordinate unit, misconception IDs, abstain/reason, reviewer person/registry revision, method HUMAN/AI/DETERMINISTIC, round ID, timestamp | DRAFT → COMMITTED_BLIND → REVEALED → ADJUDICATED or DISPUTED; raw labels retained; author cannot act as independent reviewer |
| ReviewRound | exact example/rubric inventory, reviewer appointments, blind commitments/reveals, timing and expiry, adjudicator, agreement report | Close only after required labels or explicit missing-label state; adjudication never overwrites initial disagreement |
| EvaluationRun | model/config/tokenizer/prompt/code/dependency hashes, dataset seal, lock, access log, per-attempt outcome, predictions, aggregate/slice metrics and intervals | CREATED → RUNNING → COMPLETE/FAILED/INCONCLUSIVE; missing attempts remain in denominator; consumed holdout cannot become fresh |
| WorkflowEvidence | run/child/nonce, actor/tenant/class/entity/revision, boundary type, actual browser/worker producer, started/finished, artifacts and hashes, expected/control observations | Immutable; qualifier validates bytes, schema, correlated identities and current manifest; no child borrowing |
| CurrentStatusOverlay | obligation, implementation state, verification state, qualified scope, unresolved reason, historical receipt, replacement receipt, updated_at | Append supersession; UI/report generated from current validated evidence, never task checkboxes |

Existing paper import/transcription, blueprint/variant assignments and feedback bundle records stay authoritative for product state. UI draft state must pin actor, class, entity and expected revision. Null accommodation means documented reset, not retain-stale; zero score is valid, missing score is not zero. Pending/retracted evidence cannot silently contribute to confirmed aggregates.

Example rubric uses half-point ticks: maxima [4,6], awards [3,4], total_ticks=7 (=3.5/5). A correction to [3,5] has total_ticks=8 (=4.0/5). API compatibility can continue decimal points, but conversion is checked exactly against allowed tick granularity. Evidence spans must identify the exact original text revision and agreed Unicode indexing convention, including combining marks and emoji.

Half-point ticks above are one fixture only. Preserve parent004 scale20/scale100 contracts, quarter-point awards and ties-lower rounding controls. Bind tick scale and allowed ticks to rubric/label/model manifests; conversion across scales must be exact or explicitly rejected, never inferred from a UI step value.
