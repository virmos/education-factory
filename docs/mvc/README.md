# MVC implementation plan — KHTN Evidence Assistant

**Revised:** 5 September 2026.  
**Audience:** school leaders and teachers; MVC means minimum viable concept.  
**User-confirmed requirement:** trained AI, instructional effectiveness, vendor integration, production security, legal compliance and measured time savings are **all mandatory, with evidence before MVC acceptance**.  
**Status:** implementation plan; these capabilities and their acceptance evidence have not been delivered by this documentation work.

## Current implementation review

The implementation has advanced beyond the historical planning baseline below.
Use [the 5 September supervisor review](../implementation/supervisor-review-20260905.md),
[the demo runbook](../implementation/demo-rehearsal.md), and the current run evidence
for demonstrated local behavior. Historical statements about work not yet implemented
are planning context; they do not supersede fresh implementation evidence. A1–A6
remain mandatory and unmet.

## Product and acceptance decision

Build a teacher-controlled loop around **finding a class pattern, assigning a useful check before the next lesson, and reusing confirmed evidence for instruction and reporting**. The accepted MVC must run a genuinely trained model, connect to one authorized school vendor, operate on a verified production deployment, satisfy the applicable legal requirements for its defined use, and have measured instructional and teacher-time outcomes.

The current implementation is a useful visual/persistence prototype. The [implementation review](01-current-state-review.md) found wrong-learner context, unsupported comment wording, unrestricted draft exports and weak workflow transitions. Those core defects remain required repairs. Adding a trained model or a vendor connector does not replace the evidence/approval rules.

Retain the current visual direction, Python domain implementation and narrow curriculum scope. Use typed APIs, PostgreSQL, real identity and class/tenant permissions, private storage, deployment controls, an actual trained concept-relevance model, and a documented vendor adapter. Keep deterministic claim compilation and manual fallback. SQLite and fictional teacher sessions are developer fixtures, not the accepted MVC deployment.

Public presentations use fictional individual records and authorized vendor test records. Instructional effectiveness requires a separate, properly authorized real-cohort study. The presenter shows approved aggregate study results and measured task savings, with provenance and scope; synthetic follow-up responses explain the workflow but do not substantiate those outcomes.

## Required evidence before acceptance

| Requirement | What closes it |
| --- | --- |
| **A1 — Trained AI** | Reproducible task-specific training, rights-cleared data/splits, held-out improvement versus baselines, versioned weights and actual inference in the deployed teacher workflow |
| **A2 — Instructional effectiveness** | Prespecified, appropriately designed comparative study with real learner outcomes, delayed transfer/retention, uncertainty/attrition analysis and a positive result on the declared criterion |
| **A3 — Vendor integration** | One named vendor's authorized supported interface, real destination receipt/readback, reconciliation and retry/failure tests; local export alone is insufficient |
| **A4 — Production security** | Verified controls on the release deployment, independent assessment/retest, no unresolved critical/high findings, scoped access and operational recovery/deletion evidence |
| **A5 — Legal compliance** | Completed applicable obligations and operational controls, required executed documents/approvals, and dated school/legal/product authorization for the exact deployment, purposes and cohort |
| **A6 — Measured time savings** | Actual paired baseline/app task measurements including preparation/rework, predefined improvement and quality criteria, denominators, uncertainty and a reviewed report |

Detailed definitions, training plan, study design, connector contracts, security/legal work, acceptance gates and estimates are in [08 — Mandatory MVC capabilities](08-mandatory-mvc-capabilities.md). All six must close; a failed or inconclusive outcome cannot be replaced by a synthetic demonstration or a waived metric.

## Reading order

| Document | Purpose |
| --- | --- |
| [08 — Mandatory MVC capabilities](08-mandatory-mvc-capabilities.md) | Controlling scope and evidence contract for the six required capabilities; T18–T29 |
| [01 — Current-state review](01-current-state-review.md) | Evidence-backed defects, assets to retain and reconciled scope decisions |
| [02 — Customer outcomes and scope](02-customer-outcomes-and-scope.md) | Critical jobs, exact journeys, deterministic fixtures and formative usability research |
| [03 — Architecture and contracts](03-architecture-and-contracts.md) | Production target, module boundaries, storage, API, scope and transactions |
| [04 — Evidence and instructional correctness](04-evidence-and-instructional-correctness.md) | Import, aggregation, evidence, claims, trained-model boundary and teaching states |
| [05 — Delivery work packages](05-delivery-work-packages.md) | Core application packages T00–T17; incremental packages and total budget linked to document 08 |
| [06 — Verification and demo runbook](06-verification-and-demo-runbook.md) | Application and expanded acceptance scenarios, release evidence and demo script |
| [07 — Deployment and decision register](07-pilot-transition-and-decisions.md) | Required MVC operational work, risks, ownership and source notes |

Original inputs: [plan.md](../../plan.md), [project README](../../README.md) and [ADR 0001](../adr/0001-local-first-p0-demo.md). Their current-implementation description is retained. The earlier local-only, model-optional MVC recommendation is superseded by this user-confirmed scope; it is not an alternative acceptance path.

## Required customer experience

1. Correct and commit a supported teacher-scored result file atomically; retry without inflating results.
2. Inspect exact observed/eligible denominators and source rows; create the correct learner group and a real colleague assignment.
3. Enter an unfamiliar observation; the deployed trained model proposes relevant published concepts; the teacher chooses and approves their meaning.
4. Open different learners and observe independent histories, appropriate abstention/conflict handling and only authorized team evidence.
5. Use complete reviewed checks/practice, record teacher-scored item results and separate follow-up observations without unsupported causal claims about an individual.
6. Inspect and edit source-linked clauses; approve the exact revision; invalidate stale output after evidence correction.
7. Deliver approved records through the named vendor's supported interface and inspect actual receipt/readback; preserve explicit official-submission authority.
8. Show measured instructional/time outcomes and deployment/security/legal acceptance summaries tied to the evaluated version and scope.
9. Repeat changed-input, retry, denied-access, missing-evidence and outage branches without fabricated completion.

## Delivery envelope

Core application work T00–T17 remains **58–82 technical days**. Required training, vendor, production and field-validation work T18–T29 adds **77–119 technical days**. Combined: **135–201 technical days**, or approximately **162–242 with 20% reserve**, plus teacher labeling, study delivery, independent assessment, legal/vendor review and infrastructure costs.

Planning envelope: **16–24 calendar weeks** with approximately 3–4 technical FTE across application, ML and platform/integration, plus curriculum, evaluation, QA/security and school/legal participation. This replaces the previous 7–10 week estimate. Vendor access, school calendar, dataset throughput, study sample needs and legal/security approvals determine the actual critical path; positive empirical results cannot be guaranteed by a delivery date.

| Stage | Indicative window | Required exit |
| --- | --- | --- |
| G0 — Scope, rights, vendor and study design | Weeks 1–3 | Named owners; documented interface/access path; approved training/content purpose; protocol/power and production design |
| Core + trained/integrated build | Weeks 2–10 | Correct application, trained checkpoint, actual connector, production deployment controls |
| G1/G2 — Verification and authorized field use | Weeks 9–13 | Technical/security/vendor checks; completed applicable legal/ethics/school authorization for exact cohort and purposes |
| G3 — Outcome measurement | Weeks 13–20 | Real study including delayed outcomes; paired teacher-time/quality evaluation |
| G4 — MVC acceptance and demo | Weeks 20–24 | A1–A6 evidence accepted, exact-build regressions and integrated demonstration complete |

Training-data preparation, vendor access and legal/study design start immediately alongside core repairs. Real student data and vendor writes wait for their actual authorization gates. No external messages, agreements, filings, training runs, deployment or live study have been executed as part of this planning revision.

## Scope discipline

Keep one school/vendor interface, one narrow unit and the minimum reviewed content needed to establish the outcome. Cut additional units/vendors, universal OCR/audio, full textbook ingestion, generic free-form generation, graph-editor UI and convenience features before cutting A1–A6. Deterministic/manual fallback remains necessary for safe failure but cannot substitute for trained-model acceptance. An example export profile is a development fixture; it cannot substitute for vendor acceptance.

## Evidence boundary

The earlier [review evidence](../../evidence/mvc-review-20260905/review-evidence.json) records focused implementation findings, not achievement of this expanded scope. Application code remains unchanged by this roadmap revision. New capability evidence is work to produce, evaluate and approve under the controlling acceptance contract.
