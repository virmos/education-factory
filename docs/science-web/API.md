# API — Web Science

**Status**: Draft; gauntlet complete
**Style**: REST over HTTPS, JSON only, poll for async state
**Base**: `/api/v1`
**Auth**: OIDC session for staff; signed guest cookie for public learners; class
code + roster check for class learners
**Errors**: the existing envelope `{error:{code,message,request_id,fields,retryable}}`

No endpoint returns a score without a status and a track. No endpoint returns
another tenant's object; foreign objects are `404`.

---

## 1. Surface map

| Area | Endpoints | Audience |
|---|---|---|
| Public catalogue | `GET /public/catalogue`, `GET /public/concepts/{code}`, `GET /public/phenomena/{id}` | Anonymous |
| Guest | `POST /public/guest`, `POST /public/merge` | Anonymous |
| Class join | `POST /class/join` | Learner |
| Practice | `POST /practice/sessions`, `GET /practice/sessions/{id}`, `POST /practice/sessions/{id}/responses`, `POST /practice/sessions/{id}/submit` | Learner, guest |
| Results | `GET /practice/results/{id}`, `GET /practice/results/{id}/advice` | Learner, guest |
| Intake | `POST /intake/uploads`, `POST /intake/uploads/{id}/complete`, `GET /intake/uploads/{id}`, `POST /intake/questions` | Learner, guest |
| Teacher | `GET /teach/classes/{id}/insights`, `POST /teach/assignments`, `GET /teach/review`, `POST /teach/review/{response_id}/decision` | Teacher |
| Studio | `POST /studio/imports`, `GET /studio/imports/{id}`, `POST /studio/candidates/{id}/validate`, `POST /studio/items/{id}/publish`, `GET /studio/coverage` | Reviewer, curriculum owner |
| Admin | `GET /admin/rights`, `POST /admin/rights/{id}`, `POST /admin/retention/requests` | Tenant admin, operator |
| Health | `GET /health/live`, `GET /health/ready` | Ops |

---

## 2. Authorization matrix

| Endpoint family | Guest | Learner | Teacher | Reviewer | Curriculum owner | Tenant admin | Operator |
|---|---|---|---|---|---|---|---|
| Public catalogue | read | read | read | read | read | read | read |
| Class join | no | own | no | no | no | no | no |
| Practice session | own | own | read class | no | no | read tenant | no |
| Result | own | own | class | no | no | read tenant | no |
| Intake photo | own | own | class | no | no | no | no |
| Teacher review | no | no | class | no | no | read | no |
| Studio import/publish | no | no | no | tenant | tenant | read | no |
| Rights | no | no | no | read | read | read | read |
| Retention | own delete | own delete | no | no | no | tenant | run |

The database enforces tenant isolation with RLS; the API enforces role and
ownership. A request with a valid session but the wrong role is `403`; a foreign
object is `404`.

An actor may hold several roles through `identity.memberships` (for example,
teacher and reviewer). Authorization checks the required role for the route, not a
single global role. `rights_owner` is the role that writes a rights decision;
`tenant_admin` reads it and cannot silently override it.

---

## 3. Public catalogue

### `GET /public/catalogue?grade=4&domain=life-science`

Returns published, public-cleared concepts only. The response is cacheable for
60 seconds at the CDN.

```json
{
  "grade": 4,
  "domain": {"code": "life-science", "name": "Life Science"},
  "concepts": [
    {
      "code": "ecosystem-energy-flow",
      "name": "Dòng năng lượng trong hệ sinh thái",
      "definition_short": "Năng lượng truyền từ sinh vật sản xuất sang sinh vật tiêu thụ.",
      "grade_min": 4,
      "grade_max": 5,
      "phenomenon_ids": ["ph-food-web-pond"],
      "item_count": 12
    }
  ],
  "next_cursor": null
}
```

- `grade` is required; `domain` is optional.
- `limit` defaults to 20, maximum 50.
- `cursor` is opaque and stable.
- Items with no public concept link are excluded by the query, not filtered after
  fetch.

### `GET /public/concepts/{code}`

Returns the concept, its phenomenon cards, sample public items, and reading
anchors that are cleared for public display. It never returns an answer key.

---

## 4. Guest session and merge

### `POST /public/guest`

Creates a guest session in the public tenant and sets an HttpOnly, host-only,
`SameSite=Lax` cookie. No request body. Returns:

```json
{"guest_id": "0193...", "expires_at": "2027-11-21T00:00:00Z"}
```

Rate limit: 30 per IP per hour with a 10/minute burst. A repeat call with a valid
cookie returns the existing guest, not a new one. A school class uses the class
path, not guest creation, so a shared school NAT is not the primary use case.

### `POST /public/merge`

Requires an authenticated account and a guest cookie. Body:

```json
{"merge_key": "0193..."}
```

Merges evidence once. A second call with the same key returns the receipt. A
different key for an already-merged guest returns `409 GUEST_ALREADY_MERGED`.

Response `200`:

```json
{
  "merge_id": "0193...",
  "status": "completed",
  "evidence_superseded": 12,
  "questions_linked": 1,
  "receipt_hash": "..."
}
```

---

### `POST /class/join`

```json
{"join_code": "G4A-7Q2", "learner_pin": "4821"}
```

Response `200`:

```json
{
  "class_id": "0193...",
  "learner_id": "0193...",
  "display_name": "Minh Anh",
  "assignment_count": 2
}
```

Both values are required. A wrong code or PIN returns the same neutral
`404 CLASS_JOIN_FAILED`; the endpoint never lists classes, names, or whether the
code exists. The roster is not returned. Rate limit: 10 attempts per IP per minute
and 5 per learner per hour; repeated failures are audited without the attempted
name. School SSO is an alternative and skips the PIN.

---

## 5. Practice

### `POST /practice/sessions`

```json
{
  "intent": "CLASS_ASSIGNMENT",
  "assignment_id": "0193...",
  "idempotency_key": "0193..."
}
```

or

```json
{
  "intent": "OPEN_DIAGNOSTIC",
  "grade": 4,
  "domain": "life-science",
  "idempotency_key": "0193..."
}
```

Response `201`:

```json
{
  "session_id": "0193...",
  "intent": "OPEN_DIAGNOSTIC",
  "policy_version": "pol-2026-11-21.1",
  "item_count": 8,
  "expires_at": "2026-11-21T10:30:00Z",
  "items": [
    {
      "session_item_id": "0193...",
      "item_version_id": "0193...",
      "position": 1,
      "stem": "...",
      "item_type": "single_choice",
      "archetype": "PHENOMENON_RECOGNITION",
      "options": [{"label": "A", "text": "..."}],
      "media": [{"asset_id": "...", "role": "anchor", "alt": "...", "poster_url": "..."}],
      "estimated_seconds": 60
    }
  ]
}
```

- The response never contains the answer key, rubric, or concept weights.
- `OPEN_DIAGNOSTIC` produces 8–12 items; a shortfall is disclosed in `warnings`.
- A learner with an active session for the same assignment receives the existing
  session (`200`), not a duplicate.

### `GET /practice/sessions/{id}`

Returns the session shell, item states, and server time. It does not return other
learners' data. A submitted session returns a read-only summary.

### `POST /practice/sessions/{id}/responses`

```json
{
  "client_response_id": "0193...",
  "item_version_id": "0193...",
  "answer": {"selected": ["B"]},
  "client_saved_at": "2026-11-21T09:41:03Z",
  "client_sequence": 4
}
```

Headers: `Idempotency-Key` equal to `client_response_id`.

Response `200`:

```json
{
  "response_id": "0193...",
  "canonical": true,
  "saved_at": "2026-11-21T09:41:04Z",
  "superseded": false
}
```

- Same `client_response_id` returns the existing response.
- A lower `client_sequence` than the canonical row returns `200` with
  `canonical: false` and the current canonical answer; the attempt is retained.
- An answer that violates the item contract returns `422 ANSWER_INVALID` with
  field-level errors.
- The endpoint never returns correctness or a score.

### `POST /practice/sessions/{id}/items/{item_version_id}/reveal`

```json
{"claim": "Nhiệt truyền từ thìa sang nước vì..."}
```

Response `200`:

```json
{
  "item_version_id": "0193...",
  "mechanism": "...",
  "revealed_at": "2026-11-21T09:42:00Z"
}
```

The claim must be non-empty and at least 10 characters. The mechanism is withheld
from the session payload until this call; repeated calls after a claim are
idempotent and audited. A response with no claim returns `422 CLAIM_REQUIRED`.

### `POST /practice/sessions/{id}/submit`

```json
{"idempotency_key": "0193...", "allow_partial": false}
```

Response `202`:

```json
{
  "result_id": "0193...",
  "status": "SCORING",
  "poll_after_ms": 1000,
  "objective_scored": 6,
  "pending_review": 2
}
```

- A second submit returns the same `result_id`.
- A session with unanswered required items returns `409 INCOMPLETE_SESSION` unless
  `allow_partial` is true and the assignment permits it.
- Objective items may be scored before the response returns.

### `GET /practice/results/{id}`

```json
{
  "result_id": "0193...",
  "session_id": "0193...",
  "track": "FORMATIVE",
  "status": "READY",
  "concepts": [
    {"code": "energy-transfer", "band": "INSUFFICIENT_EVIDENCE", "items": 2,
     "n_obs": 0.8, "sufficient": false, "message": "Chưa đủ dữ liệu để kết luận."}
  ],
  "score": null,
  "pending_review": 0,
  "advice_ready": true
}
```

`score` is `null` for formative results. A summative result carries a separate
`assessment` object only after teacher admission, and it is never mixed into the
formative concept bands.

### `GET /practice/results/{id}/advice`

```json
{
  "run_id": "0193...",
  "policy_version": "pol-2026-11-21.1",
  "actions": [
    {
      "action_id": "0193...",
      "type": "RE_READ",
      "target": {"kind": "reading_anchor", "id": "0193...", "label": "trang 42–43"},
      "reason": "Hai câu sai cho thấy năng lượng bị thất thoát chưa được tính.",
      "evidence_count": 2,
      "minutes": 5
    },
    {
      "action_id": "0193...",
      "type": "EXTEND",
      "target": {"kind": "item_version", "id": "0193..."},
      "reason": "Em đã vững phần này; thử một tình huống mới.",
      "evidence_count": 4,
      "minutes": 8
    },
    {
      "action_id": "0193...",
      "type": "ASK",
      "target": {"kind": "question_composer"},
      "reason": "Em đã quan sát hiện tượng; hãy đặt một câu hỏi kiểm chứng được.",
      "minutes": 6
    }
  ],
  "expires_at": "2026-11-22T09:41:00Z"
}
```

At most one action per type and at most three actions. If no evidence is
sufficient, the response contains a single `DIAGNOSE` action and a message.

---

## 6. Photo intake

### `POST /intake/uploads`

```json
{"content_type": "image/jpeg", "bytes": 1843200, "purpose": "LEARNER_QUESTION"}
```

Response `201`:

```json
{
  "asset_id": "0193...",
  "upload_url": "https://storage...signed...",
  "expires_at": "2026-11-21T09:51:00Z",
  "max_bytes": 10485760
}
```

The signed URL is host-only to the storage domain. The client must not send the
learner cookie to it. The bucket CORS allows only `PUT` from the app origin, the
URL expires in 10 minutes, the object key is random, and public read is disabled.

### `POST /intake/uploads/{id}/complete`

```json
{"sha256": "..."}
```

Response `202` with a moderation status. No model call has happened yet.

### `GET /intake/uploads/{id}`

Returns `QUARANTINED`, `SAFE`, `REJECTED`, `INTERPRETED`, or `DELETED`, plus a
safe message. A rejected image never returns a reason that reveals a classifier
score or a face.

### `POST /intake/questions`

```json
{
  "asset_id": "0193...",
  "text": "Vì sao lá này có màu khác ở hai mặt?",
  "concept_codes": ["leaf-structure"],
  "visibility": "class"
}
```

Response `201`:

```json
{
  "question_id": "0193...",
  "status": "saved",
  "visibility": "class",
  "ai_label": "AI gợi ý, chưa được giáo viên xem."
}
```

`visibility` defaults to `private`. A minor cannot set `public` in the first
release.

---

## 7. Teacher

### `GET /teach/classes/{id}/insights`

Returns class-level formative concept bands, completion, and misconception
hypotheses. It does not return a ranked list of children, a grade, or an admitted
assessment score. The payload is labelled as a practice signal.

```json
{
  "class_id": "0193...",
  "track": "FORMATIVE",
  "label": "Tín hiệu luyện tập — không phải điểm",
  "freshness": "2026-11-21T09:40:00Z",
  "concepts": [
    {"code": "energy-transfer", "band": "Cần củng cố", "students_with_evidence": 24}
  ],
  "misconceptions": [
    {"code": "energy-is-used-up", "label": "Năng lượng bị mất đi", "signals": 7}
  ],
  "review_queue": 5
}
```

### `POST /teach/assignments`

Creates a formative or summative assignment, pins item versions, and publishes to
a class. Requires `teacher` role and class scope. Idempotency key required.

### `POST /teach/review/{response_id}/decision`

```json
{
  "decision": "approve",
  "criteria": [{"id": "claim", "points": 1}, {"id": "evidence", "points": 2}],
  "comment": "Em nêu đúng bằng chứng; phần lý giải cần nối với cơ chế.",
  "reason": "checked against rubric v3"
}
```

- `approve` writes a teacher score and, if the assignment is summative, an admitted
  evidence event through the existing assessment spine.
- `return` sets `review_status = returned` and shows the comment to the learner.
- A teacher cannot approve their own authored item as a learner response.

---

## 8. Studio

### `POST /studio/imports`

Multipart upload or JSON with a storage key. Returns a batch id and a validation
summary. Accepted adapters: `docx_questions`, `xlsx_grid`, `forms_export`,
`scan_ocr`.

### `GET /studio/imports/{id}`

Returns per-row status: `parsed`, `needs_fix`, `ready`, `rejected`, with rule
codes and source spans. It never returns a published item.

### `POST /studio/items/{id}/publish`

Requires reviewer role, a completed review, rights clearance for the requested
visibility, and a valid mapping. Returns `202` with an `indexing` state until the
search projection catches up.

### `GET /studio/coverage?program=...&grade=...`

Returns the blueprint coverage by outcome × archetype × difficulty × phenomenon,
including uncovered cells and under-demand cells.

---

## 9. Admin and retention

### `POST /admin/retention/requests`

```json
{"subject_id": "0193...", "scope": ["responses", "evidence", "photos"], "reason": "guardian request"}
```

Returns `202` with a receipt id and a deadline. The job deletes or anonymizes each
scope and records a receipt. A second request for the same subject returns the
existing receipt.

---

## 10. Cross-cutting rules

| Rule | Contract |
|---|---|
| Idempotency | Every POST that creates work requires `Idempotency-Key`; identical replay returns the original; divergent payload returns `409` |
| Pagination | Cursor-based; `limit` max 50; responses include `next_cursor` |
| Concurrency | `If-Match` with an ETag on mutable teacher resources; mismatch `412` |
| Rate limits | Guest 60 req/min; learner 120 req/min; photo 5/hour/identity, 20/hour/IP for public guests, 120/hour/school IP for enrolled learners; staff 300 req/min; `429` with `Retry-After` |
| Body limit | 64 KB for JSON; 10 MB for photo; 35 MB for import |
| CORS | Same-origin only; no wildcard |
| Cache | Public catalogue 60 s; session/result `no-store`; media immutable |
| Errors | Vietnamese message and machine code; no stack traces |
| Tracing | `X-Request-Id` echoed; server logs the id and route, never content |
| Versioning | Path version; additive fields only; removals require a new version |

---

## 11. Contract tests

| Test | Assertion |
|---|---|
| Session payload | No `answer_key`, `rubric`, `weight`, `mechanism`, or `model_answer` fields anywhere in the JSON |
| Foreign object | Guest A reads guest B result → `404` |
| Public leak | Internal item never appears in catalogue, concept, or sitemap |
| Replay | Same idempotency key returns the same ids and no new rows |
| Divergence | Same key with a different body → `409` |
| Partial submit | Required item missing → `409`; allowed partial → `202` |
| Advice cap | Never more than three actions; never two of the same type |
| Photo rejection | No classifier score or face reason in the response |
| Review admission | Formative result never contains an admitted assessment score |
| Rights revocation | Public concept and item return `410` within 60 s of the flag |

---

## 12. Open API questions

1. Whether the class learner signs in with a class code plus roster selection or a
   school SSO only. The pilot needs both; the API supports both with an
   `identity_mode` claim.
2. Whether a teacher can assign a single phenomenon rather than an item list. The
   first release supports an item list plus a phenomenon context id.
3. Whether the public path needs server-sent events for long AI jobs. Polling is
   sufficient for the first release and matches the current runtime.
4. Whether a school requires CSV export of results. The first release provides a
   signed download of a result summary; official gradebook sync is out of scope.
