# Proposed data model and authority contracts

Status: Draft; new entities are proposed. Reuse existing submission/evaluation/evidence/job/content records by foreign key. Add migration number only after checking the then-current migration head. Every new table is tenant-scoped with RLS, immutable audit fields and current authorization checks; restricted source/response storage follows existing retention and deletion/restore replay.

| Entity | Key / fields / units | Validation, authority and lifecycle |
|---|---|---|
| CriterionRoutingPolicy | tenant + rubric_revision + criterion_id; schema_version; evaluator_kind; model_policy_id; component IDs or ordinal level IDs/exact ticks | Teacher-published immutable policy; exact four legacy kinds plus proposed SEMANTIC_RUBRIC/HYBRID_COMPONENTS; known enum required |
| ContextPacket | packet_id; tenant/class/subject scope; answer/rubric/context/source revisions and SHA256; normalization_version; locale; ordered source regions; allowed purposes | Server assembled from authorized sources; immutable packet, no model-written lineage; whole answer scope retained for omission/contradiction checks |
| ProposalRun | run_id, job_id, operation, packet_id, attempt IDs, model/prompt/schema/policy versions, state, timestamps | Append-only output; no authority; uses existing outbox/lease pattern; states QUEUED/RUNNING/REVIEWABLE/INCOMPLETE/FAILED/CANCELLED |
| CriterionProposal | run+criterion; status; score_basis; component verdicts or score_level_id; proposed_ticks nullable; support/counterevidence refs; concise rationale; alternatives; uncertainty codes | Ticks integer, nonnegative, published allowed set; unknown/manual invalid state has null award; one current proposal per criterion per run, originals retained |
| ValidationFinding | run+criterion+check_id; version; HARD/SOFT; outcome; reason_code; source refs | Deterministic integrity findings separate from semantic challenge. No pass implicitly grants teacher approval |
| DecisionExplanation | evaluation_id + effective_revision; proposal refs; applied rule checks; teacher disposition; display fact/interpretation/action blocks | Derived projection bound to current authoritative event, never separate grade authority; stale source cannot be newly published |
| ProviderAttempt | attempt_id; operation+run; provider_request_id nullable; model identity; request/response digests; finish state; input/output usage; rate version; decimal currency amount | Server/provider telemetry authoritative, not model-authored usage; failed/unknown outcomes retained; no secret/raw learner text in public telemetry |
| CandidatePlan | candidate_id+revision; packet/context/constraint hashes; content; source bindings; hard findings; heuristic preferences; teacher selection | Draft → reviewable → selected → approved or stale/rejected. Selection creates a frozen execution-spec revision; edits never mutate published original |
| EvaluationManifest | dataset/family/split hashes; reviewer authority; model/routing/prompt/policy identity; real/mock/environment scope; metric protocol/thresholds | Existing scoring custody/release machinery extended; cannot self-appoint reviewers or reuse consumed test data as fresh holdout |

## Field representation and UI post-back

| Field | Stored representation / unit / mutability | Display / input / error oracle |
|---|---|---|
| evaluator_kind | Enum string; categorical; immutable after rubric publication | Editable selector on draft only; unknown enum422 `EVALUATOR_KIND_UNSUPPORTED`; submitted/readback value identical |
| proposed_ticks | Integer or null; ticks; immutable proposal | Decimal points or “Chưa chấm”; never null→0 conversion; teacher submits criterion replacement ticks, not authoritative total |
| tick_scale | Positive integer; ticks/point; published rubric authority | Read-only conversion; 150/100=1.50; error422 if inconsistent |
| confidence | Optional diagnostic number, calibration artifact ID separate; immutable | No percent unless specifically qualified; no self-confidence field can enable final grade |
| answer anchor | NFC/LF canonical answer hash + code-point [start,end) + quote; immutable | Highlight only matching revision; mismatch422 `EVIDENCE_ANCHOR_INVALID`; preserve raw answer/image alongside canonical text |
| source region | Source version+page+region coordinates or text offsets+hash; immutable | Clickable scoped excerpt; unsent/foreign source422, no arbitrary link execution |
| expected_revision | Integer; revision count; command precondition | UI sends last observed value; conflict409 `DECISION_REVISION_CONFLICT`, reload current card |
| uncertainty_codes | Closed reason-code array plus bounded reviewed hypothesis text | Distinct unknown/dispute/provider/source messages; no markup interpreted as trusted HTML |
| effective_revision | Integer; teacher authority revision; server only | Read-only on every consumer/artifact manifest; never model writable |
| usage/cost | Integer tokens + decimal amount + ISO currency + rate snapshot; append-only | Operator view totals all attempts; missing usage is UNKNOWN, not free |
| constraint_hash | SHA256; teacher-selected context/policy content; immutable | Sent on select/regenerate; mismatch409 `CONTEXT_STALE`; UI disables stale action |
| authority_state | Enum; categorical; authority service only | Draft/reviewable/approved/stale labels; model `APPROVED` ignored/rejected |

## Integrity and migration

Unique local operation key: `(tenant_id, actor_id, operation, idempotency_key)` plus canonical payload digest. Unique effective publication: existing evaluation/authority revision compare-and-swap. Lock the effective evaluation/publication row before writing decision/outbox; preserve existing lock ordering on touched paths and test concurrent correction before adopting additional locks.

Do not alter old rubric meaning. Legacy records read with the prior schema; explicit reviewed new publication opts into v2 routing. New `null` proposal ticks must adapt to existing evaluation storage without being interpreted as a real zero: persist incomplete state and keep it excluded from mastery until teacher adjudication. A mixed criterion draft can show known proposals while its total remains incomplete.

Deletion must remove sensitive proposal text, anchors and derived narratives wherever current retention policy requires, including caches/artifacts/backups replay. Retain only permitted minimal audit digests. Never assume a hash is an adequate anonymization policy by itself.

## Ordinal rubric alternative

Semantic rubrics may publish holistic levels rather than keyword-like components. Each `score_level_id` maps to an exact allowed tick value and reviewed level descriptor. The model proposes a level with evidence/counterevidence; the server performs the mapping. COMPONENTS and ORDINAL_LEVEL are mutually exclusive, and neither forces valid novel reasoning into exact phrase matching. UNSCORED carries no award. Ordinary newer rubric versions do not invalidate a learner attempt bound to an older published version; explicit withdrawal/regrade authority is separately recorded.
