# MVC and demo readiness review — 6 September 2026

Advisory posture: suitable for a bounded, fictional-data workflow demonstration with the limitations below; not ready for the mandatory MVC acceptance or real school use. This review assesses the existing implementation and does not change product code, train models, or authorize an external release.

## Findings, in priority order

1. **P1 — Teacher-time analysis can declare success while excluding failed work.** `src/khtn/evaluation/studies.py:133` drops non-COMPLETE rows before accumulating time or quality; lines 165–168 can still set `criterion_met=true`. A fresh synthetic control with two completed paired tasks reports 50% savings. Adding 100 abandoned APP tasks of 100,000 ms each leaves that estimate and successful criterion unchanged, with only an excluded count changing. This contradicts the A6 requirement to include preparation/rework/failed effort. Require complete workflow-cost accounting or an inconclusive result when omitted work prevents it, with a regression against this probe before any savings evaluation. The independent acceptance dossier remains a separate gate; this finding does not mean school acceptance can be bypassed. Evidence: `evidence/codex-readiness-review-20260906-1305/timing-negative-control.json`.
2. **P1 for measurement readiness — UI instrumentation cannot yet measure the promised benefit.** `web/workspace.js:17` defaults events to SUCCESS and null durations; current callers never supply active/elapsed time or FAILURE/ABANDONED. The inspected live panel had 550 events and zero timed events. Implement task timing, failure/abandonment, preparation/rework accounting and manual baseline capture before collecting A6 evidence. The existing aggregate panel is appropriate only for explicitly limited operational counts.
3. **MVC blocker — A1–A6 remain unmet, with missing implementation as well as outside evidence.** E10 and E13–E19 are partial or planned; E15 and E19 have no executable routes. Only a local synthetic vendor receiver exists. School/vendor/deployment/legal/evaluation intake records are PENDING_INPUT with owners unassigned. All six records in the supplied acceptance templates were rejected freshly. Blank templates are not a completed dossier.
4. **ML blocker — no accepted model or reviewed curriculum release.** Current local app runs without `--with-inference`; manual fallback is the available presentation path. The existing September 6 ML diagnostic report records augmented stress top-three at 75–82.5%, below its proposed 90% target, and 40% accentless top-one. These are historical generated diagnostics, not a new evaluation in this review. Teacher reviews, rights-qualified data, independent held-out evidence and deployment qualification remain absent. Do not present generated-development accuracy as school performance.
5. **P2 — release reproducibility and status drift.** The repository has no commits and application files are untracked. Create a reviewed source/dependency/fixture release baseline before sharing a build. The tracker still references September 5 route statuses while current routing marks E08/E09 implemented. Use this review's source-fingerprinted routed evidence for current status; do not infer completion from old tracker prose.

## Readiness by domain

| Domain | Posture | Evidence or remaining requirement |
| --- | --- | --- |
| Architecture | Suitable local foundation | Browser modules → scoped FastAPI/domain/application services → PostgreSQL; separate export/vendor worker; optional inference. Legacy SQLite app is separate. |
| Teacher workflow | Verified locally | Import correction/replay, trends/source readback, learner scope, checks/practice/worksheets, collaboration and CSV/XLSX browser routes. |
| Data integrity and recovery | Local scope only | Immutable evidence, stale-source rejection, fenced outbox leases and local restore/restart routes. |
| Availability and capacity | Single-host demo only | App, DB and worker share the host fault domain; no target deployment failover or concurrent-load evidence. |
| Security and authorization | Local controls; school release blocked | Scope/session/authorization tests exist; intended OIDC/MFA/TLS/secrets, assessor and operating authorization remain pending. |
| ML and educational effectiveness | Blocked | No promoted model, independent reviewed holdout or authorized comparative outcome study. |
| Vendor | Blocked for real integration | Only explicitly synthetic receiver and local readback mechanics. |
| Teacher-time evaluation | Blocked | Instrumentation and analysis findings above, plus missing paired teacher measurements. |
| Release ownership | Unassigned | Presenter/recovery owner and school release owners must be named for the relevant event. |

## Presentation boundary and next actions

The bounded demo affects fictional local records only; it makes no external service commitment and has no live student-data or school-critical durability requirement. Stateful demo changes still persist: rehearsals use disposable fixtures where configured, while reporting/trend routes can create synthetic records in the running local demo. No source database was reset. Re-run preflight immediately before presenting and read counts from the screen (q3 was 10/42; overall difficulty union 11 on inspection).

Use the six-minute story in `demo-rehearsal.md`: question/group → source → learner/check/practice → reviewed comment → export/readback. Keep AI optional and explicitly unavailable/experimental; do not claim vendor synchronization, learning improvement or time savings. The first screen visibly labels development and fictional data. Desktop screenshot and live API/console trace were captured this turn.

Before the demo, the presenter should own start/recovery and watch the entire rehearsal/presentation. Abort the affected live step on unexpected errors, missing source/readback, wrong scope or stuck jobs; inspect request/job state before retrying. A recording is a disclosed fallback, not fresh evidence. Retain the current working source snapshot and local data backup for recovery; no production rollback or high-availability claim is made.

Before school evaluation, assign product/school, curriculum/ML, vendor, platform/security/legal and independent evaluation owners. Fix the two measurement findings, secure reviewed content/data and the supported vendor interface, freeze the authorized protocol and exact release, and complete A1–A6. Due gates are before the demo or before school evaluation as stated; no dates or risk acceptances have been supplied. No exceptions waive mandatory MVC gates.

## Fresh verification

- Full unit/integration suite: 224 passed, one dependency deprecation warning.
- JavaScript syntax: all README-listed files checked successfully.
- Running demo preflight: 16/16 checks; READY_FOR_SYNTHETIC_DEMO.
- Empty acceptance templates: accepted=false, all six mandatory records invalid.
- Full routed harness: 35 commands returned zero; 11 routes VERIFIED (E01–E09, E11, E12), 8 BLOCKED (E10, E13–E19); no FAILED routes. Source manifest unchanged and all recorded log/artifact hashes verified. Overall technical_success=false and mvc_acceptance=UNMET, as required for incomplete mandatory routes.
- Exact negative-control finding: retained; not fixed by this review.

Evidence context and phases: `evidence/codex-readiness-review-20260906-1305/run.json`. Full route artifacts: `evidence/codex-readiness-routes-20260906-1305/`.

## Loop 2 update — 6 September 2026

The implementation gaps called out above were rechecked in a fresh run. Task
timing now records active versus elapsed time, hidden-tab pauses, scoped
abandonment and terminal events across the teacher workflows. A browser
negative control captured a timed abandonment and proved that the next attempt
starts with a clear clock. This makes the product observable for a future
paired workflow study; it does not satisfy the study or savings gate.

The source drawer now continues to the same learner profile. E02's browser
route passes 8/8 checks for projection, denominators, source readback,
continuation, stale-response rejection, class switching and logout clearing.
The initial loop-2 run also caught a telemetry privacy rejection for the
literal `student` label; the metric now uses content-free `pupil|teacher`
codes, and E05/E08 plus the final route pass.

Fresh evidence: `evidence/codex-demo-gauntlet-20260906-02/run.json`,
`evidence/codex-demo-gauntlet-20260906-02-final/checks.json`,
`evidence/codex-demo-gauntlet-20260906-02-final/E02-3-artifacts/overview.json`,
`evidence/codex-demo-gauntlet-20260906-02-final/E13-1-artifacts/task-timing.json`
and `evidence/codex-demo-gauntlet-20260906-02/readiness-final.json`.
The final local suite is 237 passed with one dependency warning; routed status
is 11 VERIFIED, 8 BLOCKED and 0 FAILED. MVC acceptance remains UNMET because
the paired study, reviewed/promoted model, school/vendor authorization,
production security/legal/deployment and other A1–A6 evidence are still open.

## Loop 3 update — 6 September 2026

The opening workspace now has a reversible presentation mode that keeps the
teacher narrative visible while hiding operational measurement, plus a
source → priority group → teacher confirmation evidence spine. The browser
rehearsal verifies focus/restoration, source-to-learner continuation and the
existing scope/stale-response/logout boundaries. Defensive projection bounds
malformed counts before rendering. A clock-rounding regression also preserves
`active_ms <= elapsed_ms`; the retained E13 failure and repaired rerun prove
that boundary on the browser surface.

Fresh loop-3 evidence is recorded in
`evidence/codex-demo-gauntlet-20260906-03/run.json` and
`evidence/codex-demo-gauntlet-20260906-03-final4/checks.json`. The final suite
is 239 passed with one dependency warning; the routed result remains 11
VERIFIED, 8 BLOCKED and 0 FAILED. These changes improve synthetic demo quality
and observability. They do not satisfy the paired study, promoted-model,
school/vendor authorization, production security/legal/deployment or other
MVC acceptance requirements.
