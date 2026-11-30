# Feature Specification: Web Science Practice Platform

**Feature Branch**: `010-science-practice-web`

**Created**: 2026-11-21

**Status**: Draft; gauntlet complete (conditional pass)

**Input**: User description: "Access the Web Sci Google Doc; review the current system; design one web that serves both Science Dimensions book-following students and open domain/grade learners, with a question bank, phenomenon-based practice, personalised advice (re-read, extend, ask with a photo), and defensible assessment."

## Four-axis contract (mandatory)

| Axis | This feature's answer |
|---|---|
| Domain | Primary: **content authoring and item bank**, **student assessment runtime**, **scoring**, **knowledge-gap diagnosis**, **remediation**. Overlaps: **authorization/RBAC**, **async workers**, **data model**, **UI interaction**, **security/privacy**, **curriculum graph**. Canonical sources: `docs/system-design/01`, `02`, `03`, `04`, `07`, `08`; `specs/001`, `003`, `004`, `009`. |
| When to use which | **CT-01 new feature-pack** for the dual-path practice product, with **CT-03 domain-rule** changes to the item/concept/mastery model, **CT-05 API** for new contracts, **CT-06 UI** for the two entry modes and phenomenon player, **CT-07 async** for import, AI generation, photo moderation, and scoring queues, and **CT-08 RBAC** for the public/class boundary. |
| Checklist | `.specify/memory/constitution.md`; `docs/agent-memory/document-writing-checklist.md`; `docs/standards/spec-tightness-parity.md`; `docs/standards/spec-lint.md`; new-feature-pack admission when implementation starts. |
| Measurement | Evidence level **E3 (runtime-observed on the named surface)** for the P1 slices; closure conjunction per `docs/standards/measurement-rubrics.md` §7. A documents-only pass is **E1** and cannot close this feature. Learning-efficacy claims require a separate study and are outside this feature. |

This specification is a **Draft architecture contract**, not evidence that the
product exists. It authorizes design and synthetic implementation only.

## User Scenarios & Testing

### User Story 1 — A class-following learner practises the current book unit (Priority: P1)

A Grade 4 learner opens the web on a phone, signs in with a class code, sees the
unit their teacher assigned, answers a short practice set that mixes concept
checks and phenomenon explanation, and receives a result that names one thing to
re-read and one thing to try next. The learner can resume after losing the network.

**Why this priority**: This is the teacher's existing workflow and the fastest path
to real classroom value. It also exercises the full content-to-evidence loop.

**Independent Test**: Seed one school tenant, one class, one published unit with
six items across at least three archetypes, and one learner. Complete the session
online, then repeat with the network disabled after the second item. Both runs
produce one immutable response set and one advice card.

**Acceptance Scenarios**:

1. **Given** a published assignment for unit `SD-G4-U5` and a learner with no
   mastery history, **When** the learner starts the assignment, **Then** the
   session contains exactly the assigned item versions, shows the unit and book
   reference, and records `started_at` once.
2. **Given** a learner has answered item 2 and the connection drops, **When** the
   learner answers item 3 and reloads the page, **Then** items 1–3 are present with
   their saved answers and no duplicate response exists.
3. **Given** the learner finishes all items, **When** the result is computed,
   **Then** the result shows per-concept status, one reading anchor, one extension
   action, and the prompt "What would you like to ask?" — with no numeric grade,
   rank, or public comparison.
4. **Given** an item is published but its media asset fails to load, **When** the
   learner opens it, **Then** the item renders its text fallback, the session
   remains completable, and the incident is recorded.

### User Story 2 — An open learner practises by domain and grade (Priority: P1)

A learner who does not follow the book opens the public site, chooses Grade 4 →
Life Science → Interactions in Ecosystems, takes a short diagnostic, and gets a
sequence of practice items that adapts to what they already know. No class, teacher,
or school account is required.

**Why this priority**: It proves the "one web, two populations" claim and the
textbook-independent index. Without it, the product is only a classroom tool.

**Independent Test**: In a clean browser with no account, select a grade and
domain, complete the diagnostic, and verify that the next item changes according
to the previous responses and that the concept map reflects the chosen domain, not
a book unit.

**Acceptance Scenarios**:

1. **Given** an anonymous visitor, **When** they choose Grade 4 and a domain,
   **Then** the diagnostic presents 8–12 items drawn only from published,
   public-cleared items mapped to that grade and domain.
2. **Given** the visitor answers three items correctly on one concept and one
   incorrectly on a prerequisite, **When** the next item is selected, **Then** the
   prerequisite concept is preferred and the reason is recorded in the session
   trace.
3. **Given** the visitor creates an account after practising anonymously, **When**
   they confirm the merge, **Then** their responses and mastery estimates transfer
   once, with no duplicate evidence and no overwrite of newer account data.
4. **Given** a concept has fewer than three distinct item observations, **When**
   the result is shown, **Then** the concept is labelled "chưa đủ dữ liệu" and no
   mastery percentage is displayed.
5. **Given** a concept has a published phenomenon and the learner starts practice
   from the concept map, **When** the first screen renders, **Then** it shows the
   observe prompt and media alternatives before any scored item; the mechanism is
   not revealed.

### User Story 3 — Results become three specific next actions (Priority: P2)

After practice, the learner receives at most three actions: re-read a specific
book or concept anchor, extend with a transfer task, or ask a new question. Each
action states why it was chosen and how long it should take.

**Why this priority**: This is the teacher's core personalization request. It turns
scores into learning behaviour without inventing a grade.

**Independent Test**: Given a synthetic response set with one strong concept, one
weak concept, and one misconception, the advice engine returns exactly one re-read,
one extension, and one ask action, each traceable to evidence.

**Acceptance Scenarios**:

1. **Given** mastery 0.82 on concept A and 0.31 on concept B, **When** advice is
   generated, **Then** the re-read action targets B's prerequisite anchor, not A.
2. **Given** no reading anchor exists for the weakest concept, **When** advice is
   generated, **Then** the action becomes a concept card with an explicit
   "no book page available" note and the extension action is still offered.
3. **Given** the learner has already completed the same extension task, **When**
   advice is regenerated, **Then** a different task or a "you have tried this"
   state is returned, not a duplicate.

### User Story 4 — A learner asks a question from a photo (Priority: P2)

A learner photographs a leaf, a circuit, or a kitchen phenomenon and asks "what is
the essence of this?" The system screens the image, returns non-identifying
observations and three candidate scientific questions, and lets the learner refine
and save one. A teacher may answer it later.

**Why this priority**: It is the brief's most distinctive learning behaviour and
the highest safety risk. It must be designed before it is built.

**Independent Test**: Upload a synthetic image with a face and a location EXIF tag.
The face is not identified, EXIF is absent server-side, the image is quarantined,
and the learner sees a safe rejection or a cropped, non-identifying derivative.

**Acceptance Scenarios**:

1. **Given** a JPEG under the size limit with GPS EXIF, **When** it is uploaded,
   **Then** the stored object has no GPS metadata and the response contains no
   location.
2. **Given** an image containing a person's face, **When** it is screened, **Then**
   the system rejects the image without cropping or identifying it, records a
   moderation event, and offers the text-only path.
3. **Given** a valid leaf photo, **When** interpretation completes, **Then** the
   learner sees observations, a confidence label, and three questions, each
   editable, and no answer is presented as a teacher judgement.

### User Story 5 — A teacher imports and reviews a question set (Priority: P3)

A teacher uploads a Word export from NotebookLM or an XLSX grid, maps columns,
sees validation errors, fixes them, and submits candidates for review. Published
items become available to the assigned class and, if rights-cleared, to the open
path.

**Why this priority**: It removes the manual re-keying that created the current
bank, but it depends on the content model and review surfaces.

**Independent Test**: Import a 20-row XLSX with three deliberate errors (missing
answer, unknown outcome code, duplicate stem). The preview shows exactly three
errors, publishes the other 17 only after review, and records the source hash.

**Acceptance Scenarios**:

1. **Given** a Word file with numbered questions and an answer key, **When** the
   import runs, **Then** each question becomes a candidate with a preserved source
   span and no candidate is published automatically.
2. **Given** a candidate with a duplicate stem hash in the tenant, **When** review
   opens, **Then** the duplicate is flagged with a link to the existing item and
   cannot be published without an explicit override.
3. **Given** an item is published, **When** its source rights are marked
   `internal-only`, **Then** it is excluded from the open path and public search.

### Edge Cases & Failure Scenarios

- **EC-001 (Transport Boundary)**: An answer is submitted with a missing
  `session_id`, a malformed item version, or a body over 64 KB. The API MUST return
  `400` with a field-level error envelope; it MUST NOT create a response row.
- **EC-002 (Temporal Isolation)**: An item is edited after an assignment is
  published. The assignment MUST continue to serve the pinned item version, and
  historical evidence MUST resolve to that version, not the edited one.
- **EC-003 (Cascade Reset)**: A concept mapping is removed from a published item.
  The item MUST become `MAPPING_INCOMPLETE` and MUST NOT be selected by either path
  until a replacement mapping is published; existing evidence remains readable.
- **EC-004 (Query Semantics)**: Filtering the open path by grade and domain MUST
  filter in the database on published, public-cleared, currently effective
  mappings. Post-fetch filtering is forbidden.
- **EC-005 (Async Ownership/IDOR)**: A learner from tenant A requests the status of
  a photo-question job owned by tenant B or another learner. The API MUST return
  `404`, not `403` with existence details, and MUST log the attempt without content.
- **EC-006 (Guest Merge)**: An anonymous learner merges into an account that
  already has newer evidence for the same item. The merge MUST keep both immutable
  evidence events, mark the older one as superseded for mastery calculation, and
  MUST NOT delete either.
- **EC-007 (AI Unavailable)**: The scoring provider times out. The response MUST be
  persisted, marked `PENDING_REVIEW`, and shown as "being checked"; the learner
  MUST be able to leave and return without resubmitting.
- **EC-008 (Rights Revocation)**: A source's rights status changes to `revoked`.
  Public visibility MUST be removed within 60 seconds; class assignments already
  delivered MAY finish, and the incident MUST be recorded.

## Input Contract

| Declaration | Required content |
|---|---|
| Population / required-parent facts | A **learner** is either an enrolled member of an active class in an active school tenant or a guest/public account in the public tenant. A **session item** requires a published item version, at least one active concept mapping, a response contract, and — for the Class Path — an active assignment containing that item version. Resolution precedence: pinned assignment version > published current version > retired version for historical read only. |
| Units | Mastery is a probability in `[0,1]` stored to four decimals; display is a band, never a percentage below three distinct item observations. Item difficulty is a logit `b` in `[-4,4]`; raw score is points, not a percentage, until the blueprint total is known. Durations are seconds; media limits are bytes. |
| Temporal window | Sessions use the learner's tenant timezone (default `Asia/Ho_Chi_Minh`). Assignment windows are half-open `[start_at, due_at)`. Evidence is append-only with `occurred_at` from the client and `recorded_at` from the server; mastery uses `recorded_at` and excludes superseded events. |

### State dictionary

One state per cause for session-item availability. A state named after an effect is
not permitted.

| State | Cause | Applicable? | Rendering + action | Nearest control |
|---|---|---|---|---|
| `AVAILABLE` | Published version, active mapping, learner eligible, media ready or text fallback present | yes | Item renders; answer controls enabled | New session, fresh item |
| `NOT_PUBLISHED` | Item is draft, candidate, or in review | no | Not shown in either path; teacher sees it in Studio only | Published sibling |
| `RIGHTS_BLOCKED` | Rights record is `internal-only` or `unverified` for the requested path | no | Excluded from open path; class path only if internal use is cleared | Rights-cleared item |
| `MAPPING_INCOMPLETE` | No active concept mapping or no active curriculum link for the requested path | no | Excluded from selection; authoring warning | Fully mapped item |
| `MEDIA_DEGRADED` | Primary media missing, transcode failed, or CDN error | yes | Poster/text fallback; completable; incident recorded | Item with ready media |
| `RETIRED` | Item version retired after use | no for new sessions | Historical evidence renders read-only with a retired badge | Active version |
| `SESSION_EXPIRED` | Session past its idle or absolute deadline | yes | Read-only summary; "start again" creates a new session | Active session |
| `OFFLINE_QUEUED` | Client has the item locally and the network is unavailable | yes | Answer saved locally; sync badge; no false "submitted" state | Online session |

**Conformance check**: `RIGHTS_BLOCKED` (a policy decision) and `MAPPING_INCOMPLETE`
(a data defect) are separate causes and must not collapse into "unavailable".

## Requirements

### Functional Requirements

**Content graph and dual index**

- **FR-001**: The system MUST store each item once and link it to zero or more
  curriculum nodes (program, syllabus version, grade, unit, chapter) and one or
  more concepts (domain, topic, concept), with effective-date windows.
- **FR-002**: The system MUST expose a Class Path query (curriculum node → learning
  outcome → success evidence → published items) and an Open Path query (grade →
  domain → concept → published items) over the same item rows.
- **FR-003**: The system MUST reject publication of an item with no learning
  outcome link, no concept link, or no response contract. A `SCORED` item MUST also
  have an answer key or scoring rubric. An `UNSCORED_FORMATIVE` item MUST have a
  feedback rubric and MUST be excluded from mastery and evidence.
- **FR-004**: The system MUST version items immutably; an edit after first use MUST
  create a new version and MUST NOT mutate the version referenced by historical
  evidence.
- **FR-005**: The system MUST store facts, concepts, phenomena, learning outcomes,
  success evidence, reading anchors, and items as distinct entities with typed
  relationships, not as free-text tags.
- **FR-006**: The system MUST tag every item with exactly one primary cognitive
  archetype from: `CONCEPT_CHECK`, `PHENOMENON_RECOGNITION`,
  `RESEARCH_PRACTICE`, `PHENOMENON_EXPLANATION`, plus zero or more skill tags.
- **FR-007**: The system MUST support at least these item types: single-choice,
  multiple-response, true/false cluster, matching, ordering, numeric with unit,
  short constructed response, CER-structured response, image hotspot, table
  completion, and question-formulation (`UNSCORED_FORMATIVE`).
- **FR-008**: The system MUST record a rights status per source document and
  derive public visibility from it; default MUST be `internal-only`.

**Practice runtime**

- **FR-020**: The system MUST create a practice session with a stable identifier,
  an explicit intent (`CLASS_ASSIGNMENT`, `OPEN_DIAGNOSTIC`, `OPEN_TOPIC`,
  `REVIEW`), and a deterministic item-selection policy recorded in the session.
- **FR-021**: The system MUST persist each answer locally before sending it and
  MUST retry idempotently with a client-generated response identifier.
- **FR-022**: The system MUST allow a learner to resume a session after reload,
  process restart, or network loss without duplicate responses.
- **FR-023**: The system MUST enforce one response per `(session_id, item_version_id)`
  and return the existing response on identical retry.
- **FR-024**: The system MUST NOT show a numeric grade, rank, percentile, or public
  comparison in the learner result surface.
- **FR-025**: The system MUST display the concept-level status with an explicit
  insufficient-evidence state when fewer than three distinct item observations exist.
- **FR-026**: The system MUST allow a teacher to pin an item version to an
  assignment and MUST serve that version for the life of the assignment.
- **FR-027**: The system MUST degrade to a text/poster fallback when media cannot
  load and MUST keep the item completable.
- **FR-028**: The system MUST withhold a phenomenon's mechanism and model answer
  from the session payload until the learner records a non-empty explanation claim.

**Scoring and evidence**

- **FR-030**: The system MUST score objective item types deterministically on the
  server and MUST NOT require a model call.
- **FR-031**: The system MUST score constructed responses against a versioned
  rubric and MUST return criterion-level evidence, a confidence value, and a
  `review_required` flag.
- **FR-032**: The system MUST route every summative response, and any constructed
  response below the 0.92 admission confidence with the existing two flags, to
  teacher review before the result is treated as assessment evidence. A 0.75 score
  is only a review-priority flag; it never admits evidence.
- **FR-033**: The system MUST append an immutable evidence event for every scored
  response, including item version, concept weights, rubric version, scorer type,
  and model/prompt version when applicable. Formative events are written to the
  formative projection; summative events are written through the existing admitted
  assessment spine.
- **FR-034**: The system MUST make scoring idempotent per response and MUST NOT
  double-count a response in mastery after a retry.
- **FR-035**: The system MUST expose a re-score action that appends a new evidence
  event with a supersedes link; it MUST NOT mutate the original.
- **FR-036**: The system MUST distinguish **practice signals** from **assessment
  evidence**. A practice signal MAY update the learner-facing formative estimate
  and a teacher class aggregate labelled "practice signal" immediately; it MUST NOT
  be admitted to the teacher-approved assessment spine, reported as a grade or
  school record, or used for a summative claim until the existing admission rule is
  satisfied.
- **FR-037**: The system MUST reuse the existing adaptive assessment evidence spine
  for admitted evidence and MUST NOT create a third **admitted** mastery store. The
  formative ledger is separate, and every formative result and event carries
  `track = FORMATIVE`.

**Personalised advice**

- **FR-040**: The system MUST produce at most three advice actions per result:
  `RE_READ`, `EXTEND`, `ASK`, ordered by expected utility and deduplicated.
- **FR-041**: Each action MUST state the evidence that triggered it, the target
  concept, the expected duration, and a fallback when the primary resource is
  unavailable.
- **FR-042**: The `RE_READ` action MUST resolve to a specific reading anchor
  (book/edition/page range or concept card) or explicitly state that none exists.
- **FR-043**: The `EXTEND` action MUST NOT repeat an item or task the learner has
  already completed; if no alternative exists, the system MUST return a
  "you have tried this" state.
- **FR-044**: The `ASK` action MUST open the question composer, optionally with a
  photo, and MUST NOT require a correct answer to proceed.
- **FR-045**: The advice engine MUST be deterministic for the same evidence
  snapshot and policy version, and MUST record its inputs and chosen actions.
- **FR-046**: The system MUST record unscored skill observations (observation
  notes and question-formulation feedback) separately from mastery evidence and
  MUST NOT use them to compute a concept mastery estimate.

**Photo questions**

- **FR-055**: The system MUST accept JPEG, PNG, WebP, and HEIC-derived JPEG under
  10 MB, strip EXIF/GPS on the server, and store the original only in a quarantine
  bucket with a 30-day maximum retention.
- **FR-056**: The system MUST run MIME sniffing, malware scanning, decode checks,
  and image moderation before any model call.
- **FR-057**: The system MUST NOT perform face identification, emotion inference,
  age estimation, or identity matching on learner uploads. In the first release it
  MUST reject any image with a detectable face; cropping is out of scope until a
  DPIA and a human review process exist.
- **FR-058**: The system MUST return non-identifying observations, a confidence
  label, and three editable candidate questions; it MUST label them as AI-generated
  and not teacher-reviewed.
- **FR-059**: The system MUST let the learner save, edit, or discard the question
  and MUST record consent for any teacher or public visibility.
- **FR-060**: The system MUST rate-limit photo uploads per identity and per IP and
  MUST enforce a per-tenant daily AI budget with a fail-closed state. The public
  tenant MUST also cap one guest at 1% and one IP at 10% of the daily budget so a
  single actor cannot exhaust the open path.
- **FR-061**: The system MUST check an active photo-processing consent, and
  guardian consent where required by law or school policy, before accepting a
  learner upload. If consent is absent, the photo path is disabled and the text
  path remains. A school deployment MUST also have a recorded data-processing
  agreement.

**Authoring, import, and review**

- **FR-070**: The system MUST import DOCX, XLSX, CSV, and Google Forms exports
  through adapters that preserve source spans and a content hash.
- **FR-071**: The system MUST create candidates, never published items, from an
  import or an AI generation run.
- **FR-072**: The system MUST validate candidates for answer correctness,
  curriculum alignment, concept alignment, duplicate stems, reading level,
  distractor rationale, media alt text, and rights before review.
- **FR-073**: The system MUST require a named human reviewer to publish and MUST
  record reviewer, timestamp, decision, and reason.
- **FR-074**: The system MUST derive learning outcomes and success evidence from a
  syllabus version and require curriculum-owner approval before use in generation.
- **FR-075**: The system MUST generate a blueprint matrix (outcome × archetype ×
  difficulty × phenomenon) and report uncovered cells before generating items.
- **FR-076**: The system MUST support retirement without deletion and MUST keep
  historical evidence readable.

**Teacher and class surfaces**

- **FR-090**: A teacher MUST be able to assign a published unit or a custom
  selection to a class, with a due date and a maximum attempt count.
- **FR-091**: A teacher MUST see class-level concept status, common misconception
  signals, and completion state, with drill-down to a learner only within their
  tenant and class.
- **FR-092**: A teacher MUST be able to review, edit, and return a constructed
  response; the learner MUST see the teacher's comment and the rubric criterion.
- **FR-093**: A teacher MUST be able to answer a learner's photo question or mark
  it "not a science question" with a reason.

**Access, tenancy, and public path**

- **FR-100**: The system MUST isolate every school tenant by `tenant_id` in the
  database, object storage path, cache key, and authorization check.
- **FR-101**: The system MUST allow an anonymous public session without creating a
  school tenant record and MUST rate-limit it.
- **FR-102**: The system MUST merge an anonymous session into an account at most
  once, idempotently, without deleting evidence.
- **FR-103**: The system MUST expose only `public-cleared`, published items on the
  open path; it MUST exclude internal-only content from search, sitemap, and API.
- **FR-104**: The system MUST provide a rights-holder takedown path that unpublishes
  content within one operational day.
- **FR-105**: The class join flow MUST NOT expose the class roster to a person who
  only knows the class code. A learner MUST prove membership with a per-learner PIN
  or school SSO before the roster, assignments, or learner names are shown.

**Accessibility, language, and privacy**

- **FR-110**: Every learner surface MUST meet WCAG 2.2 AA and MUST be operable by
  keyboard and screen reader, including the phenomenon player and photo flow.
- **FR-111**: The system MUST render Vietnamese as the primary language with
  correct `lang` attributes and MUST preserve English scientific terms as marked
  spans.
- **FR-112**: The system MUST NOT place learner names, answers, photos, or free
  text in logs, analytics events, or error messages.
- **FR-113**: The system MUST provide a deletion request path for learner data and
  MUST complete it within the stated retention window.
- **FR-114**: The system MUST block real learner data, including photo upload, until
  a DPIA, a school data-processing agreement, guardian consent where required, and
  a breach-notification procedure are recorded. The block MUST be a runtime gate,
  not a policy note.

### Edge & Reliability Requirements

- **ER-001 (Frozen Inputs)**: Scoring, advice, and import workers MUST read a
  frozen snapshot captured at submission, never live mutable content.
- **ER-002 (Idempotent Retries)**: Identical `Idempotency-Key` requests MUST return
  the existing result; divergent payloads with the same key MUST return `409`.
- **ER-003 (Durable Receipts)**: Each async job MUST commit a per-unit receipt;
  replay MUST skip committed units.
- **ER-004 (Transactional Publication)**: Every enqueue MUST be written to the
  outbox in the same transaction as the state change.
- **ER-005 (Offline Integrity)**: A locally saved answer MUST carry a client
  timestamp and a monotonic sequence; the server MUST resolve conflicts per item
  by last-writer-wins with version fencing and MUST retain the losing attempt in
  the audit record.

### Non-Functional Requirements

- **NFR-001 (Performance)**: Item fetch p95 ≤ 300 ms and answer submit p95 ≤ 500 ms
  at 150 req/s, excluding model inference. Session start p95 ≤ 800 ms.
- **NFR-002 (AI latency)**: Constructed-response feedback p95 ≤ 8 s; if exceeded,
  the response returns `202` with a review-pending state and the learner is not
  blocked.
- **NFR-003 (Availability)**: 99.5% monthly for the P1 slices; read-only degraded
  mode when the primary database is unavailable.
- **NFR-004 (Offline)**: A session MUST remain completable for at least 30 minutes
  offline after the items are loaded, and MUST sync within 60 s of reconnect.
- **NFR-005 (Accessibility)**: Zero critical or serious axe-core violations on the
  five P1 surfaces; manual keyboard and screen-reader script passes.
- **NFR-006 (Privacy)**: No learner PII in logs; photo originals inaccessible
  without a signed URL; EXIF removed before storage outside quarantine.
- **NFR-007 (Cost)**: AI cost per active learner per month ≤ a configured budget;
  generation and scoring MUST cache by content hash and model version.
- **NFR-008 (Observability)**: Every session, response, scoring job, advice
  decision, upload, and moderation event MUST be traceable by correlation ID
  without content.
- **NFR-009 (Compatibility)**: Current and previous major versions of Chrome,
  Safari, Firefox, and Samsung Internet on Android 10+ and iOS 15+.
- **NFR-010 (Localization)**: All user-facing strings externalized; Vietnamese
  default; no concatenated sentence fragments that break translation.

### Architectural & Domain Decisions

- **D-001**: One item row, many mappings. Curriculum and concept navigation are
  joins, not duplicate banks.
- **D-002**: Practice is formative; summative status is an explicit assignment
  property, never inferred from the item.
- **D-003**: Mastery is per concept, not per item or per book unit; items contribute
  through a Q-matrix with weights.
- **D-004**: The class path pins item versions; the open path serves the current
  published version.
- **D-005**: AI output is a candidate or a draft; deterministic scoring and human
  review own consequential decisions.
- **D-006**: The public tenant is a first-class tenant with its own rate limits,
  content visibility, and retention, not an unauthenticated bypass.
- **D-007**: Media is addressed by asset ID and derivative profile, never by a
  mutable original path.
- **D-008**: Every recommendation is reproducible from an evidence snapshot and a
  policy version.
- **D-009**: Formative practice and summative assessment are separate admission
  tracks. Immediate learner feedback and a teacher's class aggregate may read
  practice signals, but the teacher view is explicitly labelled "practice signal"
  and never a grade. Summative reporting reads only admitted assessment evidence.
  The two tracks share items and scoring code but never share an admissibility
  claim.

### Key Entities

- **Tenant**: school or public boundary; owns users, content visibility, policy.
- **Program / SyllabusVersion / CurriculumNode**: the book-aligned axis.
- **LearningOutcome / SuccessEvidence**: observable outcomes and their evidence.
- **Domain / Concept / ConceptRelation**: the textbook-independent axis.
- **Fact / Phenomenon / PhenomenonMedia**: the explanatory layer.
- **Item / ItemVersion / ResponseContract / Rubric**: the atomic practice unit.
- **ItemCurriculumLink / ItemConceptLink / ItemPhenomenonLink**: dual-axis joins.
- **ReadingAnchor**: specific source location supporting a concept.
- **SourceDocument / RightsRecord / ImportBatch / ItemCandidate / ReviewEvent**:
  provenance and publication control.
- **Assignment / PracticeSession / SessionItem / Response / EvidenceEvent**:
  delivery and immutable evidence.
- **MasteryEstimate / MisconceptionSignal / AdviceAction / SkillObservation**: the
  learner model, with unscored skills kept separate from mastery.
- **LearnerQuestion / MediaAsset / ModerationEvent**: photo-question flow.
- **AiInvocation / OutboxEvent / AuditEvent**: cost, reliability, and audit.

## Failure Timelines & Distributed Lifecycle Invariants

| Timeline ID | Trigger & Sequence | Observable Outcome | Retained State | Recovery Owner | Deadline | Nearest Control |
|---|---|---|---|---|---|---|
| **TL-01** | **Scoring provider times out**: response commits, enqueue succeeds, worker call exceeds 8 s | Learner sees "being checked"; result is partial; `202` semantics | Response row, outbox intent, pending scoring job | Scoring reconciler | Retry at 30 s, 2 min, 10 min; dead-letter at 30 min | Provider timeout fixture; assert no duplicate evidence and a review-pending state |
| **TL-02** | **Photo upload succeeds, moderation dies**: object is in quarantine, worker crashes | Learner sees "checking your photo"; no model call | Quarantine object, job row, moderation receipt | Moderation reconciler | 10 min retry; delete after 30 days | Kill worker after upload; assert no vision call and quarantine cleanup |
| **TL-03** | **Offline submit conflict**: two tabs save different answers for the same item | One answer wins by version fence; the other is retained as superseded | Both attempts in audit, one canonical response | Client sync + server conflict resolver | On reconnect, ≤ 60 s | Two-tab test; assert exactly one canonical response and no lost audit |
| **TL-04** | **Publish partially fails**: item version commits, search index publish fails | Item readable by direct ID but absent from search; author sees "indexing" | Published row, outbox index intent | Index reconciler | 60 s | Mock index failure; assert search catches up and no duplicate document |
| **TL-05** | **Media transcode fails**: original uploaded, derivative job fails | Item serves poster/text fallback; author sees an error | Original, failed job, fallback flag | Media worker | 15 min retry; manual re-run | Corrupt media fixture; assert item stays completable |
| **TL-06** | **Rights revoked mid-flight**: public item becomes `revoked` | Public page returns `410`; class assignment continues | Rights event, audit record, unpublish receipt | Rights operator + cache invalidator | 60 s cache; 1 day full takedown | Revoke in test; assert search/sitemap/API removal |

## Exact Constants & Response Contracts Inventory

| Constant | Value | Surface | Failure behavior |
|---|---|---|---|
| Mastery display minimum | 3 distinct items per concept | Result, teacher dashboard | Show `INSUFFICIENT_EVIDENCE`, no percentage |
| Mastery clamp | `[0.02, 0.98]` | Model | Clamp and record |
| Diagnostic length | 8–12 items; at most 3 target concepts; 3 items per target concept | Open path | If fewer available, shorten and disclose |
| Practice session cap | 20 items | Both paths | Stop and offer reflection |
| Rubric review-priority flag | 0.75 | Formative scoring | Below → prioritise review; above is still a draft, never admitted |
| Assessment auto-admission confidence | 0.92, existing two flags, default off | Summative scoring | Below or flag mismatch → teacher review |
| Photo max size | 10 MB | Upload | `413` with limit in message |
| Photo retention (original) | 30 days | Quarantine | Hard delete job |
| Upload rate limit | 5 per learner per hour; 20 per IP per hour for public guests; 120 per school IP per hour for enrolled learners | Upload | `429` with `Retry-After` |
| AI budget | Per tenant per day, configured | AI gateway | `503 AI_BUDGET_EXHAUSTED`, deterministic fallback |
| Session idle timeout | 30 min | Runtime | `SESSION_EXPIRED`, read-only summary |
| Idempotency retention | 72 h | All async APIs | `410` after expiry |

## Success Criteria

- **SC-001 (Q5, Q6)**: A single published item is reachable through both the book
  unit and the domain/grade path with no duplicated content row; automated test
  proves both joins resolve to the same `item_id`.
- **SC-002 (Q4)**: Every completed session produces at least one evidence-grounded
  advice action, and no action lacks a target or a reason.
- **SC-003 (Q8, Q9)**: Every phenomenon item has an observation prompt, an
  explanation scaffold, and a question prompt, validated by schema and reviewer.
- **SC-004 (Q3)**: A syllabus version yields approved LO/SE records and a blueprint
  with a coverage report; uncovered cells are enumerated, not hidden.
- **SC-005 (Q2)**: A 20-row DOCX/XLSX import preserves source spans and produces
  candidates with zero manual re-keying.
- **SC-006 (Q11)**: Photo upload with EXIF GPS and a face produces no GPS in stored
  metadata, no identity output, and a recorded moderation event.
- **SC-007 (Q6)**: An anonymous visitor completes the open diagnostic and receives
  advice without a school account or teacher.
- **SC-008 (Q12)**: P1 slices pass E3 runtime evidence in a synthetic environment;
  no learning-efficacy claim is made.
- **SC-009 (Q1)**: The chosen domain and deployment topology are recorded, and the
  public/class hostnames resolve to the same application with tenant routing.
- **SC-010 (Q7)**: All four question groups map to a declared archetype, authoring
  validator, and scoring path; an item with an unmapped archetype cannot publish.

## Non-Goals

- No high-stakes exam delivery, proctoring, or official grade certification.
- No social feed, leaderboard, direct messaging, or public learner profile.
- No face, emotion, age, or identity inference from photos.
- No automatic publication of AI-generated content.
- No claim of improved learning outcomes without a controlled study.
- No native mobile app in the first release.
- No full replacement of Google Classroom or the school gradebook.
- No ingestion of copyrighted content for public distribution without a recorded
  rights decision.
