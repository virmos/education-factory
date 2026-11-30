# System boundary remediation specification

Status: **Draft — planned, no runtime acceptance**. Date: 2026-09-17.

This pack addresses the 13 findings in [the system review](../../docs/principal-review/system-boundary-review-20260917.md) and the user's three graph defenses G01–G03. The attachment is a problem statement, not proof that current scoring already produces the claimed tags/anchors. Historical review probes demonstrate defects; they must be inverted into desired-behavior evaluators.

## User stories and independently observable acceptance

| Story | Priority | Outcome and independent acceptance |
|---|---|---|
| US1 | P1 | A teacher sees arithmetic evidence across subject boundaries without treating unknown or a single slip as a confirmed prerequisite deficit; correction, recovery and revocation change recommendations. |
| US2 | P1 | A reviewed correction has one value in SQL, replay, dashboard and downloaded feedback; a real worker processes it after a crash. |
| US3 | P1 | Only selected learners can take a frozen, correctly rendered assessment within its server-enforced availability window. |
| US4 | P1 | A numeric answer earns credit for the requested quantity, with grounded explanations at zero as well as partial credit. |
| US5 | P1 | Invalid curriculum cycles cannot enter active storage, including concurrent writes; formula relationships remain usable without becoming prerequisites. |
| US6 | P1 | Each consumer proves the current revision and a release cannot pass on missing, stale or mock-only evidence. |

## Four-axis scope

Domain: education assessment, curriculum, evidence, worker, reporting, privacy. Change types: bug remediation, field/schema additions, authority changes, asynchronous lifecycle, migration. Apply constitution and spec-tightness parity P1–P8; imported HR/Django domain examples are not this application's architecture. Measurement: authoring checks now; fresh local synthetic real-runtime evidence during implementation; shared deployment proof separately before any shared-runtime claim. External Reasonix machinery is optional reference, never authoritative over this repository.

## Functional obligations
### FR-001 — Criterion concept evidence (R01; US1)

Rubric criteria carry reviewed versioned concept mappings; confirmed criterion results emit separately addressable evidence without counting one answer twice.

Acceptance: chemistry=1/1 and arithmetic=0/1 emits two scoped observations; one arithmetic failure is observed difficulty, not confirmed gap. Negative control: unmapped legacy criterion stays explicitly unmapped; unrelated learner unchanged.

### FR-002 — Unknown is not deficient (R02; US1)

Missing and null evidence both return UNKNOWN; recommendations request a diagnostic check rather than remedial placement.

Acceptance: missing and null concept rows produce the same UNKNOWN state and no confirmed bottleneck. Negative control: repeated reviewed comparable failures can support a candidate.

### FR-003 — Correction conservation (R03; US2)

A correction conserves total=sum(criteria); total-only edits require criterion allocation before confirmation; all readers use one effective revision.

Acceptance: two 1-point criteria changed to total=1 without allocation rejected 422; allocated [1,0] yields exactly 0.5 everywhere. Negative control: unchanged second submission keeps its original revision.

### FR-004 — Projection worker dispatch (R04; US2)

The shipped worker dispatches evidence projection intents, including retractions, durably and idempotently.

Acceptance: retraction through API and separate worker removes effective evidence; crash/retry produces one effective revision. Negative control: other tenant queued job completes.

### FR-005 — Feedback export worker dispatch (R04; US2)

Every exposed feedback export format reaches its real worker renderer and authorized download with current evidence.

Acceptance: CSV/XLSX/PDF/DOCX jobs each finish and parsed visible values equal corrected criteria; stale artifact is denied. Negative control: unmodified learner row and literal-safe formula text preserved.

### FR-006 — Variant authorization (R05; US3)

Assignment list, detail, drafts, submission, polling and downloads enforce assigned learner membership in addition to class membership.

Acceptance: unselected same-class learner cannot discover or submit a selected learner variant through generic APIs: 403 on direct access. Negative control: selected learner succeeds; foreign tenant receives 403.

### FR-007 — MCQ round trip (R06; US3)

Learner payload contains frozen question type and ordered choice IDs/text, never keys; valid one-character choice IDs are accepted.

Acceptance: choice A submits successfully and scores against frozen key; unknown choice returns 422. Negative control: free response retains its own validation; key absent from learner JSON.

### FR-008 — Assignment immutability (R07; US3)

Publishing freezes question, rubric, concept mapping, answer key and variant membership; later edits cannot change delivered or graded content.

Acceptance: edit question and rubric after publish; first and later learners receive identical frozen version and scoring basis. Negative control: new publication uses the new versions.

### FR-009 — Targeted numeric scoring (R08; US4)

Numeric scoring binds quantity, unit and answer span to the asked target; incidental matching numbers do not earn credit.

Acceptance: container 16g, product 160g scores product criterion 0/1 for expected16g; correct product16g earns1/1. Negative control: quoted worked example16g without an answer is insufficient.

### FR-010 — Grounded zero-score explanations (R09; US4)

Zero and partial scores retain grounded quotes, valid Unicode anchors and supported error tags; unsupported inference is review-needed.

Acceptance: 0.5 × 32 = 160 is quoted on 0-point criterion; byte/codepoint conversion highlights exact text. Negative control: correct chemistry criterion remains1/1; absent quote is never fabricated.

### FR-011 — Human regrade admission (R10; US2)

Immutable fallback provenance is distinct from effective teacher-reviewed validity; mastery and aggregate use the same admission predicate and reasons.

Acceptance: fallback excluded before full human regrade, included exactly once after valid criterion regrade in both consumers. Negative control: mere approval of unchanged fallback remains excluded.

### FR-012 — Recovery and comparability (R11; US1)

A versioned recent comparable-evidence policy permits recovery without erasing history; mastery and observation candidates expose the same evidence window semantics.

Acceptance: five failures followed by five comparable reviewed full successes yields RECOVERED, no active deficit; old failures remain audit-visible. Negative control: mixed or incomparable observations do not imply recovery.

### FR-013 — Candidate lifecycle validity (R12; US1)

Candidate display and execution revalidate active source revisions; revoked or superseded observations invalidate old recommendations and approvals.

Acceptance: revoke source then select old candidate:409 CANDIDATE_STALE; fresh diagnosis excludes it. Negative control: unrelated active candidate remains actionable.

### FR-014 — Assignment availability (R13; US3)

Server UTC time enforces start/end and per-attempt time limit on detail disclosure, draft and final submission with explicit boundary semantics.

Acceptance: at start-1ms no question disclosure and submission409; at start allowed; at effective deadline submission409. Negative control: allowed accommodation is frozen in attempt; client clock irrelevant.

### FR-015 — Database DAG invariant (G01; US5)

PostgreSQL rejects self/multi-node prerequisite cycles for direct insert/update and batches within tenant graph scope.

Acceptance: A→B then B→A rejects23514 with CURRICULUM_CYCLE_DETECTED; update and multirow equivalents rollback atomically. Negative control: valid diamond and same IDs in another tenant allowed.

### FR-016 — Concurrent graph mutation (G01; US5)

Every edge mutation uses SERIALIZABLE isolation; database rejects weaker transactions; retry serializable conflicts from a fresh transaction at most three times.

Acceptance: two independent connections insert opposite edges concurrently: at most one commits; loser retries and receives cycle rejection. Negative control: disjoint tenant writes both succeed; isolation downgrade rejected25001.

### FR-017 — Whole batch graph validation (G02; US5)

All book/packet/teacher graph changes validate final candidate graph before activation, report a deterministic closed cycle chain and never partially publish.

Acceptance: Volume→Density→Volume rejected with those IDs repeated at end; SCC/self-loop/missing reference fail; old active revision unchanged. Negative control: acyclic diamond activates; equation-only reciprocal references accepted separately.

### FR-018 — Equation association separation (G03; US5)

Prerequisites represent temporal learning dependencies only; equations and variable/concept participation have separate storage and cannot drive prerequisite traversal.

Acceptance: density=mass/volume associates all three concepts while prerequisite traversal receives zero implicit equation edges. Negative control: explicit reviewed temporal edge remains traversable.

### FR-019 — Graph migration and quarantine (G01,G02,G03; US5)

Audit existing graphs and cross-taxonomy mappings before enforcing/activating; quarantine invalid versions without silently deleting or reversing edges.

Acceptance: legacy cyclic tenant version is unavailable for diagnosis until reviewed replacement; full SCC report retains source IDs. Negative control: valid tenant stays available; dry-run changes no rows.

### FR-020 — Revision and consumer closure (R01,R03,R04,R10,R11,R12; US6)

Correction/retraction/replay updates every mapped teacher, learner, diagnostic, aggregate and export consumer or reports pending/stale explicitly.

Acceptance: no old value labelled current after committed correction; projection revision compared to authority revision. Negative control: untouched class and learner remain stable.

### FR-021 — Scope and input resilience (R01,R05,R07,G01,G02,G03; US6)

Reject untrusted concept/graph IDs, prompt instructions, cross-tenant references, invalid units, malformed choices and over-limit graph payloads without partial writes.

Acceptance: foreign concept403; invalid own concept422; graph over10000 nodes or50000 edges422 GRAPH_LIMIT_EXCEEDED; no data committed. Negative control: largest allowed valid synthetic batch accepted within benchmark budget.

### FR-022 — Release evidence and safe rollout (R01,R02,R03,R04,R05,R06,R07,R08,R09,R10,R11,R12,R13,G01,G02,G03; US6)

Enable only after fresh mapped real-path receipts, forward/backward migration rehearsal and feature flag rollback preserving audit and graph guards.

Acceptance: qualifier rejects missing browser/export/concurrency children and stale source hashes; rollback disables new diagnosis without re-admitting cycles. Negative control: complete current manifest accepted only in its recorded environment.

## Policy details carried into design

FR-001/002/012: Use reviewed criterion mappings, not label similarity. One source answer contributes at most one independent observation per concept. Error classification (slip, conceptual, ambiguous) is descriptive and teacher-reviewable; one apparent structural error is not automatically PREREQUISITE_GAP_CONFIRMED. No universal quarter-point penalty is introduced: the published rubric controls points. The initial conservative, versioned engineering policy uses the latest five comparable active reviewed observations, requires at least three observations from distinct submissions and at least two difficulties for a corroborated candidate, and marks five consecutive full successes RECOVERED. Mixed evidence below the candidate threshold is CONFLICTED; zero observations UNKNOWN; insufficient counts OBSERVED_DIFFICULTY or OBSERVED_SUCCESS. This is not a validated psychometric diagnosis. Comparability binds concept, mapping version, rubric skill/scale and task demand; incomparable records remain visible separately. Teacher confirmation is required for a prerequisite intervention.

FR-014: effective deadline=min(assignment end, server attempt start + frozen allowed seconds), start inclusive/deadline exclusive. Published assignments without a limit use assignment end; no end means no deadline. Grace=0. Submission idempotency returns an already accepted result even after expiry; a new payload is not a retry. Start-at metadata may be visible before start; questions/keys may not. Revocation denies subsequent actions even for an open attempt.

FR-015/016/017/019/021: graph scope is tenant plus active graph revision. Existing prerequisite storage initially remains one active graph per tenant; graph guard metadata versions replacements and snapshots. Only SERIALIZABLE graph DML is supported; weaker writes fail closed. Retry a whole transaction at most three attempts on serialization/deadlock failure, then return409 GRAPH_WRITE_RETRY_EXHAUSTED. Validate whole staged batch and activate atomically. Maximum proposed ingestion size10000 nodes/50000 edges, reject over-limit, never truncate; legacy content packet8–12 node/10–18 edge limits remain for that format until explicitly versioned. Every SCC with>=2 nodes or a self-loop is invalid; return one deterministic closed path per SCC and full downloadable scoped report if truncated in UI. Formula links never imply prerequisites. Persist reviewed graph edge provenance and immutable prior versions. All edge mutations, including direct SQL, advance graph revision so bound recommendations become stale.

FR-004/005/020/022: asynchronous readers expose pending/current/stale using authority and projection revisions; do not label an older projection current. Three bounded transient attempts, visible terminal failure and authorized retry; no infinite poll. Local fixture target completion<=30 seconds, poll timeout60 seconds, production budget must be measured before rollout. Current export downloads recheck scope and revision. Immutable audit retention follows existing configured policy; this feature introduces no extra raw-answer retention or historical audit deletion.

## Success and exclusions

All obligations and every declared scenario child must have a fresh receipt before Accepted. A plan validator cannot satisfy runtime gates. No new model training, automatic psychometric calibration, unreviewed taxonomy equivalence, legal compliance claim, or production deployment is included. No promise that source review exhaustively discovers every possible system defect. All findings identified in the supplied review and added graph scope are covered.
