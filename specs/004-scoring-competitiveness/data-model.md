# Scoring qualification data model

These are the target entities; implementation is mixed. See plan.md current-state table and the implemented custody records below. Offline records are immutable JSON files; existing student/evidence tables remain authoritative for application data.

| Entity | Identity and fields | Validation / relationships |
|---|---|---|
| PolicyAnchor | anchor_id, approver, approved_scope, approved_at, digest inventory | Separate from candidate writes; binds exact policy/evaluator/input/reference bytes; no implicit approval |
| InputManifest | manifest_id, canonicalization, code files, model files, effective config, dependencies, corpus/policy digests | SHA-256 of canonical manifest; normalized confined paths; required files all present |
| RunReceipt | run_id, parent_run_id, label, path, mode, state, start/end, pre/post manifests, environment/import inventory, worker_exit, result_digest | Exclusive identity; successful publication requires all hashes and exit 0; path/mode cross-field validation |
| CriterionPrediction | case_id, criterion_id, rubric_revision, gold/predicted/max ticks, allowed_ticks, abstained, evidence spans | ID set equals input inventory; integer units; spans refer to exact raw source; no authority |
| MetricRecord | name, numerator, denominator, value, unit, aggregation, unavailable_reason | N/A only if denominator 0; recomputed from predictions; all-attempt accounting |
| EffectiveArtifact | artifact_id, upstream revision, weights/tokenizer, scoring/ordinal config, calibration/training receipts | Full digest changes on any behavior-affecting artifact edit; historical receipts immutable |
| DatasetManifest | dataset_id, split families, provenance, source permissions, annotation/adjudication IDs, custody log, seal | No family leakage or unauthorized rows; authentic and synthetic cannot be conflated |
| ComparisonProtocol | protocol_id, frozen_at, primary_claim, metric, minimum_effect/margin, bootstrap seed/count, paired IDs, candidates/budget | Locked before confirmation; missing precision produces inconclusive claim |
| QualificationVerdict | scope, version, input/receipt digests, selected/executed/evidenced IDs, failures, status, exit code | Scope=authoring/offline/application/serving; no transitive permission; no skipped children |
| EvaluationExecutionReceipt | tenant/evaluation/submission/answer/rubric identity plus RunReceipt-like artifact digest and execution policy | Additive schema; legacy marked LEGACY_UNBOUND; published receipt immutable; API lineage scoped |
| ExistingAuthorityEvent | confirmed criterion ticks, total, actor, revision, watermark, reason, supersedes | Existing authority store; atomic event/projection intent; sum and admissibility agree |

State transitions: offline CREATED→RUNNING→SUCCEEDED or FAILED; QUALIFIED is a separate verdict referencing SUCCEEDED receipts. Crash without terminal receipt is incomplete and inadmissible. Reattempt gets a new identity, never edits prior state into success. Any changed input requires a new manifest and new qualification.

Application: existing submission/outbox→PENDING_REVIEW→TEACHER_APPROVED or rejected; correction creates a new authority revision, retraction creates a retracting revision. Projection catches up to target watermark; no pending watermark is advertised as current. Read models use pinned source identity. Runtime receipt addition must not backfill invented model identities into historical rows.

There is no data-retention migration in this scope. Synthetic qualification evidence is retained for review; authentic source retention is required in its authorization record. Timeouts in the feature are runner/rehearsal budgets, not retroactive changes to database lease semantics.


## Implemented local custody records at handoff

| Record / version | Stored fields and relationships | Current enforcement / remaining work |
|---|---|---|
| `scoring-comparison-lock-v3` | `locked_at`, four `bindings` (protocol/confirmation/baseline/candidate path+SHA256), `confirmation_identity_sha256`, `approval_created=false` | Exact file hashes plus canonical corpus identity. JSONL rows sort by ID for reuse detection. Independent approval and prospective event ordering still need full validation. |
| `scoring-confirmation-use-v3` | `state=CLAIMED`, `claimed_at`, raw confirmation SHA, canonical confirmation identity, lock SHA, `confirmation_use_count=1`, serving false | Exclusive atomic claim keyed by canonical identity; concurrent second claimant rejects. Failed executions remain consumed. Legacy byte-only records block pending reviewed migration. |
| `scoring-paired-execution-v1` | state/reason, baseline/candidate per-path receipt+result hashes, lock/claim/policy-anchor hashes, confirmation identity, superiority/serving false | Actual existing workers execute after claim. O19 authenticates this receipt and normalizes source-bound worker results. |
| Arithmetic comparison result | eligibility/inconclusive/invalid status, partial MAE and paired intervals where measurable, input hashes, execution_authenticated=false | Direct arithmetic inputs are not independently authenticated; never a superiority verdict. |

Implemented O19 boundary: verified `prediction_records.case_id` maps to comparison `id`; criterion ID, rubric, gold/max/allowed ticks and family must come from the frozen source inventory, while prediction/abstention come from verified worker results. Family identity must be explicitly present or supplied in a separately locked manifest. Reuse current inventory/metric validators. Version new admission/protocol records explicitly; do not rewrite v2/v3 historical receipts.

## Planned custody audit bindings

[next-plan-o16-o18.md](next-plan-o16-o18.md) defines the required source authority, canonical family, split/access-log, original-rating, reviewer-registry and blind-event bindings to design under T050/T053/T056. These are planned extensions, not fields guaranteed by current schemas. Preserve original records and version any interface change. Missing independent trust remains BLOCKED for authentic claims.

2026-09-12 increment: implemented bindings are the versioned annotation registry document (`revision`, optional `expires_at`/`scope`, `reviewers` with `person_id`/`kind`/`subject_qualified`/`active`/`independent`), blind `COMMIT`/`REVEAL` event receipts keyed to row/rubric/reviewer/rating digest, the canonical source-family registry (`<source_id>:<source_record_id>` to family), the emitted `split_receipt`, and the scoring training manifest admission fields.

2026-09-13 gauntlet increment: the scoring training manifest requires an explicit non-empty `allowed_purposes` list; `validate_scoring_data` reports missing required row identity fields as `DATA_IDENTITY_INVALID`. `build_scoring_evaluation.py --check splits --split-admission` emits a sealed `scoring-split-admission-v1` document; `scripts/admit_split_corpus.py` consumes it against a worker corpus and appends a `scoring-split-access-v1` access-log entry with exact reasons `SPLIT_ADMISSION_MISSING`/4, `SPLIT_RECEIPT_CHANGED`/2, `SPLIT_CORPUS_CHANGED`/2 and `SPLIT_ACCESS_BEFORE_SEALING`/2. `lock_comparison` binds `split_receipt`/`split_admission` as `scoring-comparison-lock-v4`, verified by `run_scoring_comparison` at the worker corpus path. `validate_human_annotation` returns a `review_inventory` that preserves both initial ratings with `agreement_basis=pre_adjudication_initial_ratings`. The legacy `DataCustody.human_admission` record no longer fabricates an independent `blind:*` receipt (`independent_blind_receipt=None`, `independent_evidence=False`). The statistical protocol still requires lock v3, so the split-bound v4 path is verified at the lock/worker layer only.
