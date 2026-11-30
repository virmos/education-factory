# HLD — Web Science High-Level Design

**Status**: Draft; gauntlet complete
**Version**: 0.1
**Companions**: `ARCHITECTURE.md`, `LLD.md`, `ALGORITHMS.md`, `DATA-MODEL.md`,
`UX-FLOWS.md`, `CONTENT-PIPELINE.md`
**Current-system evidence**: `01-current-system-review.md`

---

## 1. Design thesis

The brief appears to ask for two products: a book-following classroom tool and an
open, textbook-independent practice site. Building two would duplicate content,
scoring, and evidence, and would guarantee drift.

This design builds **one content graph, two navigation paths, and one practice
runtime**:

- **One content graph.** Facts, concepts, phenomena, learning outcomes, success
  evidence, items, media, and reading anchors are stored once with typed links.
- **Two paths.** The **Class Path** traverses curriculum nodes (program → grade →
  unit → outcome → evidence). The **Open Path** traverses domain nodes (domain →
  topic → concept → phenomenon). Both resolve to the same published item versions.
- **One runtime.** The same session engine, renderer, scoring, evidence ledger, and
  advice engine serve both. The differences are admission, visibility, assignment,
  and teacher oversight, not code paths.
- **Three actions.** Every result ends in at most three concrete next actions:
  **re-read** a verified anchor, **extend** with a transfer task, or **ask** a
  question (optionally from a photo).

The product is formative. It produces evidence for teaching and self-direction; it
does not certify grades or rank children.

---

## 2. Actors and jobs

| Actor | Job to be done | Success looks like | Surface |
|---|---|---|---|
| Class learner (pilot Grade 4; corpus Grades 1–5) | Practise the current unit and understand what to do next | Finishes a 10-minute set, sees one weak concept and one next action, can ask a question | `/class/:code`, `/session/:id` |
| Open learner | Practise a chosen domain at the right level without a class | Completes a short diagnostic, gets a concept map and a next action | `/learn`, `/session/:id` |
| Teacher | Assign, review, and see class misconceptions | Publishes an assignment in under 5 minutes; reviews flagged responses in one queue | `/teach`, `/teach/review` |
| Content reviewer | Turn sources and AI drafts into publishable items | Imports 20 rows, fixes only flagged errors, publishes with provenance | `/studio/import`, `/studio/review` |
| Curriculum owner | Keep outcomes, evidence, and blueprint coverage coherent | Sees coverage by outcome × archetype and approves LO/SE changes | `/studio/curriculum` |
| School admin | Manage classes, teachers, and data requests | Adds a class and a teacher without support tickets | `/admin` |
| Guardian (later) | Understand and control a child's data | Requests export or deletion; sees what is stored | `/privacy/request` |
| Platform operator | Keep the service safe, affordable, and recoverable | Meets SLOs, catches abuse, restores from backup | Ops console |

The first release serves class learners, open learners, teachers, and content
reviewers. Guardian self-service is a documented later slice; the deletion path is
manual-with-receipt in the first release.

---

## 3. Quality attributes

| ID | Scenario | Target | Verification |
|---|---|---|---|
| QA-01 | Learner opens a 10-item session on 4G | Session interactive p95 ≤ 1.5 s; item fetch p95 ≤ 300 ms | Synthetic load + RUM |
| QA-02 | Learner submits an objective answer | Response acknowledged p95 ≤ 500 ms | Load test at 150 rps |
| QA-03 | Constructed response needs model scoring | Feedback p95 ≤ 8 s, or `202` pending within 1 s | Provider-latency fixture |
| QA-04 | Network drops mid-session | No lost answer; resume within 60 s of reconnect | Two-tab and offline browser test |
| QA-05 | Photo contains GPS and a face | No GPS stored; no identity output; moderation event exists | Adversarial upload suite |
| QA-06 | Rights revoked for a public source | Public page, search, and sitemap removed within 60 s cache TTL and 1 day fully | Revocation drill |
| QA-07 | Primary database fails | Read-only concept browsing and queued answers; no data loss | Failover drill |
| QA-08 | AI budget exhausted | Deterministic scoring continues; generation stops with a clear state | Budget cap test |
| QA-09 | Screen-reader learner completes a phenomenon item | All controls named; media alternatives present; no keyboard trap | Manual script + axe |
| QA-10 | School tenant attempts cross-tenant access | `404` for foreign objects; zero rows returned | Authorization matrix test |
| QA-11 | Content team imports 200 rows | ≥ 90% auto-mapped; every error has a row and field | Import benchmark |
| QA-12 | Operator restores after region loss | RPO ≤ 15 min; RTO ≤ 4 h | Restore drill |
| QA-13 | A phenomenon image or video loads under the current CSP | No cross-origin block; poster/text fallback renders if blocked | Browser console plus throttled-network test |

The targets are `[target]`, not measured. The pilot must record the measured value
before any of them is quoted externally.

---

## 4. System context

```mermaid
flowchart LR
  L[Class learner] -->|HTTPS| W[Web Science]
  O[Open learner] -->|HTTPS| W
  T[Teacher] -->|HTTPS| W
  R[Content reviewer] -->|HTTPS| W
  A[School admin] -->|HTTPS| W
  W -->|roster and assignment import| G[Google Classroom or file export]
  W -->|media delivery| C[CDN and object storage]
  W -->|text, vision, moderation| M[AI providers]
  W -->|email or Zalo notification| N[Notification provider]
  W -->|backup and metrics| P[Ops and observability]
```

**Caption**: The product is a single web application with four external dependency
classes: identity/roster import, media delivery, AI inference, and operations. No
external system is authoritative for learner evidence.

---

## 5. Containers

```mermaid
flowchart TB
  subgraph Client
    B[Browser PWA]
    IDB[(IndexedDB answer queue)]
    B --- IDB
  end

  subgraph Edge
    CDN[CDN and WAF]
    LB[Load balancer and TLS]
  end

  subgraph Application
    WEB[FastAPI web and API]
    WORK[Worker: import, scoring, media, moderation, advice]
    SCHED[Scheduler and reconcilers]
    AIG[AI gateway module]
  end

  subgraph Data
    PG[(PostgreSQL 16 primary and replica)]
    OBJ[(Object storage: media and quarantine)]
  end

  B --> CDN --> LB --> WEB
  WEB --> PG
  WEB --> OBJ
  WEB --> AIG
  AIG --> M[Model providers]
  WEB -->|outbox| PG
  WORK -->|claim jobs| PG
  WORK --> AIG
  WORK --> OBJ
  SCHED --> PG
  SCHED --> WORK
  PG -->|replica reads for analytics| WEB
```

**Caption**: A modular monolith with one web deployable, one worker deployable, and
one scheduler. No model call is on the session-start, item-fetch, or answer-save
path. Constructed-response scoring and photo interpretation are worker jobs; the
learner receives `202` and polls. An explicit "explain my answer" request may call
the gateway with a 3-second timeout and otherwise returns `202`. The first release
deliberately adds no Redis and no separate search cluster: rate-limit counters,
idempotency, and search live in PostgreSQL, matching the current runtime.

### 5.1 Why a modular monolith

The current repository already runs a FastAPI monolith with an outbox and worker.
The first release's load (20k MAU, peak 150 rps) fits a single primary database and
a small worker pool. Splitting into services now would add network failure modes,
distributed tracing burden, and deployment overhead without a measured bottleneck.
The module boundaries below are enforced in code and reviewed as if they were
services, so extraction remains possible.

### 5.2 Deployables

| Deployable | Responsibility | Scaling unit | Reuse from current system |
|---|---|---|---|
| `web` | HTML, API, auth, session start, answer write, advice read | Stateless, 2+ replicas | `src/khtn/main.py`, `api/`, `domain/` |
| `worker` | Import, generation, scoring, media transcode, moderation, index publish, advice precompute | Queue-depth based, 1–4 replicas | `src/khtn/worker.py`, `application/*_worker.py` |
| `scheduler` | Outbox drain, lease recovery, retention, budget reset, nightly calibration | Single leader with lease | Existing durable jobs and reconcilers |
| `postgres` | Source of truth | Vertical + read replica | Existing schema and migrations |
| `object-storage` | Media originals, derivatives, quarantine | Managed service | Existing S3 abstraction for library objects |

---

## 6. Bounded contexts

| Context | Owns | Does not own | Key aggregates |
|---|---|---|---|
| Identity and tenancy | Tenant, user, account, membership, class, enrollment, consent | Content, evidence | `Tenant`, `User`, `Class`, `Enrollment` |
| Content graph | Facts, concepts, phenomena, outcomes, evidence definitions, anchors, media links | Learner state | `Concept`, `Phenomenon`, `LearningOutcome` |
| Authoring and ingestion | Sources, rights, imports, candidates, review, publication, versions | Delivery | `SourceDocument`, `ItemCandidate`, `ItemVersion` |
| Practice runtime | Sessions, item delivery, answers, resume | Scoring truth | `PracticeSession`, `Response` |
| Scoring | Deterministic keys, rubrics, model drafts, review, evidence events | Mastery display | `Score`, `EvidenceEvent` |
| Learner model | Mastery, misconceptions, calibration | Content | `MasteryEstimate`, `MisconceptionSignal` |
| Advice | Action candidates, utility, selection, explanation | Delivery | `AdviceAction` |
| Question intake | Photo quarantine, moderation, observations, learner questions, teacher answers | Grading | `LearnerQuestion`, `ModerationEvent` |
| AI gateway | Provider routing, prompts, schemas, budgets, cache, evaluation | Domain decisions | `AiInvocation` |
| Operations | Outbox, jobs, audit, telemetry, retention | Product content | `OutboxEvent`, `AuditEvent` |

Cross-context rule: a context may read another's published snapshot but must not
write another's tables. The practice runtime calls the scoring application service;
it never inserts evidence directly.

---

## 7. Domain model at a glance

```mermaid
erDiagram
  TENANT ||--o{ USER : contains
  TENANT ||--o{ CLASS : contains
  CLASS ||--o{ ENROLLMENT : has
  USER ||--o{ ENROLLMENT : joins

  PROGRAM ||--o{ SYLLABUS_VERSION : versions
  SYLLABUS_VERSION ||--o{ CURRICULUM_NODE : contains
  CURRICULUM_NODE ||--o{ LEARNING_OUTCOME : states
  LEARNING_OUTCOME ||--o{ SUCCESS_EVIDENCE : evidenced_by

  DOMAIN ||--o{ CONCEPT : contains
  CONCEPT ||--o{ CONCEPT_RELATION : relates
  PHENOMENON ||--o{ PHENOMENON_MEDIA : shows
  PHENOMENON }o--o{ CONCEPT : illustrates
  FACT }o--o{ CONCEPT : supports

  ITEM ||--o{ ITEM_VERSION : versions
  ITEM_VERSION }o--o{ CURRICULUM_NODE : aligned_to
  ITEM_VERSION }o--o{ CONCEPT : assesses
  ITEM_VERSION }o--o{ PHENOMENON : uses
  ITEM_VERSION ||--o{ READING_ANCHOR : supported_by

  ASSIGNMENT ||--o{ ASSIGNMENT_ITEM : pins
  ASSIGNMENT_ITEM }o--|| ITEM_VERSION : references
  PRACTICE_SESSION ||--o{ RESPONSE : records
  RESPONSE ||--o{ EVIDENCE_EVENT : yields
  EVIDENCE_EVENT }o--o{ CONCEPT : updates
  MASTERY_ESTIMATE }o--|| CONCEPT : estimates
  ADVICE_ACTION }o--|| EVIDENCE_EVENT : cites

  LEARNER_QUESTION }o--o{ CONCEPT : asks_about
  LEARNER_QUESTION ||--o{ MODERATION_EVENT : screened_by
```

**Caption**: The graph separates the curriculum axis, the concept axis, the
phenomenon layer, and the evidence ledger. An item version is the only unit that
can be delivered; a concept is the only unit that can be mastered.

### 7.1 The four question groups as one item model

| Brief group | Primary archetype | Typical item types | Scoring | Evidence produced |
|---|---|---|---|---|
| Concept check | `CONCEPT_CHECK` | Single choice, classify, matching, definition apply | Deterministic | Concept mastery |
| Phenomenon recognition | `PHENOMENON_RECOGNITION` | Observe and select, hotspot, sequence, odd-one-out | Deterministic | Observation accuracy |
| Research practice | `RESEARCH_PRACTICE` | Design an investigation, choose measurement, interpret table/graph, control variables | Deterministic + rubric | Inquiry skill profile |
| Phenomenon explanation | `PHENOMENON_EXPLANATION` | CER, short response, predict-and-justify, transfer | Rubric + model draft + review | Explanation quality |

`CONCEPT_CHECK` is not "recall only". It includes applying a definition to a new
case. `PHENOMENON_RECOGNITION` is not "name the picture"; it requires selecting the
observable that matters. The archetype is the primary demand, not the format.

---

## 8. End-to-end flows

### 8.1 Class Path session

```mermaid
sequenceDiagram
  participant L as Learner
  participant W as Web/API
  participant P as Postgres
  participant S as Scoring
  participant A as Advice

  L->>W: Open class code, start assignment
  W->>P: Resolve class, enrollment, assignment, pinned versions
  P-->>W: Items and media descriptors
  W-->>L: Session shell and first item
  loop Each item
    L->>W: Save answer with client response id
    W->>P: Insert response if new, return existing if replay
    W-->>L: Saved state
  end
  L->>W: Submit session
  W->>P: Freeze snapshot, enqueue scoring in same transaction
  W-->>L: 202 with result id
  S->>P: Score objective deterministically, rubric items as drafts
  S->>P: Append evidence events
  A->>P: Compute advice from evidence snapshot
  L->>W: Poll or receive result
  W-->>L: Result, three actions, ask prompt
```

**Caption**: The learner never waits for model inference to finish a session.
Objective scoring and advice are synchronous or near-synchronous; rubric scoring is
queued and review-aware.

### 8.2 Open Path diagnostic

1. Visitor chooses grade and domain; no account required.
2. Server creates a public-tenant guest session with a signed cookie and a
   rate-limit bucket.
3. The diagnostic selects 8–12 public-cleared items across target concepts using
   A3 and A8. Items may carry a phenomenon context; the full observe/explain player
   begins only after the learner selects a concept, so the diagnostic is not a
   forced tutorial.
4. Answers update mastery as in the Class Path, but no teacher review exists; rubric
   items show "AI draft, not teacher-reviewed".
5. The result offers a concept map, three actions, and an optional account merge.
6. If the visitor registers, A15 merges evidence once and marks superseded events.

### 8.3 Authoring and import

```mermaid
flowchart LR
  S[Source: DOCX, XLSX, CSV, Form, scan] --> R[Rights check]
  R --> I[Import batch and parser]
  I --> C[Item candidates with source spans]
  C --> V[Validators: answer, mapping, duplicate, reading level, media, rights]
  V -->|block| F[Fix queue]
  V -->|pass or warn| Q[Reviewer queue]
  Q -->|approve| P[Published item version]
  Q -->|reject| X[Rejected with reason]
  P --> X1[Search and concept index]
  P --> X2[Class Path availability]
  P --> X3[Open Path only if public-cleared]
```

**Caption**: Nothing reaches a learner without a named reviewer and a rights status.
The source span and hash survive into the published version.

### 8.4 Photo question

```mermaid
sequenceDiagram
  participant L as Learner
  participant W as Web/API
  participant Q as Quarantine
  participant M as Moderation/vision
  participant T as Teacher

  L->>W: Request upload URL with size and type
  W-->>L: Signed quarantine URL
  L->>Q: Upload image
  L->>W: Complete upload
  W->>Q: Sniff, strip EXIF, scan, moderate
  alt unsafe or no science concept
    W-->>L: Safe rejection and guidance
  else acceptable
    W->>M: Interpret sanitized derivative
    M-->>W: Observations, concepts, candidate questions
    W-->>L: Three editable questions and confidence
    L->>W: Save chosen question
    W->>T: Queue for optional answer
  end
```

**Caption**: The raw image never reaches the vision provider; a sanitized derivative
does. Identity inference is forbidden by contract and validator.

---

## 9. How the pedagogy becomes product behaviour

| Brief principle | Product mechanism | Evidence it produces | Failure if omitted |
|---|---|---|---|
| Facts → concepts | Fact cards linked to concept attributes; classification and definition-application items; concept map | Concept mastery, attribute confusion | Recall-only quiz |
| Concepts → phenomena → understanding | Anchor phenomenon per concept; observe → explain → transfer sequence; CER scaffold | Explanation quality, transfer success | Media decoration |
| Experimental reasoning | Investigation-design items: choose variable, measurement, sample, data table, inference | Inquiry skill profile per strand | "Method" memorization |
| Scientific statement-making | CER rubric: claim, evidence, reasoning, precision; compare-two-statements item | Criterion-level evidence | Ungraded paragraph |
| Question-asking from phenomena | Notice/wonder board; question-quality feedback; photo question | Question sophistication, curiosity log | Text box with no coaching |
| Personalised advice | Weakest concept → re-read anchor, extension, ask | Action completion, next-session choice | Generic "review chapter" |

The phenomenon object is the unit that makes the middle row real. It is not a media
attachment to an item; it is a first-class entity with an observable, a hidden
mechanism, a misconception set, and media.

The four archetypes are the **scored** cognitive demands. L0 observation and L6
question-asking are **skill strands**: they produce unscored formative feedback and
a skill log, not a mastery observation. A question-formulation activity is stored
as an item version with `scoring_mode = UNSCORED_FORMATIVE` and a feedback rubric;
it is never admitted as evidence. This keeps the six-level progression complete
without inventing a fifth archetype or forcing a key onto an open question.

---

## 10. Consistency, transactions, and evidence

- **Writes** that change learner state and enqueue work share one transaction and
  one outbox row.
- **Responses** are idempotent by `(session_id, item_version_id)` for canonical
  answers and by client `response_id` for retries.
- **Evidence** is append-only. A correction is a new event with `supersedes_id`;
  mastery recomputation ignores superseded events.
- **Item versions** are immutable after first delivery. Edits create a new version;
  assignments pin the delivered version.
- **Advice** reads a frozen evidence snapshot and a policy version; it is
  reproducible and expires after 24 hours.
- **Read models** for teacher dashboards are projections; they may lag and must show
  a freshness timestamp.

### 10.1 Two admissibility tracks

The current platform admits learner evidence only after teacher approval. Web
Science keeps that rule and separates two tracks:

| Track | Source | Audience | Admission rule | Stored as |
|---|---|---|---|---|
| **Practice signal** | Formative session, self-directed or class practice | Learner (own progress) and teacher (class aggregate, explicitly labelled practice signal) | Immediate; no teacher approval; never a grade or school record | Derived formative projection over the practice ledger |
| **Assessment evidence** | Summative assignment, teacher review | Teacher reports, school records | Existing teacher-approval / strict auto-approval rule | Existing adaptive assessment spine |

A practice signal may raise or lower the learner's "what to try next" estimate and
may appear in a teacher's class aggregate, but it must never be presented as an
assessment result, a grade, or a claim about the school record. A summative response
is routed through review and, once admitted, may update the assessment spine. The
two tracks share items and scoring code; they do not share an admissibility claim.

The teacher's class view is an aggregate of practice signals: concept bands,
completion, and misconception hypotheses, labelled "Tín hiệu luyện tập — không phải
điểm". It never ranks children. A per-learner drill-down is a deliberate, audited
action and carries the same label. A teacher cannot promote a formative signal to
the assessment spine; a summative submission is a separate act with its own
snapshot and review.

This avoids a third **admitted** evidence spine. `learning.formative_evidence` is a
separately labelled formative ledger; `learning.formative_mastery` is its derived
projection. Admitted evidence continues to live in the existing
`evaluation_evidence_events` and `criterion_concept_observations` structures.

---

## 11. Capacity model

Assumptions `[assumption]`: 20,000 monthly active learners in year one, 2,000 daily
active, 8 sessions per learner per month, 10 items per session, 5% of sessions
include a photo, 20% of items require model scoring.

| Dimension | Calculation | Year-one estimate |
|---|---|---|
| Sessions per month | 20,000 × 8 | 160,000 |
| Responses per month | 160,000 × 10 | 1,600,000 |
| Peak sessions per minute | 2,000 DAU × 20% in peak hour / 60 | ~7 |
| Peak requests per second | session + item + save + poll | 150 |
| Response storage per month | 1.6M × 1.5 KB | 2.4 GB |
| Evidence storage per month | 1.6M × 0.5 KB | 0.8 GB |
| Photo originals live | 160,000 × 5% × 1.5 MB × 30/30 | 12 GB |
| Media library | 5,000 items × 2 assets × 400 KB | 4 GB |
| AI scoring calls | 1.6M × 20% | 320,000 |
| Vision calls | 160,000 × 5% | 8,000 |
| Postgres size, year one | responses + evidence + indexes | ≤ 60 GB |
| Object storage, year one | media + photos + backups | ≤ 300 GB |

A single 4 vCPU / 16 GB application node and a 4 vCPU / 16 GB Postgres primary with
one replica are sufficient for this load with headroom. The design targets 5×
headroom before horizontal scaling is required. These are planning numbers, not
benchmarks.

---

## 12. Failure model and degraded behaviour

| Failure | Learner sees | System behaviour | Recovery |
|---|---|---|---|
| AI provider down | "Being checked" or basic feedback | Deterministic scoring continues; queue retries; generation paused | Auto-retry with backoff; operator alert at 15 min |
| Scoring worker backlog | Pending result, session complete | Backlog metric; prioritise assessment over generation | Add worker replica; drain |
| Primary database down | Read-only concept pages; answers queued locally | Fail writes; do not pretend success | Failover to replica; reconcile queued answers |
| Media CDN down | Poster or text fallback | Item stays completable; incident recorded | CDN retry; purge and re-publish |
| Object storage down | Photo upload disabled; existing media cached | Fail closed for new uploads | Restore bucket access |
| Rate-limit store slow | Slightly slower request admission | Postgres counter contention; bounded wait | Add index or partition; no learner data lost || Rights revocation | Public page `410`; class continues | Cache purge; search removal | Operator confirms takedown |
| Budget exhausted | Generation and photo interpretation unavailable | Deterministic paths continue; clear message | Reset at tenant day boundary |
| Outbox stuck | Eventual actions delayed | Reconciler drains; duplicate-safe | Alert and replay |

The system never shows a "submitted" or "graded" state that is not persisted.

---

## 13. Security and privacy zones

| Zone | Contents | Controls |
|---|---|---|
| Public edge | CDN, WAF, TLS | Rate limiting, bot defence, no learner content cached publicly |
| Application | Web/API, workers | OIDC for staff, signed guest cookie, CSRF/origin checks, RBAC |
| Data | Postgres, object storage | Encryption at rest, RLS by tenant, least-privilege roles, PITR |
| Quarantine | Uploaded photos | No public URL, 30-day retention, malware scan, EXIF strip, restricted reader role |
| AI boundary | Prompts and provider calls | Data minimisation, no names or identifiers, schema-constrained output, budget, audit |
| Operations | Logs, metrics, backups | No content or PII, access review, retention, incident runbook |

The public tenant and school tenants share the application but not data. A public
item is a read-only projection of a published version that passed the rights gate.
A school item never becomes public by default.

---

## 14. Deployment

| Environment | Purpose | Data | Who can access |
|---|---|---|---|
| Local | Development and synthetic tests | Synthetic only | Engineers |
| Staging | Release candidate, import rehearsals | Synthetic or consented pilot data | Engineers + content lead |
| Production | School pilot and public path | Real learner data under consent | Authorized staff, audited |
| DR | Restore target | Encrypted backups | Operators only |

The first release runs in one Vietnamese region with a cross-region backup bucket.
The public site and the class site share the application but use separate hostnames
and tenant resolution: `app.chamhoctomo.vn` for class, `www.chamhoctomo.vn`
for open. A `.edu.vn` hostname, if obtained, becomes an alias for the class tenant
and does not change the architecture.

---

## 15. Architecture decisions

| ID | Decision | Alternatives | Rationale | Reopen trigger |
|---|---|---|---|---|
| ADR-001 | Modular monolith, not microservices | Service per context | Load fits one primary; current codebase is a monolith; team is small | A context needs independent scaling or a different compliance boundary |
| ADR-002 | Postgres as source of truth, search as projection | Separate search cluster | Item volume is small; transactional consistency matters more | Search p95 or corpus size exceeds Postgres capability |
| ADR-003 | One item row, join tables for both axes | Two banks, duplicated items | Prevents drift; one evidence stream | A licensing constraint forbids shared items |
| ADR-004 | Guest public tenant, optional account | Account required | Removes friction for open learners | Abuse or safety requires identity |
| ADR-005 | Server-rendered content pages + JS practice island | Full SPA | SEO for concept pages; fast first paint; reuses current static stack | Interaction complexity exceeds the island model |
| ADR-006 | AI as draft, never authority | Auto-publish, auto-grade | Child safety, legal risk, pedagogical accountability | A validated, audited model meets the review threshold |
| ADR-007 | Immutable evidence with supersedes | Mutable scores | Auditability and replay | None foreseen |
| ADR-008 | Object storage + CDN for media | Database blobs | Cost and delivery performance | Small corpus where DB blobs simplify operations |
| ADR-009 | Vietnamese-first UI, English science terms | Bilingual UI | Matches the classroom language | A bilingual school contract requires full English |
| ADR-010 | No gamified rank or leaderboard | XP, streaks, leagues | Avoids coercion and comparison; protects assessment validity | A controlled study shows benefit without distortion |

---

## 16. Risks

| Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|
| Content rights block public launch | High | High | Rights register, internal-only default, takedown, licensed alternatives | Product + legal |
| AI generates pedagogically weak items | High | Medium | Blueprint, validators, reviewer queue, golden set, rejection metrics | Content lead |
| Teachers do not trust automated feedback | Medium | High | Draft labels, criterion evidence, easy override, review SLA | Product |
| Public path attracts abuse | Medium | Medium | Rate limits, guest caps, moderation, budget guard | Platform |
| Low-bandwidth learners cannot use media | Medium | High | Text fallback, poster, low-bitrate derivative, offline queue | Frontend |
| Mastery looks precise but is not | High | High | Insufficient-evidence state, CI, no percentage under 3 distinct items | Learning eng |
| Scope expands into LMS replacement | High | High | Non-goals, phase gates, explicit integration boundary | Product |
| Small team cannot operate the surface | Medium | High | Single deployable, managed services, runbooks, SLO alerts | Platform |
| Copyrighted scans enter the public index | Medium | High | Rights gate before publish, source hash, audit | Content ops |

---

## 17. Delivery slices

| Slice | Outcome | Includes | Exit evidence |
|---|---|---|---|
| S0 — Foundation | One item, two indexes, one session | Content graph migration, item versioning, class and open session shell, objective scoring, evidence ledger | E3 on a synthetic class and a guest |
| S1 — Class Path | Teacher assigns, learner completes, teacher sees gaps | Assignment, pinned versions, resume, result, class heatmap, misconception hypothesis | E3 with 2 classes × 30 learners synthetic |
| S2 — Advice | Results become re-read, extend, ask | Reading anchors, advice engine, concept cards, question composer (text only) | E3; every action traceable |
| S3 — Open Path | Public diagnostic and domain browse | Public tenant, guest sessions, diagnostic, sitemap, rights-cleared subset | E3; anonymous completion + merge |
| S4 — Phenomena | Media-rich phenomenon player | Phenomenon entities, media derivatives, observe/explain/transfer templates, captions | E3; WCAG AA and low-bandwidth fallback |
| S5 — Photo questions | Safe photo intake and coaching | Quarantine, moderation, vision, question feedback, teacher answer queue | E3; adversarial upload suite |
| S6 — Authoring at scale | Import and AI generation with review | DOCX/XLSX/Form adapters, blueprint, validators, review queue, coverage report | E3; 200-row import benchmark |

S0 and S1 are the minimum classroom value. S3 is the minimum evidence for the
"one web, two populations" claim. S5 is the highest-risk slice and must not ship
before S4's media and moderation foundations.

---

## 18. What is reused

| Capability | Current asset | Reuse decision |
|---|---|---|
| Tenancy and auth | `tenants`, `users`, `classes`, `enrollments`, OIDC | Extend with public tenant and guest identity |
| Item bank | `questions`, `question_rubrics`, `content_snapshots` | Extend with item versions, archetypes, phenomenon links |
| Curriculum graph | `curriculum_concepts`, `curriculum_prerequisites`, boundary graph tables | Reuse for concept axis; add curriculum/book axis |
| Practice runtime | `assignments`, `student_submissions`, `student_drafts` | Add a new practice session layer; leave the one-attempt assessment spine intact and link summative work explicitly |
| Scoring | `student_evaluations`, AI scoring packets, rubric policy | Reuse; add deterministic item-type handlers and review states |
| Mastery | `student_mastery_states` and the adaptive assessment projections | Do not create a third store; add a derived formative projection and reuse the admitted spine for summative evidence |
| Evidence | `evidence_events`, revisions, dependencies | Reuse as the ledger |
| Library/import | library documents, imports, durable jobs | Reuse for source ingestion and storage |
| AI gateway | provider pool, permits, usage records | Reuse for routing, budget, and audit |
| Outbox/jobs | durable jobs, outbox, reconcilers | Reuse |
| UI shell | static HTML/JS, workspace CSS | Reuse; add public pages, phenomenon player, photo flow |

The detailed gap list and file evidence are in `01-current-system-review.md`. The
current system does not have: a textbook-independent concept axis with published
visibility, phenomenon as a first-class entity, photo intake, learner question
objects, public guest tenancy, or an advice engine that emits typed actions.

---

## 19. Open assumptions that can invalidate this HLD

1. The existing item and evidence tables can be extended without a destructive
   migration. If not, the migration becomes a parallel schema with dual-write and a
   cutover plan.
2. The rights position permits at least a synthetic/public subset. If no content is
   public-cleared, S3 ships with original open-licensed items only.
3. The pilot has reliable enough connectivity for a 10-item session; if not, the
   offline queue becomes P1, not P2.
4. Teachers accept draft AI feedback with review, rather than demanding fully
   automatic grading. If not, the product narrows to objective items first.
5. A small team can operate one region and one primary database. If not, the
   deployment model changes before S3.
