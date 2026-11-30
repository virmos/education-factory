# Feature Specification: Trustworthy scoring qualification and competitive evaluation

**Feature**: 004-scoring-competitiveness | **Created**: 2026-09-12 | **Status**: Draft

**Branch**: existing `master`; no implementation branch created. Parent: `003-system-correctness-performance`, including its dated offline model-assisted scoring amendment.

**Input**: User requested a detailed Spec Kit plan, contract and quality gates for the scoring competitiveness review. Source review: `docs/implementation/scoring-competitiveness-plan-20260912.md`; prior evidence: `evidence/codex-scoring-competitiveness-review-20260912/`.

## Scope and observable outcome

An evaluator can distinguish a trustworthy offline regression result from a claim of competitive educational quality and from permission to serve. A teacher can review criterion-correct proposals, make internally consistent corrections, and see only confirmed evidence contribute to mastery and class aggregates. No offline verdict enables serving or auto-approval.

This package specifies the required end state; implementation is now in progress. See plan.md and handoff.md for current completion boundaries. Local synthetic training/evaluation authorization in parent003 remains valid; this authoring task does not execute it. Authentic data/review and serving need their applicable evidence and authorization. R6 remains immutable, a consumed synthetic regression corpus, not a new blind confirmation set. No historical corpus, model, result, or acceptance report is rewritten.

## User Scenarios & Testing

### US1 — Trust the qualification receipt (P1)

Evaluator receives one scoped verdict tied to the exact policy, inputs and completed execution. Given complete frozen inputs, a fresh full run returns a verified offline result. Given new code with old predictions, qualification returns `STALE_RESULT` and exit 2. Given empty selected paths, it returns `POLICY_INVALID` and exit 3. Independent test: real file-backed CLI fixtures with a passing control for every rejected dossier (O01–O08).

### US2 — Reproduce the exact artifact (P1)

Model maintainer sees the complete effective configuration and lineage. Given omitted `bidirectional`, load is rejected before inference. Given an explicit versioned artifact, restart yields identical effective settings and records its full digest. Historical receipts remain historical. Independent test: real local artifact loading plus malformed file controls (O09–O10).

### US3 — Award the right criterion and partial mark (P1)

Teacher sees credit for a correct formula even when a sibling answer is wrong: c1=100 and c2=0 ticks in the existing open development scenario. Two of four equally weighted supported components yield 100/200 or 75/150 ticks. Contradictory relevant evidence is not hidden by a matching clause; unrelated negation does not veto correct support. Independent test: paired open fixtures and actual local model inference, followed by all-path R6 regression qualification (O11–O15).

### US4 — Make a qualified competitiveness claim (P2)

Evaluation lead receives a matched algorithm/model comparison with labeled data provenance, exact metrics, uncertainty and full cost. Synthetic-only evidence yields diagnostic conclusions, not authentic superiority. Incomplete matched IDs or an unlocked protocol yields no superiority verdict. Independent test: real dataset manifests and raw predictions; externally supplied reviewer evidence is required only for authentic qualification (O16–O22).

### US5 — Preserve teacher authority everywhere (P1)

Teacher opens pending review, sees exact proposal evidence, adjusts criterion ticks and confirms; student feedback, mastery and aggregate consume the same approved revision after projection. Pending feedback is visibly a proposal. Total-only inconsistency returns 422 `REVIEW_VALUE`, with no partial writes. Unconfirmed import returns 422 `TEACHER_CONFIRMATION`. Foreign class mutation returns 403. Correction/retraction leaves history and unrelated learner unchanged. Independent test: real submission → separate scoring worker → terminal polling → teacher browser → projection worker → API/browser readback and applicable parsed export (O23–O33).

### US6 — Qualify and recover a release (P2)

Release owner receives separate offline/application/serving outcomes; absent authentic or authorization evidence blocks serving with exit 4. A wrong-authority event stops model dispatch; rollback selects the prior approved artifact or manual workflow and preserves learner evidence history. Independent test: local process/config rehearsal plus release-dossier negative controls; no actual shared deployment is performed by this pack (O34–O36).

## Requirements

The normative FR-001–FR-036 inventory is [requirements.md](requirements.md), included as part of this specification. The exact clause-to-scenario-to-E/I/V mapping is [obligations.json](obligations.json). Every independently failing clause has a distinct obligation; detailed semantics are in contracts/obligation-contracts.md and contracts/interfaces.md.

| Edge/reliability requirement | Required outcome | Obligations |
|---|---|---|
| ER-001 Frozen identity | Freeze precedes execution; actual imports/config/output are bound; concurrent drift rejects | O02–O04, O33 |
| ER-002 Crash and retry | No overwrite of an existing run directory; new attempt ID references failed run; partial outputs never accepted | O05 |
| ER-003 Completeness | Exact case/criterion sets; finite metrics; explicit denominator-based N/A; no skipped mandatory child | O01, O06–O08, O36 |
| ER-004 Authority lifecycle | Persisted submission, real outbox, lease fencing, idempotent teacher event, projection watermark and immutable correction | O23–O29, O33 |
| ER-005 Time and context | New code invalidates evidence; late browser result cannot replace newer selection; live concept edits cannot rewrite history | O04, O26–O27, O32 |
| ER-006 Invalid input atomicity | Malformed configuration/policy/score cannot create success receipts or partial authoritative writes | O01, O07, O09, O25, O30 |

| Architectural/domain decision | Decision | Obligations |
|---|---|---|
| D-001 Separate qualification | Offline, authentic quality, application and serving states never imply each other | O16–O22, O34–O36 |
| D-002 Evidence and scoring units | Integer ticks and explicit allowed sets govern marks; probabilities are not marks; abstention is distinct from zero | O07, O11–O15, O30 |
| D-003 Local-first immutable evidence | Reuse file receipts for offline jobs and existing PostgreSQL/outbox for application; no second grade store | O03–O05, O24–O26, O33 |
| D-004 Teacher-only authority | Stricter parent003 no-auto-approval scope applies even though general constitution permits authorized thresholds | O23–O33 |
| D-005 Independent comparison | Holdout custody and reviewer separation precede claim selection; no training on R6 items | O16–O21 |

## Edge cases, constants and failure timelines

EC-001: omitted/null/false/string/NaN/empty/duplicate policy and metric values → CT-01/07/09. EC-002: changed code/config after run and edited live question after submission → CT-04/32/33. EC-003: missing rubric component or explicit abstention → CT-11/14/15. EC-004: class query page-boundary and source-admission differences → CT-28/32. EC-005: foreign identity, old browser response, cancelled/crashed worker → CT-05/27/33. These lenses expand the named obligations rather than introduce unmapped generic tests.

| Timeline | Trigger / failure | Observable outcome / retained state | Recovery and deadline | Nearest control / mapping |
|---|---|---|---|---|
| TL-01 | Freeze, mutate input before worker imports | exit 2; immutable failed receipt | runner terminates path, new attempt only | unchanged freeze completes; O03–O05 |
| TL-02 | Worker killed after partial file write | no accepted terminal receipt; partial file retained under failed run | parent records failure; supervisor kills by 1800s per path | complete atomic receipt accepted; O05 |
| TL-03 | Worker completion acknowledged, caller retries same run ID | exit 3 RUN_EXISTS; original files unchanged | caller creates new attempt with parent ID | new run ID succeeds; O05 |
| TL-04 | Scoring worker loses lease before publication | no second evaluation publication; retained submission/outbox | existing lease/retry contract, verifier waits up to 120s on isolated test fixture | current lease publishes once; O24/O33 |
| TL-05 | Teacher correction then projection crash | immutable correction event remains; pending watermark not presented as current | existing projection worker recovers, test deadline 120s | current projection converges; O26/O28/O32 |
| TL-06 | Late response after student/class selection or membership revoke | no stale UI replacement; class mutation denied 403 | UI epoch guard; no retry under revoked actor | permitted current selection updates; O27 |

Offline jobs are local subprocesses, not database queue jobs. No fictitious SQL outbox is added for them. Existing application queue semantics apply to real submission/projection/export flows. No automatic evidence-retention deletion is introduced: synthetic receipts are retained until explicit owner cleanup; authenticated data follows its separately approved retention record. 120s is a rehearsal deadline, not a changed product lease TTL.

## Success criteria

SC-001: Every source clause, CT and consumer maps to one or more explicit non-null evaluator/implementation/verification tasks. SC-002: All five prior dossier escapes reject at the named assertion; setup/collection failures do not count as rejection evidence. SC-003: Both known scoring integration failures are resolved without weakening their oracles or R6 gates. SC-004: The sole confirmatory primary claim is partial-credit improvement under CT-21; overall-quality/efficiency comparisons are secondary diagnostics until a future prospective policy maps those claims. SC-005: No pending model result becomes authority; all independently implemented consumers agree after teacher action. SC-006: Missing or stale child evidence blocks its scope; no runtime authorization is manufactured.

SC mappings: SC-001→O36; SC-002→O01–O07; SC-003→O08–O11; SC-004→O16–O22; SC-005→O23–O33; SC-006→O34–O36. Authentic qualification may remain blocked while local engineering completes.
