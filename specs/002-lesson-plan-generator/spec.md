# Feature Specification: Multi-Domain Lesson Plan Generator

**Feature Branch**: `master` (existing checkout; feature directory `002-lesson-plan-generator`)

**Created**: 2026-09-09

**Status**: Implementation-Ready design; product evaluators and external qualification pending

**Input**: Teacher-authored KHTN lesson drafts combining verified curriculum, Science of Learning, classroom logistics and three-tier differentiation; CV 5512 preview, editing, review, teaching aids, DOCX/PDF and feature 001 assessment linkage.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Generate and review a usable lesson draft (Priority: P1)

A subject teacher selects a concept; PRE resolves the verified active classroom profile, recommends a feasible framework/activity pattern/grouping and displays two concise reasons. The teacher can use three Equipment/Room/Class Pace chips, then generate a Vietnamese draft with objectives, materials and executable activities. Manual45/5E and90/Gagné paths remain compatible. A subject head independently reviews the same revision. The classroom practitioner can read an execution sheet without converting the draft into learner scores.

**Why this priority**: A complete single-concept lesson with visible provenance, feasible timing and differentiated prompts delivers value before advanced editing or file export.

**Independent Test**: On fictional school A/class A8 with32 learners, verified movable-room profile, eight complete student kits, admitted conceptual/high-empirical-misconception annotation and an explicitly labeled synthetic reviewed fixture for `solution`, recommend and generate from the browser, poll the actual worker, read back and render revision 1. No feature 001 tables are needed. Synthetic review records cannot authorize production.

**Acceptance Scenarios**:

1. **Given** the full-kit fixture and an authorized teacher, **When** the concept is selected, **Then** PRE displays FIVE_E_LAB_POE, utility400/400,8 teams of4 and two evidence-linked rationale bullets; **When** “Tạo giáo án” is clicked, **Then** HTTP 202 returns one queued job and plan identity; eventual draft shows “Bản nháp AI — cần giáo viên duyệt”, 5 stages Engage/Explore/Explain/Elaborate/Evaluate of exactly 5/12/10/10/8 minutes, total 45, and precisely Tier 1, Tier 2, Tier 3 in each activity (15 in-class cards plus 3 outside-class application cards). Preview contains objectives for knowledge, competencies and qualities; equipment/materials; four CV 5512 activity groups with objective, content, expected product and implementation steps.
2. **Given** the Explore activity, **When** its logistics and source drawers open, **Then** they show 8 teams of 4, Leader/Scribe/Technician/Speaker roles, per-team versus whole-class equipment quantities, setup/cleanup time included in the 12 minutes, one visible and one optional audible transition cue, and source locators for every scientific claim. Dissolving and chemical reaction are not conflated; no unreviewed experiment or invented equation appears.
3. **Given** a complete draft, **When** the author validates and submits it, **Then** an independently authenticated subject head sees the same revision, timing, curriculum evidence and pedagogical rationale. Approval requires explicit checks of curriculum, pedagogy, logistics, differentiation and safety. Rejection requires a reason, returns an editable draft, and records actor/time/revision. Neither action writes student mastery, grades or assessment submissions.
4. **Given** 26 authorized plans including a title changed from “Bản cũ” to “Dung dịch 8A”, **When** search, concept/status/duration filters, title sort and page navigation are used, **Then** the new title matches, the old title does not, count is exact, pages of 25 and 1 contain distinct IDs, and equal titles use ID as tie-breaker. A school B control is absent from rows, counts and pickers.
5. **Given** class A8 selected, **When** the teacher switches to A9 or logs out during generation/polling, **Then** late A8 responses never replace A9 cards or restore a logged-out view; the original A8 job remains queryable only with current authority. Clearing a concept clears dependent source, objective and activity selections before generation.

6. **Given** only `solution` entered and one authorized active class with a current verified profile, **When** recommendation is requested, **Then** no manual framework/group selector is required; the exact profile/version, source and policy drive the card within the NFR-001 PRE budget. Missing profile gives409 PROFILE_REQUIRED; ambiguous class gives409 CLASS_CONTEXT_REQUIRED and one actionable choice, never invented defaults.
7. **Given** fixed rows with seat blocks10/10/10,30learners,no student kits,no projector,confirmed board and standard pace, **When** PRE resolves the context, **Then** lab/simulation/Jigsaw are pruned, GUIDED_WORKED_DUAL scores320 and15 neighbor pairs are shown; no lab island or nonexistent device appears. The “Why” drawer names exclusions, factors, policy and context facts.
8. **Given** a verified profile using MOVABLE_DESKS, **When** Express Context renders, **Then** its default remains visibly “Bàn di chuyển được” and is not silently mapped to Lab Tables. Three chip groups expose Equipment FullLab/DemoOnly/NoMaterials, Room LabTables/StandardRows plus current-default details, and Pace Fast/Standard/NeedsSupport. Selecting a higher equipment tier cannot create resources; changing room requires a valid profile/layout.
9. **Given** a profile administrator publishes a new authorized class revision, **When** an independently authenticated teacher opens the concept drawer, **Then** the new default is used and shown with provenance; stale in-flight cards cannot replace it. Clearing a pace override restores the current verified profile value and recomputes advice.

### User Story 2 - Edit activities without breaking the lesson (Priority: P2)

Teachers switch PlanA/PlanB, reorder activities using keyboard or pointer controls, replace Direct Instruction with Predict–Observe–Explain (POE), edit content and duration, and rebalance unlocked time. They can also select a 90-minute, two-period plan or a Gagné lesson pattern.

**Why this priority**: Teachers need to adapt the generated draft to the room and learners while retaining scientific and instructional coherence.

**Independent Test**: Persist a valid revision through the authoring API, then edit/reopen in the browser without a model call. Use the same validation gates as generated drafts.

**Acceptance Scenarios**:

1. **Given** durations 5/12/10/10/8, **When** Explore becomes 15 and is locked and the remaining time is rebalanced, **Then** the preview proposes exactly 5/15/9/9/7; after explicit save and authoritative read, total remains 45, activity IDs and tiers are preserved, and revision increments once. A no-op save with identical content leaves the revision unchanged.
2. **Given** a Direct Instruction block, **When** POE is selected, **Then** prediction, observation and explanation prompts are required; swapping does not retain contradictory old block fields. A missing safe observation alternative or Tier 3 gives HTTP 422 and the stored revision is unchanged. A reorder that puts a dependent activity before its required precursor gives HTTP 422; no silent scientific repair.
3. **Given** revision 2 opened in two sessions, **When** one saves revision 3 and the other saves against 2, **Then** HTTP 409 `VERSION_CONFLICT` preserves revision 3 and exposes a reload action. Editing an approved lesson creates a new DRAFT revision; prior review and exported revision remain immutable.
4. **Given** a 90-minute lesson, **When** activities are scheduled, **Then** period 1 and period 2 each sum to exactly 45; breaks are outside instructional minutes. For 30 learners, team sizes are 4×6 + 3×2, with Scribe/Speaker combined only in the two teams of 3. Team totals equal 30; no named learner ability labels are generated.
5. **Given** a required apparatus is unavailable, **When** its availability is cleared, **Then** the affected experiment becomes invalid until replaced by a reviewed safe equivalent; an unrelated title edit does not restore the old equipment. Clearing assessment links removes them from the next revision and sheet without rewriting history.

6. **Given** full-kit PlanA=A400 and its validated fallback, **When** “Dùng phương án B: GV trình diễn” is clicked before generation, **Then** student-kit count becomes0 only in the selected lesson context, complete demo inventory is retained, B370 with16neighbor pairs is selected, and generation freezes that alternative. The school profile and original card remain unchanged.
7. **Given** an existing approved revision1, **When** the teacher switches to a fresh valid fallback against revision1, **Then** one202 replacement job is created, revision1 stays readable until success, and a newDRAFT revision contains changed strategy/materials/grouping/time and assessment-link revalidation. Failed replacement leaves revision1; duplicate click replays; stale expected revision409. A fallback unable to satisfy constraints is disabled with a reason and direct invocation422 FALLBACK_UNAVAILABLE.
8. **Given** a card computed before inventory/profile revocation, **When** Generate or PlanB is invoked, **Then**409 RECOMMENDATION_STALE prevents any job and displays a recompute action; an unrelated authorized class remains usable. The server never repairs a stale card invisibly.

### User Story 3 - Export, teach and connect assessment (Priority: P3)

Teachers export the selected revision to DOCX or PDF and open a concise teaching sheet with timing controls and differentiated prompt cards. Approved lessons can link to immutable question/rubric snapshots in feature 001; the teacher explicitly chooses any later assessment publication.

**Why this priority**: Portable school documents and real assessment handoff complete the authoring-to-classroom journey.

**Independent Test**: From a persisted reviewed lesson, enqueue each format through the browser, run the real export worker, download and independently parse both files. With feature 001 installed, link an existing active question and read it back in that authoring surface; without it, return the specified dependency error.

**Acceptance Scenarios**:

1. **Given** revision 3, **When** DOCX and PDF exports are requested, **Then** each returns HTTP 202 and a scoped job; downloaded files contain the same plan/revision, all Vietnamese headings, all activities and exact 45-minute total, chemical subscripts/units without corruption, all 18 tier prompts and an annex execution sheet. Draft exports visibly say “BẢN NHÁP”; approved revision snapshots display their recorded approval with a historical label when superseded. No automatic Ministry certification is asserted.
2. **Given** an export queued for revision 3, **When** revision 4 is saved before rendering finishes, **Then** the file still contains revision 3 and its recorded review state; the UI labels it historical. Revoking the source or permission before download denies delivery even when rendering already finished.
3. **Given** the teaching sheet, **When** Start, Pause, Resume and Next are used, **Then** elapsed time excludes pauses, remaining activity time never drops below zero, an overrun indicator appears, and the next cue is visible without relying on sound. Reload pauses the session and restores only the same authorized plan/revision; session switching clears timers. Timers are aids, not guaranteed background alarms.
4. **Given** a same-school active `solution` question and rubric version 1, **When** the author selects it for Evaluate, **Then** the plan records question ID, rubric ID, immutable prompt/rubric snapshot and concept mapping; assessment authoring opens that exact reference. An unrelated concept or foreign-school question is denied. Missing feature 001 yields HTTP 409 `ASSESSMENT_DEPENDENCY_UNAVAILABLE`, never a fabricated link.

### Edge Cases & Failure Scenarios *(mandatory)*

- **EC-001 (Time Overrun)**: A 44- or 46-minute candidate for a 45-minute lesson, fractional/string duration, 90-minute total split 44/46, or impossible locked allocation gives HTTP 422 with field diagnostics. Validation is atomic; a 45-minute control succeeds. Only in-class activities count toward 45/90; the CV 5512 application task has a separate outside-class estimate. Setup, role assignment, transitions and cleanup are included; alternative tiers are concurrent options, not three successive time budgets.
- **EC-002 (Missing Concept Grounding)**: Unknown `solution_typo` gives HTTP 422 `CONCEPT_GROUNDING_MISSING`, fields identifying concept and selected curriculum version, and zero new jobs. Missing one mandatory source, standard outcome, prerequisite or reviewed claim also rejects; a valid concept with an explicitly reviewed empty prerequisite list is valid. Unreviewed/revoked/expired source gives HTTP 409 `CONTENT_REVIEW_REQUIRED` or `CONTENT_UNAVAILABLE` as applicable. Current ML draft is not an approved register.
- **EC-003 (Differentiation Void)**: Missing/blank Tier 1 scaffolding, Tier 3 extension, duplicate tiers or a Bloom label without a corresponding observable prompt gives HTTP 422; validation shows the exact activity/tier. A candidate provider response with these defects never becomes a ready draft.
- **EC-004 (Tenant Isolation / IDOR)**: Any authenticated foreign-school plan read, clone, job poll, retry, review or file download gives exactly HTTP 403 `LESSON_ACCESS_DENIED`; same-tenant non-owner without review permission and unknown UUID receive the same envelope. This new namespace intentionally follows constitution Law 7’s 403 rule, while existing endpoints keep their current 404 behavior. Correct owner remains successful. Missing/expired sessions give 401 before object lookup.
- **EC-005 (Async Timeout / Crash)**: Durable intents survive API response loss and worker death. A stale worker cannot publish after lease reassignment; at most one revision/artifact is committed for an operation. At 300 seconds after acceptance unfinished work becomes FAILED/`GENERATION_TIMEOUT` (export uses `EXPORT_TIMEOUT`), is shown with a retry action, and never remains spinning indefinitely. Cancellation wins when committed before publication.

- **EC-006 (Contradictory constraints)**: A requested student lab with NO_EQUIPMENT_DIGITAL_ONLY, insufficient complete kits, blocked movement or missing observation gives422 CONTEXT_CONTRADICTION/NO_FEASIBLE_STRATEGY as defined by explicit-request versus automatic-selection paths. For automatic selection prune infeasible candidates and choose a feasible alternative; if none survive, return422 and0jobs. “No Materials” does not imply projector/internet; unsupported context escalation never passes on utility alone.
- **EC-007 (Fallback resolution)**: Recompute under declared loss of primary resources. A fallback requiring a missing demo item is rejected even if it was the old runner-up. At card expiry900s or material profile/source change, consume gives409 RECOMMENDATION_STALE. No distinct candidate→fallback.status=UNAVAILABLE,candidate=null; direct switch422 FALLBACK_UNAVAILABLE. Valid fallback preserves teacher oversight and exact45/90periods.

## Requirements *(mandatory)*

### Functional Requirements (FR)

- **FR-001**: Offer only authorized classes and reviewed concept/version choices; accept one concept, class, duration 45/90 and supported pedagogy. PRE P1 chooses supported frameworks automatically for45minutes, with90minutes available through the existing duration control. Original manual45/5E and90/Gagné choices remain supported. Classroom size is an explicit, frozen count in 1–60, not individual student profiles.
- **FR-002**: Ground every objective, scientific claim, equation, unit, expected answer and misconception correction in a versioned, reviewed curriculum packet with source locators and standard outcomes. Unsupported claims block readiness; “zero hallucination” is a release gate, not a provider guarantee.
- **FR-003**: Produce a complete five-stage 5E lesson and explain each stage’s intended learning function. Gagné’s nine events are an alternative whole-lesson pattern; Direct Instruction and POE are activity patterns, not aliases for either.
- **FR-004**: Make cognitive load reduction, verbal/visual pairing, worked example with faded support, and retrieval with feedback explicit in applicable activities; record rationale and transfer evidence for any non-applicability. Map modeled → guided → independent → transfer scaffolding without claiming to measure an individual learner’s ZPD.
- **FR-005**: Enforce integer-minute per-period totals of 45 and aggregate 45/90, unique activity order, prerequisite precedence, and non-overlapping instructional allocation. Outside-class application has a separate estimate and never fills a classroom time deficit.
- **FR-006**: Provide Solo, Think-Pair-Share or teams with roles, group-size accounting, equipment quantities/availability, safe procedures/alternatives and visual/audible transition cues; include operational time inside each activity.
- **FR-007**: Every activity contains exactly three actionable tiers: support with hints, core expected grade outcome, extension/open inquiry; each has expected evidence and a cognitive demand tag. Cover Nhận biết, Thông hiểu, Vận dụng and Vận dụng cao across the lesson; tiers are flexible supports, not permanent learner categories.
- **FR-008**: Render header, objectives, equipment/materials, four CV 5512 teaching activity groups and per-group objective/content/product/implementation; preserve all five 5E stages through an explicit many-to-one mapping and annexes.
- **FR-009**: Allow full draft editing, reorder, supported pattern replacement, duration locks and previewed rebalance; reject invalid saves atomically and enforce optimistic concurrency/no-op semantics.
- **FR-010**: Require human author submission and separate lead/administrator approval; persist immutable review records and reasons, and invalidate current approval on any material revision. No generated lesson directly changes grades or mastery.
- **FR-011**: Provide authorized search, concept/status/duration filters, title/updated-time sorting, exact filtered counts and stable pagination from the same effective revision shown in detail; preserve scope on navigation.
- **FR-012**: Provide immutable revision readback, owner clone within the same authorized school/class, archival and provenance history; source revocation blocks new generation/submission/export while retaining visibly stale history for authorized review.
- **FR-013**: Show durable generation/export status, cancel and explicit bounded retry, idempotent operation identity and actionable failures. Enforce authority on every child resource and before asynchronous publication.
- **FR-014**: Export DOCX/PDF of a frozen revision, with draft/approval label and an execution annex; provide accessible start/pause/resume/next timing and tier cards derived from exactly that revision.
- **FR-015**: Link active same-tenant feature 001 questions with frozen rubric/prompt identity and matching concept to activities; clear/revise links explicitly, preserve past references and require separate teacher action for assessment publication/scoring.

- **FR-016 (Context intake)**: Resolve authorized class and current verified school-derived classroom profile; accept the three Express Context overrides, equipment counts/room blocks, class size1–60,time45/90, teacher-declared pace/variance/prior knowledge/attention/noise, and reviewed content domain/misconception/load annotations. Preserve field-level provenance; omission inherits, explicit null rejects, clear override recomputes. Concept-only flow requires no additional input at a correctly provisioned school. No child identities or automatic diagnostic inferences.
- **FR-017 (Pruning, ranking and grouping)**: Eliminate unsupported physical/resource/safety/time/content combinations before ranking; compute the pinned35/30/20/15 integer-weight utility over0–4 factors and stable ties; deterministically partition every seat exactly once, honor row/bench boundaries and kit concurrency, assign rotating role functions and individual-response/turn/reflection protocols. Generate a distinct fallback by rerunning the same gates under declared resource loss. Revalidate recommendation/profile/source/policy at use; preserve manual API compatibility without bypassing feasibility.
- **FR-018 (Explainable recommendation)**: Return an instant card with selected method, exactly two concise Vietnamese evidence-linked reasons, grouping and one-click Generate/PlanB; expose full factors, exclusions, context/profile/policy hashes and fallback trigger in a drawer. Store the selected advice with plan/revision/activity/export/teaching projections. Edits and strategy switches create auditable revisions and reset approval; feasibility evidence is not a promise of learning efficacy. Teacher can inspect and override a feasible recommendation explicitly, with reason and continued hard validation.

### Non-Functional Requirements (NFR)

- **NFR-001 (Latency)**: On a recorded 4-vCPU/8-GiB Linux environment, two tenants, 1,000 plans and 20 concurrent sessions: metadata reads/saves p95 ≤500ms, enqueue p95 ≤1s; 100 generation requests at concurrency 2 p95 ≤60s acceptance-to-draft, 100 exports at concurrency 2 p95 ≤20s. PRE (no model call): server p95≤200ms,p99≤400ms over1000requests/20sessions/2tenants/≤60seats/6candidates; concept/chip→card p95≤500ms under100ms round-trip network,150ms debounce included. Timeout/error attempts remain counted; no cached-only benchmark. Timeouts/refusals remain in the denominator; publish provider/model/runtime details and qualify live provider separately from fixture timings.
- **NFR-002 (Inference controls)**: Every generation and semantic verifier request uses temperature exactly 0.0 with pinned model, prompt, schema and packet hashes. Unsupported temperature configuration refuses dispatch. Identical operations replay stored output; temperature alone does not guarantee bitwise determinism.
- **NFR-003 (Schema integrity)**: Closed JSON schemas and strict Pydantic validation reject additional fields, wrong types, invalid references and semantic totals before persistence/publication. Provider output and manually edited output pass the same gates. Transport errors keep the existing structured error envelope.
- **NFR-004 (Isolation/privacy)**: Tenant RLS plus actor/class authorization apply to all plans, revisions, reviews, jobs and artifacts. Provider packets exclude learner IDs, names, raw answers and mastery profiles. No production authorization bypass via synthetic flags in client payloads.
- **NFR-005 (Durability)**: One intent and receipt per idempotent mutation; leases/fencing, cancellation, five-attempt ceiling and 300s absolute deadline bound recovery. Failed calls remain metered; unknown usage is not zero usage. Metadata reads remain available during provider outage.
- **NFR-006 (Export fidelity)**: DOCX and PDF preserve Unicode Vietnamese, headings, scientific symbols, paragraph order, table cells, totals and provenance. Zero clipped/blank mandatory cells in a 10-document boundary corpus including long prompts and 90-minute lessons; independently parse both formats and visually review rendered pages.
- **NFR-007 (Usability/accessibility)**: Keyboard reorder and labeled controls, 390px viewport and 200% zoom, visible error focus, screen-reader timing status, optional sound and printable cues; no required information encoded solely by color or sound. Draft/review controls are Vietnamese.
- **NFR-008 (Scientific/pedagogical quality)**: A frozen release corpus of at least 30 independently reviewed lessons spans chemistry/physics/biology, 45/90 minutes and all supported patterns. Require zero critical scientific/unit/safety/unsupported-claim errors and all mandatory pedagogical/logistical gates; retain rejected cases. Subject and Vietnamese/scientific reviewers approve exact manifests. These are release targets, not demonstrated results or a universal correctness promise.

### Edge & Reliability Requirements (ER)

- **ER-001**: Freeze inputs, reviewed curriculum/claims, source versions, class size, model/prompt/schema versions, policy and revision hashes at acceptance. Recheck current authorization and revocation before publication without silently replacing frozen content.
- **ER-002**: Same actor/operation/idempotency key and canonical payload returns the original receipt; changed payload returns HTTP 409 `IDEMPOTENCY_CONFLICT`. Recheck permission before replay. Mutation receipt persists for plan lifetime; job details expire after 72 hours and return 410.
- **ER-003**: Commit output revision or artifact manifest and terminal job receipt atomically under a valid lease. Persist per-provider-call receipt before dispatch; uncertain calls remain unknown. Provider retries may incur multiple calls, but never multiple visible results.
- **ER-004**: Commit plan shell/frozen request, durable outbox job and idempotency/audit record in one transaction. A worker claims committed work directly; no in-memory queue or notification is the durability boundary.

### Architectural & Domain Decisions (D)

- **D-001**: The user approves an immutable revision, not a mutable plan identity. Lock the source packet first, then mutation identity, admission row when needed, job (when present), plan and revision/review dependencies consistently; details and retry classification are in plan.md.
- **D-002**: Reuse durable job infrastructure through separate lesson job kinds and worker dispatch, rather than assuming feature 001 scoring intents exist or sending lesson drafts to grading.
- **D-003**: Keep the ML source register experimental. Introduce a reviewed lesson curriculum packet without weakening the existing small-graph validator; independent review gates apply before normal use.
- **D-004**: CV 5512 structure and pedagogical sequence are distinct. Its application group is primarily outside class; use an explicit outside-class task and do not force homework into the 45/90 sum. Vietnamese four-level demand mapping is a product convention; Analyze/Create is not a claim that Bloom and MOET taxonomies are identical or mandated for every activity.

- **D-005 (PRE/version compatibility)**: PRE ranking/partitioning/rationale templates are deterministic policy, separate from temperature0.0 content synthesis. Introduce v2 endpoints/content while retaining exact v1 request/response definitions. Existing manual content is never backfilled with invented recommendations; v2 metadata carries current selection and immutable original recommendation. “Optimal” is bounded to feasible catalog choices. PRE requires confirmed context even for newly requested manual strategies; legacy saved content remains readable but needs a new context recommendation before physical-use revalidation.

### Key Entities

- **LessonPlan**: Class-scoped author-owned identity, status, current immutable revision and lineage.
- **LearningActivity**: Stable ID, revision-specific order/period/minutes, objectives, products and four-domain blocks.
- **PedagogicalBlock**: Whole-lesson stage, activity pattern, cognitive supports and scaffold/assessment sequence.
- **LogisticsBlock**: Group sizes, roles, equipment, procedures, cues and included operational minutes.
- **DifferentiationTier**: Tier identity, cognitive demand, prompt, hints and expected evidence.
- **LessonPlanReview**: Separate reviewer decision on a frozen revision/hash with five attested dimensions.
- **ClassroomProfile**: Versioned verified class context derived from a school template, resource inventory and teacher-declared class summaries; operator-managed physical truth.
- **PedagogicalRecommendation**: Actor/class-owned immutable input context, source/policy hashes, feasible ranking, exclusions, grouping, two reasons and separately solved fallback.
- Supporting entities: reviewed curriculum packet, immutable revisions, provider-call receipts, export manifests and versioned assessment links.

## Failure Timelines & Distributed Lifecycle Invariants *(mandatory)*

| ID | Trigger and sequence | Observable outcome | Retained state | Recovery owner | Deadline | Nearest control |
|---|---|---|---|---|---|---|
| TL-01 | Commit job; API loses connection before response | Same key returns same 202 receipt and identity | Plan shell, job, request hash | API replay + worker | 300s from original commit | Rollback before commit leaves zero shells/jobs |
| TL-02 | Provider responds; worker dies before/after result transaction | Reclaim may repeat call before commit; after commit one revision only | Attempt receipts and atomic result/job | Lesson worker | 120s lease; 5 attempts; 300s total | Old lease publish returns 409 LEASE_LOST; other job succeeds |
| TL-03 | Input policy or curriculum changes while queued | Frozen input unchanged; revocation blocks publish | Input and result hashes, source refs | Worker publish check | Next publication; ≤300s | New unrelated content version does not alter queued lesson |
| TL-04 | Class grant or author active state revoked | No new revision/file; scoped read denied | Content-free failure receipt | Worker + API access check | Before publish/download | Independently authorized class still usable |
| TL-05 | User cancel races publication; deadline expires | First terminal transaction wins; cancelled output discarded; deadline FAILED | Terminal reason, metered calls | Reconciler polled every ≤1s | 300s, 72h detail expiry | Late return cannot revive; expired poll gives 410 |
| TL-06 | Export revision 3 queued, revision 4 approved, source later revoked | Artifact labeled revision 3; after revocation download 409 CONTENT_UNAVAILABLE | Immutable export hash and approval-at-request | Renderer + download check | 300s render deadline, 72h file expiry | Unrevoked plan downloadable; historical revision 3 not relabeled 4 |

## Exact Constants & Response Contracts Inventory *(mandatory)*

| Constant / contract | Exact value | Oracle |
|---|---|---|
| Durations, periods, activity count | 45 or 90 minutes; 45 per period; 4–18 activities | EC-001; P1 uses 5 in-class + 1 outside-class application |
| Class size / groups | 1–60; team sizes3–4 where feasible; n5 uses3+2; solo/pair fallback for1–2 | Group sum = class size |
| Input size | title 1–200 chars; notes 0–2,000; text fields ≤2,000; ≤1MiB JSON body | 422 field error / 413 body boundary |
| Idempotency key | 1–128 ASCII `[A-Za-z0-9._:-]` | Missing/malformed 422 INVALID_REQUEST |
| Page size / query | default25, max100; q≤100; offset≥0 | 26-row fixture, 25+1; scope before count |
| Artifact / render / admission | ≤10MiB artifact; render120s;2running/10pending/100calls UTC day per tenant,10calls/job; account limit configured before external dispatch | capacity and renderer failure gates |
| Provider / lease / retry | temperature0.0; per-call timeout45s; lease120s; attempts≤5; retry2/4/8/16s | Controlled clock + worker restart |
| Deadlines / polling / retention | total300s; reconciler≤1s; UI poll2s; job/file72h=259200s | At deadline terminal; at expiry410 |
| PRE policy/card | weights35/30/20/15; factors0–4;score0–400; tie transition then ID; card900s; debounce150ms; max6candidates | PRE vectors + stale card boundary |
| PRE profile | validity≤30days; actual inventory/room changes invalidate immediately; no automatic student-data import | profile-admin→teacher handoff and revoke controls |
| Revision | positive integer, required on edits/review/export; immutable history | stale409; invalid type422 |
| Success HTTP | create/generate/export/retry202; clone201; read/edit/validate/review/cancel200 | contracts request/response tables |
| Error envelope | `{"error":{"code":string,"message":string,"request_id":string,"fields":[{"field":string,"code":string}],"retryable":boolean}}` | existing app shape, no new top-level `detail` |
| Errors | 401 session; 403 authority/CSRF/policy; 409 stale/source/state/dependency; 410 expired; 413 size; 422 invalid; 429 admission; 503 provider unavailable; 500 internal | Exact codes enumerated in authoring contract |

## Success Criteria *(mandatory)*

- **SC-001**: All accepted corpus lessons have exact period totals, complete four-domain activity blocks and explicit draft/review status.
- **SC-002**: All 30 reviewed release lessons meet NFR-008; all 10 export fixtures meet NFR-006; missing mandatory input never produces a ready lesson.
- **SC-003**: At least 8 of 10 consenting adult teachers can select, generate, review and export a lesson in ≤10 minutes excluding provider outage; record tasks and failures, no fabricated study result.
- **SC-005**: PRE admits zero infeasible choices across its frozen adversarial constraint corpus; every N1–60 partition conserves all seats, every rationale traces to actual factors/constraints and source principles, and v1 compatibility tests remain unchanged. Independent reviewers evaluate usefulness separately from arithmetic correctness.
- **SC-004**: Every isolation/replay/race scenario retains one authorized result and zero foreign-scope records/artifacts; every worker job reaches a bounded terminal outcome.

## Assumptions

PRE upgrades P1 to single-concept KHTN8 with automatic feasible method/grouping; manual45/5E remains a compatibility fixture. P2 adds PlanA/PlanB switching and retains90/Gagné/activity editing; multi-concept optimization is excluded. “Multi-domain” means the four stated domains, not automatic coverage of all grade curricula. Vietnamese is the output language. Teacher review and subject-head approval are product policy, not a claim that CV 5512 mandates this software workflow. Lesson generation never evaluates individual children; adaptation from named learner profiles, student delivery, assessment scoring and official gradebook writes remain feature 001 work. Curriculum and export template legal applicability need accountable school review at rollout. No runtime/model/compliance acceptance is claimed by this design.

## Scenario derivation receipt (mandatory)

Source clauses are the attached mission Steps 1–4 and quality constraints, constitution governance 1–5/Laws1–11, and fresh repository discovery in research.md. D-001–D-005 resolve new-feature choices; they do not rewrite sibling 001 policy. Consumer inventory C01–C14 and obligation ledger O01 onward derive valid/boundary/authority/lifecycle cases and bind each independently failing source-to-consumer obligation. Temporal coverage includes review revision, source expiry and queued context; reset includes apparatus and assessment dependencies; query controls exercise actual selection/count/pagination. Student scoring, heatmaps and SQLite writes are excluded because no lesson mutation is allowed to write them; assessment handoff includes a zero-write control for those tables. Planned evaluators and missing external review evidence remain explicit release blockers in the checklist.
