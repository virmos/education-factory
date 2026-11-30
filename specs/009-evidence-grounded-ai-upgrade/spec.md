# Feature Specification: Evidence-grounded AI upgrade

**Created:** 2026-09-19. **Status:** Draft. **Feature identifier:** 009-evidence-grounded-ai-upgrade. **Actual Git branch:** master.

**Input:** Review deterministic explainability versus external model capability; review other current usages and competitiveness; produce a detailed Spec Kit upgrade plan. Source clauses U1–U4 are conserved in [source-clauses.json](source-clauses.json).

## Four-axis contract

Domain: scoring, lesson/PRE, evidence, library, reporting and operations across features 001–006/008. Current change CT-10; proposed implementation CT-02/03/05/07/09/11. Checklists: constitution's 11 laws, consumer/field/source accounting, negative controls and eight admission parities. Measurement: draft quality now; later exact-surface runtime, authorized model-quality and school gates separately. Imported workforce/HRA examples are excluded.

## User scenarios and priorities

### US1 — Teacher reviews a nuanced answer (P1)

Given a frozen mixed numeric/semantic rubric, when a learner uses an unfamiliar valid explanation or makes an arithmetic error within an otherwise valid method, the teacher sees separate criterion proposals, exact checks and grounded explanations. HUMAN_ONLY criteria remain unscored. An invalid criterion does not fabricate a zero mark or erase valid sibling proposals. A teacher correction yields one effective revision in feedback, diagnosis, class view and exports.

### US2 — Teacher creates a usable lesson (P1)

Given published objectives, approved sources and classroom constraints, when the teacher requests alternatives, the system offers up to three grounded feasible candidates with meaningful activity differences. The teacher can revise one section, see constraints and source changes, then publish/export the same approved revision. Missing sources and provider failure are visible states.

### US3 — Teacher closes the learning loop (P2)

Given reviewed learner evidence, the teacher compares plausible explanations, selects a discriminating check, administers an intervention and records follow-up evidence. Unknown prerequisites are not confirmed gaps. Recovery changes current recommendations without deleting historical difficulty.

### US4 — School evaluates practical value (P2)

Given authorized data and a locked comparison protocol, reviewers see quality, teacher correction time, cost, accessibility, delivery reliability and limitations by workflow. An incomplete or inconclusive result does not authorize deployment or superiority claims.

## Root-cause state inventory

| Cause / visible state | Expected behavior | Minimal wrong behavior / nearest control |
|---|---|---|
| Provider unavailable / `PROVIDER_UNAVAILABLE` | Retain answer and pending human review, no final grade | Convert outage to zero / same answer with successful provider |
| Invalid schema / `PROPOSAL_INVALID` | Record exact failed checks and repair count | Drop invalid criterion and publish incomplete total / all-valid proposal |
| Semantic dispute / `SEMANTIC_DISAGREEMENT` | Present competing interpretation; teacher decides | Treat two models agreeing as truth / adjudicated clear-answer control |
| No supporting source / `SOURCE_INSUFFICIENT` | No fabricated citation; distinguish draft from supported content | Similar but unrelated passage cited / exact supporting passage |
| Source changed / `SOURCE_STALE` | Preserve historical receipt; disable publication pending refresh | Cached old support remains actionable / unchanged source |
| Explicit manual criterion / `HUMAN_REQUIRED` | No machine award | Loaded local model awards it / semantic sibling routed correctly |
| Policy/actor revoked / `AUTHORITY_REVOKED` | Stop unauthorized reads/publication at boundary | Old queued credentials permit write / authorized actor control |
| Complete draft / `REVIEWABLE` | Teacher can decide, not automatically final | Schema-valid self-confidence promotes / explicit teacher approval |
| Valid published teacher decision / `APPROVED` | Project exact effective revision | Late prior worker overwrites / correct-current revision |

## Functional Requirements

- **FR-001:** Teachers MUST author, persist, publish and read back explicit criterion-level evaluator kinds, including semantic and hybrid kinds, without one sibling changing another's route.
- **FR-002:** Every proposal MUST bind frozen answer/rubric/source/context revisions and actual criterion provenance, model/prompt/policy versions and provider attempt identity.
- **FR-003:** The system MUST separate hard validity checks, exact score composition, uncertain semantic findings and teacher authority; HUMAN_ONLY never receives a machine award. Unknown or invalid criteria make the draft total incomplete, not final zero.
- **FR-004:** Teachers MUST see evidence, criterion judgment, counterevidence/uncertainty, exact checks and their own decision; learners receive the approved projection appropriate to their role. Source absence and contradiction MUST have distinct explanations.
- **FR-005:** Provider errors, refusals, incomplete/invalid output and timeouts MUST have typed outcomes, bounded recovery and durable attempt/cost records. No error becomes a final academic mark.
- **FR-006:** Retrieval MUST preserve authorized source selection, curriculum/version, passage/page integrity and scope while supporting tested semantic recall; missing, conflicting and withdrawn evidence MUST be observable.
- **FR-007:** Lesson generation MUST permit contextual candidate diversity while respecting teacher locks, safety, accessibility, duration, equipment, grouping and objective coverage; edits and exports MUST preserve revision/source lineage.
- **FR-008:** Library-to-assessment authoring and differentiated variants MUST support teacher-reviewed multi-criterion rubrics and meaningfully distinct scaffolds while preserving intended objectives and answer-key restrictions.
- **FR-009:** Diagnostic suggestions MUST distinguish observations, hypotheses and confirmed teacher decisions, propose discriminating checks, and preserve current evidence admission/recovery rules.
- **FR-010:** Narrative reports MUST bind factual sentences to approved claims and exact populations; suggestions MUST be labeled as suggestions and source corrections MUST stale dependent text.
- **FR-011:** A preregistered evaluation MUST compare current rules, current local hybrid, model-led external and governed external approaches at comparable coverage/budgets, with honest uncertainty and teacher workload accounting.
- **FR-012:** Publication and rollback MUST be controlled by exact-version, tenant/operation qualification; existing school gates and immutable histories MUST survive migration.

## Edge and Reliability Requirements

- **ER-001:** Queued/retried work MUST consume immutable packet snapshots; authority/source validity MUST be rechecked before publication. Ordinary successor rubric publication MUST NOT invalidate an existing frozen attempt; explicit withdrawal/regrade decisions are separate. Snapshot history and current permission are separate checks.
- **ER-002:** Identical idempotent retries MUST return the same local operation; divergent payloads under the same key return 409. Unknown provider execution outcome MUST remain recorded; exactly-once remote billing is not promised.
- **ER-003:** Authority changes and outbox intents MUST commit atomically; per-criterion receipts and lease fencing MUST prevent duplicate effective publication after crash/replay.

## Non-Functional Requirements

- **NFR-001:** Tenant/class/actor, answer-key and data-purpose boundaries MUST hold at packet assembly, provider dispatch, cache read, review, projection and export, including revocation and late browser responses.
- **NFR-002:** The Vietnamese teacher/student flows MUST preserve uncertainty labels, keyboard access, mobile reflow and equivalent accessible task intent; model utility/confidence MUST not be rendered as calibrated probability without qualification.
- **NFR-003:** Qualification MUST include declared load, bounded provider/job deadlines, all-attempt cost and content-free observability; no silent dropped/failed attempts in denominators.

## Architectural and Domain Decisions

- **D-001:** Proposal, validation, authority and explanation are separate records.
- **D-002:** Hard constraints and teacher locks are enforceable; pedagogical preferences admit alternatives.
- **D-003:** Extend the modular app, PostgreSQL authority and durable worker.
- **D-004:** Retain temperature 0.0 for scoring; no new automatic final-grade promotion.
- **D-005:** Synthetic mechanics, authentic educational evaluation and school authorization remain distinct.
- **D-006:** Evaluate semantic constraint costs through controlled ablation; preserve security in every arm.

Decisions, alternatives, consequences and reversal costs are in [research.md](research.md).

## Failure timelines and constants

These are proposed v1 contracts, to implement and test; not claims about current endpoints.

| ID / trigger | Visible outcome | Retained state / recovery owner / deadline | Nearest control |
|---|---|---|---|
| TL-01 Intent commits; dispatch fails | 202 queued; no mark | Outbox + packet; worker retries within 30s, settles scoring by 120s | Dispatch success commits once |
| TL-02 Provider succeeds; worker dies before local receipt | Pending or retry, never duplicate authority | Attempt ID/outcome-unknown marker; worker within 120s; possible duplicate remote cost recorded | Receipt already committed reuses proposal |
| TL-03 Response to submit is lost | Retry returns same operation; divergent retry 409 | Tenant/actor/operation key and payload digest; submission handler | Different key creates separate explicit operation |
| TL-04 A source is withdrawn or a governed regrade invalidates queued evidence | Old packet retained; explicitly invalidated candidate cannot publish | Immutable snapshots plus withdrawal/regrade authority; publisher checks every write | Ordinary newer rubric publication leaves an older frozen attempt valid |
| TL-05 Actor revoked mid-job | Forbidden access; terminal review-unavailable state, no unauthorized write | Minimal audit/attempt receipts; worker checks before dispatch/publication | Same-tenant authorized actor retains access |
| TL-06 Invalid criterion, refusal or deadline | Incomplete/manual-review draft; no final numeric total | Valid sibling proposals retained, max two attempts; scoring120s/lesson180s | All-valid sibling control retains exact total |
| TL-07 Teacher approves while old proposal arrives | Current approved revision survives | Compare-and-swap + authority event; immediate conflict on stale writer | Current expected revision succeeds once |

| Constant / policy | Exact proposed value | Contract check |
|---|---|---|
| Scoring sampling | temperature=0.0 | Unsupported provider cannot enter scoring route |
| Provider attempt timeout / max attempts | 30 seconds / 2 including repair | Retry/refusal receipts reconcile all attempts |
| Job deadlines | scoring120 seconds; lesson180 seconds | Watchdog settles; no endless spinner |
| Candidate cap | 3 | Response cannot exceed cap |
| Initial tick scale | 100 ticks/point for new v1 fixtures | 150 ticks = 1.50 points; historical scales retained |
| Idempotency key limit | 128 characters | 129 rejected422; changed body409 |
| Accepted job / bad schema / stale / unauthorized | 202 / 422 / 409 / 403 | Parsed error.code, error.message and error.fields; no HTTP-only assertion |
| Route unavailable | 503 before job admission | No durable job falsely claimed; existing accepted job settles typed state |
| Proposal expiry | No new wall-clock expiry; validity follows source, authority and existing retention policy | No fabricated TTL or silent loss of history |

Retention duration is inherited from the applicable school/data-purpose policy; this feature does not invent a universal retention period for child records. New sensitive proposal stores must be included in deletion and restore replay before release.

## Measurable success criteria

SC-001: no routing ambiguity, arithmetic mismatch or authority/scope violation in declared mechanical fixtures; all failures block the corresponding release. SC-002: governed semantic path meets preregistered quality and coverage criteria in [evaluation.md](evaluation.md). SC-003: teacher review/correction time improves under the paired protocol without worse serious grading errors. SC-004: grounded lessons meet blind reviewer usefulness/feasibility gates and preserve parsed export parity. SC-005: full learning-loop completion and school-operational gates are observed before competitive/school claims.

## Assumptions and admission receipt

Initial segment is Vietnamese lower-secondary science. Named reviewers, provider, partner school and production environment are execution dependencies. No implied permission to spend, send learner records externally or deploy follows from this plan.

P1–P8 status, source/requirement mapping, consumers, fields, authority and evidence dispositions are recorded in [review.md](review.md). All obligations are **planned**, with no current runtime rejection evidence for new behavior. Existing source hashes and the dispatch characterization are planning evidence only. Full Implementation-Ready admission is withheld until semantic linter interoperability and all required parity gates are resolved.

## Cascade edge-case scenario

Correct one approved criterion after a report and lesson candidate were generated. The correction must cascade through effective evidence, diagnosis, class totals and current export eligibility; the prior report text/candidate becomes stale and cannot be newly approved. An unrelated learner, unchanged criterion and unchanged source remain actionable controls. Verify API readbacks, teacher browser and parsed artifact separately.
