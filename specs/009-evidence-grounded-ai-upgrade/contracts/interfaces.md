# Proposed interface contracts

Status: Draft009; these are additive interfaces to implement, not existing routes. Reuse current auth/session/outbox conventions. Public errors retain the existing nested `error` envelope from `src/khtn/main.py`: `code`, `message`, `request_id`, `fields`, `retryable`, with compatibility tests. Roles/tenants are derived server-side, not trusted from the model or request body.

## Internal proposal port

`propose(operation, packet, criterion_routes, execution_policy) -> ProposalEnvelopeV1`

Operations: SCORING, LESSON_COMPOSITION, RUBRIC_DRAFT, DIFFERENTIATION, REPORT_NARRATIVE; retrieval/OCR have separately scoped adapters. Request binds rubric and answer revisions, all allowed criterion/component IDs, source-region references, schema, language and constraints. Prompt explicitly requests component verdicts when the rubric defines them; do not retain the current prompt/validator mismatch.

```json
{
  "schema_version": "criterion-proposal-v1",
  "criterion_id": "c-method",
  "status": "SUPPORTED",
  "score_basis": "COMPONENTS",
  "component_verdicts": [{"component_id": "method", "verdict": "SUPPORTED", "evidence_ref_ids": ["answer-span-1"]}],
  "evidence_ref_ids": ["answer-span-1"],
  "counterevidence_ref_ids": [],
  "justification": "The response applies the published relation m = n × M.",
  "uncertainty_codes": [],
  "alternative_interpretations": []
}
```

Statuses are SUPPORTED, CONTRADICTED, INSUFFICIENT, REQUIRES_REVIEW, HUMAN_REQUIRED. The actual strict JSON schema must close objects, enforce cardinality/length limits and reject unknown fields. Model does not set authority, confidence calibration, actual usage or effective revision. Scoring uses a strict discriminated union: `score_basis=COMPONENTS` carries component verdicts, or `score_basis=ORDINAL_LEVEL` carries a single rubric-authored `score_level_id`. Each published ordinal level has an immutable ID, exact tick value, description and required evidence/omission conditions; the model selects a level and justifies it, while the server maps that ID to ticks. Unknown IDs, both modes at once and missing mode are rejected422. SUPPORTED/CONTRADICTED statuses alone never determine partial credit. HUMAN_REQUIRED and unresolved criteria use `score_basis=UNSCORED` with no level/components/award. Component verdicts are proposals; server computes exact allowed ticks under the versioned rubric. Multiple anchors and shared evidence across distinct criteria are allowed only where the published credit-allocation policy permits them; do not globally ban a sentence supporting two distinct concepts.

## Additive API sketch

| Proposed interface | Success | Failure / exact consumer semantics |
|---|---|---|
| POST `/api/v2/assessment-proposal-runs` with submission_id, expected_answer_revision, idempotency key | 202 run_id/state; duplicate identical returns existing run | 403 scope; 409 stale/key divergence; 422 unsupported policy; 503 unavailable before admission |
| GET `/api/v2/assessment-proposal-runs/{run_id}` | 200 state, criterion receipts, incomplete reasons, attempt summary | 403 foreign scope; 404 absent; no raw credentials or unrestricted response text |
| GET `/api/v2/evaluations/{id}/explanation?revision=N` | 200 role-filtered evidence/decision/validation view and exact effective revision | 403 unauthorized; 409 revision unavailable/stale for current action; historical authorized read labeled historical |
| Existing teacher correction/approval API plus expected_revision and proposal references | Existing success code retained; one authority event and outbox | 409 DECISION_REVISION_CONFLICT; invalid/incomplete publication422; controls preserved |
| POST `/api/v2/lesson-plans/{id}/candidate-runs` | 202 with frozen context/constraint/source hashes | 409 CONTEXT_STALE; 422 SOURCE_INSUFFICIENT if requested mode requires grounding |
| POST `/api/v2/lesson-plans/{id}/sections/{section_id}/regenerate` | 202 new draft revision; unchanged sections preserved | 409 stale section/context; 422 lock/constraint incompatibility |

Publishing a candidate that violates a hard constraint is rejected; changing the teacher's context creates a new context revision and revalidates it. A preview never implies publication. Existing v1 create/review/list contracts remain supported; shape changes require explicit v2 projections.

## Error envelope example

```json
{
  "error": {
    "code": "DECISION_REVISION_CONFLICT",
    "message": "This decision changed. Reload the current revision before reviewing.",
    "request_id": "request-example-001",
    "fields": [{"field": "expected_revision", "code": "stale"}],
    "retryable": false
  }
}
```

Implementation localizes `message` for Vietnamese without changing stable codes. Original provider error bodies are retained only under approved restricted diagnostics and never rendered directly. Deadline/refusal states are typed job results, not endlessly retried transport errors.

## Readback and artifact contract

Teacher decision → authority event → worker → learner/diagnostic/class/report/export must carry identical evaluation ID, effective revision, rubric hash and admitted criterion ticks. Narratives carry sentence-to-fact references; exports pin content/revision and recheck download scope/current validity. An export becoming stale after a correction is historical or unavailable according to the existing policy, never relabeled current.

Provider protocol fixtures verify transport only. Live provider quality, exact UI behavior and independently parsed documents require separate native evidence. Test doubles cannot supply school or competitor receipts.
