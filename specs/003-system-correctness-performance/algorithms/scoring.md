# Scoring algorithms: current behavior and replacement design

Status: proposed algorithm contract, 2026-09-11. This amendment preserves feature003's no-runtime-model-grading boundary. It designs trusted teacher review and explicit scoring semantics; it does not authorize a trained grading model or auto-promotion. Retrieval relevance, PRE utility, rubric points and mastery summaries are four different quantities.

Scope note 2026-09-12: [scope-amendment-20260912-model-assisted-scoring.md](../scope-amendment-20260912-model-assisted-scoring.md) authorizes an offline-evaluated, non-authoritative semantic scorer for research. Runtime dispatch stays default off; this section's no-runtime-grading boundary is unchanged.

## 1. Current behavior, measured limitations

`src/khtn/domain/semantic_evaluator.py` tokenizes the answer and criterion name/description/exemplars/keywords into sets. Tokens shorter than3 and stopwords are removed, including Vietnamese “không” and English “not”. For criterion j:

```
Tj = terms(criterion j)
xj = |Tj ∩ terms(answer)| / |Tj|   # when Tj empty, code sets xj=1
points_j / max_j = 1     if xj >= .50
                  .50   if xj >= .25
                  .25   if xj > 0
                  0     otherwise
confidence = .95 if all criteria full, else .70
```

A substring-based suspicious-input rule instead emits zero and .10 confidence. Validation failure emits a zero-valued FALLBACK pending review. `evaluate_submission` labels validated deterministic output MODEL. `auto_approve` accepts confidence≥.92 plus no misconception when assignment allows it. Temperature0 in a prompt is not a calibrated-confidence or determinism proof.

Fresh pure-domain probe: affirmative and negated conservation sentences both receive10/10, confidence.95 and an eligible auto_approve result when enabled. An empty-term criterion and blank answer receive10/10. A fabricated quote is accepted by the current validator; NaN raises Decimal InvalidOperation instead of a controlled domain rejection. See [observations](../../../evidence/codex-algorithm-review-20260911-02/algorithm-observed.json). These are direct function observations, not a live grading/deployment claim.

The current provider adapter requests json_object, not an exact closed scoring schema, and reads arbitrary output text. Its availability switch shares library provider configuration. The existing student evidence worker can recompute mastery for pending output; feature003 W0 must contain this before further integration.

## 2. Proposed scoring contract

Keep raw answer bytes and normalized display text as separate immutable representations. Normalization is NFC + declared line-ending normalization with a versioned offset map; never remove negation, decimal separators, units or mathematical operators. Transport rejects NaN/infinity/booleans/numeric strings for point fields. Store authoritative points as Decimal or integer ticks, never float accumulation.

Each criterion is a closed record:

```
criterion_id, rubric_version/hash, maximum_ticks, tick_scale,
allowed_tick_values, outcome_ids, evaluator_kind,
required_evidence_types, accepted_equivalences,
unit_dimension/tolerances where applicable,
contradiction_rules, reviewed_exemplars, safety_constraints
```

`evaluator_kind` is HUMAN_ONLY, EXACT_MATCH, NUMERIC_WITH_UNIT or SYMBOLIC_RESTRICTED. New deterministic helpers propose evidence/results; a teacher confirms them under this feature. Free-form scientific argument remains HUMAN_ONLY. Lexical overlap may retrieve evidence spans for a teacher but never assigns points, misconceptions or confidence.

Return `criterion_id, status(SUPPORTED|CONTRADICTED|INSUFFICIENT|REQUIRES_REVIEW), proposed_ticks|null, anchors, evaluator_version, review_state`. Missing/unsafe/unsupported evidence produces null points pending review, not an academic zero. If the teacher judges an unanswered required item zero, that is a separate confirmed decision with explicit absence evidence. A suspicious string flags review without assuming the underlying academic answer is false.

Algorithm:

```
validate frozen answer/question/rubric identities and actor scope
for each rubric criterion exactly once:
    select reviewed typed evaluator; otherwise HUMAN_ONLY
    extract candidate spans without deleting semantic tokens
    evaluate only supported grammar; unknown -> REQUIRES_REVIEW
    bind every assertion to answer revision + exact source span/artifact locator
    validate proposed ticks against allowed_tick_values and finite bounds
aggregate proposed total only if every required criterion has a proposal
return draft; do not call mastery or external grade delivery
on teacher confirmation:
    check expected evidence/rubric/answer revisions atomically
    persist criterion decisions + exact sum + immutable confirmation event
    enqueue trusted projection recompute using that evidence revision
```

For numerical evaluation, parse signed value, decimal convention, scientific notation and unit separately. Convert only dimension-compatible units using a reviewed conversion table. Accept iff |v−target|≤max(abs_tolerance, rel_tolerance×|target|), with explicit finite bounds and unit/significant-figure requirements from the rubric. Example: target2m, abs_tolerance.01m, rel_tolerance0;200cm succeeds,200s is dimension mismatch,201cm meets the inclusive boundary,202cm fails. A scalar “2” is insufficient if unit is required. This is a proposed typed evaluator, not a universal science grader.

For symbolic equivalence, use a restricted parser/AST with bounded expression length/depth and a declared variable/domain set. Never eval arbitrary code. Structural transformations must preserve domain restrictions: x/x is not universally1 when x=0 is allowed. Unsupported expression returns review; random substitution alone cannot prove equivalence. No new symbolic dependency is selected until the restricted grammar is finalized.

Tick example: scale100, criterion maxima[200,300,500], awarded[150,200,400]→750ticks→7.50/10.00. Decimal display rounding happens after sum according to a declared ROUND_HALF_UP policy; no repeated binary float conversion. Transport validation and teacher override use the same tick/finite/coverage rules.

## 3. Evidence, provenance and lifecycle

Anchor convention: zero-based Unicode code-point offsets [start,end) into the immutable canonical answer; answer[start:end] must equal quote. Store answer_sha256 and normalization_version. Tests include combining Vietnamese characters, emoji, escaped LaTeX and line breaks. UI highlighting must use the same offset convention or an explicit UTF-16 mapping. Artifact evidence binds file hash/page/region rather than pretending it is text.

Provenance distinguishes TEACHER, DETERMINISTIC_RULE, SYNTHETIC_FIXTURE and MODEL_DRAFT. No helper may relabel a heuristic as MODEL or infer confidence from keyword coverage. Fallback is an operational state, never scored evidence. Confidence for an eventual separate model experiment must be empirically calibrated on independent data and never supplied by the model's prose. Feature003 leaves model dispatch and auto-promotion off.

Correction/retraction appends lineage rather than rewriting the original student response. Idempotency key includes tenant/actor/operation/body; same replay one event, changed body409. Lock evidence head before recomputing. Retraction removes the event's contribution; retraction replay cannot decrement twice. Student feedback, teacher queue/filter/count, class projection, export and any future AGS delivery bind the same confirmed revision.

## 4. Mastery and instructional scores

Current `knowledge_diagnostics.recompute_mastery` orders submissions newest first, scores the latest5 normalized ratios r_i and weights them .8^i:

```
M = round_half_up(sum(i=0..min(n,5)-1, .8^i * r_i) /
                  sum(i=0..min(n,5)-1, .8^i), 3)
r_i = round_half_up(total_i / maximum_i, 3)
```

Lifetime success count uses the configured threshold; low count becomes PRELIMINARY and lifetime success fraction in[.4,.6] becomes CONFLICTED. This is a recency-weighted performance statistic, not Bayesian knowledge tracing or a probability of mastery. There is no time-decay between submissions; .8 is an event-order heuristic. For recent ratios .8 then .2, M=.533. Empty evidence currently uses0; the new trusted projection uses UNKNOWN/null and count0.

Proposed v2 preserves the formula initially as a transparent baseline but admits only current teacher-confirmed evidence with comparable rubric/outcome scales; rejects maximum≤0 and incomplete/conflicted authority. Version normalizers and grouping by rubric/task family. Report coverage, independent-event count, latest-observation age and conflicting evidence separately. Do not infer misconception solely from low score or low coverage. Compare the existing direct-observation path in `domain/curriculum.py` with grade-derived diagnosis through an explicit evidence adapter; their CORROBORATED meanings differ and cannot be merged by matching the enum string.

Class intervention currently thresholds struggling/enrolled at .6/.3 and chooses15/20/25-minute action types. New behavior computes distinct currently enrolled students, eligible-evidence denominator and UNKNOWN count separately; no intervention for zero demonstrated deficits. Compute global top deficits before display pagination. Evidence filters cannot silently lower the denominator or turn one measured child into an entire-class diagnosis. Such recommendations remain reviewable pedagogical heuristics.

## 5. Evaluators and complexity

Required negatives: negated/full-keyword answer, synonyms without exact keywords, blank criterion terms, arbitrary injection text, forged quote, Unicode offset mismatch, NaN/infinity, duplicate/missing criteria, mismatched total, wrong dimensions, tolerance boundary, denominator0, pending→mastery, duplicate/retracted/concurrent confirmation. Positive controls use reviewed synthetic mechanics fixtures, then independent teacher-reviewed examples for quality.

Deterministic extraction/evidence checks target O(answer_length + total_criterion_terms + anchor_text), with input length/criteria/AST caps declared in contract. Latest-five retrieval transfers bounded rows plus SQL lifetime aggregates; performance budgets remain in the feature's benchmark contract. Track exact criterion agreement, normalized absolute point error, false-award/false-deduction rates, evidence-anchor validity, review burden and UNKNOWN coverage. Report by criterion/task/language slice. Agreement with synthetic keyword labels cannot certify scoring quality.
