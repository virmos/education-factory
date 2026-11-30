# Implementation Plan: Close remaining integration and evidence gaps

**Branch:** existing `master`; no branch switch. **Date:** 2026-09-13.
**Readiness:** Draft remediation design; implementation and fresh qualification remain outstanding.
**Parent:** [feature005](../plan.md). **Specification:** [spec.md](spec.md).

## Summary

Repair the difference between successful component tests and the complete product workflows required by the parent plan. Preserve working code and all historical receipts. Replace overstated closure with evidence at the actual failing boundary, connect the unfinished product surfaces and then rerun the complete inherited LOCAL inventory. Competitor access and A1–A6 remain separately qualified; none blocks the local engineering repairs.

The concrete baseline is the [completion-result review](../../../evidence/codex-competitive-result-review-20260913/review.md): 203 retained child receipts are schema/hash-consistent, but CM12 is an emulator, CM23 tests helper functions, CM08/CM15/CM17 have unconnected additions, and manifests omit executed dependencies. A fresh CM12 dispatcher invocation accepted emulator-only tests. An additional current-source planning observation is `exports.render_feedback_pdf`: it emits a PDF header plus encoded JSON and EOF without PDF objects/pages; `parse_feedback` reads the producer's marker. This must be repaired independently of export wiring.

Deliver **one actual local workflow** from source/bank → published blueprint → differentiated assignment → digital or paper submission → real scoring worker → teacher confirmation → projection → valid downloadable artifacts. Require the same tenant, learner, question, rubric and revision identities through every layer. No test count, schema validity or `AI_VERIFIED` label substitutes for a missing layer.

## Technical context and constraints

Reuse the existing Python/FastAPI/PostgreSQL application, durable jobs/outbox, private library objects, JavaScript UI and locked interpreter. Reuse `rehearse_library_browser.py` for isolated app/worker setup, `rehearse_accessibility.py` for real browser checks, reporting/restore helpers for isolated export and recovery. New modules are proposed only where current APIs do not expose the needed domain functions. Do not add a second score authority store.

No new paid service, real learner collection, external write or model serving authorization is implied. Original synthetic scans and fictional actors suffice for local integration. Actual OCR/extraction binaries must execute on image/PDF bytes: supplied symbol dictionaries are only component fixtures. Offline local engine selection is an implementation spike with pinned dependency/license and image-fidelity output; inability to handle a handwriting class must return explicit manual review, never be reported as handwriting accuracy. Arbitrary handwriting-quality comparison remains outside synthetic mechanics.

Scope: all parent005 34 obligations/203 child requirements are inherited; repair obligations RM01–RM16 and their children add enforcement rather than replace parent cases. Parent004 O01–O36 and 14 variants plus affected E01–E30 routes remain required. Re-read any changed parent inventory at implementation start; reject unexplained added/removed children instead of assuming these counts are permanently current.

## Constitution check

All 11 authoring laws apply. Observable user journeys and exact oracles are in spec and obligations; consumer/control research traces current functions and missing routes; test profiles require persisted events, all transformations, identity controls, negative/control pairs, real processes and sibling views/downloads. Former component tests remain useful lower-level checks. They cannot close Law 8/9 real-path requirements. Legal references in the constitution are not re-certified by this engineering plan. No governance exception or new confidence-based auto-approval is proposed.

## Delivery sequence

| Wave | Work | Mandatory exit | Effort estimate |
| --- | --- | --- | --- |
| R0 | Archive status/manifests; install correction overlay and reopen-map; stop inherited helper-only evidence from asserting LOCAL ready | Old receipts retained; each old task has explicit implementation vs verification status | 1–2 engineer-days |
| R1 | Boundary profiles, execution/identity checks and dependency manifests | Old CM12/CM23 evidence rejected for missing boundary; valid real-path control remains accepted | 3–5 days |
| R2A | Paper extraction, persistence, review UI and scoring bridge | Raw bytes → actual extraction → persisted correction → outbox/scoring process → teacher readback | 6–10 days |
| R2B | Blueprint and differentiated assignment routes/UI | 5/5/10 matrix and three variants round-trip into real learner assignments without source drift | 4–7 days |
| R2C | Approved feedback jobs, proper documents and independent parsers | Queued multi-format downloads render correctly and agree with approved DB revisions | 4–7 days |
| R3 | Actual browser accessibility, historical identity controls, full proof-depth audit | Required pages work at 390px, 200% zoom and keyboard; no inherited mock-only gaps remain hidden | 3–5 days plus discovered work |
| R4 | Scope qualifier, final immutable run, independent challenge | Every selected LOCAL child and inherited route has current profile-compliant evidence; SCHOOL/COMPETITIVE remain explicit | 2–4 days |

Estimate: 23–40 engineer-days plus any newly discovered inherited gaps, not a calendar guarantee or AI speedup promise. Re-estimate after R1 and the first real paper journey. Parallelize R2 fixture/UI design only with disjoint file ownership; shared migrations, worker routing, dispatcher changes and final qualification serialize. Up to three specialists plus coordinator may work concurrently. Implementer cannot issue its own independent challenge approval.

## R0 — Reconcile the ledger without erasing history

Create a new run and manifest; preserve original `final.json`, parent receipts and checkbox history. Record a supersession overlay with reason, affected CM/RM IDs, original evidence reference and current status. Minimum reopen set: CM08/CM12/CM15/CM17 integration and verification, CM23 browser verification, CM34/final reconciliation, plus CM25/CM28–CM33 actual external verification. All other V tasks require proof-depth audit before renewed qualification because the common dispatcher admitted only JUnit proof.

An E task that actually tested a helper may stay COMPONENT_VERIFIED. An I task with a helper but missing UI/route/worker is PARTIAL_IMPLEMENTATION. V tasks requiring missing boundaries become VERIFICATION_REQUIRED. External AI-preparation subchecks stay separate from EXTERNAL_REQUIRED actual observations. RM01 produces the proposed checkbox/status diff and applies the exact reviewed mapping; never mass-uncheck useful implementation work or mass-check tasks from a parent pass count.

Do not rename a failed readiness claim as accepted with a footnote. Presentation must show current unresolved LOCAL requirements beside historical test counts. The new evidence-profile version rejects old receipts for renewed readiness with `LEGACY_RECEIPT_UNQUALIFIED`; it does not destroy them or assert the old tests did not run.

## R1 — Require semantic proof, not merely valid receipts

Define a fixed, versioned profile per parent child: COMPONENT, API_DB, BROWSER, WORKER, DOWNLOAD_RENDER or combinations. A manifest for each profile lists required artifact types and correlation fields. Browser proof requires actual served URL/assets, action, HTTP response, authoritative follow-up read, rendered state, screenshot and console/network record. Worker proof requires real process/build/config identity, claim/lease, input snapshot, completion and downstream read. Download proof requires downloaded bytes, scoped manifest, independent content parser and document rendering where applicable.

Artifacts must agree on run, tenant, actor, learner, assignment, job, evaluation revision, input digest and timing. A PNG or process log belonging to another run cannot satisfy a required type. Negative/control evidence has separate observed outcomes. A pure helper can be AI_VERIFIED as COMPONENT, but aggregation rejects it for WORKER/BROWSER requirements with `BOUNDARY_EVIDENCE_MISSING`. Ordinary pytest may orchestrate a real browser/process; the distinction is evidence of actual execution, not which command launched it.

Require subprocess exit zero **and** exactly the intended JUnit testcase inventory, with no missing/duplicate/skipped/error cases. Bind the test case's collected node ID; stale XML is rejected by new artifact ownership and execution timestamps. Capture process failures even if XML says passed. `verifier_id='independent-suite'` alone proves no independent review: an independent challenge receipt needs a separately executed verifier command/identity and reproduced negative/control artifacts.

Freeze the union of declared relevant files and discovered imports/assets before execution: dispatcher/qualifier/schema/catalog, generic test loader, every `_competitive_cm*.py` reached, conftest/support fixtures, transitive Python files, `.js`/`.mjs`/HTML/CSS actually served, model/tokenizer/config, migration checksums, lockfile, installed versions and runtime fixture/config manifests. Discovery runs before the candidate freeze; final execution must not consume undeclared imports. Absolute local paths normalize to canonical repository paths with symlinks resolved; duplicate aliases cannot bypass identity. Declared large external artifacts have exact digests and allowed immutable roots.

Compare before, worker start, publication and after-run manifests. Source mutation while tests run, adding a new dynamically loaded case module, changing workspace.mjs while workspace.js is unchanged, modifying a fixture or changing device/model config yields `MANIFEST_CHANGED_DURING_RUN` or `UNDECLARED_RUNTIME_INPUT`. Untracked code is included. Never put secret values in evidence: publish secret configuration identifiers/digests from restricted capture, not plaintext. Hashes bind bytes, not permission or pedagogical truth.

## R2A — Real paper pipeline

Keep PaperImportEmulator as a unit-test reference only. Add tenant-scoped paper import/source page/transcription revision records, using the next available additive migration number. Raw object bytes and template version are immutable. Idempotency uses tenant+actor+operation+payload digest and explicit learner/assignment mapping; same scan can legitimately exist in another authorized tenant without exposing cross-tenant existence.

Browser uploads supported two-page OMR template PDF/images, sees real extraction job progress, reviews region overlays/alternatives, corrects `v=t/s` to `v=s/t`, maps the verified learner and confirms expected revision. Actual extraction runs in a separate process against admitted raw bytes. Unsupported template, missing page, ambiguous learner, duplicate question region, nonfinite confidence and uncertain symbols enter review or explicit 422 validation; none can create final marks. Low confidence is a diagnostic review rule, not a calibrated accuracy guarantee.

Confirmation transaction persists the correction and outbox intent together and calls the existing submission policy path; no fake `paper-submission-*` identifier stands in for an actual submission row. Scoring worker consumes that snapshot, creates MODEL_DRAFT/PENDING_REVIEW and enters the existing teacher approval/projection workflow. Correcting transcription creates a new revision and explicit rescore, not an overwrite of historical student work. A valid unchanged scan follows the same path without manual correction.

Rehearse kill after extraction claim, kill after confirmation commit, two concurrent confirmations, response loss/retry, permission revocation and stale lease publication. Inherit current 120-second lease and max-five-attempt policy only after checking the exact job family. Final confirmation, idempotency and publication are database-fenced. Account/class switching must cancel late progress responses and never reveal another learner's page.

## R2B — Blueprint and differentiation wiring

`api/questions.py::build_blueprint` is a selection helper; add scoped persisted blueprint endpoints and wire question studio controls to them. Server queries the actual permitted bank with effective grade/strand/type/demand filters, handles 41 matching rows across a 40-row page, and builds exactly 20 items in cells 5/5/10. Missing cells produce explicit INCOMPLETE and no published assessment. Never pass caller-authored bank dictionaries as authoritative content. Preview records pinned question/rubric/source revisions; publishing rechecks rights and expected revision and produces a normal assessment assignment.

`domain/pedagogical_recommendations.py::build_variants/assign_variant` must be called by the application/API layer. Store parent objective/source/rubric revision and selected membership snapshot. Teacher preview and approve produces real easy/standard/stretch learner assignments through the existing assignment mechanism, not an in-memory membership list. Student fetch/submit, teacher queue, analytics and exports trace back to the variant. Unknown mastery recommends collecting evidence; accommodations remain distinct from a different objective.

Verify selecting group A then B with unsaved changes, null/reset accommodation, stale variant revision, future membership changes and foreign learner injection. Changing a base question after assignment leaves the historical variant intact. Do not merge team-assignment and assessment-assignment stores implicitly: use their existing explicit contracts and distinct routes.

## R2C — Export jobs and real documents

Use approved evaluation revisions from the database to create a feedback bundle manifest. Reuse the existing export/durable worker pattern, with a distinct job type if needed, and expose prepare/status/download controls. Filter by tenant/class/learner and current approved revision before paging. Pin selection and recheck actor rights and revision validity before publication/download. Correction or retraction during queueing invalidates current-use publication with 409 EXPORT_STALE; historical exports are outside this release; never silently use the wrong version.

Replace marker-only PDF output with a valid page tree, fonts and actual visible feedback. Use an installed maintained renderer chosen after verifying local availability; no paid dependency is assumed. DOCX must encode text safely and render ordinary WordprocessingML, including `&`, `<`, `>`, Vietnamese diacritics, long multiline feedback and page breaks. A hidden custom JSON part is optional metadata and cannot be the content oracle.

Parse CSV with a separate reader, XLSX actual worksheets, DOCX visible XML plus office/PDF rendering, and PDF through an independent parser/renderer. For every format compare exact learner identities, confirmed ticks, revision, source anchors and displayed text against an independently queried fixture oracle. Render all pages in the bounded corpus and inspect missing glyphs, clipping, mixed learner pages and key leakage. Tamper visible text while preserving the private JSON part: the evaluator must fail. A valid JSON marker with no readable pages is `ARTIFACT_NOT_RENDERABLE`.

Worker crash after file creation but before manifest commit leaves no exposed orphan. Atomic publication requires immutable bytes and a matching manifest; replay results in one READY bundle. Separate per-learner feedback files and answer keys have independent access controls. Test each listed format rather than letting PDF success stand in for DOCX/CSV/XLSX.

## R3 — Browser and inherited regression scope

Exercise the actual served workspace, question studio, paper review, teacher review, variant planner, learner exam and export status pages. Desktop 1440px, mobile 390px, real 200% zoom, keyboard-only traversal, focus trap/Escape/return and visible error/pending/approved states all require real interactions and screenshots. Assert DOM geometry, scroll dimensions and actual activeElement/accessible names, not `responsivePlan` return values. Force a 520px unshrinkable control, remove a Tab target or disconnect a handler as negative controls; the browser suite must detect each while normal page controls pass.

Retain CM11 student-scoped idempotency migration/query controls through actual same-key A/B API submission plus browser actor/assignment transitions. Retain CM16 explicit concept snapshots under live question edits and separately label legacy missing/null fallback. Legacy live fallback is not historical pinning; if the product contract requires pinned history for legacy rows, migrate only provable historical values and otherwise show LEGACY_UNBOUND/unknown rather than invent them.

Audit every parent child, not only the five initially observed groups. Pay particular attention to CM03: an optional two-attempt helper guard is not the planned 1000-attempt, real-clause/concurrency/cold-start performance experiment. Check CM04 model/custody, CM19 actual simulator transport, CM20/21 authorization/deletion, CM22 process recovery, CM24 end-to-end AI timings and CM27 alert/rollback paths. A fixture dictionary saying authorized/delivered/complete is not the real boundary. Any newly found gap creates a mapped remediation item; final closure requires the complete inventory, not a sample audit.

## R4 — Qualifier and final release evidence

Separate TEST_COMPONENTS results from LOCAL readiness, COMPETITIVE trials and SCHOOL acceptance. LOCAL requires all parent local obligations and inherited applicable routes at their declared evidence levels. COMPETITIVE adds actual allowed comparator execution. SCHOOL = LOCAL + CM28–CM33 (genuine A1–A6 through the existing acceptance evaluator); COMPETITIVE = LOCAL + CM25. Comparator trials are not a SCHOOL prerequisite in this version. This plan retains parent normative separation: comparator access is not a substitute for A1–A6 and absence of access does not block LOCAL.

Current hard-coded external blocking is safe against false acceptance but not a complete future qualification path. Plan a validated external-evidence adapter with fail-closed missing/rejected/expired behavior, delegated existing authority checks and exact environment/purpose/cohort binding. Synthetic fixtures test this adapter's decisions; they never generate real approvals or change serving flags. Genuine external inputs remain absent until supplied.

Final independent verifier receives the frozen catalog and manifest, executes the mandatory negative/control challenge and independently parses selected output artifacts, then reconciles **all** selected/executed/evidenced IDs/children and their profiles. Unexecuted, stale, mock-only or structurally valid but insufficient receipts block LOCAL. Refresh task states only from those reconciled results. A source fix during qualification creates a new run; preserve the failed run. No mutation or source edits during final evidence generation.

## Data model, contracts and recovery

See [data-model.md](data-model.md), [contracts/interfaces.md](contracts/interfaces.md), [evidence-contract.md](evidence-contract.md) and [consumer-research.md](consumer-research.md). Migration order: new tables/indexes → dual-compatible reads → feature-gated writes → isolated migration/restore test → complete UI activation. Do not drop legacy receipts, overwrite approved evidence or renumber existing migrations. Rollback stops new paper/blueprint/variant/feedback dispatch and returns to prior approved/manual workflow; historical records remain readable.

Local launch/rollback/verification ownership is assigned to separate AI operator roles; actual school operators remain external. Watch the complete first end-to-end cycle plus backlog drain in the isolated run. Abort on cross-tenant exposure, wrong learner, unauthorized authority event, missing committed job, invalid document, source drift or failed restore. Retain failure samples and preserve the unaffected control tenant. Before any school pilot the existing A4/A5 ownership, deployment, recovery and authorization gates must be satisfied. No risk waiver is implied.

## Obligation ledger and execution handoff

[obligations.json](obligations.json) maps RM01–RM16 to FR, existing CM IDs, exact negative/control cases, code paths and R-task E/I/V chains. [tasks.md](tasks.md) is the executable planning handoff. Proposed evaluators/runners are marked PLANNED until implemented. Existing helper tests remain; new boundary runners complement them. [reopen-map.json](reopen-map.json) preserves old task IDs and identifies scope-specific reopening. Authoring-only validation cannot certify implementation.

## Complexity and design tradeoffs

Prefer extending current components to building a second platform. Broader dependency manifests cost hashing time but prevent stale proof; cache digests only by trusted immutable content. Full browser matrices cost more than helper tests but are mandatory for actual UI claims. OCR review increases manual/agent interactions, which remain in task timings. Valid document renderers add dependencies but are necessary for usable downloads. Versioned evidence profiles prevent silent strengthening of old receipts at the cost of explicit requalification. These are bounded costs directly tied to observed escapes.


Current-use export contract: correction or retraction during queueing or after READY makes the old bundle unavailable with HTTP 409 `EXPORT_STALE`; regenerate against current approved revisions. Historical audit exports are outside this remediation release. School scope is LOCAL + CM28–CM33; competitive scope is LOCAL + CM25.
