# Data model — proposed extensions

Planning only. Reuse existing tenant, class, source, question, assignment, evaluation, job, authority event and export entities. Never create parallel authoritative score tables. New migration names/numbers are chosen after reading the current directory; migrations are additive and checked against existing fixtures.

| Entity | Required fields and relationships | Validation / lifecycle |
| --- | --- | --- |
| VerificationClaim | id, run_id, obligation_id, child_id, actor_kind=AI, actor_id, verifier_id, model/version/prompt hashes, claim_scope, dataset_origin, environment, source_manifest_sha256, protocol_sha256, artifact inventory, created_at, expires_at, result, limitations | PLANNED → RUNNING → AI_VERIFIED / FAILED / BLOCKED / INCONCLUSIVE; hash drift → STALE; expiry → EXPIRED. AI_VERIFIED requires distinct implementer/verifier IDs and actual complete artifacts. Never becomes HUMAN_VERIFIED by relabeling |
| ReadinessDecision | release/config/schema/input hashes, selected_scope, required IDs/children, executed/evidenced IDs, evidence references, decision, blockers | Scope LOCAL, COMPETITIVE or SCHOOL; missing child invalidates only dependent scope. No default pass; no automatic serving toggle |
| CompetitorCapability | CP id, vendor/product/plan/version/date, source URL, access kind, overlap, task mapping | Advertised/unknown/hands-on states separate. A source crawl does not imply tested workflow |
| ComparisonProtocol | id, frozen_at, source/task/prompt hashes, comparator inventory, budgets, task ordering, retry rules, metric definitions, margins, analysis plan | DRAFT → LOCKED → CONSUMED; change creates new version. Record missing access and failed attempts |
| ComparisonAttempt | protocol/task/product IDs, actor_kind, attempt sequence, start/end, active/wait/rework durations, inputs/outputs, costs, quality findings, terminal status | SUCCESS/FAILED/INVALID/ABANDONED/TRUNCATED; never drop cost on failure; zero usable outputs cannot produce finite cost-per-usable-output |
| SourceAssessmentBridge | tenant/source/version/passage/question/rubric IDs, permission-evidence hash, origin, purpose, created_by | Unique tenant+source version+question transformation identity; source withdrawal blocks new publication; old assessment snapshot immutable |
| AssessmentBlueprint | tenant, grade, strand, outcome revision, total count/ticks, cell counts/types/demand, generation budget, source inventory | Cells sum exactly; incomplete bank returns missing-cell inventory; clone creates new revision |
| PaperTranscription | tenant, raw artifact hash, template/version, page/item regions, proposed learner ID, text, uncertainty, correction chain, reviewed_by, submission ID | RECEIVED → EXTRACTED → NEEDS_REVIEW → CONFIRMED → SUBMITTED; identity/uncertainty cannot auto-promote; duplicate raw hash + mapping reuses existing import |
| DifferentiatedVariant | parent assessment/objective/source revision, difficulty/accommodation, teacher decision, member snapshot, variant rubric | Objective equivalence and allowed rubric constraints; explicit assigned membership; no live-group backfill into historical work |
| FeedbackBundle | tenant/class, approved evaluation revisions, format, per-learner artifact hashes, generation job, terminal inventory | QUEUED → RUNNING → READY/PARTIAL/FAILED; pending grades excluded; each file independently scoped and parsed |
| ExternalPrerequisite | A1–A6 id, requested input, owner role, supplied_by, authority kind, environment/scope/date, artifact hashes, status | MISSING → SUBMITTED → VALIDATED/REJECTED/EXPIRED; AI can prepare/check completeness, cannot forge supply/authority |

## Example scoped claim

```json
{
  "schema_version": "competitive-ai-claim-v1",
  "run_id": "example-unexecuted",
  "obligation_id": "CM11",
  "child_id": "CM11.actor_switch",
  "actor_kind": "AI",
  "actor_id": "browser-operator",
  "verifier_id": "scope-challenger",
  "claim_scope": "LOCAL_SYNTHETIC",
  "dataset_origin": "SYNTHETIC",
  "result": "PLANNED",
  "artifacts": [],
  "authentic_qualified": false,
  "serving_authorized": false,
  "superiority_claim": false
}
```

This example is deliberately not a completed receipt. Execution must add exact model/prompt/input/source/protocol hashes, complete observed results and expiry. A separate agent identity demonstrates separation of tasks, not human expertise or institutional authority.

## Query and transformation invariants

For each list/search/page/count/export, derive eligible rows before pagination. A proposed eligibility view must join tenant, approved evaluation revision and source snapshot, and exclude retracted/pending/unauthorized rows. Validate against an independently computed fixture identity set; avoid using the same production helper as its own oracle.

```sql
-- Conceptual query contract; adapt actual column names during implementation.
SELECT evaluation_id, revision_id, learner_id, confirmed_ticks
FROM approved_evidence_projection
WHERE tenant_id = :actor_tenant AND class_id = :authorized_class
  AND revision_id = current_approved_revision_id
  AND retracted_at IS NULL
ORDER BY learner_id, evaluation_id
LIMIT :limit OFFSET :offset;
```

The view is proposed, not an existing table or a license to bypass membership checks. Total counts use the same predicate without paging. Historical queries select their explicit watermark/revision rather than the current view. Clearing filters returns to authorized defaults, never global rows.

## Migration and retention

Backfill only derivable foreign keys/hashes. A historical evaluation without execution lineage stays LEGACY_UNBOUND. New AI claims expire after 30 days or earlier source/protocol/scope drift; artifacts remain historical according to purpose-specific retention. Erasure records are replayed after restore before reopened access. Do not copy raw learner responses into the global verification registry; use protected tenant-scoped artifacts and content-free indices.
