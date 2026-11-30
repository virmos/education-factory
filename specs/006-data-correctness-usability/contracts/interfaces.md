# Proposed interface and acceptance contracts

All additions below are planned. Preserve existing API compatibility unless an explicitly versioned transition is required. Route implementation must follow the existing `DomainError` transport shape; capture exact current error JSON in fail-first fixtures rather than substituting the generic template's different schema.

## CT-01 Evidence qualification

Final qualification takes a selected scope, trusted catalog and frozen current manifest. It reopens each receipt/artifact; validates schema, all required children, child terminal outcomes, actual process exit/JUnit/nonce, per-child source/actor/entity/time correlation, complete boundary profile and current dependency hashes. Missing profile or unknown token blocks. `ALL_DECLARED_PROFILES` expands to the catalog's exact selected profiles; empty is not success. BROWSER requires actual browser execution trace, screenshot bytes, network and console observations plus action/readback/control identity. An evidence manifest is a dependency artifact, not browser proof. Qualifier rejection reasons must identify obligation/child and missing or changed boundary.

## CT-02 Dataset and label admission

Manifest validation returns admissible/denied rows with stable example IDs and exact reasons. Preserve current `PURPOSE_UNAUTHORIZED`, `REVIEWER_AUTHOR_CONFLICT`, `SPLIT_CORPUS_CHANGED` and applicable existing codes. Add distinct missing label, invalid tick/span, ambiguous provenance, leakage and withdrawn-source failures as needed. No partial silent row drop; explicit excluded counts accompany every run. Synthetic fixtures are allowed for local mechanics with immutable origin, never authentic promotion.

Proposed scoped workbench routes: `/api/v1/data-reviews/rounds`, `/{round_id}/items`, `/{round_id}/labels`, `/{round_id}/commit`, `/{round_id}/reveal`, `/{round_id}/adjudications`. Use existing authentication, idempotency and expected-revision conventions. Validate reviewer assignment server-side; don't let submitted JSON grant a role. No sealed answer/other review disclosure before permitted phase. List returns exact eligible count plus pagination; exports obey the same filters and disclosure state.

## CT-03 Review completeness

Extend existing `GET /api/v1/evaluations/review-queue` compatibly with explicit total meaning: `total` is all matching scoped rows, `items` is this page; include page size/offset and next availability, or version to cursor semantics after concurrency design. Same filters in count and row queries. Stable order includes ID tie-breaker. Test offsets 0/50/100 for a stable 101-row fixture: 50/50/1 items and total 101 throughout, no duplicates/missing IDs. Class switch resets pagination and selection. Approve/correct refreshes authoritative queue; filters distinguish pending, reviewed and retracted. Pagination under concurrent mutations uses a documented snapshot/cursor policy; no invented repeatability guarantee for plain offsets.

## CT-04 Paper/assessment user flows

Wire existing paper uploads/admit/detail/transcription/submit APIs to a served page. Match documented byte limit and supported media; browser can encode within current JSON contract initially. Do not use multipart until middleware explicitly supports it. Learner/assignment selections are constrained by class authorization. Show raw page and selected region beside transcription, unresolved item count and revision conflict recovery. Submit requires confirmed learner and complete item inventory.

Use existing blueprint and variant endpoints for preview/publish/clone/assign. Show exact format counts and total, selected rubric versions, learner membership and resulting assignment. Publishing 5/5/10 items gives exactly 20 item identities in ordinary assignment/student readback. No shortfall silently filled by duplicates or unsupported content. Variant preview must match delivered text; reset accommodation is visible before assignment.

## CT-05 Revision and artifact consistency

A confirmed criterion correction creates a new effective revision. Verify exact teacher/learner/aggregate and all four file values, full row inventories and exclusions. Correction or retraction racing creation, rendering or download yields a stale/conflict result (`EXPORT_STALE` where applicable), not mixed revisions. Download authorization rechecks role/scope; answer keys never appear in learner files. CSV formula-shaped strings stay literal-safe and XLSX cell types are verified. PDF/DOCX proof parses visible content independently and renders pages; producer-private metadata cannot serve as the oracle.

## CT-06 Failure schedules

| Schedule | Required final invariant | Nearest control |
|---|---|---|
| Client sends, server commits, response lost, client retries same key | One submission/job; returned stable identity; changed body same key rejected | Different legitimate submission commits separately |
| Worker claims, crashes before commit, replacement starts | One eventual current evaluation; recoverable state and lease fencing | Other tenant's queued work progresses |
| Worker publishes after lease/revision changed | Stale worker cannot overwrite current result | Current lease/revision completes |
| Correction/retraction during export | Old artifact unavailable as current; replacement uses only new effective rows | Unchanged learner output retained |
| Logout/revoke/class switch with pending request | No stale/foreign data or enabled stale action rendered | Still-authorized class works |
| Provider timeout/refusal/schema failure | Bounded retry/review path, unknown attempt counted, no invented score | Valid finite response completes |

## CT-07 Usability evidence

For each journey retain fixture manifest, browser actions, network/console, authoritative read, rendered result and unaffected control. Exercise keyboard, 390px and 200% zoom separately. Operational labels say suggested, awaiting review, confirmed, failed or stale in Vietnamese; raw confidence values must not imply calibrated probability. Human usability results require genuine authorized participants, task script and measured baseline; AI walkthroughs are local mechanical evidence only.

## CT-08 Derived-data withdrawal and scoring scales

Withdrawal or label correction invalidates dependent training/calibration/checkpoint/evaluation/qualification manifests for new claims, including admission→worker→publish races. Recheck at publication; deny an in-flight derived artifact after withdrawal while preserving a minimized historical audit and unrelated eligible-source control. Operational learner corrections and dataset withdrawal have separate authorities and cannot delete each other's history implicitly.

All score/label contracts bind tick_scale, allowed ticks and rounding policy. Keep parent004 scale20/scale100, quarter-point and ties-lower cases; the half-point example does not narrow the supported model. Every parametrized child in scenario-variants.json must execute exactly; no aggregate Q result can substitute for missing format, dispatch, failure schedule or journey proof. Provider-fixture tests prove mechanics; genuine model performance needs separately admitted provider evaluation.
