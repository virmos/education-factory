# Proposed contracts and failure schedules

These contracts bind FR-001–FR-022; proposed fields are not claims about current API support. Preserve existing DomainError envelope and authentication middleware. T001 captures concrete route decorators and envelope fixtures. HTTP status and stable error code below are required; existing equivalent codes may be retained with a documented compatibility mapping before implementation, never silently changed in clients.

## C1 — Criterion evidence, scoring and review (FR-001/003/009/010/011/012)

New rubric version representation:

```json
{"criterion_id":"arithmetic","concept_id":"MATH6_ARITHMETIC_DECIMALS","mapping_version":1,"max_ticks":4,"tick_scale":4}
```

Teacher-reviewed output example:

```json
{"criterion_id":"arithmetic","earned_ticks":0,"max_ticks":4,"error_kind":"SLIP","evidence_quote":"0.5 * 32 = 160","anchor":{"unit":"unicode_codepoint","start":0,"end":14},"concept_id":"MATH6_ARITHMETIC_DECIMALS","mapping_version":1,"authority_revision":2}
```

The example quote actually has14 codepoints; assert the frozen answer substring equals it. Non-ASCII fixtures must test byte/codepoint conversion independently. Classification can suggest SLIP because the setup appears correct, but does not establish a latent deficit or change the published rubric penalty. Numeric extraction identifies target quantity and units from question/rubric structure; ambiguous free text requests review. Do not search all numbers for any match. Keep non-numeric chemistry criteria independent.

Correction command contains `expected_revision`, exact integer criterion allocations and reason. Missing allocations when total changes:422 `CRITERION_ALLOCATION_REQUIRED`; mismatched sum/range:422 `SCORE_ALLOCATION_INVALID`; stale revision:409 `EVALUATION_REVISION_CONFLICT`. A full human replacement preserves original fallback provenance while creating valid reviewed criterion scores. Simple approve of a fallback does not suffice. Reducer returns eligible plus explicit exclusion reasons for each source. Total/mastery/aggregate/exports use the same reducer and same source inventory.

Admission order: tenant/class ownership → active source revision → complete reviewed criterion result → valid positive denominator/tick scale → trusted effective validity → comparable concept mapping. Missing mapping does not create an inferred prerequisite event. Suppress duplicate contributions per source/concept. Emit authority event and outbox intent in one transaction, with stable idempotency key bound to payload hash; same key/different body409, same key/same body same identity.

## C2 — Diagnosis and action validity (FR-001/002/012/013/020)

Example response for one reviewed arithmetic failure:

```json
{"concept_id":"MATH6_ARITHMETIC_DECIMALS","state":"OBSERVED_DIFFICULTY","independent_observations":1,"confirmed_gap":false,"next_action":"DIAGNOSTIC_CHECK","policy_version":"recent-comparable-v1","source_revisions":[2]}
```

No records and null mastery produce UNKNOWN with count0. Select latest five comparable active observations ordered by event time plus immutable event ID; replay retains source occurrence time, not replay time. Full success means earned=max; difficulty means earned<max with reviewed grounded evidence. Within this window: all five full successes→RECOVERED; >=3 independent observations with>=2 difficulties→CORROBORATED_CANDIDATE; mixed outcomes below threshold→CONFLICTED; otherwise observed success/difficulty. Corroboration still requires teacher review to authorize intervention; partial scores without grounded evidence are review-needed, not evidence of a deficit. No retained prior success means fewer than five new full successes cannot establish RECOVERED under this initial policy.

Candidate binds tenant/class/learner, exact source IDs/revisions, policy/mapping/graph revision. Recompute freshness both when rendering and within the action transaction. A source revoke concurrent with apply must serialize against the same authority revision; compare-and-write or row lock prevents stale approval. Stale result:409 `CANDIDATE_STALE` with refresh action. Retain the old candidate as historical, never leave its action enabled after current readback. Traversal node/depth/edge limits yield INCOMPLETE rather than a definitive bottleneck.

## C3 — Assessment boundary (FR-006/007/008/014/021)

Publish freezes content/rubric/mapping versions, question type, ordered choices, private answer key and selected membership. Learner projection:

```json
{"question_id":"q1","snapshot_version":2,"question_type":"MCQ","choices":[{"id":"A","text":"16 g"},{"id":"B","text":"160 g"}]}
```

Submission uses choice ID `A`, not display index or localized text; validate exact membership, not string length. Reject unknown choice422 `ANSWER_CHOICE_INVALID`. Free response keeps separate minimum/schema policy. Keys, model answers and grading rubrics that reveal solutions stay private. Publish/edit race is resolved by locking or optimistic version comparison: snapshot all dependencies from one committed version or return409; never mix question and rubric revisions.

Use one assignment authorization helper in generic and variant list/detail/draft/submit/status/download paths. Direct access for unauthorized scope returns403, no body containing question or another learner's identity. Lists exclude unauthorized variants entirely. Membership changes revoke affected open attempts and are audited. Expected availability errors409 `ASSIGNMENT_NOT_STARTED` / `ASSIGNMENT_EXPIRED`; server time authoritative, deadline exclusive. Persist first attempt start once; repeat start/draft cannot extend it. Capture boundary fixtures at start-1ms/start/deadline-1ms/deadline plus end-before-duration, duration-before-end and no-deadline cases.

## C4 — PostgreSQL graph guard (FR-015/016/019)

The user's recursive trigger is the starting intent. Implementation must additionally cover concurrency, updates, legacy cycles and bounded termination. Proposed database contract:

1. BEFORE INSERT/UPDATE/DELETE guard requires `current_setting('transaction_isolation') = 'serializable'`, otherwise raise SQLSTATE25001. Migration/seed/admin adapters must comply. Tenant changes on an existing edge are forbidden; delete+insert with full authorization is required. RLS and composite foreign keys continue to apply.
2. BEFORE INSERT/UPDATE cycle trigger checks candidate `(concept_id, prerequisite_id)`. Self-edge rejects23514. Recursive reachability uses deduplicating UNION (not UNION ALL) so legacy cycles terminate. On UPDATE exclude OLD tuple from the graph being searched. If NEW.concept_id is reachable from NEW.prerequisite_id, raise23514 with stable `CURRICULUM_CYCLE_DETECTED`.
3. All transactions mutating edges participate in SERIALIZABLE isolation, including direct SQL. Whole transaction retries on40001/40P01, maximum three attempts, fresh snapshot each time. A retry discovering a cycle returns the domain rejection, not another blind retry. Retry exhaustion409; timeout leaves transaction rolled back and active version unchanged.
4. Atomic whole-graph replacement first validates a staging set, then deletes affected old edges and inserts the valid final set in the same serializable transaction; updates graph guard revision and immutable snapshot before commit. Direct SQL changes must also bump the guard revision through a database trigger, invalidating bound candidates; they may never bypass revision invalidation. Other readers see old or new committed graph. A prefix of a DAG is acyclic, so insertion order of the validated replacement cannot create a transient cycle.

Illustrative reachability core (design sketch, not an executable migration):

```sql
WITH RECURSIVE reachable(node) AS (
  SELECT NEW.prerequisite_id
  UNION
  SELECT cp.prerequisite_id
    FROM curriculum_prerequisites cp
    JOIN reachable r ON cp.concept_id = r.node
   WHERE cp.tenant_id = NEW.tenant_id
     -- UPDATE path additionally excludes OLD's exact composite tuple.
)
SELECT 1 FROM reachable WHERE node = NEW.concept_id;
```

Use separate INSERT/UPDATE code paths to avoid referencing an undefined OLD record. Qualify schema and search_path; preserve RLS visibility necessary to inspect the entire same-tenant graph. Runtime role must not be able to disable triggers or change replication role; verify deployed privileges. Superuser bypass is outside the ordinary application threat model, with maintenance audit required. Do not grant a security-definer function cross-tenant readback. Database integration must validate the runtime role actually sees every edge needed for cycle checks under RLS.

Concurrency evaluator schedules two real sessions with barriers before opposing inserts, commits both, retries the aborted transaction and queries final graph. Repeat for three-edge write skew, updates, different insertion orders, read-committed rejection and distinct tenant control. Proving one isolated INSERT is insufficient. This selected isolation strategy is a design to validate against the actual PostgreSQL deployment before enabling writes, not an already tested guarantee.

## C5 — Ingestion and equation separation (FR-017/018/019/021)

Existing `content.py` packet validation already checks a DAG. Replace/extend its generic cycle diagnostic using an iterative SCC/reachability helper shared with lesson curriculum ingestion. Retain existing packet size contract; larger book graph input gets an explicitly versioned schema. Book extraction produces a proposal with source page/region, relation type and review state. Only reviewed LEARNING_PREREQUISITE relations enter edge staging. Unknown relation types or uncertain direction require review and cannot activate.

Legacy/content identifiers use `curriculum_taxonomy_crosswalks` rather than
name matching. A source namespace and identifier can have several immutable
crosswalk revisions, but at most one `ACTIVE` revision. A curriculum owner
must approve activation against an active canonical concept version; retiring a
mapping records the reason and leaves the source visibly unmapped. Criterion
authoring and evidence admission never infer a replacement when a crosswalk or
its target version is retired.

Normalize content `(prerequisite, dependent)` to SQL `(concept_id=dependent, prerequisite_id=prerequisite)` exactly once at the adapter; test asymmetric chain to catch reversal. Validate duplicate concept IDs/edges, missing/foreign endpoints, self loops and SCCs across the entire candidate graph, including existing edges outside an incremental import. A individually acyclic batch may create a cycle when merged with existing edges: reject it too. Use iterative O(V+E) SCC logic to avoid Python recursion overflow. Extract a deterministic actual closed edge path within each SCC; an arbitrary list of SCC members is not necessarily a valid cycle.

```json
{"code":"CURRICULUM_CYCLE_DETECTED","graph_revision":7,"cycle":["Volume","Density","Volume"],"source_refs":[{"page":12},{"page":14}],"activated":false}
```

API validation returns422 for invalid input,409 for stale expected graph revision. Worker retains FAILED_VALIDATION and scoped review report, not success-with-skipped-edges. Rejected batch writes no active concepts/edges/equations; staging diagnostic rows may remain under existing retention policy. Parser retries use input hash+review revision to avoid duplicate proposals. Corrected import gets a new hash/revision.

Equation example stores `density = mass / volume` and three participants with quantity/unit information. Relationships are navigable in either direction for formula explanation only. No implicit prerequisite edges are written; diagnosis queries only the temporal table. A reciprocal equation pair is valid; reciprocal prerequisite pair is invalid. Existing suspected formula cycles go to curriculum review; never auto-delete one edge or infer which was intended.

## C6 — Async, sibling consumers and release (FR-004/005/020/022)

| Timeline | Required assertion | Control |
|---|---|---|
| Commit succeeds; response lost; retry | Same intent/result ID, exactly one effective contribution | Different request creates its own result |
| Worker crashes before commit | Lease reclaimed, eventual current projection, no duplicate event | Other tenant progresses |
| Worker crashes after commit before ack | Replay idempotent, one applied revision | Newer legitimate correction advances once |
| Retraction after export enqueue/during render/before download | Old artifact stale/denied; regenerated artifact contains only active revision | Unchanged rows identical |
| Old projection arrives after new revision | Revision fence denies overwrite; read reports pending until current | Current lease publishes |
| Source revoked during candidate apply | Apply rejected or serialized before revoke and invalidated immediately after | Unrelated candidate remains valid |
| Class switch/logout while response pending | No old-scope data/action rendered | Newly authorized scope loads |
| Graph worker crashes between staging and activation | Active version unchanged or complete new version, never partial | Valid independent tenant import finishes |

For each feedback format create through the actual exposed API, run the shipped worker as another process, poll to terminal state and parse downloaded bytes. CSV/XLSX assert exact row inventory, value and literal-safe cell handling. PDF/DOCX independently parse visible text and render pages; producer metadata is not the oracle. Retain network and console plus rendered browser state for UI mutations. Real deterministic provider fixture proves pipeline mechanics only; genuine model accuracy remains a separate admitted evaluation gate inherited from004/006.

Release manifest binds all22 obligations, all child IDs, source/config hashes, runtime role/version, fixture origins, commands/exits and artifacts. Missing, extra unknown, skipped or stale child rejects qualification. Do not copy historical006 acceptance into this scope. Rehearse forward migration, rollback and pending-job compatibility on a disposable clone before per-tenant activation.

Per-tenant activation is a maintenance-only state in
`boundary_feature_activation`. Runtime readers require the diagnostics switch
and graph writes require the graph-import switch; missing state fails closed.
Enabling requires an `ENABLED` release decision and stores the manifest hash.
Rollback clears every serving switch and appends an audit event while retaining
open attempts, queued jobs, corrected exports, audit history and graph guard
triggers. No down-migration is used to implement rollback.
