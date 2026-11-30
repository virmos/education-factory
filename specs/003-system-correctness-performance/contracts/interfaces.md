# Interface contracts — proposed v2 completion

This document specifies semantic deltas; exact closed JSON Schema expansion is an implementation deliverable of W1/W2 and keeps this plan Draft. Use 002 contracts as the compatibility baseline and reconcile their richer activity/objective structures explicitly. Never accept both shapes by silently discarding fields.

## Existing and completed HTTP surfaces

- POST /api/v2/pedagogical-recommendations: closed concept/class/profile/version/allowed-overrides input; preserve existing 002 recommendation response/status (200); no-feasible422, stale/missing required context409. Includes primary, ranked_candidates, pruned and fallback with separately hashed resolved context. Scores are utility, never probability.
- POST /api/v2/lesson-plans: complete the 002 v2 generation contract; initial creation must consume the selection directly. No prerequisite throwaway v1 generation. Exactly202 JobReceipt {id,plan_id,state,created_at}; persist idempotency before dispatch. Selection contains recommendation_id, recommendation_sha256 and PRIMARY/FALLBACK only; client cannot set trusted grouping/score.
- POST /api/v2/lesson-plans/{plan_id}/switch-strategy: existing exact {expected_revision,selection}; same202 receipt; stale head/hash409; unavailable fallback422 FALLBACK_UNAVAILABLE (current application code has a409 path to reconcile).
- GET list/detail, PUT edit, submit/review, teaching/preview and export/download v2 surfaces follow the 002 endpoint matrix and versioned DTOs. Add no required v2 fields to v1. V1 lists remain legacy-only; v1 detail of a v2 identity returns an explicit documented version boundary error (proposed409 SCHEMA_VERSION_REQUIRED), rather than a v2 body. Final schema review must record this compatibility decision.
- Jobs remain scoped by tenant/class/current authority on every poll; actual job state and documented retention errors must agree across namespace aliases. Do not invent successful receipts for metadata-only consume.
- Profile collection uses limit≤100 (default25), cursor and exact scoped total; join current revision in the same snapshot. Count and rows share authorization predicate. Optional timestamp filter uses UTC and stable ID tie break.
- Every mutation uses Idempotency-Key bound to actor/tenant/operation/canonical body; same key/body returns same receipt, divergent payload409. Transport types are strict; malformed JSON/schema422; existing security envelopes/status semantics remain compatible.

## Execution validation contract

Compiler input: stored recommendation record + selected choice + admitted source snapshot + validated user edit intent. Output: SelectedExecutionSpec in data-model.md. Generation must materialize selected framework, observation modality, groups/roles, resource counts and period timing. Publication validator compares semantic fields in activities against the execution spec, not only recommendation_metadata. Reject a forged internally consistent metadata record attached to incompatible activities. Document any pedagogically valid per-activity grouping deviations explicitly in the compiled spec; never use that allowance to retain primary lab grouping in a demo fallback.

## Trusted evidence and mastery bridge

Criterion confirmation binds submission/answer/rubric revisions and exact anchor offsets; stale revisions409, invalid/missing/forged criteria422 with zero authoritative writes. Confirmation/retraction returns evidence revision and projection watermark. Aggregate is an internal scoped adapter initially; no new public learner-data endpoint. PRE v1 remains unchanged. New policy metadata optionally references only classroom aggregate revision/hash/state and coverage; absent/unqualified aggregate returns baseline selection with UNKNOWN reason. Grade/LMS write must reference current confirmed evidence, not a PRE recommendation or heuristic mastery score.

## Exports

Projection v2 freezes content/review/source/policy/template versions. Four CV5512 groups map every activity exactly once with objective/content/product/steps plus tiers/resources/timing. PRE selection/reasons/pruned alternatives appear in an appendix; do not expose named learner evidence in general lesson files. Criterion links expose reviewed lesson-assessment bindings, while student evidence stays in separately scoped feedback/report exports. DOCX/PDF share projection hash; byte hashes are format-specific. Converter failure cannot produce READY or a DOCX falsely labeled PDF.

## LMS seam

Authenticate/validate issuer, audience/client, deployment, signature, expiry, state/nonce and context mapping on launch; bind deep-link return to its original request/context. Reject replay/wrong deployment before writes. Configure service endpoints through trusted deployment policy, never arbitrary request URLs. AGS delivery references tenant/deployment/context/line-item/student mapping and confirmed local grade revision, with current state/maximum and timestamp. Durable retries handle429/503/timeouts and avoid older revision overwrite; readback includes expected score and maximum. Remote instructor override becomes REVIEW_REQUIRED. Platform fixtures are explicitly synthetic. OneRoster import is staged, previewed, versioned and reconciled with absent/withdrawn enrollments before class membership changes.

## Algorithm-specific transport and internal interfaces

AR contracts are specified in [scoring](../algorithms/scoring.md), [generation](../algorithms/curriculum-generation.md) and [training](../algorithms/model-training.md).

Internal typed functions proposed: `admit_curriculum_ir(raw,source_manifest,reviewer_registry)`, `compile_execution(admitted_ir,recommendation,choice)`, `allocate_period(activities,locks,preferred_vector)`, `validate_scientific_bindings(content,ir,execution)`, `propose_criterion(answer_revision,criterion_spec)` and `decide_relevance(raw_scores,scope_decision,score_contract)`. Return either a closed success record or typed rejected/incomplete reasons. No exception coerces a partial result into a valid artifact.

Training CLI adds a task/config manifest and explicit serving-catalog reference shared by both trainers. Existing dev-format files require a custody adapter to distinguish SELECTION from CALIBRATION; merely renaming the split string does not admit data. Exact CLI flags/schema are implementation deliverables before readiness, with compatibility tests for existing diagnostic commands. Feature-local planned verifiers must report raw score metrics and actual emitted IDs separately.

## Remaining-gap contract refinement

[Resolution contracts](resolution-contracts.md) define proposed review and retraction/lineage HTTP shapes, common hash/idempotency rules, persisted numeric criteria, aggregate qualification, independent agent/human records, retrieval ScoreContract and promotion receipts. They refine deferred choices here for future implementation; schema generation, route compatibility and executable contract evaluators remain required. The retrieval score contract is distinct from learner tick scoring.
