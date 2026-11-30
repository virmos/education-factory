# Remaining-gap contracts

Status: normative proposed contracts for future implementation; no endpoint/schema/evaluator below is claimed implemented. Compatibility baseline is [interfaces.md](interfaces.md); [resolution plan](../resolution-plan.md) supplies algorithms. Closed objects reject unknown fields, strict booleans reject strings/integers, IDs are nonempty strings, UTC timestamps include timezone, digest fields are lowercase `^[0-9a-f]{64}$` with actual byte equality. Null and absent have explicitly different meanings only where specified. Future JSON Schemas and API models must implement these tables and run positive/negative examples before Implementation-Ready.

## 1. Common response, persistence and hashing

Success objects carry a schema_version and immutable revision/hash when content-bearing. Errors use existing compatible `{code,detail}` envelope; structured diagnostics are encoded in the documented detail shape for each version, never leaked stack traces. Malformed schema422; foreign tenant/unauthorized actor403 using current security semantics; stale expected revision409; absent identity404; expired recommendation410 where the existing endpoint contract specifies expiry. No implicit conversion of unavailable numeric proposal to0.

Mutation idempotency scope `(tenant_id,actor_id,operation,idempotency_key)` binds canonical body hash and original receipt. Same key/body replays original status/receipt, different body409 IDEMPOTENCY_CONFLICT. Expected revision and head update are atomic. Canonical JSON is versioned (UTF8, sorted keys, compact separators, no NaN/Infinity); canonical text hashes bind exact frozen normalized bytes and normalization_version. Each receipt has content hash and origin manifest; no self-supplied `reviewed=true` grants authority.

## 2. SemanticAuditRecord and BenchmarkReceipt

| Record | Required fields / constraints | Rejection example |
|---|---|---|
| SemanticAuditRecord v1 | obligation_id O01..O101; clause_path/hash; selector; assertion_ids[]; fixture_hash; boundary; property; expected_value; wrong_behavior; nearest_control; owner; status ENFORCED/PARTIAL/MISBOUND/MISSING/BLOCKED_PREREQUISITE; run_id; rejection_receipt or null with reason; reviewer_id or null | O85 with vector-equality assertion and no timing samples cannot be ENFORCED |
| HarnessRouteProposal v1 | source_obligations[]; implementation/evaluator/verification IDs; commands as argv arrays; artifact_types[]; scope; owner; cadence; refresh_triggers[]; failure_response; readiness PLANNED | Empty mandatory command or only HTTP200 for download proof rejects |
| BenchmarkReceipt v1 | run_id; source/lock/schema/config/fixture/route hashes; environment; scheduled/start/end times; request status/expected status; raw latency samples; SQL counts/rows/time; pool/lock/solve/UI/queue metrics; budget version; warm/cold tags; all repetitions; decision | Missing samples, hidden failures or source mutation yields INVALID, not PASS |

Performance programs emit machine JSON plus raw samples to a caller-provided unique evidence directory; directory collision fails. Summary records sample count and exact quantile method (nearest rank), separate intentional4xx and unexpected failures. Admission fixture failures cannot be dropped from the workload. Pure solve and end-to-end budgets are separate.

## 3. Teacher context, review and projection

`RecommendationViewState v2` is client-only: epoch integer≥0, request_id, context tuple, state enum, selection null or `{recommendation_id,recommendation_sha256,choice:PRIMARY|FALLBACK}`. The server ignores/rejects client-computed score/grouping claims. All response commits require matching active epoch and tuple, including errors and finally callbacks. Exports/history retain their own identity and cannot authorize current-context actions.

Proposed `POST /api/v2/lesson-plans/{plan_id}/review` body:

```json
{"expected_revision":7,"content_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","checks":{"curriculum":true,"pedagogy":true,"logistics":true,"differentiation":true,"safety":true}}
```

The digest above is a shape example, not admitted content. Success200 returns `{schema_version:"lesson-review-v2",plan_id,revision,content_sha256,review_id,reviewer_id,state:"APPROVED"}`. All checks required and true; false/missing422 REVIEW_CHECKS_INCOMPLETE; stale content409 REVIEW_REVISION_STALE; author/self-review403 INDEPENDENT_REVIEW_REQUIRED. Reviewer authority is derived from session/registry, not body. Approval transaction binds source/review validity and content head. Existing submit/review routes require an explicit compatibility adapter; no silent endpoint alias with weaker checks.

`LessonProjection v2` contains plan/revision/content/source/policy/review/template hashes, selection and full reasons/pruned causes, ordered activities with stable IDs, periods/durations/groups/resources, objective/content/product/steps, tier operators/assessment bindings and all scientific claim bindings. Each activity maps exactly once to one of four CV groups. `ExportReceipt v2` freezes projection_sha256, format DOCX/PDF, converter version, job ID, state and artifact hash nullable until READY. Preview and teaching return the projection hash; download must match receipt hash and real format. Changed source/review after enqueue invalidates approval eligibility before publication; prior READY artifact is immutable and explicitly historical.

## 4. Evidence retraction, canonical replay and lineage API

Proposed `POST /api/v1/evaluations/{evaluation_id}/retract`, teacher-scoped, with Idempotency-Key:

```json
{"expected_evidence_revision":3,"reason_code":"RUBRIC_CORRECTION","reason":"Criterion was superseded"}
```

Reason codes: RUBRIC_CORRECTION, ANSWER_REVISION, REVIEW_ERROR, AUTHORITY_REVOKED. Nonempty reason length≤1000 codepoints. Success202 returns `{schema_version:"evidence-mutation-v1",evaluation_id,evidence_revision,event_id,projection_state:"PENDING",target_watermark}`. Repeating same request returns same receipt; stale head409 EVIDENCE_REVISION_STALE; illegal state422 EVIDENCE_STATE_INVALID; unauthorized403. Append event+projection outbox atomically. No direct delete or academic zero. Existing approval/correction routes must return/bind the same revision/watermark via a versioned compatibility extension.

Proposed `GET /api/v1/evaluations/{evaluation_id}/lineage?limit=25&cursor=...`: limit1..100, stable committed-sequence/ID cursor pinned to snapshot_watermark. Success200:

```text
schema_version = evidence-lineage-v1
 evaluation_id, answer_revision, answer_sha256, rubric_revision, rubric_sha256
 current_evidence_revision, snapshot_watermark
 projection {state: CURRENT|PENDING, applied_watermark, target_watermark,
             projection_version, projection_sha256|null}
 events [{event_id,sequence,kind:PENDING|CONFIRMED|REJECTED|CORRECTED|RETRACTED,
          evidence_revision,supersedes_event_id|null,observed_at,recorded_at,
          reason_code|null,criteria:[{criterion_id,ticks|null,anchors:[]}]}]
 next_cursor|null
```

Teacher receives authorized reviewer audit through the existing audit policy; student receives only their own allowed feedback and no private reviewer notes/identities. Access checks precede cursor decoding data disclosure. Wrong scope403; invalid cursor422; nonexistent404. Cursor cannot change tenant/evaluation/snapshot. GET performs no projection mutation. Poll boundedly for applied_watermark≥target; proposed qualification verifier timeout30s reports failure with receipts rather than claiming an old projection current. Production queue timeout remains the existing worker policy, not redefined by this test deadline.

`EvidenceEvent v1` persists tenant/class/student/evaluation/answer/rubric identities, actor authority receipt, immutable event sequence, observed_at, recorded_at, supersedes, criterion decisions, idempotency/body hash and outbox linkage. `Projection v2` binds input event watermark, formula/admission versions, eligible lineage heads, latest-five IDs and lifetime counts, UNKNOWN or finite mastery. Canonical replay consumes event history; incremental path consumes current heads. Oracle code must not call incremental production fold.

`PersistedCriterion v2` includes criterion_id, evaluator_kind HUMAN_ONLY|EXACT_MATCH|NUMERIC_WITH_UNIT|SYMBOLIC_RESTRICTED, maximum_ticks positive integer, tick_scale positive integer, allowed_tick_values sorted unique integer list within bounds, target decimal string|null, abs/rel tolerance nonnegative finite decimal strings|null, unit_required boolean, unit_dimension|null, conversion_table_version|null and rubric hash. NUMERIC_WITH_UNIT requires target/tolerances/dimension/conversion version. Unsupported evaluator never defaults to lexical grading. Proposed ticks null require non-authoritative status; only teacher confirmation commits a grade.

`TextAnchor v1` contains answer_revision/hash, normalization_version, start/end codepoint integers `0≤start<end≤len(answer)`, exact quote and criterion_id. Empty-answer zero decisions use explicit absence evidence, not fake zero-length quote. Browser conversion maps these offsets to UTF16 without changing canonical bytes.

## 5. AggregateSnapshot and PolicyAdmission

`AggregateSnapshot v1`: tenant_id,class_id,enrollment_revision,as_of,concept_ids(sorted unique),evidence_watermark,formula_version,snapshot_sha256,state QUALIFIED|UNKNOWN,reason_codes[],per_concept[{concept_id,enrolled_count,eligible_count,coverage,unknown_count,conflict_count,statistics|null}]. No learner IDs/text. UNKNOWN statistics are null, never0. Coverage uses distinct enrolled denominator; if denominator0 coverage null. Reasons include TOO_FEW_ENROLLED, LOW_COVERAGE, STALE_EVIDENCE, FUTURE_EVIDENCE_EXCLUDED, INCOMPATIBLE_SCALE, PROJECTION_PENDING. Qualification requires all concepts, ≥10 enrolled, coverage≥.80 and eligible recency≤30days as defined in resolution-plan.md. Public PRE metadata reveals only approved coarse aggregate fields; internal tenant/class scope is never caller-selected without authorization.

`PolicyAdmission v2`: policy_id pre-policy-v2, factor_definitions_hash, matrix_records[], experts_registry_revision, aggregation_method, RI_table_hash, consistency_results[], weights, integer_apportionment_version, oracle_receipt, evaluation_manifest, approval_receipt, policy_sha256. CR must be finite and<.10. Missing real expert registry keeps label UNCALIBRATED and cannot admit expert v2. Aggregate UNKNOWN requests execute frozen v1 with identical primary/fallback/score outputs; response adds provenance reason without relabeling v1's history.

## 6. Source, labels, agent receipts and partitions

`SourceIntake v1`: source_id,url,accessed_at,publisher,author_id,source_version,source_sha256,locator,license_url/license_text_sha256,rights_record_id|null,allowed_purposes[],attribution,origin AUTHENTIC_ADULT|GENERATED|DERIVED|UNKNOWN,personal_data_check,source_family,parent_ids[]. UNKNOWN rights/origin never counts as authentic admitted data. Rights decisions come from operator registry and bind exact version/purpose/expiry.

`CandidateObservation v1`: observation_id,text,text_sha256,language,concept_catalog_hash,origin,source_intake_ids[],author_family,source_family,scenario_family,template_family|null,augmentation_parent|null,generation_receipt|null,status. Generated row requires generator/version/prompt/seed/parent receipt; authentic row cannot have invented human author. Labels/review records are append-only separate objects.

`ClassificationRecord v1`: batch_id,observation_id,input_sha256,catalog_sha256,agent_id,agent_run_id,task_version,labels[{concept_id,relevance:RELEVANT|IRRELEVANT|UNRESOLVED,evidence_spans[],rationale}],scope IN_SCOPE|OOS|AMBIGUOUS|INSUFFICIENT,uncertainty_notes,created_at,output_sha256. Each catalog concept appears exactly once, with compressed negative representation permitted only through a lossless explicitly versioned adapter. OOS requires all concepts IRRELEVANT and sufficient adjudicable evidence; IN_SCOPE needs at least one RELEVANT. AMBIGUOUS/INSUFFICIENT cannot become hard negatives. Text spans use the frozen codepoint convention.

`ValidationRecord v1`: all input identity fields,validator_agent_id/run_id distinct from classifier,blind_labels_sha256,blind_commit_receipt,classifier_reveal_receipt,classifier_output_sha256,verdict AGREE|DISAGREE|UNRESOLVED,differences[],source_checks[],created_at,output_sha256. Custodian checks causal ordering blind_commit before reveal using orchestrator receipts, not agent-declared timestamps alone. AGREE requires exact scope/label equality and valid supported spans; agreements on unresolved labels remain UNRESOLVED for admission.

`HumanLabelReview v1`: reviewer_id,authority_registry_revision,observation_sha256,label_sha256,independent_blind_receipt,ratings,decision,rights_purpose_reference,reviewed_at,signature_or_operator_receipt. Two distinct authorized humans, neither the author, and adjudication if needed; agents cannot populate these as human identities. Store pre-adjudication votes for IRR.

`PartitionManifest v2`: task_id,catalog_hash,component_algorithm/version/hash,dependency_edges_hash,roles{TRAIN,SELECTION,CALIBRATION,SEALED,HUMAN_CHALLENGE,EXPOSED_DIAGNOSTIC},row/component counts by origin/scope/slice,seed,allocation_objective,precision_plan_hash,rights/review_registry_hashes,custodian_id,freeze_receipt. Every component belongs to exactly one role; no training read access to calibration/sealed labels. Partial human labels and ambiguous/OOS conflation block admission rather than silently dropping difficult final cases.

## 7. Shared retrieval ScoreContract and promotion registry

This contract is for retrieval relevance, distinct from the existing student tick-scoring module. Use unambiguous `RetrievalScoreContract` as the runtime type. It binds task RETRIEVAL_ANY_POSITIVE|COMPLETE_TAGGING, encoder/tokenizer hashes, full serving_catalog_sha256, normalization/pooling/prototype aggregation MAX|MEAN, finite raw-score domain, score transform, scope gate version, threshold/margin/calibration/conformal versions, max_set_size and deterministic tie policy. Model-specific score transforms are explicitly versioned; no silently clamping negative cosine in only one consumer.

Pure `decide_relevance(raw_scores,scope_decision,contract)`:

1. Validate exact concept catalog coverage, finite numbers and score origin hash; invalid returns abstain INVALID_SCORE_INPUT.
2. Apply declared score transform once; sort descending with canonical concept-ID ties. Log raw ranking separately.
3. Scope block returns emitted_ids=[] with SCOPE_BLOCK, regardless of top score.
4. Evaluate frozen threshold and runner-up margin on this score scale; insufficient margin or threshold returns abstain with typed reasons. Singleton catalog uses the explicitly declared singleton policy; default margin gate bypass for no runner-up, with threshold still required.
5. Apply calibrated set rule if enabled; empty or set larger than max_set_size returns abstain, never truncates an oversized uncertain set to appear confident. Complete-tagging metrics are reported only for the declared tagging task.
6. Return decision, emitted_ids in stable order, reason codes and contract/hash/version. Offline selection, calibration fitting simulation, final evaluation and live serving use the same function.

Threshold numeric values are not invented here: they are outputs of the preregistered calibration algorithm, frozen before SEALED execution. Existing calibration policy's maximize-coverage then accuracy then threshold rule must be named/versioned. Checkpoint selection is separately preregistered MRR (retrieval) or macroF1 (tagging) with OOS/coverage constraints, tie lower measured cost then earlier epoch; temporary SELECTION policy is discarded and refit only on CALIBRATION. Both rules and their datasets are recorded to prevent conflating selection with calibration.

Parity fixtures include raw cosine−.2, all ties, low margin, scope blocked with high score, empty/missing catalog score, NaN, oversized conformal set and a held-out prototype excluded by TRAIN cap. Exact emitted IDs/reasons must match sealed evaluator and HTTP serving. Raw scores tolerate only contract-specified numeric reload tolerance (existing1e−5 where applicable); final discrete decisions must match exactly, including threshold-boundary fixtures.

`ScoreExecutionReceipt v1`: custodian-run ID, actual loaded checkpoint/tokenizer/catalog/contract hashes, environment/command, input partition manifest/hash, raw score output hash, emitted decision hash, start/end, row counts, access receipt. User-supplied prediction hash without actual checkpoint execution is inadmissible.

`PromotionRecord v1`: immutable release_id, model/tokenizer/training/serving catalog hashes, training receipt, dataset/partition/rights/review/precision plan hashes, selection+calibration artifacts, ScoreContract hash, sealed execution receipt, metrics+intervals, latency/hardware qualification, approval identities, status CANDIDATE|QUALIFIED|ACTIVE|SUSPENDED|REVOKED|ROLLED_BACK, parent release. Training output cannot set ACTIVE. Atomic serving-pointer update verifies all bound dependencies, with rollback only to an admissible previous release. Changed rights/content/catalog invalidates dependent admission; matching weights alone is insufficient.

## 8. External delivery and science bindings

`ExternalDelivery v1`: tenant,deployment,context,line_item,external_user_mapping_revision,local_evidence_revision,score,maximum,confirmed_at,outbox_id,idempotency_digest,attempts,next_attempt_at,status QUEUED|SENDING|RECONCILING|CONFIRMED|SUPERSEDED|REVIEW_REQUIRED|FAILED,remote_readback_hash|null. Secrets are references, never logged tokens. Score/maximum finite and in bounds; mapping scoped and active. Timeout never sets CONFIRMED; latest durable remote readback must match grade revision semantics. Adapter qualification specifies retry ceilings, token scopes and unsupported retraction handling from the pinned platform capability record before live writes.

`ScientificBinding v1`: output_field_path,output_span/hash,kind EXACT_EXTRACT|REVIEWED_PARAPHRASE|VERIFIED_CALCULATION|SAFETY_PROCEDURE,claim_ids[],source_manifest_hash,source_locators[],support_review_receipt|null,derivation|null. All claim/source digests pass format and equality checks. Calculation derivation contains typed operation/version,input values/units/source bindings,result/tolerance. Paraphrase/safety support review binds exact output/source hashes and authorized independent reviewer; changing text or source invalidates it. ContentCoverageReceipt enumerates every substantive statement across all output fields and reports missing/unsupported bindings, including uncited statements. Unsupported count>0 prevents approved publication. Structural citation integrity and semantic support are separate gates with separate receipts.
