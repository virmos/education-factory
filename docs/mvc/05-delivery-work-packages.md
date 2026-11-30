# Delivery work packages

All tasks below are **planned**, not completed. These are the core application packages T00–T17; the mandatory expansion T18–T29 and A1–A6 acceptance gates are in [document 08](08-mandatory-mvc-capabilities.md). Completing this file alone does not complete the expanded MVC. Estimates are engineer-days including focused implementation tests and review, excluding customer recruiting and curriculum-authoring time. Use the dependencies, not ticket numbering, as execution order. Do not advance a milestone by hiding a failed negative case or marking a known gap as “demo only.”

## Work breakdown and capacity

M0–M5 below label core development milestones. They do not replace G0–G4 in document 08; completing M5 is only a prerequisite to final G4 acceptance.

| Task | Package | Depends on | Engineering days | Primary owner | Milestone |
| --- | --- | --- | --- | --- | --- |
| T00 | Capture regressions and route the harness | None | 2–3 | Backend + QA | M1 |
| T01 | Customer task contract and truthful UI | None | 1–2 | Product + frontend | M0 |
| T02 | Typed API, modules, migrations, application boundary | T00 | 4–6 | Backend | M1 |
| T03 | Scoped principals, memberships and session contracts | T02 | 4–6 | Backend | M1 |
| T07 | Reviewed content and fixture contracts | T01, T02 for loader | 2–3 | Curriculum specialist + backend | M0/M3 |
| T06 | Evidence revisions and resumable review | T03, T07 | 5–6 | Backend + frontend | M1/M2 |
| T04 | Strict import, correction and idempotency | T03, T06, T07 | 5–6 | Backend | M1/M2 |
| T05 | Correct class matrix and source drill-down | T04 | 3–4 | Backend + frontend | M2 |
| T08 | Entity-specific navigation and evidence drawer | T03, T06 | 4–6 | Frontend | M2 |
| T09 | Real group assignment and team handoff | T05, T08 | 4–6 | Full-stack | M2 |
| T10 | Candidate reasoning and verification states | T06, T07, T08 | 4–5 | Backend + curriculum specialist | M3 |
| T11 | Practice, administration and reviewed follow-up | T07, T09, T10 | 5–7 | Full-stack + curriculum specialist | M3 |
| T12 | Claim compiler and safe edit contract | T06, T07; integrate T11 results | 4–6 | Backend | M1/M4 |
| T13 | Bulk comment review and approval | T08, T12 | 3–4 | Frontend | M4 |
| T14 | Scoped CSV/XLSX export and manifest | T03, T12, T13 | 3–4 | Backend + administrator reviewer | M4 |
| T15 | Print, responsive and keyboard completion | T07, T08, T11, T13 | 2–3 | Frontend + QA | M4 |
| T16 | Real measurements and evaluation views | T01, T05, T09, T13 | 1–2 | Product + full-stack | M5 |
| T17 | Integrated gates, recovery and rehearsal | T04–T16 | 2–3 | QA + technical lead | M5 |
| **Total** | | | **58–82** | | |

The **58–82 days** above cover the core application only. T18–T29 add **77–119 technical days** for required training, vendor, production and field validation: **135–201 combined**, or **162–242 with 20% reserve**. Use the **16–24 week conditional envelope** and staffing/external dependencies in document 08. The earlier 7–10 week local-only estimate is superseded; production controls are now mandatory MVC work.

Separate work: formative product research/baselines 4–6 days spread across sessions; curriculum authoring/review 6–10 specialist-days plus teacher review; school administrator template review 1–2 sessions. Field-study delivery, training-data labeling and external review add the work described in document 08. Those dependencies cannot be replaced by generated fake signoffs. One engineer cannot sustain the proposed 3–4 FTE parallel schedule: 162–242 reserved technical days alone represent roughly 33–49 five-day working weeks, before external waits or specialist capacity gaps.

## T00 — Capture the actual escapes before fixing them

**Files:** add `feature_list.json`, `docs/general_harness/harness.md`, `tests/integration/test_review_regressions.py`, `tests/e2e/context-and-approval.spec.*`, isolated fixtures and `scripts/verify_mvc.py`. Retain existing tests as historical characterization while updating expectations explicitly.

Implement reproductions for R01–R16, prioritizing wrong learner, unsupported progress, arbitrary edit approval, unapproved exports, repeat-preview failure, changed-file duplication and invalid transitions. Each bug case includes a valid control. Use a temporary DB and actual API/server for request semantics. Existing review probes are a starting point, not the final test oracle.

Record fail-first evidence and stable requirement IDs before the corresponding code change. Add source hashes/build ID, fixture hashes, run ID and command outputs to each run's evidence. The harness must fail when a required category or scenario was skipped; distinguish unsupported environment from application failure.

**Accept:** R01–R07 are demonstrably failing under the current implementation and become blocking regressions after repair. Tests must not simply check a `grounded=true` flag. E01/E03/E06/E07/E08 in document 06 map to executable scenarios. Never commit an unrelated permanent red release suite: keep characterization/fail-first runs recorded and land each repair with the applicable regression.

## T01 — Fix the promise and agree the customer task

**Files:** `index.html`, future `web/views/overview.js`, `demo/mvc-v1/manifest.json`, customer-session templates under `docs/mvc/validation/`.

Remove or explicitly mark unsupported 32%, 100%, weekly-active and static 11-person claims. Render no-data states from server state. Replace core mixed-language developer terms with reviewed Vietnamese. Define one selected school/result/export workflow, required source preparation and exact next-lesson task using document 02. Record a labeled example-profile fallback if no school template is available.

**Accept:** empty fixture shows no invented pattern, time saving or grounding guarantee. Product owner has a baseline protocol and scheduled reviewer roles, or an explicit field-validation blocker. T01 does not manufacture interview results.

## T02 — Establish a safe, typed and replaceable application boundary

**Files:** `server.py`, `src/khtn/main.py`, `api/`, `persistence/`, `pyproject.toml`, lockfile, configuration sample and launch scripts.

Extract an app factory, database unit of work, domain service interfaces and response schemas. Add ordered migrations with a schema-version table. Migrate a copy of current synthetic data; report incompatible rows instead of silently coercing them. Keep a launcher compatible with local development, but target PostgreSQL for acceptance. Coordinate the storage/identity deployment with T23; do not implement a separate SQLite acceptance stack first.

Replace arbitrary `/demo/` file resolution with an explicit manifest allowlist; resolve canonical paths and reject escapes. Set body/file/row limits, centralized error codes, allowlisted Host/Origin checks for local operation, no debug stack traces to clients, and static-only file serving. Bind local demo to loopback; reject non-loopback configuration for synthetic demo identities. Serve no data/source/evidence directory through a catch-all static route. Remove destructive reset from normal API or require an explicit local presenter session and synthetic database marker.

**Accept:** clean setup from locked dependencies, migration from empty and copied old DB to the target schema, protected source path, controlled invalid-payload errors and permitted fixture download. E09/E11 are core checks; final production acceptance additionally requires T23/T24 and A4.

## T03 — Enforce real scope and identity contracts

**Files:** `domain/scope.py`, membership/grant migrations, `api/session.py`, `web/api.js`, session UI and access tests.

Implement the server-resolved principal and membership policy used by actual OIDC-authenticated users; T23 supplies deployment/provider integration. Do not trust an actor ID header or selected display name as authorization. Resolve actions through tenant, class membership, dates and sharing grants. Session switching clears browser data. Fictional role shortcuts are allowed only in isolated developer fixtures and cannot satisfy MVC authentication acceptance.

Cover students, evidence, group membership, assignment assignee, hypothesis, check, activity, comment, export, audit and any artifact route. Add composite scoped constraints and consistent not-found behavior. Use real session revocation, CSRF/origin controls and HTTPS in the acceptance deployment; verify the identity provider and scoped database configuration with T23/T24.

**Accept:** KHTN sees assigned class; Math sees only explicitly shared class; unassigned teacher and second tenant cannot enumerate or mutate it. Role switches cannot display cached previous-session content. E03/E04/E09. Admin metadata access does not imply access to raw learner text.

## T07 — Publish the minimal content and scenario slice

**Files:** `demo/mvc-v1/`, curriculum/template schema and loader, `tests/unit/test_content_contracts.py`, reviewer records.

Create the exact 164-row and learner-control fixtures in document 02. Publish 8–12 concept nodes and 10–18 justified edges with explicit source and rights metadata; do not reuse “PUBLISHED” as proof that real teachers reviewed the seed. Author at least three discriminating checks and three practice templates with alternate follow-up forms. Review the grade/unit appropriateness, complete chemistry context, numeric/unit keys and Vietnamese wording.

The loader validates graph acyclicity, node/edge membership in snapshot, allowed outcome mappings, template completeness and answer-key constraints. An independent expected-count manifest must not call the production aggregation function to compute its own expectations.

**Accept:** two actual reviewers accept every shown template/path, or the demo is explicitly an internal content draft and M3 is blocked. New fixture counts are 163+1 before correction and 164 after correction; original 42+1 remains an adversarial regression case. E01/E02/E05.

## T06 — Preserve evidence and let teachers finish review later

**Files:** `domain/evidence.py`, evidence/assertion/revision/dependency migrations, `web/views/review.js`, capture components.

Implement typed assertions, actual observed time, immutable approved payloads and supersession. Saved capture selects any allowed class/student; start from no preapproved concept. Suggest from published aliases/assessment mapping, allow search, and require selection. Add durable review, quarantine, redaction, discard and correction screens. All free-text fields use the shared content policy.

Corrections create a new revision with reason and invalidate dependent drafts, approvals and prepared exports transactionally. Audit stores IDs/action/category, not raw sensitive text. Handle concurrent reviewers with expected versions.

**Accept:** save → close → refresh → reopen → review works; unapproved and quarantined assertions never appear downstream. Reapproval cannot mutate old payloads. One correction stales the exact affected objects and leaves the unaffected control learner unchanged. E02/E08/E09.

## T04 — Make import semantics reliable under real user retries

**Files:** `domain/imports.py`, result identity/current-revision and preview migrations, import UI, adapters and fixtures.

Implement strict preview/revision/commit semantics from document 04. Tie rows to tenant, selected class/attempt, question/criterion version and teacher-scoring vocabulary. Make logical result identity independent of file bytes. Add fingerprint-bound idempotency responses; do not reuse `UNIQUE(checksum,status)`.

Show per-row errors, multiple header errors, missing coverage, duplicate rows, and current-result conflicts. Allow row correction with provenance or a replacement file/new preview. Commit revalidates scope/mappings; zero unresolved errors and one atomic transaction. Explicit correction mode requires old revision and reason, supersedes evidence, and invalidates consumers.

**Accept:** original invalid file cannot commit; corrected file commits exactly once; concurrent click/retry/rename/reorder do not double counts; same key/different payload returns 409; transaction fault leaves zero partial results. Bad headers display an actionable error without a JavaScript exception. E01/E08. XLSX input is a separately estimated 2–4 engineering-day option if M0 makes it essential; update capacity before adding it.

## T05 — Deliver a class view that reconciles

**Files:** `domain/trends.py`, trend/group-source API, `web/views/class.js` and `group-detail.js`.

Implement current-result projection and per-item/concept grid with explicit class/attempt/period scope. Distinguish result rows, observed learners, eligible learners, missing and mixed outcomes. Use one projection for headline, matrix and drill-down. Expose query fingerprint and exact source IDs to group creation; render truthful axes.

**Accept:** 11/42 unit, 3/42 chemistry, two-person overlap, 12-person union, q4 38/42 coverage; second class unchanged. Reimport leaves all counts unchanged. Correction alters only the relevant source cells and proposed group fingerprint. E01/E02.

## T08 — Remove global learner state and make evidence inspectable

**Files:** `app.js` split into `web/{state,routes,api}.js`, profile, timeline, evidence-drawer and dialog components; student detail APIs.

Replace `selected_student=stu-001`, global latest hypothesis/comment/intervention and hardcoded roster truncation. Add selected class/student/period routes and paginated roster search. Fetch or cache by entity/scope key; abort or discard obsolete requests. Modal actions carry actual resource IDs and expected revisions. Support hyperlinks from claim → assertion → source/revision while retaining the selected learner.

**Accept:** creating Minh's hypothesis then opening An shows An only; a delayed Minh response cannot populate An; reopen/switch/refresh and period changes retain correct identity. Source drawer exposes actual matching provenance and safely handles revoked access. E03/E06.

## T09 — Implement the class group and colleague handoff

**Files:** `domain/collaboration.py`, group/member/assignment tables, team inbox and task detail UI.

Snapshot explicit selected learners and source query/revisions. Require purpose, assignee and due lesson/time. Authorize every group member and assignee scope. Implement open/accept/decline/complete/cancel states, acknowledgment and linked contribution/check. Display task ownership and missing follow-up, not a static colleague name.

No Slack, email, Zalo or other external send is part of this task. A second session can see the persisted in-app assignment, respond and provide evidence. Revoked membership blocks subsequent access; already-administered member history remains intact.

**Accept:** actual 11-member assignment reaches Math session, can be declined or accepted, and requester sees response after refetch. Unassigned teacher is denied. Group CTA never opens an unrelated individual modal. E04.

## T10 — Explain candidates and enforce the verification boundary

**Files:** `domain/curriculum.py`, candidate/check domain code, hypothesis/evidence records and UI.

Implement graph snapshot/path identity, max-depth/cycle handling, per-learner evidence cutoff, source-event deduplication, descriptive evidence bands and conflict rules. Show candidate reasons and let the teacher choose a candidate or abstain. Generate a candidate-specific complete check through the published template engine.

Implement check DRAFT → APPROVED → ADMINISTERED → REVIEWED, explicit per-item teacher outcomes and separate candidate decision. Require matching reviewed evidence for SUPPORTED; retain unresolved and dismissed paths. Do not allow a UI state badge or arbitrary decision endpoint to bypass prerequisites.

**Accept:** positive-only/sparse/stale/conflicting/duplicate-source fixtures produce their reviewed expected states; depth/version errors cannot surface unpublished content; nonexistent or stale approvals fail. Supported requires the matching reviewed check. E05/E08.

## T11 — Make the activity and follow-up usable

**Files:** `domain/instruction.py`, attempt/item-review/exit-ticket tables, canonical content rendering, activity/result UI.

Implement explicit exploratory-group/exploratory-practice/targeted-practice purpose rules. Bind selected candidate and template; require preview approval, actual administration and individual item reviews. Add learner attendance/missing-result states. Group completion cannot imply every member improved. Support alternative follow-up form and preserve conditions/rubric for valid comparisons.

Enforce optimistic transitions, request idempotency, and unique evidence source per reviewed attempt/item. A repeat result command returns the original result, while a changed result becomes an explicit correction. Never default to success/improvement.

**Accept:** ratio candidate receives ratio content; complete worksheet/key agree; absent learner remains unobserved; exit before administration fails; double exit creates one record; unresolved/dismissed candidate cannot become targeted confirmed-gap practice. E05/E08.

## T12 — Make the evidence promise enforceable

**Files:** `domain/claims.py`, claim schema/policy, canonical renderer, comment revision and dependency storage; connect bounded gateway.

Implement per-reference predicate, learner, concept, direction, time, independent-source, task-family/rubric and conditions checks. Define narrow `demonstrated`, `needs-practice` and `improved` clauses. Separate semantic eligibility from final phrase selection. Render only validated clauses and bind source/claim/template/text hashes.

Structured edits rebuild and revalidate; arbitrary final prose cannot be saved as grounded. Clear approval on every changed revision. Connect the required trained concept model through T20 and record actual execution/checkpoint provenance. Deterministic clause rendering/fallback remains; no model output can broaden eligible facts. Revalidation runs at approval and export, not just draft generation.

**Accept:** needs-practice-only never renders progress; cross-concept positive evidence and unsupported step-presentation fail; score/rank injection is rejected; reversed/incomparable dates fail; valid positive-only and comparable-change controls succeed with narrow wording. E06/E08.

## T13 — Build a real reporting queue

**Files:** batch/comment APIs, `web/views/comments.js`, clause editor and source drawer integration.

Select class/period and learners; return individual draft/insufficient/error states with stable IDs. Filter/paginate rows; open any learner; show final approval and staleness. Provide wording variants, clause removal and supported next-step selection. Require explicit approval for each final revision; no global “approve all.” Retain unsent edits on recoverable errors and prevent stale response overwrites.

**Accept:** at least three ready, two insufficient and one stale control profile render correctly; all source buttons open matching evidence; changed clause clears approval; switching learner/period never carries another draft. E03/E06.

## T14 — Deliver the exact approved file

**Files:** export profile/manifest tables and service, CSV/XLSX renderer, export preview/report UI, independent artifact tests.

Replace unrestricted GET export with protected manifest creation/download. Implement strict current approved revision selection by class/period/student. Require explicit missing-row policy; show exclusions and reasons. Use one row projection for both formats, preserve string IDs, guard formula-like fields, apply profile length/encoding/newline rules, and save actual checksums.

Use a maintained workbook reader/writer from pinned dependencies. Add actual validation JSON/report alongside the file. Recheck staleness and authorization at download. Remove old permissive export URLs when the new flow lands.

**Accept:** parsed CSV/XLSX equal the manifest; DRAFT/STALE/wrong-class/wrong-period never leak; newer unapproved revisions are excluded; leading-zero IDs/diacritics survive; exact school profile is verified. E07/E08/E09 close export correctness only. Actual authorized vendor delivery/readback in T21/T22 and A3 is required for MVC acceptance.

## T15 — Complete the physical and browser interaction

**Files:** shared worksheet/key templates, print CSS, `styles.css`, modal/navigation components, E2E accessibility checks.

Render student A4 sheet and separate key from the same versioned content. Ensure supported activities fit one page with no clipped Vietnamese diacritics. Verify desktop and 390 px mobile layouts, keyboard-only critical tasks, modal labels/focus/return, status beyond color, and 200% zoom. Remove fake buttons/statuses or implement them.

**Accept:** worksheet and key artifacts match content hashes; student sheet contains no answers; actions remain visible/reachable; capture/review/source drawer/export work on supported browser sizes. E05/E12. Installability/offline support is deferred and not advertised.

## T16 — Measure benefit rather than display assertions

**Files:** `telemetry.py`, content-free task events, evaluation queries/views and customer session report template.

Instrument task started/saved/reviewed/approved/abandoned, source preparation, correction events, source opens, handoff acceptance and missing follow-ups. Use monotonic active-time measurement with idle/background handling; server timestamps measure elapsed time separately. Associate synthetic session IDs with matched manual/app tasks. Avoid learner names/text in telemetry.

Compute metrics with explicit numerator, denominator, window and scenario/build. No paired baseline means unavailable savings. Export an evaluation summary of quality, timing and customer decisions without manufacturing adoption or live-student outcomes.

**Accept:** known timed fixture/session events produce expected counts; failed/abandoned tasks remain in denominators; teacher UAT records raw times and quality judgments. E13 and document 02's concept gates.

## T17 — Prove the core workflow before expanded acceptance

**Files:** `scripts/verify_mvc.py`, `scripts/seed_mvc.py`, restore/rehearsal scripts, run manifests and `docs/mvc/validation/` reports.

Run all mapped checks on the same build and synthetic fixture version; inspect generated print and spreadsheet artifacts. Include state refresh, two-user handoff, changed input, sparse/conflicted learner, stale evidence, duplicate request, invalid file, unsupported clause and service restart. Restore a copied synthetic database or reseed from manifest and repeat the business-count checks. Record differences; do not restore the user's working demo as a testing shortcut.

Freeze source/dependency/schema/content/renderer/fixture versions for rehearsal. Run the core synthetic flow repeatedly, then let teachers perform formative independent tasks. T29 runs the final twelve-minute trained/integrated MVC script after A1–A6 evidence is complete. Record technical and concept gates separately. Package a known-good seed, exact run commands, demonstration assets, failure branches and honest limitations.

**Accept:** every applicable core-workflow evidence row is complete; zero known blockers R01–R16; three reproducible core rehearsals and a formative task report. This is a prerequisite to final acceptance, not a substitute for trained AI, vendor readback, production/legal verification or the A2/A6 outcome studies. T29 closes the final integrated gate.

## First three working days

Day 1: freeze review reproductions and current file hashes; agree demo jobs, fixture and template ownership; replace unsupported visible metrics. Day 2: define scoped request/evidence/claim contracts, create migrations and fail-first API cases; curriculum specialist drafts the first complete check. Day 3: repair highest-risk entity/claim/export boundaries behind those contracts; demonstrate one scoped source-linked comment without invented wording. In parallel, ML starts T18 data/rights/baselines, the vendor owner starts T21 access/specification, and legal/evaluation leads start T25/T26. Avoid unrelated OCR, additional vendors or cosmetic dashboards.
