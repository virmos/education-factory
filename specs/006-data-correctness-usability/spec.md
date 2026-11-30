# Feature 006: Reliable data, correct decisions and usable teaching workflows

**Status:** Draft planning package. **Date:** 2026-09-14. **Scope:** local synthetic engineering improvement with separately gated authentic evaluation. Original user request: review current implementation and plan improvements, especially test/label data, correctness and ease of use. No production implementation is claimed.

## User stories and outcomes

### US1 — Trust the status and evaluation data (P1)
As a maintainer, I can see which behavior was implemented, independently checked and qualified for which environment. As a label reviewer, I can inspect rubric-bound examples, record blind judgments and see disagreements without AI labels being represented as human reviews.
Acceptance: a receipt missing real browser evidence cannot qualify a browser journey; a row with missing purpose or conflicting reviewer identity cannot enter an authentic evaluation split; valid synthetic rows remain usable for mechanical development with visible synthetic labeling.

### US2 — Receive correct, traceable assessment results (P1)
As a teacher, I can confirm criterion-level judgments and see the same confirmed revision in learner feedback, class summaries and exports. As a learner, I can submit or retry without lost work or duplicated scoring.
Acceptance: a fixed rubric with 2.0 and 3.0 point maxima, awarding 1.5 and 2.0, displays 3.5/5.0 everywhere; correcting the second criterion to 2.5 yields 4.0/5.0, preserves the prior revision and marks prior exports stale. An unrelated learner remains unchanged.

### US3 — Finish normal work without using APIs (P1)
As a teacher, I can upload and correct a scan, compose an assessment, assign a differentiated version, review all work and download feedback through discoverable controls. As a learner, I can open the assigned version and recover my draft.
Acceptance: the teacher completes each journey in the browser with clear next actions; 101 review items remain reachable across pages; class switches never show a previous class's data or reuse its selection.

### US4 — Know when evaluation is strong enough (P2)
As an operator, I can compare candidate and baseline on the same sealed set, see error severity and uncertainty by slice, and distinguish inconclusive data from evidence of improvement.
Acceptance: missing/consumed holdout, underpowered slices, unlabeled examples or unavailable provider output cannot produce a quality-passed claim. Local fixtures continue without needing fabricated external participation.

## Requirement catalog

FR-001: Separate implementation, component verification, integrated verification and environment qualification in current status; preserve historical receipts.
FR-002: Qualify only reopened, current, semantically valid evidence for every selected child and required consumer.
FR-003: Every admitted example has immutable provenance, purpose, content/rubric hashes, source family, split and explicit origin.
FR-004: Keep AI suggestions, independent reviewer labels, adjudicated labels and teacher operational overrides distinct; never silently convert one into another.
FR-005: Measure independent rubric-label agreement, severity, slice coverage and leakage before scoring quality claims.
FR-006: Use exact pinned rubric arithmetic, valid evidence spans and finite bounded outputs; unsupported or uncertain cases require review.
FR-007: Preserve submission/job idempotency and revision fencing across retries, restarts, corrections and retractions.
FR-008: Bind source-page, learner and question identities throughout scan review, submission and results; unsupported images require recovery guidance.
FR-009: Deliver paper review, blueprint composition, variant preview/assignment and feedback download controls on served pages.
FR-010: Review queue listing, count, filters and pagination describe the same scoped population, including after mutation.
FR-011: Teacher, learner, aggregate and export consumers show the authorized effective revision consistently.
FR-012: All critical journeys support keyboard use, 390px layout, 200% zoom, descriptive Vietnamese labels and actionable errors.
FR-013: Candidate comparison uses prospectively frozen data, metrics and all-attempt denominators; external readiness is separate.
FR-014: Every release blocker has an owner role, evaluator, wrong-behavior assertion, nearest control, fresh evidence and failure response.

ER-001: Unknown outcome after response loss must reconcile committed state before retry; no duplicate submission or export.
ER-002: Revoked/foreign actor access fails at the next read/mutation/download; in-flight jobs cannot publish newly unauthorized content.
ER-003: Missing, stale, retracted, pending and valid-empty data are distinct observable states.
ER-004: Post-freeze source/config/rubric/model/test/dependency drift invalidates affected qualification; historical evidence remains readable.
ER-005: Labels/learner data require minimization, access scope and retention; withdrawn sources are excluded from future builds and derivative manifests are invalidated.

## Success criteria and assumptions

SC-001: All proposed obligations have evaluators and fail-first controls before their implementation is accepted; no missing child is skipped into success.
SC-002: Independent corpus contract checks show zero cross-split source-family leaks and zero inadmissible rows in a release manifest.
SC-003: Exact arithmetic and lifecycle fixture outcomes match across all four consumers; no unauthorized rows or duplicate committed submissions in mandatory failure schedules.
SC-004: All critical workflows complete with browser action/request/readback/rendered state/control/screenshots and console/network evidence. All 101 review fixtures reachable once in a stable snapshot.
SC-005: Local usability scripts meet zero dead ends, zero horizontal page overflow at 390px and complete keyboard reachability. Human usability targets are proposed separately in plan.md and remain unmeasured until authorized sessions.
SC-006: Statistical conclusions require the existing governed scoring policy and sufficiently independent data; insufficient samples report INCONCLUSIVE.

Synthetic-only local engineering remains authorized; real collection/contact, genuine appointments and school deployment are not part of this planning task. No arbitrary new universal accuracy threshold overrides parent004. No new OCR/free-text capability is promised by fixed-template OMR.

## Scenario derivation receipt

Source clauses are the user's three priorities, FR/ER above, constitution Laws 1–11, current consumer inventory, parent004 O16–O22 and parent005/remediation. `obligations.json` maps each independent obligation to exact scenario, minimal wrong behavior, nearest control and E/I/V tasks; `contracts/interfaces.md` defines transport/consumer invariants. API-only proof can satisfy API obligations, never browser outcomes. Async/download evidence is mandatory only for the journeys using jobs/files; not for pure label arithmetic. Statistical source-family independence and temporal evidence applicability apply wherever data is reused. This package extends parent work without declaring it complete.
