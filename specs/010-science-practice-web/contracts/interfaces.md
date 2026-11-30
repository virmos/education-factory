# Interface Contracts

**Status**: Draft
**Scope**: practice session, response, evidence, advice, intake, publication events

These contracts are normative for the API and workers. JSON examples are
illustrative; the schema files are the validation source.

---

## 1. Start session

`POST /api/v1/practice/sessions`

Request:

```json
{
  "intent": "OPEN_DIAGNOSTIC",
  "grade": 7,
  "domain": "life-science",
  "idempotency_key": "0193b2f4-7c1a-7d3e-9b2a-1f0e9d8c7b6a"
}
```

Response `201`:

```json
{
  "session_id": "0193b2f4-...",
  "policy_version": "pol-2026-11-21.1",
  "seed": "8f14e45f...",
  "items": [
    {
      "session_item_id": "0193...",
      "item_version_id": "0193...",
      "position": 1,
      "stem": "...",
      "item_type": "single_choice",
      "archetype": "CONCEPT_CHECK",
      "options": [{"label": "A", "text": "..."}],
      "media": [],
      "estimated_seconds": 45
    }
  ],
  "warnings": []
}
```

Rules:

- No `answer_key`, `rubric`, `weight`, or `misconception` fields.
- Same idempotency key + same payload returns the same session.
- A learner with an active session for the same assignment receives it with `200`.

---

## 2. Save response

`POST /api/v1/practice/sessions/{session_id}/responses`

```json
{
  "client_response_id": "0193...",
  "item_version_id": "0193...",
  "answer": {"selected": ["B"]},
  "client_saved_at": "2026-11-21T09:41:03Z",
  "client_sequence": 4
}
```

Response `200`:

```json
{"response_id": "0193...", "canonical": true, "saved_at": "2026-11-21T09:41:04Z"}
```

Rules:

- `client_response_id` is the idempotency key.
- A higher `client_sequence` wins; a lower one is retained as superseded.
- The response never includes correctness.

---

## 3. Submit

`POST /api/v1/practice/sessions/{session_id}/submit`

```json
{"idempotency_key": "0193...", "allow_partial": false}
```

Response `202`:

```json
{"result_id": "0193...", "status": "SCORING", "poll_after_ms": 1000}
```

---

## 4. Result

`GET /api/v1/practice/results/{result_id}`

```json
{
  "result_id": "0193...",
  "track": "FORMATIVE",
  "status": "READY",
  "concepts": [
    {"code": "energy-transfer", "band": "Cần củng cố", "items": 2,
     "n_obs": 0.8, "sufficient": false}
  ],
  "score": null,
  "pending_review": 0
}
```

Rules:

- Formative results have `score: null`.
- A summative result carries an `assessment` object only after admission.
- No rank, percentile, or learner comparison.

---

## 5. Advice

`GET /api/v1/practice/results/{result_id}/advice`

```json
{
  "run_id": "0193...",
  "policy_version": "pol-2026-11-21.1",
  "actions": [
    {
      "action_id": "0193...",
      "type": "RE_READ",
      "target": {"kind": "reading_anchor", "id": "0193...", "label": "trang 42–43"},
      "reason": "Hai câu sai cho thấy em chưa tính phần năng lượng thất thoát.",
      "evidence_refs": ["0193...", "0193..."],
      "minutes": 5
    }
  ],
  "expires_at": "2026-11-22T09:41:00Z"
}
```

Rules:

- `type` is one of `RE_READ`, `EXTEND`, `ASK`, `DIAGNOSE`.
- At most three actions, at most one per type.
- Every action has a reason and at least one evidence reference.
- `DIAGNOSE` is exclusive when evidence is insufficient.

---

## 6. Publication event

`item.published` payload:

```json
{
  "item_version_id": "0193...",
  "item_id": "0193...",
  "version_no": 2,
  "public_visibility": "cleared",
  "content_hash": "...",
  "published_at": "2026-11-21T09:00:00Z",
  "reviewer_id": "0193...",
  "rights_record_id": "0193..."
}
```

Consumers: search projection, public catalogue, class bank, coverage report.

---

## 7. Evidence event

`learning.evidence.appended` payload:

```json
{
  "evidence_id": "0193...",
  "track": "FORMATIVE",
  "tenant_id": "0193...",
  "learner_id": "0193...",
  "concept_id": "0193...",
  "response_id": "0193...",
  "weight": 0.7,
  "correct": false,
  "scorer_type": "rubric_model",
  "supersedes_id": null,
  "recorded_at": "2026-11-21T09:41:10Z"
}
```

Rules:

- `track` is `FORMATIVE` for this event type. Admitted assessment evidence keeps
  its existing event type and admission fields.
- A correction sets `supersedes_id`; it does not mutate the old row.

---

## 8. Photo intake

`POST /api/v1/intake/uploads`

```json
{"content_type": "image/jpeg", "bytes": 1843200, "purpose": "LEARNER_QUESTION"}
```

Response:

```json
{
  "asset_id": "0193...",
  "upload_url": "https://storage.example/signed",
  "expires_at": "2026-11-21T09:51:00Z",
  "max_bytes": 10485760
}
```

`GET /api/v1/intake/uploads/{asset_id}`:

```json
{
  "asset_id": "0193...",
  "status": "SAFE",
  "message": "Ảnh đã sẵn sàng để em đặt câu hỏi.",
  "can_interpret": true
}
```

Rules:

- No face, identity, age, ethnicity, or health inference.
- A rejected asset returns a neutral message.
- The original is not accessible through a public URL.

---

## 9. Error envelope

```json
{
  "error": {
    "code": "ANSWER_INVALID",
    "message": "Câu trả lời chưa đúng định dạng.",
    "request_id": "0193...",
    "fields": [{"field": "answer.selected", "code": "INVALID_OPTION"}],
    "retryable": false
  }
}
```

---

## 10. Schema files

- `item-version.schema.json` — published item version contract.
- `evidence-event.schema.json` — formative evidence contract.
- `advice-action.schema.json` — advice action contract.
- `photo-intake.schema.json` — upload/moderation contract.

A contract change requires a version bump, a migration note, and a replay test.
