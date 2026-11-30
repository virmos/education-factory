# Implementation Plan: Reliable data, correct decisions and usable workflows

**Branch:** current `master` preserved; future implementation may use `codex/006-data-correctness-usability`. **Date:** 2026-09-14. **Spec:** [spec.md](spec.md). **Readiness State:** Draft. This is a detailed implementation handoff, not runtime acceptance.

## Summary

Prioritize three outcomes: trustworthy test/label evidence, exact results across the full assessment lifecycle, and complete teacher/learner workflows. First repair false-positive qualification paths and inventory exposed data; then deliver paper/reviewer/review-queue controls and stronger independent correctness fixtures. Train or widen model scope only after those foundations yield meaningful evaluation.

Read [review.md](review.md) for current statuses and fresh counterexamples; [data-audit.md](data-audit.md) for corpus findings. [tasks.md](tasks.md) and [obligations.json](obligations.json) and [scenario-variants.json](scenario-variants.json) bind all proposed work to evaluator/implementation/verification steps. Parent003/004/005 and RM obligations remain inherited; no old checkbox or receipt is rewritten as new evidence.

## Technical context

Python >=3.11,<3.13; FastAPI, psycopg/PostgreSQL, durable outbox worker; vanilla browser JavaScript/CSS; pytest, existing browser rehearsal infrastructure and independent artifact parsers. Dependencies and versions are already in pyproject.toml/uv.lock. Preserve modular `src/khtn/{api,application,domain,persistence,governance}` and `web/`; no new framework, model purchase or hosted service is required. Add dataset/workbench code alongside existing custody validators, not a parallel authority system.

Targets below are proposed acceptance budgets, not observed performance: fast merge lane p95 <5 minutes, full merge lane <10 minutes; paginated teacher queue p95 <1 second API time on named local hardware at a 10,000-evaluation fixture; UI interaction feedback <300 ms while long work continues asynchronously. Measure first and record machine/build/data/concurrency before claiming any result. Human workflows and authentic data require later authorized participants.

## Current priority and delivery sequence

| Wave | Work and resulting behavior | Dependency / exit evidence | Estimate |
|---|---|---|---|
| W0 | Repair qualifier/profile rejection, isolate child artifacts, reconcile status; catalog data and exposure | F01/F02 mutations rejected with real accepting controls; current status generated; no source corpus edits | 4–6 engineer-days |
| W1 | Versioned labels, blind-review workbench, coverage/oracle matrix and original degraded scans | Dataset admission round trip; label provenance and independence; meaningful critical regression pairs | 8–12 engineer-days |
| W2 | Exact scoring/revision parity, review queue completeness, retry/crash/export races | Persisted fixture → actual worker → teacher/learner/aggregate/parsed artifacts; 101-row browser proof | 7–11 engineer-days |
| W3 | Paper review, blueprint/variant assignment, feedback UI, recovery and accessibility | Five end-to-end teaching journeys with screenshots, console/network, readback and controls | 8–12 engineer-days |
| W4 | Governed candidate comparison, inherited route reconciliation, frozen local qualification and usability baseline | Every selected gate current or explicitly blocked; no synthetic-to-authentic promotion | 4–6 engineer-days |

Planning range: **31–47 engineer-days**, excluding externally authorized annotation, participant recruitment, school/vendor evidence and new defects found by inherited requalification. Re-estimate after W0 and the first paper browser journey. Ownership is by role until assigned: quality/harness engineer, data/ML engineer, backend engineer, frontend/accessibility engineer; independent verifier is separate from implementer. Do not claim actual staffing or independent human approval.

Within W1, dataset inventory/oracles and UI layout can progress independently after interface decisions; W2 pure scoring checks and review paging can be disjoint. Shared migration numbers, worker dispatch, evidence validator and final manifests serialize. This is a scheduling option, not authorization for uncontrolled concurrent edits.

## W0: Make readiness truthful

1. Reproduce F01/F02 in permanent fail-first tests. Validate browser artifact schema and bytes, actual browser provenance, action/readback/control identities and child-specific correlation. Require all necessary artifacts; reject unknown/empty profiles. Remove the manifest-as-browser shortcut.
2. Final reconciler uses the same strict validator at the consumption boundary. Reject missing/failed/skipped children, stale hashes/dependencies, inconsistent run nonce, tampered artifact, self-declared boundary success and reused sibling artifacts. Test a complete valid run too, to prevent reject-all implementations.
3. Generate an additive status overlay. Show component/API/worker/browser verification separately, remediation-subset result beside full LOCAL status, and COMPETITIVE versus SCHOOL separately. Resolve the existing SCHOOL scope disagreement between saved context and `SCOPES` in code using original clauses; do not silently adopt whichever is easier to pass. Audit all 34 CM obligations, while LOCAL selects the 27 applicable CM obligations; CM25 and CM28–CM33 require their respective external scope decisions.
4. Record data exposure history. Existing V5/V6/R6 and benchmarks retain exposed/regression classifications where appropriate. Count unique source/question/rubric families, duplicates, rights/purpose, label origin and missing metadata before authoring more rows.

## W1: Improve test and label data

Implement the protocol and coverage matrix in data-audit.md. Start with an inventory report and isolated synthetic review packets, then a usable reviewer workspace over existing admission checks. Separate rater identity/authority from submitted strings; preserve raw independent votes, blind timing and adjudication. Teacher overrides are operational decisions; explicit later admission is needed before training reuse.

Use three local fixture layers: tiny independent arithmetic/reference cases; original structured semantic adversaries; production-shaped persisted workflow fixtures with at least two tenants, two teacher scopes, several learner identities, 101 review items and separate controls. Add stable source/rubric revision keys, timestamps, seeded randomness and a manifest. No mutable shared demo DB. Include Unicode combining characters, units, zero/partial/full ticks, uncertain labels, revoked actors and stale dependencies.

Create paper fixtures independently from production crop helpers: original canonical sheets with a separate geometry specification, then rotation/translation/scale/crop, lighting/contrast, pencil/erasure, double marks, blank/missing/duplicate pages and unsupported formats. Expected answer/learner/page associations are handwritten fixture metadata, not obtained by running the extractor. For unsupported transforms, safe NEEDS_REVIEW is an acceptable product outcome; confidently wrong acceptance is not.

Keep train/dev/confirmation split assignments at canonical family level. Use hash/exact duplicate checks plus semantic candidate review with independent decisions; track exposure across derived variants. Calibration and final confirmation families are disjoint. Synthetic labelers remain explicitly synthetic even after human review unless the correct reviewed-origin semantics and source rights actually apply. Label revisions propagate manifest invalidation through calibration, checkpoints, evaluation and qualification. Recheck withdrawal at publication, including an in-flight admission→publish race, and retain an unchanged eligible-source control.

## W2: Prove correctness where users consume it

Use exact rubric-bound tick arithmetic (including parent004 scale20/scale100, quarter-point and ties-lower cases; half-points are one fixture) and a separate reference oracle; exercise deterministic, local semantic and provider paths where applicable. Cover absent/invalid/nonfinite outputs, evidence spans, contradiction, negation, uncertainty and cross-criterion leakage. Finite confidence alone is not quality; low-confidence/unqualified cases stay pedagogical drafts.

Run the 3.5/5 → 4.0/5 correction scenario through approved teacher UI, learner readback, class rollup and each actual downloaded format. Trace rubric/content versions, aggregation eligibility and retraction together. Old rows/files remain historical, not current. Keep unaffected learner and explicit-empty/legacy-snapshot controls.

Add review paging and filters, accurate total, loading/error/empty states and class/request fences. First reproduce the 51st-row gap with 101 persisted evaluations. Define concurrent pagination semantics before choosing cursor versus offset. Unrelated row edits must not silently disappear, and approval refresh must not show stale count/order.

Exercise each CT-06 failure schedule with actual app and worker processes. For uncertain client outcomes reconcile server state before retry; for stale leases reject publication. Downloads use actual HTTP bytes and independent visible-content parsers plus render checks. A direct service function or worker `run_once` unit call remains complementary, not the complete separate-process proof.

## W3: Make primary work easy to finish

**Journey J1 — Digital assessment:** question/rubric → blueprint mix and total preview → publish → ordinary assignment → learner draft/submit → teacher confirmation. Show missing content before publication; never invent remaining items to satisfy 5/5/10.

**J2 — Paper:** choose class/assignment/template → upload → progress → inspect page/crop beside transcription → resolve learner/uncertainties → confirm → submit → review result. Always show how to retry, replace an unsupported scan or safely correct a conflict. Raw extraction stays separate from confirmed transcription.

**J3 — Differentiation:** compare variant text/objective/accommodations → choose learners → preview exact delivery → assign → learner opens correct assignment. Reset semantics and membership are visible; prevent assigning the wrong class after context switch.

**J4 — Review and feedback:** priority/status filter → page through work → inspect evidence → edit criteria with derived total → confirm → preview included/excluded feedback → create/poll/download. Separate score suggestion from confirmed score; present understandable reasons instead of unexplained confidence decimals.

**J5 — Label review:** open assigned blind packet → read source/rubric → label ticks/evidence → autosave/resume → commit → authorized disagreement/adjudication. No CLI/JSON editing needed by a reviewer; do not expose another review or model suggestion during independent rating.

Preserve the current Vietnamese visual language. Reuse shared controls with labels, keyboard focus/return, announced async states, visible save/conflict state and mobile layout. Replace duplicate manual total editing with a derived display while keeping server rejection of invalid totals. Use a recovery action beside each actionable error; do not display a raw internal error code as the only explanation.

Proposed human usability evaluation, separately authorized: 5–8 representative teachers for formative sessions, then a fresh cohort after changes. Measure unassisted task completion, time, errors, backtracks and need for help using fixed tasks and baseline. Initial goals: ≥90% successful primary tasks, median task ease ≥5/7, and ≥25% lower median time than the measured baseline without more severe errors. Small formative samples diagnose problems, not prove population teacher-time savings or A6. AI/browser scripts establish reachability and recovery only.

## W4: Evaluate and qualify honestly

Compare candidates only after a prospective model/data/policy lock and independent label readiness. Reuse governed parent004 admission/comparison machinery. Include baseline and candidate on identical cases, cluster-aware uncertainty, per-slice severe errors, abstention/coverage and all-attempt latency/cost denominators. Tiny or missing slices are inconclusive; repeated holdout inspection converts them to regression data. Model advancement is a consequence of better verified evidence, not a planned guaranteed outcome.

Reconcile E01–E30, O01–O36 and CM/RM proof requirements into the current overlay. Execute all mapped checks relevant to the selected scope under a frozen source/fixture/config/test/dependency/migration manifest. Missing evaluators become explicit implementation backlog; externally blocked routes remain blocked rather than removed. Only fresh complete integrated evidence can restore LOCAL readiness. Authentic labels, competitive comparisons and school approval are separate scope gates.

## Test architecture and actionable quality gates

Retain useful existing tests; reported counts are historical (384 unit, 203 inherited MVC, 87 RM, 97 curated integration), overlap is not assumed absent. Inventory exact collected IDs and classify dependencies before changing CI. Proposed composition for *new* checks: roughly 60% unit/component, 30% API/DB/worker contract/integration, 10% browser journey tests, with dataset/statistical suites classified separately. This is a cost guide, not a count quota; every critical browser boundary still needs real browser proof.

| Gate / stage | Mandatory evidence | Owner and failure response |
|---|---|---|
| G01 pre-merge evidence integrity | Tamper/missing/native/child-borrowing negatives and valid run control; strict final reconciler | Harness engineer: block qualification; reproduce exact reason, repair validator and rerun controls |
| G02 pre-merge data contract | Schema/origin/purpose/ticks/spans/family/exposure checks on changed manifests; withdrawal and valid controls | Data engineer: quarantine invalid rows without silent exclusion; regenerate versioned manifest only after repair |
| G03 pre-merge correctness | Exact reference-oracle cases, changed route integration, scope/identity and revision invariants | Backend engineer: block merge; retain counterexample and run paired consumers after repair |
| G04 pre-release journeys | J1–J5 applicable browser paths, actual worker/download proof, 390px/zoom/keyboard | Frontend + backend: block affected readiness; repair dead end/stale result and rerun that journey/control |
| G05 model promotion | Governed independently labeled, sealed paired comparison; error/coverage/calibration/slice intervals | ML/data owner: inconclusive/rejected keeps candidate unpromoted; no threshold shopping |
| G06 pre-traffic/local release | Fresh migrations/readiness, identity, durable submit→score→review smoke, scoped authorization | Runtime owner: no traffic/promotion if correctness or dependency readiness fails; retain prior working configuration |
| G07 external scope | Genuine applicable A1–A6/comparator/vendor evidence, required reviewers | Accountable external owner: remain BLOCKED_EXTERNAL; local engineering can proceed |

Static checks: changed Python Ruff, served JavaScript syntax and contract validation block on new errors; dependency/security scans use the governed dependency intake and lock check, not an unverified new provider. Establish a current baseline and block new critical findings; assign existing findings owners/expiry. No silent blanket suppression.

Proposed changed critical-logic branch coverage ≥90% plus 100% mapped critical obligations with nearest controls; coverage is supporting evidence, not correctness. Target selected mutation detection for receipt acceptance, scope checks, score arithmetic, revision fencing and split admission; all named dangerous mutants must fail. Avoid broad mutation quotas or tests that merely restate implementation.

Measure CI lane p95 from at least 20 actual runs including failures; record durations and dependencies. Budgets above are initial targets. If exceeded, profile fixture/process setup and shard independent suites; never drop required boundary checks solely to get a faster green run. Track first-run failure followed by unchanged-code rerun pass; >1% over 100 runs or two occurrences triggers investigation within 24h and quarantine/downgrade within 48h, with owner and ≤7-day expiry. A quarantined critical obligation blocks release unless equivalent deterministic proof replaces it; retries do not erase first failures.

Legacy ratchet: zero newly unmapped critical obligations and zero new unsupported completion claims. Review weekly; close at least the highest-risk inherited gap with real proof before broadening scope. Metrics are mapped/unmapped obligations and real boundary completion, not rising test totals.

## Constitution check: before research and after design

| Law | Design mapping / implementation gate |
|---|---|
| 1 outcomes | US1–US4 and J1–J5 name visible results, not helper completion |
| 2 consumers | consumer-research.md inventories fields, current controls, planned consumers |
| 3 exact assertions | 3.5/5→4.0/5; 101 rows with 50/50/1 pages; pinned IDs/ticks/statuses |
| 4 real source events | Integration/browser gates start from persisted runtime fixtures; pure oracles only complement them |
| 5 boundaries | CT-05/06 trace ingestion, worker, teacher, learner, rollup and files |
| 6 identity | All workbench/product reads and mutations scope tenant/class/actor; negative controls |
| 7 fail-first | Each obligation has E before I before V and minimal wrong behavior/control |
| 8 execution integrity | Actual processes and downloads required; profile/final-consumer repair first |
| 9 closure | Independent list/count/page, learner, aggregate and format consumers |
| 10 replay | Exposed R6 stays regression; scoring, scan and evidence escapes retained |
| 11 enforcement | obligations.json names exact planned selectors, commands and owner roles; runtime acceptance stays open |

Design review finds no planned waiver. Actual constitutional enforcement remains unverified until evaluators exist and run. The repo's legal references are treated as project policy constraints, not independently verified legal conclusions. Generic templates do not make tests optional. Missing Spec Kit helper scripts/hooks and docs/harness are recorded; use manual workflow, no fabricated script output.

## Structure, migration and rollback

This package contains review/spec/plan/research/consumer-research/data-audit/data-model/contracts/tasks/obligations/quickstart and authoring checks. Proposed product additions: scoped label-review API/application/UI, paper UI, focused enhancements to question studio/teacher review/student delivery/reporting, and reusable evidence/data validators. Reuse existing custody and outbox semantics. Select an unused migration number, validate RLS/grants and forward/backward compatibility on an isolated database.

Ship workflow improvements in bounded increments. Keep prior code/config and manifests available; never roll back by deleting teacher corrections, label history or evidence. If a new scoring candidate fails, retain teacher review/manual scoring and the prior qualified candidate where authorized. If a UI path fails, disable the affected entry point with a clear explanation while preserving submitted work and recovery. Data rollback selects a prior eligible manifest, never silently edits a sealed dataset.

## Risks and explicit limitations

Authentic collection and human usability measurements are external dependencies; no completion date is invented. Semantic correctness cannot be inferred from validators or synthetic counts. Fixed-template OMR may need image alignment work; first measure wrong-accept versus review fallback. Full inherited requalification may reveal additional implementation work beyond the estimate. Current dirty/untracked work requires a source manifest; a git commit hash alone is insufficient. No implementation or production rollout occurs in this planning delivery.
