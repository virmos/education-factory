# LLD — Web Science Low-Level Design

**Status**: Draft; gauntlet complete
**Version**: 0.1
**Companions**: `HLD.md`, `ARCHITECTURE.md`, `DATA-MODEL.md`, `ALGORITHMS.md`, `API.md`

This document specifies the implementation-level behaviour that the HLD leaves
open: module placement, state machines, transaction boundaries, locking, idempotency,
offline sync, error codes, configuration, and test obligations. It extends the
current FastAPI application; it does not replace it.

---

## 1. Package layout

```
src/khtn/
  domain/
    content_graph.py          concepts, facts, phenomena, anchors, invariants
    authoring.py              item versions, candidates, publication rules
    practice.py               session, delivery, response, resume
    scoring_policy.py         deterministic handlers, rubric policy, confidence
    learning_model.py         mastery, prerequisites, misconceptions
    advice_policy.py          action candidates, utility, selection
    intake.py                 photo states, learner question, moderation policy
  application/
    content_service.py        publish, retire, map, verify anchor
    authoring_service.py      import, validate, review, promote
    practice_service.py       start, save, submit, resume
    scoring_service.py        score response, review, evidence append
    learning_service.py       recompute mastery, misconceptions
    advice_service.py         generate run, select actions
    intake_service.py         upload intent, complete, moderate, interpret
    public_service.py         guest session, merge, public catalogue
  api/
    content.py                public catalogue and concept pages
    practice.py               session and response endpoints
    results.py                result and advice endpoints
    intake.py                 photo and question endpoints
    studio.py                 import, review, publish endpoints
    public.py                 guest, merge, sitemap
  persistence/
    migrations/               additive migrations 057+
    content_repo.py
    authoring_repo.py
    practice_repo.py
    learning_repo.py
    intake_repo.py
  ai/
    gateway.py                routing, schema, budget, cache
    prompts/                  versioned prompt files
    validators.py             schema and safety validators
  worker.py                   add job kinds and handlers
web/
  ssr/                        Jinja2 templates for public pages
  practice/                   session island, IndexedDB, sync
  phenomena/                  player and media components
  studio/                     import and review UI
  intake/                     photo capture and question composer
```

The domain modules import only `domain/`. Application services own transactions and
may import repositories through ports. API modules never touch SQL directly.

---

## 2. Domain types and invariants

| Type | Key fields | Invariants |
|---|---|---|
| `ItemVersion` | id, tenant, item_id, version_no, stem, type, archetype, scoring_mode, contract, key, rubric_id, status, public_visibility, content_hash | Published versions are immutable; weights sum to 1; a published version has a review; unscored items have no mastery effect |
| `Concept` | id, domain, code, definition, grade_min, grade_max, status, public_visibility | A public concept has at least one public item or is explicitly a navigation node |
| `Phenomenon` | id, observable, mechanism, misconceptions, media, prompts | Has observable and mechanism; media has alt text; a review approves |
| `Session` | id, tenant, learner/guest, intent, policy, seed, status, expiry | Exactly one identity; expires; submitted once |
| `Response` | id, session, item_version, client_id, answer, status, superseded_by | One canonical response per session/item; superseded attempts retained |
| `EvidenceEvent` | id, actor, response, concept, weight, correct, scorer, supersedes, superseded_by | Append-only content; only the supersession pointer changes |
| `MasteryEstimate` | tenant, actor, concept, mastery, n_items, n_obs, ci | Clamped; n_obs fractional; display gate at 3 distinct items |
| `AdviceAction` | run, type, target, rank, utility, reason, expires | Rank 1–3; one per type; expires in 24 h |
| `SkillObservation` | learner or guest, skill, activity, quality band, feedback | Unscored; never updates mastery; private by default |
| `MediaAsset` | id, kind, status, storage_key, hash, alt_text, visibility | Quarantine has no public URL; EXIF removed; hash recorded |
| `LearnerQuestion` | id, learner, asset, text, concepts, visibility, status | Private by default; no public visibility without consent |

---

## 3. State machines

### 3.1 Item lifecycle

```mermaid
stateDiagram-v2
  [*] --> candidate
  candidate --> needs_fix: validator block
  needs_fix --> candidate: fixed
  candidate --> in_review: validators pass
  in_review --> changes_requested: reviewer
  changes_requested --> in_review: revised
  in_review --> published: approve
  in_review --> rejected: reject
  published --> retired: retire
  retired --> [*]
```

Rules:

- Only `published` versions are deliverable.
- A published version cannot return to `candidate`; a correction creates a new
  version with `supersedes_id`.
- Retirement does not delete evidence or historical results.
- `public_visibility` is independent: a published version may still be
  `internal-only`.

### 3.2 Session lifecycle

```mermaid
stateDiagram-v2
  [*] --> active: start
  active --> active: save answer
  active --> submitted: submit
  active --> expired: idle or deadline
  submitted --> scored: all scores final
  submitted --> pending_review: rubric item needs review
  pending_review --> scored: teacher approves
  scored --> [*]
  expired --> [*]
```

Rules:

- `submitted` is set once and is idempotent.
- A session can be resumed only while `active` and before `expires_at`.
- `expired` renders a read-only summary; it cannot accept a new answer.
- A teacher can reopen a `pending_review` item, not the whole session.

### 3.3 Response lifecycle

```mermaid
stateDiagram-v2
  [*] --> saved: first save
  saved --> saved: newer autosave
  saved --> submitted: session submit
  submitted --> scored: objective
  submitted --> pending_review: rubric low confidence or summative
  pending_review --> scored: teacher decision
  saved --> superseded: conflict loser
  scored --> superseded: correction
```

The unique partial index on `(session_id, item_version_id) WHERE superseded_by IS
NULL` enforces one canonical response. A newer autosave updates the canonical row
only if its client sequence is greater; otherwise it is stored as a superseded
attempt. The audit retains both.

### 3.4 Photo lifecycle

```mermaid
stateDiagram-v2
  [*] --> pending: upload intent
  pending --> quarantined: object complete
  quarantined --> rejected: scan or moderation
  quarantined --> safe: scan and moderation pass
  safe --> interpreted: vision complete
  interpreted --> saved: learner saves question
  safe --> deleted: retention
  rejected --> deleted: retention
  saved --> deleted: learner or retention
```

Rules:

- No model call before `safe`.
- Any detectable face rejects the image; no crop and no identity label in the first
  release. The text-only path remains available.
- `rejected` shows a neutral message and a non-photo alternative.
- `deleted` removes the object and keeps a tombstone with the reason.

### 3.5 Advice lifecycle

```mermaid
stateDiagram-v2
  [*] --> computed: evidence snapshot
  computed --> shown: result rendered
  shown --> clicked: learner opens action
  clicked --> completed: action done
  shown --> expired: 24 h
  computed --> superseded: new evidence
```

Advice is derived, not authoritative. A new evidence event supersedes an old run;
the old run remains for analytics.

---

## 4. Use cases

### 4.1 Start a class session

Transaction:

1. Authenticate and resolve tenant, actor, class, enrollment.
2. Lock the assignment row `FOR SHARE`; verify `status = published` and window.
3. Verify attempt count for the learner.
4. Read `assignment_items` joined to published `item_versions`; verify each version
   is still deliverable and media is ready or fallback exists.
5. Insert `practice.sessions` with `intent = CLASS_ASSIGNMENT`, `policy_version`,
   `seed = random_uuid + session_id`.
6. Insert `session_items` in assignment order.
7. Commit; return the session shell and first item.

Failure: a pinned version retired after assignment publication is a hard error
(`ASSIGNMENT_VERSION_UNAVAILABLE`); the teacher must republish. The system does not
silently substitute.

### 4.2 Start an open session

1. Resolve or create a guest session in the public tenant; set a signed cookie.
2. Validate grade and domain.
3. Build a candidate pool from public-cleared, published items with at least one
   approved concept link.
4. Run the diagnostic selection (A3/A8) for the first 8 items.
5. Persist the session and the selection trace.
6. Return the first item.

If fewer than 8 items are available, disclose the shortfall and continue with what
exists; never pad with internal-only items.

### 4.3 Save an answer

```
POST /api/v1/practice/sessions/{session_id}/responses
Idempotency-Key: <uuid>
```

Transaction:

1. Verify session ownership and `active` status.
2. Verify the item belongs to the session and its version is pinned.
3. Validate the answer against the response contract (type, size, options).
4. If `client_response_id` exists, return the existing response with `200`.
5. If a canonical response exists for the item:
   - if `client_saved_at` is newer and the sequence is higher, mark the old row
     `superseded_by` the new row and insert the new canonical row;
   - otherwise insert the attempt as superseded and return the canonical row.
6. Commit; enqueue nothing for objective answers until submit.

The response body returns the canonical answer and `saved_at`, not a score. The
session item payload never contains `mechanism`, `model_answer`, or `answer_key`. A
non-empty explain claim is recorded before the mechanism can be revealed;
`POST /practice/sessions/{id}/items/{item_version_id}/reveal` returns the mechanism
after a recorded claim and writes an audit event; repeated calls are idempotent.
Hiding it with CSS or a client flag is forbidden.

### 4.4 Submit a session

Transaction:

1. Lock the session row `FOR UPDATE`.
2. Verify all required items have a canonical response, or allow partial submission
   if the assignment permits it.
3. Freeze a snapshot: item versions, answer keys, rubric versions, policy version.
4. Set `status = submitted`, `submitted_at`, and write the snapshot hash.
5. Insert outbox `score.session` with the snapshot id.
6. Commit; return `202` with a result id.

Objective items may be scored in the same transaction when the answer key is
deterministic and the rubric is absent. Rubric items are always queued.

### 4.5 Score a response

Worker handler:

1. Claim the job with a lease and fencing token.
2. Load the frozen response, item version, rubric, and policy.
3. Objective: compute exact match, numeric tolerance, set equality, or ordered
   match. Insert `response_scores` with `scorer_type = deterministic`.
4. Rubric: call the gateway with temperature 0 and a JSON schema; validate criteria,
   points, evidence quotes, and confidence. If invalid, retry once, then mark
   `pending_review`. A valid formative score is still a draft. A summative score, or
   any score below 0.92 with a flag mismatch, is `pending_review`; the 0.75 flag only
   prioritises the queue and never admits evidence.
5. Insert `response_scores` idempotently by `(response_id, scorer_type, model_id,
   prompt_version)`.
6. For each concept link, append `evidence_events` with `weight` and `correct`.
   Skip if an identical non-superseded event exists.
7. Update mastery via A1 inside the same transaction.
8. Insert outbox `advice.generate`.
9. Commit the receipt and job completion.

A teacher override inserts a new `response_scores` row with `scorer_type = teacher`
and a new evidence event that supersedes the model event.

### 4.6 Generate advice

1. Load evidence for the session's learner and concepts.
2. If every concept has `n < 3`, return `DIAGNOSE` only.
3. Compute candidates per A6, rank, cap at three, deduplicate.
4. Persist `advice_runs` with the snapshot hash and `advice_actions`.
5. The result endpoint reads the latest non-expired run.

Advice generation is idempotent by `(session_id, policy_version, snapshot_hash)`.

### 4.7 Import and publish

Import:

1. Create `source_documents` with hash and storage key.
2. Create `rights_records` default `unverified`.
3. Create `import_batches`; enqueue `import.parse`.
4. Parser writes candidates with spans and parser version.
5. Validators write `validation` JSON with per-rule status.
6. Reviewer resolves blocks; `APPROVE` promotes a candidate to an item and version.

Publish:

1. Verify rights, review, mappings, contract, answer key or rubric, alt text.
2. Insert `item_versions` with `content_hash` and `published_at`.
3. Insert links.
4. Insert outbox `index.publish`.
5. Commit; the search projection catches up asynchronously.

A publication that fails after the row commit leaves the item readable by ID and
`indexing` in Studio until the outbox drains.

### 4.8 Photo question

0. Verify an active photo consent for the learner or guardian and a recorded
   tenant data-processing agreement; otherwise return `403 PHOTO_CONSENT_REQUIRED`
   and show the text-only path.
1. `POST /api/v1/intake/uploads` with size and MIME; server creates `media_assets`
   in `pending` and returns a signed quarantine URL.
2. Client uploads directly; `POST /complete` verifies object size and hash.
3. Worker runs MIME, decode, malware, EXIF strip, NSFW, face; writes moderation
   events.
4. If safe, worker calls vision with the sanitized derivative; validates the schema
   and the no-identity rule.
5. Learner sees observations and three questions; saves one.
6. `learner_questions` is private; optional queue to the class teacher.
7. Retention job deletes originals after 30 days and unused derivatives with them.

### 4.9 Guest merge

1. Lock the guest session row and verify the signed merge token and `merge_key`.
2. Resolve the authenticated account in the public tenant.
3. For each formative evidence row with `guest_id`, insert a new row with
   `learner_id`, `supersedes_id` pointing at the guest row, and the same response,
   concept, weight, and outcome. The guest row remains for audit.
4. Recompute `formative_mastery` under the learner key from non-superseded rows;
   do not copy the guest mastery value.
5. Link learner questions and skill observations to the learner; keep the guest
   link for provenance.
6. Write a merge receipt with counts and hashes; commit once.
7. A second merge with the same `merge_key` returns the receipt. A different key
   for an already-merged guest returns `409 GUEST_ALREADY_MERGED`.

The merge never deletes a guest row before retention, and it never admits anything
to the assessment spine.

---

## 5. Concurrency and idempotency

| Operation | Key | Mechanism | Conflict behaviour |
|---|---|---|---|
| Create assignment | `Idempotency-Key` + actor + payload hash | Existing `execute_command` record | Same key + same payload returns existing; different payload `409` |
| Start session | `(learner, assignment, attempt_no)` unique | Insert with unique index | Return existing active session |
| Save response | `client_response_id` unique | Insert-on-conflict read | Same id returns existing |
| Canonical response | Partial unique index | `superseded_by` chain | Higher sequence wins; lower retained |
| Submit | Session row lock | `FOR UPDATE` | Second submit returns existing result |
| Score | `(response_id, scorer_type, model_id, prompt_version)` unique | Upsert read | Duplicate job is a no-op |
| Advice | `(session_id, policy_version, snapshot_hash)` unique | Insert-on-conflict | Return existing run |
| Publish | `(item_id, version_no)` unique | Transaction + outbox | Second publish returns existing |
| Photo interpret | `(asset_id, model_version)` unique | Job receipt | Duplicate job is a no-op |
| Guest merge | `merge_key` unique | Single transaction | Second merge returns the receipt |

Lock order: session → response → evidence → mastery. Never take a mastery lock
before a response lock.

---

## 6. Offline and resume

### 6.1 Client stores

| Store | Key | Value | Eviction |
|---|---|---|---|
| `sessions` | `session_id` | metadata, item ids, expiry | On submit + 24 h |
| `items` | `item_version_id` | rendered payload and media descriptor | 7 days |
| `answers` | `[session_id, item_version_id]` | answer, client id, sequence, saved_at, dirty | On canonical sync |
| `outbox` | `client_response_id` | request body and retry count | On `200` |

### 6.2 Save protocol

1. Write the answer to IndexedDB with `sequence = ++localCounter` before any network
   call.
2. Try the API with a 3-second timeout.
3. On success, mark clean and store the server `saved_at`.
4. On failure, keep dirty and retry with exponential backoff (1, 2, 4, 8, 16, 30 s).
5. On reconnect, flush in sequence order per item.
6. If the server returns a newer canonical answer, keep it and show "synced from
   another device"; do not overwrite silently.

### 6.3 Service worker

- Cache the app shell and item payloads with a versioned cache.
- Never cache API responses containing learner identity or results.
- Serve an offline page with the session summary if the shell is unavailable.
- Update on next navigation, not mid-session.

### 6.4 Conflict truth

The server is authoritative for scoring and canonical answers. The client is
authoritative for unsent local edits. A conflict is resolved per item by the higher
client sequence, with the server recording both. The learner sees one answer and a
"restored" note if a conflict occurred.

---

## 7. Error taxonomy

All errors use the existing envelope:

```json
{
  "error": {
    "code": "STRING_CODE",
    "message": "Vietnamese user-facing message",
    "request_id": "uuid",
    "fields": [{"field": "answer", "code": "INVALID_TYPE"}],
    "retryable": false
  }
}
```

| Code | HTTP | Meaning | Retryable |
|---|---|---|---|
| `INVALID_REQUEST` | 400 | Malformed body or field | no |
| `UNAUTHENTICATED` | 401 | Missing or expired identity | no |
| `FORBIDDEN` | 403 | Role or scope denied | no |
| `NOT_FOUND` | 404 | Object absent or foreign | no |
| `SESSION_EXPIRED` | 410 | Session no longer active | no |
| `RESULT_EXPIRED` | 410 | Result past retention | no |
| `MAPPING_INCOMPLETE` | 422 | Item not mapped for this path | no |
| `RIGHTS_BLOCKED` | 422 | Content not cleared for this path | no |
| `ANSWER_INVALID` | 422 | Answer fails the response contract | no |
| `CLAIM_REQUIRED` | 422 | Explain reveal without a recorded claim | no |
| `ASSIGNMENT_VERSION_UNAVAILABLE` | 409 | Pinned version retired | no |
| `DUPLICATE_RESPONSE` | 409 | Divergent payload for same key | no |
| `PHOTO_TOO_LARGE` | 413 | Over 10 MB | no |
| `PHOTO_UNSUPPORTED` | 415 | MIME not allowed | no |
| `PHOTO_CONSENT_REQUIRED` | 403 | No active photo consent or tenant DPA | no |
| `PHOTO_REJECTED` | 422 | Safety or decode failure | no |
| `RATE_LIMITED` | 429 | Limit exceeded | yes, after `Retry-After` |
| `AI_BUDGET_EXHAUSTED` | 503 | Tenant budget exhausted | yes, next day |
| `PROVIDER_UNAVAILABLE` | 503 | Model provider down | yes |
| `PROVIDER_INVALID_OUTPUT` | 502 | Schema validation failed twice | yes |
| `INTERNAL_ERROR` | 500 | Unhandled | maybe |

The UI maps every code to a Vietnamese message and a next action. No raw exception
text reaches the learner.

---

## 8. Caching and ETags

| Surface | Cache | ETag | Invalidation |
|---|---|---|---|
| Public concept page | CDN 60 s, stale-while-revalidate 300 s | content hash | Publish, retire, rights |
| Item payload | private 5 min | item version hash | New version |
| Session API | `no-store` | none | n/a |
| Result API | `no-store` | none | n/a |
| Media derivative | public, immutable 1 year | asset hash | New asset id |
| Sitemap | CDN 1 h | generated hash | Publish, retire |

`ETag` mismatch returns the new payload; `If-None-Match` match returns `304`. A
rights revocation purges the CDN path and the concept page cache before the API
flag flips.

---

## 9. Authorization implementation

1. Middleware resolves actor from OIDC session or signed guest cookie.
2. The actor carries `tenant_id`, a set of active `roles` from
   `identity.memberships`, and `user_id` or `guest_id`.
3. The database transaction begins with `SET LOCAL app.tenant_id`,
   `app.actor_id`, `app.tenant_kind`.
4. RLS enforces tenant isolation; application checks enforce role and ownership.
5. Every object read uses a scope predicate, not a post-fetch filter.
6. Poll and download endpoints verify the object belongs to the actor before
   returning status.

Negative controls:

| Test | Expected |
|---|---|
| Tenant A learner reads tenant B session | `404` |
| Public role reads internal item | `404` |
| Learner calls teacher review endpoint | `403` |
| Teacher reads a learner outside their class | `404` |
| Guest reads another guest's result | `404` |
| Operator reads content without a break-glass grant | `403` |

---

## 10. Configuration and feature flags

| Flag | Default | Scope | Effect |
|---|---|---|---|
| `ws_real_learner_data` | off | platform | Enables real learner routes; startup fails without recorded DPIA, DPA, consent, and breach-procedure gate IDs |
| `ws_practice_v1` | off | tenant | Enables new session runtime |
| `ws_open_path` | off | platform | Enables public tenant and guest sessions |
| `ws_public_content` | off | platform | Enables public item projection |
| `ws_phenomena` | off | tenant | Enables phenomenon player |
| `ws_photo_intake` | off | tenant | Enables uploads and vision |
| `ws_ai_rubric` | off | tenant | Enables model rubric drafts |
| `ws_teacher_review` | on | tenant | Requires review for rubric items |
| `ws_advice_v2` | off | tenant | Enables typed actions |
| `ws_offline_queue` | on | client | Enables IndexedDB queue |
| `ws_public_sitemap` | off | platform | Enables search indexing |

Flags are evaluated server-side and recorded in the session and advice snapshot. A
flag change is audited. A client cannot enable a server flag.

Configuration values are environment variables with the `KHTN_` prefix, validated
at startup. Secrets are never logged. The AI gateway requires explicit model IDs,
prices, and timeout values; a missing value fails startup rather than guessing.

---

## 11. Background jobs and receipts

| Job | Payload | Receipt | Dead letter |
|---|---|---|---|
| `import.parse` | source id, batch id | parsed candidate count, hash | after 3 attempts |
| `item.validate` | batch id, validator version | rule counts | after 3 |
| `media.transcode` | asset id, profile | derivative keys, hash | after 3 |
| `index.publish` | item version id | document id, hash | after 5 |
| `score.session` | session id, snapshot hash | scored response ids | after 3 |
| `score.rubric` | response id, rubric version | score id | after 3 |
| `advice.generate` | session id, snapshot hash | run id | after 3 |
| `photo.moderate` | asset id | moderation event ids | after 3 |
| `photo.interpret` | asset id, model version | question draft id | after 2 |
| `retention.purge` | date, entity | deleted counts | after 1 |
| `deletion.purge` | receipt id, subject, scope | deleted counts, receipt hash | after 3 |
| `calibration.nightly` | date | parameter version | after 1 |

A job row carries `attempts`, `lease_until`, `fencing_token`, `last_error_code`, and
`receipt`. A worker that loses its lease stops writing. A dead-letter job is visible
in the ops console and blocks the dependent surface only where the product says so.

---

## 12. Frontend design

### 12.1 Page types

| Route | Rendering | Purpose |
|---|---|---|
| `/` | SSR | Two doors: class and open |
| `/learn` | SSR + island | Grade and domain picker |
| `/learn/[grade]/[domain]` | SSR | Concept list, public only |
| `/concept/[code]` | SSR | Concept explanation, phenomenon, sample items |
| `/class/[code]` | Client shell | Class join and assignment list |
| `/session/[id]` | Client island | Practice, offline queue, phenomenon player |
| `/result/[id]` | SSR + island | Result, three actions, ask composer |
| `/teach` | Client shell | Classes, assignments, review queue |
| `/studio` | Client shell | Import, candidates, publish, coverage |

Public pages are SSR for SEO and first paint. Session and studio are client islands
that call the API; they do not embed data in the HTML beyond a bootstrap JSON
without answers.

### 12.2 Component boundaries

- `PracticeShell`: session state, navigation, submit.
- `ItemRenderer`: dispatches by item type; never knows the answer key.
- `PhenomenonPlayer`: observe, wonder, explain, transfer.
- `QuestionComposer`: text, photo, feedback, save.
- `ResultView`: concept bands, three actions, insufficient-evidence state.
- `TeacherReview`: queue, rubric, evidence quotes, approve/return.
- `StudioImport`: file, mapping, validation, review.

Each component has a loading, empty, error, and offline state. No component renders
a blank screen on failure.

### 12.3 Accessibility implementation

- A skip link and one `h1` per page.
- Focus moves to the item heading after navigation; a live region announces
  "Câu 3 trên 10".
- All controls have labels; icon buttons have accessible names.
- Color is not the only signal for correct/incorrect; text and icon accompany it.
- Motion respects `prefers-reduced-motion`; no parallax or autoplay.
- Target size at least 44×44 CSS pixels.
- Video has captions and a transcript; images have alt text.
- The photo flow has a non-photo alternative and a keyboard path.

---

## 13. Test obligations

| ID | Test | Level | Evidence |
|---|---|---|---|
| T-01 | Same item resolves through both paths | Integration | Same `item_version_id` from two queries |
| T-02 | Published version is immutable | Database | Update rejected by trigger |
| T-03 | Offline answer resumes without duplicate | Browser + API | One canonical response, both attempts audited |
| T-04 | Two-tab conflict resolves deterministically | Browser | Higher sequence wins, loser retained |
| T-05 | Submit is idempotent | API | Repeated call returns same result id |
| T-06 | Objective scoring needs no model | Integration | Provider stub asserts zero calls |
| T-07 | Rubric low confidence routes to review | Integration | `pending_review` state |
| T-08 | Teacher override supersedes, not mutates | Integration | New score and evidence with `supersedes_id` |
| T-09 | Mastery ignores superseded evidence | Unit + integration | Recomputed value matches golden |
| T-10 | Advice caps at three and cites evidence | Unit | Every action has `evidence_refs` |
| T-11 | Public path excludes internal item | API + DB | `404` and zero rows |
| T-12 | Cross-tenant read is denied | API + DB | `404` for six object types |
| T-13 | Photo EXIF is removed | Integration | Stored object has no GPS/XMP |
| T-14 | Face is not identified | Integration | Output validator rejects identity fields |
| T-15 | Unsafe photo never reaches vision | Integration | Provider stub asserts zero calls |
| T-16 | Rights revocation removes public page | Integration | `410` within cache TTL |
| T-17 | Import errors localize to row and field | Integration | 3 injected errors, 3 findings |
| T-18 | Advice is reproducible | Unit | Same snapshot and policy → same actions |
| T-19 | WCAG critical violations zero | Browser | axe + manual script |
| T-20 | Low-bandwidth fallback completes item | Browser | Throttled media failure, item scored |
| T-21 | Guest evidence survives merge without duplication | Integration | Guest rows superseded, learner rows canonical, no double mastery |
| T-22 | Missing `app.tenant_id` returns zero rows | Database | No cast error, no pooled-connection leak |
| T-23 | Photo consent gate blocks upload and model call | Integration | No object stored, no vision call, text path available |
| T-24 | Unsafe-image escalation follows the safety runbook | Integration | Quarantine, safety event, no learner-facing classifier detail |
| T-25 | Class code alone cannot enumerate a roster | API + DB | Same neutral 404 for wrong code and wrong PIN; no names or class count |
| T-26 | Mechanism is absent from the session payload and requires a claim | API | `422 CLAIM_REQUIRED`; no `mechanism` field in the item JSON |
| T-27 | Strength band hidden below three distinct items | Unit + UI | "Bắt đầu tốt", no mastery band |

---

## 14. Open implementation questions

| Question | Why it is open | Owner | Needed by |
|---|---|---|---|
| Should the practice island use the current vanilla ES modules or a small component runtime? | Reuse versus development speed | Frontend lead | S0 |
| Can the existing `student_submissions` table carry the new session model, or is a parallel table safer? | Migration risk | Backend lead | S0 |
| Which vision provider meets the no-training and Vietnam-region requirements? | Procurement and legal | Platform lead | S4 |
| Is `.edu.vn` obtainable through a partner, and does it change the school contract? | External eligibility | Product lead | Before S1 |
| What is the teacher review SLA that keeps the queue viable? | Operational data absent | Content lead | S1 |
| Does the school require Zalo notifications in the pilot? | Not in the brief | Product lead | S1 |

An open question here is allowed; an open question in a `MUST` requirement is not.
