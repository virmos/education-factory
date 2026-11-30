# Feature Specification: Competitive MVC

**Feature Branch**: existing `master`; no branch created
**Created**: 2026-09-13
**Status**: Draft — planned implementation and explicit external qualification dependencies
**Input**: Detailed plan for overlapping competitor capabilities and MVC readiness using AI agents when teachers/reviewers are unavailable.

## User Scenarios & Testing

### User Story 1 — Trust the AI verification and scoring foundation (Priority: P1)
A project owner sees which checks agents actually executed and which evidence is simulated, external or missing. A local successful check never appears as a school acceptance.
**Independent test:** submit a scoped AI receipt and a forged human relabel of the same receipt; accept only the valid AI scope. A one-attempt runtime result and an invalid-status scoring comparison cannot qualify.

### User Story 2 — Reuse sources to prepare lessons and assessments (Priority: P1)
A teacher-role operator imports a permitted source, finds it by effective metadata, drafts a 45-minute lesson and a 20-item 5/5/10 blueprint, edits a rubric and publishes an assignment with source-linked versions.
**Independent test:** use original synthetic Vietnamese material, exercise source search/edit/bridge through persisted views, and parse the rendered lesson and separate student/key artifacts. Withdrawn source cannot publish a new assignment.

### User Story 3 — Assess digitally or on paper and review every mark (Priority: P1)
An operator receives all learner responses, checks uncertain transcriptions, reviews criterion evidence and confirms/corrects/retracts marks. A learner sees pending, confirmed and retracted states clearly.
**Independent test:** 20-item digital submission plus scanned original fixture, actual worker execution, criterion edit from 50 to 75 of 100, approved follow-up read and parsed report; the unrelated learner stays unchanged. Unknown scan identity is not guessed.

### User Story 4 — Turn evidence into differentiated teaching and share results (Priority: P1)
The operator inspects class/learner evidence, prepares easy/standard/stretch variants of the same objective, shares source templates and exports or synchronizes only approved results.
**Independent test:** correction reaches current class/learner reports and all connected export formats after a real projection worker; historical assignment concepts remain pinned. A resource collaborator cannot read learner submissions.

### User Story 5 — Operate a reliable accessible system (Priority: P1)
The operator can use the core workflow on mobile and keyboard, control provider budget, diagnose errors and restore durable work without cross-tenant leakage.
**Independent test:** actual subprocess kill/restart, lease fencing, restore into a disposable database, quota exhaustion with zero external calls, and 390px/200%-zoom/keyboard workflow evidence.

### User Story 6 — Compare alternatives fairly (Priority: P1)
The owner sees a feature-by-feature comparison with MagicSchool, Wayground and Azota using identical allowed inputs, complete attempts and measured quality/workflow cost. Unavailable products remain unmeasured.
**Independent test:** frozen per-product task manifest rejects changed protocol and missing paired records; favorable agent opinions cannot become measured superiority. CP01–CP16 remain required overlaps, CP17 a proposed advantage to test.

### User Story 7 — Prepare and eventually complete school acceptance (Priority: P1 for preparation; external qualification gated)
Agents prepare rights, review, study, vendor and deployment packages and exercise their technical checks now. Actual rights, real observations and designated approval fill the remaining school requirements when available.
**Independent test:** AI-prepared A1–A6 packages fail school acceptance while genuine external inputs are missing, yet their executed technical subchecks can be AI_VERIFIED. No teacher or worker person is needed to implement local workflows.

### User Story 8 — Read one honest final readiness decision (Priority: P1)
The owner receives separate local-engineering, competitive-comparison and school-acceptance results with all missing/failed children visible.
**Independent test:** deleting one required artifact, changing one source byte or substituting synthetic evidence blocks only the affected scope and invalidates its dependent aggregate.

### Edge Cases & Failure Scenarios

Transport: blank/malformed identifiers and invalid tick/blueprint values return 422 without writes; foreign scoped access returns 403; identical request retry reuses the result, changed payload with the same key returns 409. Historical source revisions never change after live metadata edits. Clearing optional resource filters restores the scoped default query rather than reusing the old filter. Missing evidence is distinct from a valid empty result. Every independently executed child appears in scenario-variants.json; no aggregate failure rate can excuse an unauthorized authority event.

## Requirements

### Functional Requirements (FR)

- **FR-001**: An executed synthetic browser check may be AI_VERIFIED with actor and hashes; the same receipt cannot satisfy HUMAN or EXTERNAL_AUTHORIZED evidence.

- **FR-002**: O21 requires the exact eligible schema/status and finite ordered intervals; INVALID or missing status rejects IMPROVEMENT_POLICY_INVALID.

- **FR-003**: One attempt or no warm samples cannot qualify; NaN rejects ATTEMPT_RECORD_INVALID; actual clause/criteria/concurrency inventory and all outcomes match a frozen load manifest.

- **FR-004**: Disallowed purpose rejects before inference; source family overlaps reject; synthetic origin survives downstream comparison; feature004 O01–O22 controls are inherited.

- **FR-005**: One selected library revision creates one assessment question with identical source/rubric identity; repeated import reuses it; withdrawn source blocks new use.

- **FR-006**: 41 matching resources paginate as 40 plus 1 with exact total; accent/grade/subject/status filters and sort reflect saved metadata.

- **FR-007**: A 45-minute plan totals 45 minutes and retains selected objective/source/assessment revisions in editor and DOCX.

- **FR-008**: A 20-item blueprint produces exact 5/5/10 cell counts and declared item types or INCOMPLETE with missing cells.

- **FR-009**: Criterion maximum ticks sum to assessment maximum; 2 of 4 equal components at maximum 200 is 100; learner artifact never contains key.

- **FR-010**: Every learner receives feedback tied to their own response; mixed batch results list exact success/failure IDs and never approve invalid rows.

- **FR-011**: All 20 items have persisted status; lost-response retry returns same submission; account switch clears actor-scoped drafts; actual duration replaces constant 30.

- **FR-012**: Unsupported template, missing page, ambiguous learner or uncertain symbol yields NEEDS_REVIEW; corrected transcription retains raw hash and enters normal scoring once.

- **FR-013**: MODEL_DRAFT is visibly pending; teacher confirms exact criterion ticks; divergent total returns 422 with zero writes; foreign/nonmember action returns 403.

- **FR-014**: Correction/retraction append one immutable event; stale revision returns 409; actual projection replay reaches one watermark; legacy rows remain LEGACY_UNBOUND.

- **FR-015**: Easy/standard/stretch versions preserve objective and source revision; unknown mastery asks for evidence; teacher previews/assigns selected version.

- **FR-016**: Only approved current eligible evidence contributes; correction affects current view while historical snapshot stays pinned; all filters/counts/pages agree.

- **FR-017**: Actual worker CSV/XLSX and bulk feedback artifact match approved learner IDs/ticks/revisions; each format is independently parsed.

- **FR-018**: Share/copy retains owner/version/source; revoking access blocks subsequent fetch; sharing resource grants no learner-data permission.

- **FR-019**: Supported adapter publishes approved revision with stable key; timeout-after-commit reconciles destination readback once; fixture receipt stays SYNTHETIC.

- **FR-020**: Every list/detail/mutate/poll/export enforces tenant/class/actor; role revocation fences pending writes; real production identity is separately qualified.

- **FR-021**: Purpose/recipient rights are source-specific; deletion removes scoped objects/caches while retaining allowed audit metadata; expiry blocks future use.

- **FR-022**: Committed outbox survives process kill; lease fencing prevents old worker publication; duplicate delivery produces one domain mutation.

- **FR-023**: 390px and 200% zoom retain controls; keyboard completes all critical tasks; states and errors are visible; account switch cancels late responses.

- **FR-024**: All failed/retried/invalid calls counted; quota denial makes zero provider calls; report per-attempt and per-approved-output costs with nonzero denominators.

- **FR-025**: Frozen tasks/prompt/version/plan and all attempts produce per-competitor per-feature results; missing comparator is NOT_EXECUTED; synthetic timing is labeled.

- **FR-026**: Builder cannot approve its own output; critics retain raw blind reviews/disagreements; fixture agents cannot mutate sealed challenge or promote human status.

- **FR-027**: O35 stop thresholds deliver a local alert and restore prior artifact/manual path; missing child keeps readiness false.

- **FR-028**: AI prepares dataset/model dossier, but A1 acceptance needs rights-qualified independently reviewed held-out improvement and actual deployed inference.

- **FR-029**: AI verifies study tooling and simulated power; actual A2 requires authorized learner outcomes/delayed measurement and positive prespecified result.

- **FR-030**: AI validates supported adapter mechanics; A3 needs named authorized interface and independently read destination receipt.

- **FR-031**: Local AI audit is technical evidence; exact deployment and independent assessment/retest with no unresolved critical/high findings remain required.

- **FR-032**: AI prepares applicability/evidence register; existing gate rejects absent/expired school/legal/product authorization for deployment/purpose/cohort.

- **FR-033**: Agent timings remain agent data; actual teacher paired tasks include prep/rework/abandonment and ≥30% median recurring comment-time reduction plus positive full-bundle savings.

- **FR-034**: Selected/executed/evidenced IDs and every mandatory child agree on current hashes; local readiness and A1–A6/competitor results remain separate verdicts.

### Edge & Reliability Requirements (ER)

- **ER-001**: Queued work and historical reports use submission-pinned source/rubric/config identity; conflicting current state cannot silently rewrite it.
- **ER-002**: Identical retries preserve one result and stable identity; changed payload with a reused key returns 409; partial batches return exact terminal inventories.
- **ER-003**: Worker recovery retains committed per-item results and rejects stale lease publication; replay emits no duplicate authority event.
- **ER-004**: Submission and outbox intent commit atomically before dispatch; no accepted response can disappear because a process dies.

### Architectural & Domain Decisions (D)

- **D-001**: AI_VERIFIED is a scoped evidence result. AI_ENGINEERING_READY, measured competitive parity and MVC_ACCEPTED are separate decisions with separate prerequisite sets.
- **D-002**: Source/rubric/assignment revisions and teacher authority survive every consumer; synthetic teacher-role actions remain synthetic and cannot authorize real learner processing.
- **D-003**: Real application/model/worker execution is required for runtime assertions; agents operate processes, not simulate their output.
- **D-004**: Freeze comparator versions, task inventory and numerical criteria before evaluation; missing or inconclusive results remain visible and cannot be averaged away.

### Key Entities

Verification claim, actor identity, evidence artifact, competitor capability/task, comparison protocol, source bridge revision, assessment blueprint, paper transcription, feedback bundle, differentiated variant, external prerequisite and scope-specific readiness decision. Each has an immutable identity and explicit origin/authority; detailed fields are in data-model.md.

## Failure Timelines & Distributed Lifecycle Invariants

| ID | Trigger and sequence | Observable result | Retained state | Recovery owner / deadline | Nearest control |
| --- | --- | --- | --- | --- | --- |
| TL-01 | Commit submission/outbox, stop dispatcher before claim | Accepted request retains QUEUED job; restart claims same ID | Snapshot, idempotency digest, outbox | Actual dispatcher; recovery observed within 150s of restart | Healthy parallel job completes once |
| TL-02 | Commit item/evidence, kill worker before acknowledgement | Replay skips committed item and reaches same final total once | Item receipt, lease generation, authority ID | Lease recovery after current 120s expiry; within 150s | Live lease cannot be stolen |
| TL-03 | Destination commits grade, response lost, retry | Same delivery key reconciles exact destination revision | Request hash and delivery/readback receipts | Delivery worker; bounded five attempts under selected policy | Changed payload returns 409 |
| TL-04 | Edit source/model/rubric while job queued | Frozen revision executes or explicit stale-source block; no mixed lineage | Original manifest and revision chain | Publisher check before final write | Unchanged manifest succeeds |
| TL-05 | Revoke actor/resource access while pending | Next sensitive publication denied; no new unauthorized event | Prior lawful receipt and scoped failure code | Worker before publication; next request | Unchanged authorized actor succeeds |
| TL-06 | Cancel, timeout, expire or restart | Terminal cancellation/failure visible; no late publication; retained tombstone after cleanup | Job status, permitted audit metadata | Watchdog and retention worker; lease 120s, max attempts 5; new evidence expiry 30 days | Just-before expiry readable; expired claim cannot qualify |

Existing job families have different contracts; these are rehearsal bounds and new evidence-policy defaults, not permission to silently change legacy HTTP expiry behavior. Map exact current endpoint error envelopes before adding new controls; new qualification APIs use the contract below.

## Exact Constants & Response Contracts Inventory

| Constant | Value | Scope / oracle |
| --- | --- | --- |
| LOCAL_RUNTIME_MIN_ATTEMPTS | 1000 per path | User-requested fewer attempts remain INCONCLUSIVE |
| COLD_START_MIN | 30 isolated starts per path | Loop index alone cannot prove cold execution |
| WORKLOAD_MATRIX | clauses 1/4/16/64; criteria 1/4/8; concurrency 1/4/8 | Every cell has actual records |
| WORKFLOW_CASES | 12 families ×30 =360 | Synthetic coverage inventory; not a powered teacher study |
| LOCAL_TARGET_COMPLETION | ≥95% per required family | All attempts retained; critical authority/isolation 100% |
| RETAINED_EVIDENCE_VALIDITY | 30 days or earlier manifest/scope change | New AI claims expire; old evidence remains historical |
| NEW_ERROR_ENVELOPE | {"code": string, "detail": string, "request_id": string} | New qualification endpoints only |
| NEW_HTTP_ERRORS | 403 scope; 409 stale/reused conflict; 422 invalid input | No writes on rejection |
| QUALIFICATION_EXIT | 0 selected scope verified; 2 invalid; 3 execution failure; 4 blocked/inconclusive | Exit 0 never enables serving |
| SCORING_CONFIRMATION | 600 responses;60 families;150 zero;150 partial | Inherits feature004 prospective comparison floor |

## Success Criteria

- **SC-001**: All selected local workflow and operational children execute on the same frozen build with no missing/skipped artifacts, before AI_ENGINEERING_READY.
- **SC-002**: Each CP01–CP16 overlap meets declared feature acceptance and paired comparison criteria against each supported comparator; missing access or wide intervals leave that comparator unqualified. CP17 advantage requires measured ≥20% selected full-workflow improvement without quality regression.
- **SC-003**: Every runtime cell reports all attempts, finite latency and complete cost/coverage; prospective targets are met or explicitly fail. No sampling or denominator repair occurs after results.
- **SC-004**: School MVC acceptance requires genuine current A1–A6 packages under the existing acceptance contract, including actual learner/teacher outcomes; AI-only observations never satisfy those human claims.

## Assumptions

Agents and local compute can perform implementation and synthetic rehearsal now. No new subscription, paid inference, school data or external message/write is authorized by this planning request. Original synthetic sources are the default; reading a public resource is not a rights grant. Named external partners are execution inputs rather than unresolved architecture choices. Scope covers overlapping capabilities, not every unrelated feature marketed by all competitors; CP01–CP16 are mandatory and exclusions must be explicit in the comparison.

## Scenario derivation receipt

Original user request, docs/mvc A1–A6, feature004 obligations and current-source consumer research are the source inventory. FR/CT/consumer anchors map in obligations.json; ER/D/TL/SC map in source-coverage.json. Valid/invalid, source/state/action/consumer, ownership, temporal revision, reset, empty/missing and recovery cases are explicit. Developer-generated choices are prospective design decisions, not user testimony. The pack is not an execution receipt or a guarantee of competitive success.
