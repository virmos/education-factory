# 06. API Specifications & Service Contracts

## 1. Standards and contract discipline

| Concern | Standard |
|---|---|
| Description | OpenAPI 3.1.0, generated from code and diffed in CI |
| Errors | RFC 7807 Problem Details (`application/problem+json`) |
| Auth | OIDC; JWT bearer access tokens; rotating refresh tokens |
| Streaming | Server-Sent Events (SSE) with resume |
| Idempotency | `X-Idempotency-Key` on every unsafe mutation |
| Concurrency | `ETag` / `If-Match` on editable resources |
| Versioning | URI major version (`/api/v1`), additive minor changes only |
| Time | ISO 8601 UTC (`2026-09-17T09:30:00.000Z`) |

**Contract rule:** a schema change that can break a deployed client is a new major
version. Additive optional fields are allowed within a major version only if clients MUST
ignore unknown fields, which the client contract requires.

The OpenAPI document is the source of truth for request/response shapes; this document is
the source of truth for semantics (idempotency, concurrency, streaming, limits). When they
diverge, this document governs.

---

## 2. Authentication and authorization

### 2.1 Token model

Access tokens are short-lived JWTs; refresh tokens are opaque, rotating, and stored
`HttpOnly`.

| Token | Lifetime | Storage | Rotation |
|---|---|---|---|
| Access | 15 min | Client memory | — |
| Refresh | 8 h idle / 30 d absolute | `HttpOnly; Secure; SameSite=Lax` cookie | Rotated on every use; reuse detection revokes the family |

Required access-token claims:

```json
{
  "iss": "https://idp.example.edu",
  "aud": "assessment-api",
  "sub": "a1a1a1a1-0000-0000-0000-000000000001",
  "tenant_id": "11111111-1111-1111-1111-111111111111",
  "role": "STUDENT",
  "scopes": ["assessment:take", "report:read:own"],
  "exp": 1789713000,
  "iat": 1789712100,
  "jti": "3f2b...",
  "amr": ["pwd", "otp"]
}
```

Rules:

1. Signature verified against the IdP JWKS; `kid` selects the key; key rotation is
   supported by accepting the previous key for one token lifetime.
2. `alg` MUST be an asymmetric allowlist (`RS256`, `ES256`); `none` and HMAC-with-public-
   key confusion are rejected.
3. `iss`, `aud`, `exp`, and `nbf` are validated with a 60 s clock skew allowance.
4. `tenant_id` from the token—never from a request parameter—becomes `app.tenant_id` via
   `SET LOCAL` for the transaction (`05 §6`).
5. **Scope + role are both required.** A role grants a capability class; a scope narrows
   the resource. A student with role `STUDENT` still needs `report:read:own`.

### 2.2 Refresh and revocation

- Refresh rotation: each refresh token is single-use. Presentation of a used token
  revokes the entire token family and emits a `TOKEN_REUSE_DETECTED` security event.
- The API checks a revocation set (Redis) for `jti` on a deny-list path; the deny list is
  only consulted for tokens issued before the last global revocation epoch, keeping the
  common path to a local signature check.

### 2.3 Service and worker identity

Workers do not have user tokens. They authenticate with mTLS or a workload identity and a
short-lived service token whose only scope is the specific queue's job. Worker identity is
recorded on every evaluation (`05 §5.7`).

---

## 3. Idempotency

Every unsafe endpoint (`POST`, `PUT`, `PATCH`, `DELETE`) MUST accept
`X-Idempotency-Key: <uuid>`.

### 3.1 Fingerprint

$$\text{fp} = \text{SHA-256}\big(\text{method} \,\|\, \text{path} \,\|\, \text{canonical}(\text{query}) \,\|\, \text{SHA-256}(\text{body})\big)$$

Canonicalization sorts query parameters and object keys. The body hash is computed over the
raw bytes for binary uploads and over canonical JSON otherwise.

### 3.2 Semantics

| Situation | Response |
|---|---|
| Key unseen | Execute; persist `(key, fp, status, body)`; return result |
| Key seen, same fingerprint | Return the stored status and body (no re-execution) |
| Key seen, different fingerprint | `409 IDEMPOTENCY_KEY_REUSED` |
| Concurrent requests, same key | Second request blocks on the key row, then returns the first result |
| Key older than TTL | Treated as unseen |

The record is written **in the same transaction** as the effect, so a crash cannot leave an
effect without its idempotency record. TTL is 24 h; `idempotency_keys` is pruned by a
scheduled job (`05 §11`).

The submission flow (`02 §6.3`) is the canonical consumer: the client retries with the
same key until it receives a receipt.

---

## 4. Concurrency control

| Resource | Mechanism | Effect |
|---|---|---|
| Attempt submission | Row lock + status guard | Exactly one `IN_PROGRESS → SUBMITTED` transition |
| Question / assessment edit | Optimistic `ETag` + `If-Match` | Lost-update prevention for authoring |
| Rubric publish | `ETag` + immutable version insert | A publish either creates a new version or fails `412` |
| Draft sync | Per-item LWW (`02 §3.3`) | Deterministic merge, no lost writes |
| Remediation assignment | Status guard | Idempotent completion |

An authoring `PATCH` without `If-Match` on an entity that has a current version is rejected
`428 PRECONDITION_REQUIRED`; with a stale `If-Match` it is `412 PRECONDITION_FAILED` and the
response includes the current representation for a three-way merge.

---

## 5. Streaming: SSE

### 5.1 Why SSE

Scoring progress is server → client only. SSE has native auto-reconnect, works through the
same proxies as HTTPS, and requires no custom framing; WebSocket is reserved for a future
bidirectional proctoring channel and is not needed here.

### 5.2 Event protocol

```text
retry: 3000
event: progress
id: 0000000000000001
data: {"step":"EVALUATING_OBJECTIVE","completed":5,"total":6,"percentage":83}

event: item_scored
id: 0000000000000002
data: {"assessment_item_id":"f111...","awarded":1.0,"status":"COMPLETED"}

event: diagnostic_ready
id: 0000000000000003
data: {"report_url":"/api/v1/attempts/a111.../diagnostic"}

event: completed
id: 0000000000000004
data: {"status":"SCORED","total_score":8.5,"max_score":10.0}

: heartbeat
```

### 5.3 Semantics

| Property | Rule |
|---|---|
| Event ID | Monotonic per stream, opaque; used for resume |
| Resume | Client sends `Last-Event-ID`; server replays buffered events after that ID |
| Buffer | Bounded ring buffer per attempt (e.g. last 100 events, 15 min TTL) |
| Heartbeat | Comment line every 15 s to defeat idle proxies |
| Terminal | `completed` or `error`; server closes the stream |
| Ordering | Events for one attempt are ordered; no global order is promised |
| Backpressure | Slow clients are disconnected after buffer overrun and resume by ID |
| Auth | The SSE request carries the same bearer token; an attempt not owned by the caller is `404` (not `403`), to avoid existence disclosure |

Because resume is by ID and the underlying job state is authoritative in PostgreSQL
(`05 §5.7`), a missed event is recoverable: the client can always reconcile with
`GET /attempts/{id}`.

---

## 6. Pagination, filtering, sorting

**Cursor pagination only**; offset pagination is rejected because it is unstable under
concurrent writes and degrades on large tables.

$$\text{page}(q, c) = \{\, r : (r.\text{key}, r.\text{id}) < (c.\text{key}, c.\text{id}) \,\} \ \text{ORDER BY } (\text{key}, \text{id}) \ \text{LIMIT } n$$

`next_cursor` is an opaque base64 token encoding the last row's `(key, id)`. Keyset
pagination uses the composite index on `(tenant_id, key, id)`, so cost is $O(\log N + n)$
regardless of depth.

| Parameter | Rule |
|---|---|
| `limit` | Default 25, max 100 |
| `cursor` | Opaque; invalid cursors are `400 INVALID_CURSOR` |
| `sort` | Allowlisted fields per resource; default `-created_at` |
| `filter` | Allowlisted fields only; unknown filters are `400 UNKNOWN_FILTER` |
| `q` | Full-text search on allowlisted columns, using the trigram/tsvector indexes |

Filter allowlisting prevents a client from constructing expensive predicates and prevents
tenant-field injection.

---

## 7. Error catalog

All errors use `application/problem+json`:

```json
{
  "type": "https://errors.example.edu/attempt-already-submitted",
  "title": "Attempt already submitted",
  "status": 409,
  "detail": "Attempt a111... was submitted at 2026-09-17T10:14:22Z.",
  "instance": "/api/v1/attempts/a111.../submit",
  "code": "ATTEMPT_ALREADY_SUBMITTED",
  "trace_id": "9f28a0c1d2e3",
  "errors": []
}
```

| HTTP | `code` | Meaning |
|---:|---|---|
| 400 | `INVALID_CURSOR` / `UNKNOWN_FILTER` | Bad query |
| 401 | `TOKEN_INVALID` / `TOKEN_EXPIRED` | Auth failure |
| 403 | `FORBIDDEN_SCOPE` | Authenticated but not permitted |
| 404 | `NOT_FOUND` | Missing or not visible |
| 409 | `IDEMPOTENCY_KEY_REUSED` | Same key, different payload |
| 409 | `ATTEMPT_ALREADY_SUBMITTED` | Duplicate terminal transition |
| 409 | `CURRICULUM_CYCLE` | DAG invariant violated |
| 409 | `DRAFT_STALE` | Version fence conflict; body includes server state |
| 412 | `PRECONDITION_FAILED` | `If-Match` mismatch |
| 413 | `PAYLOAD_TOO_LARGE` | Size cap exceeded |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | Type not allowed |
| 422 | `ITEM_VALIDATION_FAILED` | Item-level validation errors in `errors[]` |
| 428 | `PRECONDITION_REQUIRED` | Missing `If-Match` on edit |
| 429 | `RATE_LIMITED` / `QUOTA_EXCEEDED` | See `06 §8` |
| 503 | `DEPENDENCY_UNAVAILABLE` | LLM or queue unavailable; semantic scoring deferred |

`trace_id` is always present and is the join key between the API log, the worker log, and
the trace backend.

---

## 8. Rate limiting and quotas

Limits are enforced per tenant and per user with a token-bucket in Redis; response headers
`X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `X-RateLimit-Reset` are always returned,
and `429` includes `Retry-After`.

| Class | Default | Rationale |
|---|---|---|
| Reads | 300 / min / user | Generous; protects against loops |
| Draft writes | 120 / min / attempt | Matches the 1.5 s debounce ceiling |
| Submit | 5 / min / attempt | Retries are idempotent but should not spin |
| Batch upload | 30 / hour / tenant | Parser pool is shared |
| Semantic scoring | Fair-share concurrency cap per tenant | Prevents one school's exam from starving another (`00 §10.2`) |
| LLM tokens | Daily budget per tenant | Hard stop with `QUOTA_EXCEEDED`; deterministic scoring unaffected |

**Admission control:** during a known exam window, the scheduler reserves worker capacity
for that tenant; a large batch import cannot consume the reserved pool. This is the
mechanism that turns QA-11 from an aspiration into a guarantee.

---

## 9. Integration endpoints

### 9.1 Roster import

Roster import is authoritative and one-directional. The API accepts a signed CSV/XLSX and
never writes back to the SIS unless a vendor API has been formally authorized.

`POST /api/v1/integrations/roster-import` returns a per-row result set:
`CREATED`, `UPDATED`, `UNCHANGED`, `ERROR`, keyed by `external_student_ref`. Deletes are
soft (`is_active = false`) because a missing row is more likely an export bug than a
student leaving.

### 9.2 Grade export

`POST /api/v1/integrations/grade-export` produces a school-template XLSX containing only
teacher-confirmed scores. It refuses to export if any included evaluation is
`PROVISIONAL_NEEDS_REVIEW`, so an unconfirmed AI score cannot leak into an official
record.

### 9.3 Result ingest (lowest-risk path)

`POST /api/v1/integrations/outcome-import` accepts
`(student_ref, item_ref, outcome_code)` tuples that were already scored by a human or
school process. The platform maps them to concepts and feeds diagnostics; it does not
compute correctness. This path requires no LLM and no inference contract (`01 §4.3`).

---

## 10. Webhooks (outbound)

For tenants that integrate with their own dashboards:

- Payload signed with Ed25519 over the raw body; signature in `X-Signature-256`, key ID in
  `X-Key-Id`.
- Delivery is at-least-once with exponential backoff for 24 h; a delivery record is
  persisted and visible to the tenant.
- Receivers MUST be able to receive duplicates and MUST verify the timestamp is within
  5 minutes to prevent replay.
- Endpoints are allowlisted to HTTPS on non-private address space (SSRF defense).

---

## 11. File uploads

Direct-to-storage uploads use presigned URLs, so large files never transit the API server.

1. `POST /api/v1/uploads` with filename, declared content type, and size. The server
   validates the allowlist, returns a presigned PUT valid for 10 minutes, and records an
   `upload_intent`.
2. The client uploads directly to object storage.
3. `POST /api/v1/uploads/{id}/complete` verifies existence, size, and checksum; then the
   server runs the AV and MIME checks of `01 §3.1` before the file is usable.

Constraints: allowed types from `01 §3.1`; max 25 MB; the server never executes uploaded
content; images are re-encoded to strip metadata before display (`08 §4`).

---

## 12. Core endpoint contracts (selected)

### 12.1 Start assessment

`POST /api/v1/assessments/{assessment_id}/start`

Response `200`:

```json
{
  "attempt_id": "a1111111-0000-0000-0000-000000000001",
  "assessment_id": "e1111111-0000-0000-0000-000000000001",
  "started_at": "2026-09-17T09:30:00.000Z",
  "expires_at": "2026-09-17T10:15:00.000Z",
  "server_time": "2026-09-17T09:30:00.105Z",
  "timer_nonce": "a79cf431e5088bd0182",
  "items": [
    {
      "assessment_item_id": "f1111111-0000-0000-0000-000000000001",
      "display_order": 1,
      "item_type": "MCQ_SINGLE",
      "max_score": 1.0,
      "stem_markdown": "Molar mass of $CaCO_3$?",
      "options": [
        { "id": "A", "text": "$56$" },
        { "id": "B", "text": "$100$" },
        { "id": "C", "text": "$84$" },
        { "id": "D", "text": "$110$" }
      ]
    }
  ]
}
```

Item payloads never include answer keys or rubric criteria; those exist only server-side.

### 12.2 Draft sync

`PUT /api/v1/attempts/{attempt_id}/draft`

Request body is the per-item vector of `02 §3.6`. Response:

```json
{
  "status": "SAVED",
  "draft_version": 5,
  "server_synced_at": "2026-09-17T09:38:12.602Z",
  "server_wins": []
}
```

`server_wins` carries any item where the server's `(seq, device)` dominated; the client
applies them (`02 §3.3`).

### 12.3 Submit

`POST /api/v1/attempts/{attempt_id}/submit` with `X-Idempotency-Key`. Response `202`:

```json
{
  "attempt_id": "a1111111-0000-0000-0000-000000000001",
  "status": "SUBMITTED",
  "submitted_at": "2026-09-17T10:14:22.812Z",
  "receipt_code": "RCPT-20260917-A111",
  "evaluation_job_id": "job_eval_918239a0",
  "sse_stream_url": "/api/v1/attempts/a1111111-0000-0000-0000-000000000001/events"
}
```

### 12.4 Override

`POST /api/v1/evaluations/{evaluation_id}/override` with `If-Match` on the evaluation
`ETag`:

```json
{
  "overridden_score": 10.0,
  "criterion_deltas": [{ "criterion_id": "c2", "from": 1.5, "to": 3.0 }],
  "reason": "Qualitative temperature description accepted"
}
```

The response is the new evaluation state plus the created audit event ID
(`08 §6`).

### 12.5 Diagnostic report

`GET /api/v1/attempts/{attempt_id}/diagnostic`

```json
{
  "attempt_id": "a1111111-0000-0000-0000-000000000001",
  "overall_score": 8.5,
  "max_score": 10.0,
  "confidence_state": "OK",
  "diagnosed_gaps": [
    {
      "target_concept": { "id": "KHTN8.CHEM.STOICH", "attained": 2.5, "max": 4.0 },
      "hypothesis": {
        "root_node_id": "MATH6.ARITH.FRACTIONS",
        "root_node_title": "Fraction multiplication and reciprocals",
        "mastery": 0.38,
        "credible_interval": [0.26, 0.50],
        "impact": 0.72,
        "alternatives": [],
        "disclaimer": "Prerequisite hypothesis based on assessed evidence; confirm before acting."
      },
      "remediation": {
        "resource_id": "REMED_MATH6_FRAC_01",
        "title": "5-minute refresher: inverting fractions in ratios"
      }
    }
  ]
}
```

---

## 13. Versioning and deprecation

- Major version in the path (`/api/v1`). A new major version is introduced only for
  breaking changes; both versions run concurrently for a defined window.
- Deprecation: the `Deprecation` and `Sunset` headers are returned on deprecated
  endpoints, with at least one full academic term of overlap.
- Removing a field requires a major version and a migration note; the suite treats a
  silent field removal as a defect.
- Generated OpenAPI is diffed in CI; an unlabeled breaking change fails the build.

---

## 14. Observability of the API

| Signal | Use |
|---|---|
| Per-route RED metrics | SLO dashboards (`00 §12`) |
| `idempotency_replays_total` | Client retry behavior |
| `rate_limited_total` by class | Capacity and abuse |
| `precondition_failed_total` | Authoring contention |
| `sse_disconnects_total` / `sse_resume_total` | Stream health |
| `problem_json_total` by `code` | Error-budget attribution |

Logs are structured and MUST NOT contain answer text or tokens; the `trace_id` correlates
API, worker, and streaming spans (`08 §4`).

---

## 15. Verification

| Claim | Method | Target |
|---|---|---|
| Idempotency | Replay unsafe endpoints 20× under loss | One effect; identical replays; `409` on fingerprint change |
| Concurrency | Concurrent submit/publish races | Exactly one terminal transition; `412`/`409` as specified |
| Pagination stability | Insert during pagination | No duplicates or gaps across pages |
| SSE resume | Kill connection mid-stream, resume with `Last-Event-ID` | No missed terminal event; no duplicates |
| Authn hardening | `alg:none`, HS/RS confusion, expired, wrong `aud` | All rejected |
| Tenant isolation at the API | Cross-tenant IDs in every path | `404`; no data leak (`05 §12`) |
| Rate limits | Burst beyond each class | Correct `429` + `Retry-After`; reserved exam pool preserved |
| Grade export safety | Attempt export with a provisional score | Export refused |
| Contract drift | OpenAPI diff in CI | Breaking change without major bump fails |
