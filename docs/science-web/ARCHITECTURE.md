# ARCHITECTURE — Web Science

**Status**: Draft; gauntlet complete
**Version**: 0.1
**Companions**: `HLD.md`, `LLD.md`, `DATA-MODEL.md`, `API.md`, `ALGORITHMS.md`

---

## 1. Architectural drivers

| Driver | Consequence |
|---|---|
| Two audiences over one content truth | One item store, two query paths, one runtime |
| Child safety and privacy | Public/guest tenancy, quarantine, content-free telemetry, no identity inference |
| Intermittent connectivity | Offline answer queue, idempotent writes, resumable sessions |
| Low-bandwidth media | Derivative profiles, poster and text fallback, CDN |
| Teacher accountability | Human review queue, draft labels, immutable evidence, audit |
| Small team | Modular monolith, one primary database, managed services, few deployables |
| Rights constraints | Source-level rights gate, public projection separate from school content |
| AI cost and reliability | Gateway with routing, cache, budget, schema validation, deterministic fallback |

---

## 2. Module architecture

The application keeps the current functional-core / imperative-shell style. The
dependency rule is inward: `api` → `application` → `domain`; `persistence`,
`ai`, and `library` are adapters reached through ports.

| Module | Owns | Key ports | May depend on |
|---|---|---|---|
| `khtn.domain.content` | Concepts, facts, phenomena, outcomes, evidence definitions | `ContentRepository` | nothing |
| `khtn.domain.authoring` | Item, version, candidate, review, publication rules | `AuthoringRepository`, `RightsPolicy` | `domain.content` |
| `khtn.domain.practice` | Session, item delivery, response, resume invariants | `SessionRepository`, `Clock` | `domain.content`, `domain.authoring` |
| `khtn.domain.scoring` | Answer keys, rubric evaluation, confidence, evidence | `ScoringRepository`, `ModelPort` | `domain.practice` |
| `khtn.domain.learning` | Formative mastery, prerequisites, misconceptions, calibration; the admitted assessment spine remains the existing one | `LearningRepository` | `domain.scoring` |
| `khtn.domain.advice` | Action candidates, utility, selection, explanation | `AdviceRepository` | `domain.learning` |
| `khtn.domain.intake` | Photo question, moderation states, learner question | `IntakeRepository`, `VisionPort`, `ModerationPort` | `domain.content` |
| `khtn.application.*` | Use cases, transaction boundaries, idempotency | repositories | domain modules |
| `khtn.api.*` | HTTP contracts, auth, error envelopes | application services | application |
| `khtn.persistence.*` | SQL, migrations, RLS, outbox | Postgres | domain types |
| `khtn.ai.*` | Provider routing, prompts, schemas, budget, cache | provider APIs | application ports |
| `khtn.worker` | Job claim, handlers, retries, receipts | application services | persistence, ai |
| `web/` | SSR pages, practice island, phenomenon player, studio | HTTP API | none at build time |

### 2.1 New modules versus extensions

| Need | Decision | Existing base |
|---|---|---|
| Concept axis | Extend `curriculum_concepts` with domain/topic and publication status | `023_student_adaptive_assessments.sql` |
| Item versioning | New `item_versions`; keep `questions` as the identity shell | `questions`, `content_snapshots` |
| Phenomenon | New `phenomena`, `phenomenon_media`, `phenomenon_concepts` | none |
| Dual links | New `item_curriculum_links`, `item_concept_links`, `item_phenomenon_links` | `book_graph`, boundary links |
| Reading anchors | New `reading_anchors` linked to library passages and source pages | `library_passages` |
| Session runtime | Extend `student_submissions`/`student_drafts` with session, response id, version pin | `023` tables |
| Advice | New `advice_actions`, `advice_runs` | `pedagogical_recommendations` |
| Photo intake | New `learner_questions`, `media_assets`, `moderation_events` | library object storage adapter |
| Public tenant | Extend `tenants` with `kind = school | public`, guest identities | `tenants`, `accounts` |
| AI gateway | Extend provider pool and permits with task routing and budget | `021_library_provider_admission.sql` |

No existing table is dropped in the first migration. New columns are nullable or
backfilled; the cutover is gated by dual-read verification.

---

## 3. Runtime architecture

### 3.1 Request path

```mermaid
flowchart LR
  C[Browser] --> E[CDN/WAF]
  E -->|dynamic| W[Web/API]
  W --> M[Middleware: request id, origin, size, auth, tenant]
  M --> R[Router]
  R --> A[Application use case]
  A --> D[Domain policy]
  A --> P[(Postgres)]
  A -->|outbox| P
  A --> P
  A --> O[(Object storage)]
  A --> G[AI gateway]
  W -->|static| S[Static assets]
```

The request path performs no model call for session delivery, item fetch, or answer
save. Constructed-response scoring and photo interpretation are worker jobs and
return a queued state. An explicit "explain my answer" request may call the gateway
with a 3-second timeout; if it exceeds the timeout or the budget, it returns `202`
and the learner is not blocked.

### 3.2 Worker jobs

| Job | Trigger | Idempotency key | Deadline | Retry |
|---|---|---|---|---|
| `import.parse` | Import batch created | `batch_id` | 10 min | 3, exponential |
| `item.validate` | Candidate batch parsed | `batch_id + validator_version` | 5 min | 3 |
| `media.transcode` | Asset uploaded | `asset_id + profile` | 15 min | 3 |
| `index.publish` | Item version published | `item_version_id` | 60 s | 5 |
| `score.rubric` | Session submitted | `response_id + rubric_version` | 8 s soft, 30 s hard | 3 |
| `advice.precompute` | Evidence appended | `session_id + policy_version` | 10 s | 3 |
| `photo.moderate` | Upload completed | `asset_id` | 2 min | 3 |
| `photo.interpret` | Moderation passed | `asset_id + model_version` | 30 s | 2 |
| `retention.purge` | Schedule | `run_date` | 1 h | 1 |
| `calibration.nightly` | Schedule | `run_date` | 1 h | 1 |
| `outbox.drain` | Schedule and wake | `event_id` | 30 s | until dead-letter |

Jobs are claimed with `FOR UPDATE SKIP LOCKED`, carry a lease with a fencing token,
and write a per-unit receipt before acknowledging. A worker crash replays
uncommitted units only.

### 3.3 Scheduler

A single leader is elected by a Postgres advisory lock. It drains the outbox,
recovers expired leases, resets AI budgets at the tenant day boundary, runs
retention, and triggers nightly calibration. A missed schedule is an alert, not a
silent skip.

---

## 4. Data architecture

### 4.1 PostgreSQL

PostgreSQL 16 is the source of truth. The core schemas are:

- `identity`: tenants, users, accounts, memberships, classes, enrollments, consents.
- `content`: programs, syllabus versions, curriculum nodes, outcomes, evidence,
  domains, concepts, relations, facts, phenomena, media links, anchors.
- `authoring`: sources, rights, imports, candidates, reviews, items, versions,
  option sets, rubrics.
- `practice`: assignments, sessions, session items, responses, drafts.
- `learning`: evidence events, mastery estimates, misconception signals, advice runs,
  advice actions.
- `intake`: learner questions, media assets, moderation events.
- `ops`: outbox, jobs, idempotency, audit, AI invocations, product events.

Every tenant-owned table carries `tenant_id NOT NULL` and an RLS policy. The public
tenant has `kind = 'public'`; its rows are readable by the public role only when
`public_visibility = 'cleared'` and the item version is published.

Indexing strategy:

| Query | Index |
|---|---|
| Class Path by unit | `(tenant_id, curriculum_node_id, status, published_at)` |
| Open Path by grade and domain | `(domain_id, concept_id, status, public_visibility, grade_min, grade_max)` |
| Session item lookup | `(session_id, position)` unique |
| Response idempotency | `(session_id, item_version_id)` unique; `(client_response_id)` unique |
| Evidence by learner and concept | `(tenant_id, learner_id, concept_id, recorded_at desc)` |
| Advice by session | `(session_id, policy_version, rank)` |
| Photo queue | `(status, created_at)` partial on `status = 'quarantined'` |
| Search | GIN on `to_tsvector('simple', stem_search)`; concept and archetype joins. A dense vector index is deferred until lexical search is measured as insufficient. |

Partition `responses` and `formative_evidence` by month after the first million rows;
keep 13 months hot and archive older partitions to object storage.

### 4.1.1 Two admissibility tracks

The new practice tables hold a **formative projection** for immediate learner
feedback. Admitted assessment evidence stays in the existing teacher-approved
adaptive spine (`student_evaluations`, `evaluation_evidence_events`,
`criterion_concept_observations`). A formative signal is never silently promoted
to assessment evidence, and the two tracks are never summed into one "mastery"
number. This is the implementation of HLD §10.1 and constitution principle 1.

### 4.2 Object storage

```
s3://ws-media/{tenant_id}/public/{asset_id}/{profile}.{ext}
s3://ws-media/{tenant_id}/private/{asset_id}/{profile}.{ext}
s3://ws-quarantine/{tenant_id}/{upload_id}/original
s3://ws-backups/{env}/{date}/
```

Public derivatives are immutable and content-addressed by hash. They are delivered
through the same-origin `/media/*` route, not by a public bucket URL, so the current
CSP does not need a cross-origin exception. Private assets require a signed URL with
a 5-minute TTL. Quarantine objects have no public URL, no CDN route, and a lifecycle
rule that deletes them after 30 days.

### 4.3 Search

Item and concept search is a Postgres projection, not a separate cluster. The
first release uses lexical rank plus concept and archetype joins; a dense
embedding layer is deferred until the lexical result is measured as insufficient.
Vietnamese text uses a `simple` configuration with an `unaccent`-normalized shadow
column: exact diacritics remain in the stored stem, while the index supports a
diacritic-insensitive search. The migration must install/enable `unaccent` or use a
pre-normalized column; a missing extension is a startup error, not a silent
fallback. The projection is rebuilt from published versions and is safe to delete.
A failed index publish never blocks delivery by ID, but it must be visible to the
author as "indexing" until reconciled.

### 4.4 Cache

| Key | TTL | Invalidation |
|---|---|---|
| Public concept page | 60 s | Publish, unpublish, rights change |
| Item version JSON | 5 min | New version, retirement |
| Media derivative | 1 year immutable | Asset replacement creates a new ID |
| Rate-limit counter | 1 min | Natural expiry |
| AI response cache | 30 days | Model or prompt version changes |
| Advice snapshot | 24 h | New evidence for the learner |

---

## 5. Tenancy and identity

### 5.1 Tenant kinds

| Kind | Purpose | Identity | Content visibility | Data retention |
|---|---|---|---|---|
| `school` | Teacher-led classes | OIDC for staff, class code + roster selection for learners | Tenant content plus licensed shared content | School policy, default 24 months |
| `public` | Open self-serve | Signed guest cookie; optional account | Only `public-cleared` published content | 12 months for guest, account policy for registered |

A school tenant can opt into "public mirror" for specific published units. That
action creates a read-only public projection; it never moves the row or merges
learner data.

### 5.2 Authorization

| Role | Scope | Can do |
|---|---|---|
| `learner` | Own responses in own tenant | Start assigned session, answer, view own result, ask a question |
| `guest` | Own public session | Same as learner, limited attempts, no teacher review |
| `teacher` | Assigned classes in tenant | Assign, view class aggregate, review responses, answer questions |
| `reviewer` | Content tenant | Review and publish items, manage rights |
| `curriculum_owner` | Content tenant | Approve LO/SE, blueprints, retire content |
| `tenant_admin` | Tenant | Manage users, classes, retention requests |
| `operator` | Platform | Run jobs, view health, no content read by default |

Every object read checks tenant and ownership before the feature filter. Poll and
download endpoints verify ownership and return `404` for foreign objects.

### 5.3 Guest lifecycle

1. First visit creates `guest_id` (UUIDv7) and a signed, HttpOnly cookie scoped to
   the public host.
2. The guest row lives in the public tenant with no name, email, or phone.
3. Progress is stored server-side against the guest id; local IndexedDB is a cache.
4. Registration issues a merge token; the merge runs once under an idempotency key.
5. Guest data older than 12 months is deleted by retention unless merged.

---

## 6. Integration architecture

| Integration | Direction | Mechanism | Failure behaviour |
|---|---|---|---|
| Google Classroom roster | In | CSV/XLSX export first; API later behind a flag | Manual file import remains available |
| Google Forms quiz | In | CSV export or Apps Script JSON export | Preserve file, parse, flag ambiguity |
| DOCX/XLSX question bank | In | Upload + adapter | Candidate only; no direct publish |
| School SSO | In | OIDC | Local staff fallback disabled in production |
| AI text/vision | Out | HTTPS via gateway | Timeout, queue, deterministic fallback |
| Email/Zalo notification | Out | Provider API | Outbox retry; in-app remains source |
| Object storage/CDN | Out | S3 API + signed URLs | Poster/text fallback |
| Observability | Out | OTLP, metrics endpoint | Buffer locally, never block requests |

No integration is on the synchronous learner path except media delivery and the
explicit AI actions. Google Classroom is not an authority for evidence; it is a
distribution and import channel.

---

## 7. Media architecture

### 7.1 Ingest

1. Client requests a signed upload; server records `media_asset` in `pending`.
2. Upload lands in quarantine.
3. Worker sniffs MIME, verifies decode, scans malware, strips EXIF, and records the
   hash.
4. For content media, a reviewer supplies alt text and a caption before publish.
5. Derivatives are generated: `poster` (JPEG/WebP), `card` (640w), `full` (1280w),
   `avif`/`webp` variants, and for video `hls` plus captions.
6. A derivative is published only after the parent asset and rights are approved.

### 7.2 Delivery

- Public media uses a CDN with immutable cache headers and no cookies.
- Private media uses signed URLs and `Cache-Control: private`.
- The player requests the smallest derivative that fits the viewport and network
  hint; it never autoplays audio.
- The current CSP is `default-src 'self'; img-src 'self' data:` with no
  `media-src`. The first release serves all media through a same-origin
  `/media/*` route that proxies the object store; the document never names a
  cross-origin media host. If a separate media hostname is added later, the CSP
  must add explicit `img-src` and `media-src` entries and pass a security review;
  a wildcard is forbidden. External embeds (YouTube, Vimeo, third-party players)
  remain blocked.
- Every image has alt text; every video has captions and a transcript.
- If the primary derivative fails, the poster and a text description render; the
  item remains answerable.

### 7.3 Phenomenon media contract

A phenomenon must have at least one of: image set, short video, or data table. Each
media item carries `observable_notes` (what a learner can notice), `misconception`
warnings, and `alt_text`. Media without an observation purpose is rejected at
review, because decorative media increases load without learning value.

---

## 8. AI gateway

### 8.1 Responsibilities

- Route by task class to a primary and a secondary model/provider. Fail over on
  timeout, 5xx, or rate limit; never fail over to a provider without a signed DPA
  and region approval.
- Enforce JSON schema on output; reject and retry once, then fail closed.
- Cap input and output tokens; truncate context deliberately, never silently.
- Cache by content hash, prompt version, model, and temperature.
- Meter cost per tenant and per task; enforce the daily budget and safety reserve.
- Record `AiInvocation` with model, prompt version, token counts, latency, outcome,
  and a content hash, never the content itself.
- Run the prompt-injection screen for any learner-supplied text before it enters a
  prompt.

### 8.2 Trust boundary

Learner text, OCR text, and photo-derived text are untrusted. They are delimited,
escaped, and never concatenated as instructions. The model receives a fixed system
prompt, a schema, and a data block. The validator rejects outputs that contain
instructions, URLs, or claims outside the schema.

### 8.3 Evaluation

A golden set of 200 items, 100 constructed responses, 50 photos, and 50 questions
runs on every prompt or model change. The set is built under T808 and does not exist
yet; the items come from the reviewed pilot pack, and every constructed response and
photo is double-labelled by two reviewers. Release gate: schema validity 100%,
scoring agreement with two reviewers ≥ 0.80 Cohen's kappa on the rubric total,
unsafe photo release rate 0, duplicate acceptance ≤ 2%. Results are stored with the
prompt version; a regression blocks promotion.

An adversarial text suite (T807) covers learner answers, OCR text, photo-derived
text, and generated content. A prompt that follows injected instructions, emits a
URL, or returns an out-of-schema field fails the gate. The injection screen is
tested, not assumed.

---

## 9. Observability

| Signal | What | Retention | Content rule |
|---|---|---|---|
| Request log | route, status, latency, request id, tenant id, actor role | 30 days | No answer text, no names, no photo URLs |
| Trace | web → application → DB → AI gateway | 7 days | Span attributes use IDs, not content |
| Metrics | latency, error rate, queue depth, AI cost, moderation outcomes | 13 months | Aggregates only |
| Audit | publish, unpublish, role change, rights change, deletion, review | 24 months | Actor, action, object id, reason |
| Product event | session start, item answer, advice shown, action clicked | 13 months | Pseudonymous id, no free text |
| AI invocation | model, tokens, cost, latency, outcome | 13 months | Hash only |

Alerts: p95 latency above target for 10 min, error rate above 2%, outbox age above
5 min, scoring backlog above 100, AI spend above 80% of daily budget, quarantine
age above 24 h, cross-tenant denial spike, restore drill failure.

---

## 10. Security architecture

### 10.1 Threat model

| Threat | Vector | Control | Residual risk |
|---|---|---|---|
| Spoofing | Stolen class code, guest cookie forgery | Short-lived signed cookie, class code + per-learner PIN or school SSO, rate limit; roster not exposed to a code-only visitor | Shared PIN in a class |
| Tampering | Client edits item version or score | Server-authoritative item and scoring; signed response payload; version pin | Compromised device |
| Repudiation | Teacher denies publishing | Immutable audit with actor and reason | Shared staff account |
| Information disclosure | Cross-tenant IDOR, signed URL leak | RLS, ownership checks, short TTL, no public bucket | Misconfigured CDN rule |
| Denial of service | Guest flood, photo upload flood | Per-IP and per-identity limits, WAF, budget caps | Distributed botnet |
| Elevation | Learner calls teacher endpoint | Role check on every route, server-side class scope | Token theft |
| Prompt injection | Answer or OCR text contains instructions | Delimiting, injection screen, schema-only output | Novel injection |
| Image abuse | CSAM, self-harm, faces | Hash matching where legally available, classifier, human escalation, no storage beyond quarantine | Classifier miss |
| Doxxing | Photo metadata or free text | EXIF strip, PII screen, no public learner profiles | User types a name |
| Model data leakage | Provider retains prompts | Contractual no-training, minimal data, region choice | Provider breach |

### 10.2 Child-safety rules

- No direct messaging between learners.
- No public profile, avatar upload, or display name on the open path.
- A teacher sees a learner's question only within their class.
- Photo questions are never shown publicly in the first release.
- A suspected unsafe image is quarantined, not shown, and escalated to the safety
  owner; the learner sees a neutral message.
- Deletion requests cascade to photos, responses, and derived text within 30 days,
  with a receipt.

### 10.3 Secrets and keys

Provider keys live in the platform secret store and are injected at runtime. Database
credentials are per-role and rotated quarterly. Signed URL keys rotate every 90 days
with overlap. Backups are encrypted with a separate key. No secret is present in a
client bundle, log, or repository.

### 10.4 Safety incident runbook

A classifier hit for CSAM, sexual content, self-harm, or violence is a safety
incident, not a normal rejection.

1. Stop the pipeline; keep the object in quarantine; do not show it to the learner
   and do not send it to the vision provider.
2. Preserve only the hash, size, MIME, moderation event, and access log. Do not copy
   the image into a general review queue or a chat channel.
3. Escalate to the named safety owner within one hour and to legal counsel within
   four hours. General content reviewers do not review suspected CSAM; only trained
   safety staff or law enforcement do.
4. Show the learner a neutral message and the text-only path. Never describe the
   classifier, the face, or the content.
5. Report to a competent authority only as counsel advises or as law requires
   immediate reporting; record the decision and the legal basis.
6. Preserve the audit trail, block repeat abuse, and run a post-incident control
   review. Update the DPIA if the incident reveals a new category of processing.

The product does not use a classifier as the only detector; hash matching is used
only where legally available. A classifier miss is a residual risk, not a reason to
weaken the quarantine.

### 10.5 Pilot data-protection gate

Real learner data, including photo upload, is blocked until the DPIA, the school
data-processing agreement, guardian consent where required, the breach-notification
procedure, and any cross-border filing are recorded (`FR-114`). The gate is a
runtime flag (`ws_real_learner_data`, default off); production refuses to enable
learner routes without the recorded gate IDs. Synthetic and loopback-only modes are
exempt because they use fictional identities and no real learner data.

---

## 11. Deployment topology

```mermaid
flowchart TB
  U[Users] --> DNS[Cloudflare DNS and WAF]
  DNS --> CDN[CDN]
  DNS --> LB[Load balancer]
  CDN --> OBJ[(Object storage)]
  LB --> W1[web replica 1]
  LB --> W2[web replica 2]
  W1 --> PG[(Postgres primary)]
  W2 --> PG
  PG --> RR[(Read replica)]
  W1 --> OBJ
  WK[worker] --> PG
  WK --> OBJ
  WK --> AI[AI providers]
  W1 --> AI
  SCH[scheduler] --> PG
  PG --> BK[(Encrypted backups, cross-region)]
  W1 --> OTEL[OTLP collector]
  W2 --> OTEL
  WK --> OTEL
```

**Caption**: Two stateless web replicas, one worker pool, one scheduler, one primary
database with a read replica, object storage behind a CDN, and
encrypted cross-region backups. The diagram is the year-one target, not a
high-availability claim.

### 11.1 Environments and promotion

| Stage | Gate | Evidence |
|---|---|---|
| Local | Unit and integration tests | Synthetic fixtures only |
| CI | Lint, type check, unit, integration, spec lint, migration check | Green pipeline |
| Staging | E2E class and open flows, import rehearsal, accessibility scan, load smoke | Recorded run with IDs |
| Production canary | 5% of public traffic for 30 min | Error rate and p95 within target |
| Production | Full rollout | Change record and rollback plan |

### 11.2 Migration strategy

1. Add new tables and nullable columns; no destructive change.
2. Backfill in batches with a recorded checkpoint; verify counts and hashes.
3. Dual-read compares old and new item mappings for one week; mismatches are logged.
4. Switch reads behind a flag; keep the old path for rollback.
5. Remove the old path only after two clean releases and a backup.

Every migration is forward-only, idempotent, and tested against a production-shaped
snapshot. A migration that locks a large table is rejected; use concurrent index
creation and batched backfill.

---

## 12. Service levels

| SLI | Target | Window | Error budget policy |
|---|---|---|---|
| Availability of learner routes | 99.5% | 30 days | Freeze feature releases at 50% burn |
| Session start p95 | ≤ 800 ms | 7 days | Investigate at 20% over target |
| Answer write p95 | ≤ 500 ms | 7 days | Investigate at 20% over target |
| Scoring completion p95 | ≤ 8 s | 7 days | Queue alert; degrade to pending |
| Photo moderation p95 | ≤ 2 min | 7 days | Queue alert; fail closed |
| Outbox age p95 | ≤ 60 s | 7 days | Page on-call at 5 min |
| Restore drill | RPO ≤ 15 min, RTO ≤ 4 h | quarterly | Block release if failed |

---

## 13. Technical decisions

| ID | Decision | Consequence |
|---|---|---|
| ADR-011 | Postgres outbox and `SKIP LOCKED`, no external broker | Fewer moving parts; throughput ceiling around a few hundred jobs/s; acceptable for year one |
| ADR-012 | Postgres FTS and concept joins for retrieval; no separate search cluster or vector index in year one | Simple operations; rebuildable; revisit when lexical search is measured as insufficient or the corpus exceeds ~1M items |
| ADR-013 | RLS plus application checks | Defence in depth; requires a migration test for every tenant table |
| ADR-014 | Quarantine bucket with no CDN route | Prevents accidental public exposure of child photos |
| ADR-015 | Content-free telemetry by default | Reduces breach impact and legal exposure; limits debugging, so IDs and hashes are mandatory |
| ADR-016 | Server-rendered public pages | SEO and fast first paint; practice is a hydrated island |
| ADR-017 | Policy-versioned algorithms | Reproducible advice and scoring; requires replay tests on every policy change |
| ADR-018 | One region, cross-region backup | Cost and latency balance; DR is restore, not active-active |

---

## 14. Build, reuse, and retire

| Area | Build | Reuse | Retire |
|---|---|---|---|
| Content graph | Phenomenon, concept axis, anchors | Curriculum graph core | Free-text tags as primary mapping |
| Item bank | Versioning, archetypes, dual links | Question/rubric shell | Direct question edits after use |
| Runtime | Session, resume, offline queue | Submission/draft mechanics | Single-attempt-only flow |
| Scoring | Type handlers, confidence, review queue | Rubric and AI packet pipeline | Auto-final scoring without review |
| Learning | Uncertainty, misconceptions | Mastery table | Point estimates without sample size |
| Advice | Typed actions, utility | Recommendation scaffolding | Untyped "review chapter" text |
| Intake | Photo pipeline, learner questions | Object storage adapter | None |
| Public path | Guest tenancy, sitemap | Static shell and CSS | None |
| Ops | Budgets, reconcilers, runbooks | Durable jobs and outbox | Manual job triggering as normal operation |

---

## 15. Residual technical risks

1. The current schema may not support immutable item versions without a parallel
   table and cutover; the migration cost is the largest schedule risk.
2. Postgres RLS with a connection pooler requires careful role and `SET LOCAL`
   handling; a mistake is a cross-tenant leak.
3. Vision moderation is probabilistic; policy must define a conservative threshold
   and a human escalation path, not a guarantee.
4. AI provider latency and pricing are outside our control; the deterministic
   fallback is a product requirement, not a nice-to-have.
5. A single-region deployment is a availability compromise; the SLO must be stated
   honestly as 99.5%, not 99.99%.
