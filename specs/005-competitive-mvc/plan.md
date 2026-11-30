> **Active remediation planning overlay (2026-09-14):** Current next work is [remediation/plan.md](remediation/plan.md) and [remediation/tasks.md](remediation/tasks.md). Prior implementation/checklist history is retained, but previous LOCAL acceptance is insufficient for renewed readiness until [the reopening map](remediation/reopen-map.json) and real-boundary requalification are completed. This planning update makes no product fix or runtime qualification claim.

# Implementation Plan: Competitive MVC with AI verification

**Branch**: existing `master`, no branch switch | **Date**: 2026-09-13 | **Spec**: [spec.md](spec.md)
**Readiness State**: Draft — detailed implementation handoff; external selection dependencies explicit; no product acceptance.
**Input**: Build a system competitive across overlapping MagicSchool, Wayground and Azota features, using AI agents for presently unavailable teacher/reviewer work. Planning only in this delivery.

## Summary

Extend the current application into a complete source → lesson/question → assignment → response → feedback → teacher decision → differentiated next lesson → report/sync workflow. Compete on the combined Vietnamese KHTN workflow, accurate criterion evidence, usable paper/digital delivery, transparent corrections and low total effort. Do not claim this combination is unique: current competitors already overlap in rubric feedback, differentiation, paper workflows and integrations.

Deliver two distinct outcomes: **AI_ENGINEERING_READY**, which can be achieved with agents, original synthetic fixtures and actual software workers; and **MVC_ACCEPTED**, which retains the project's A1–A6 requirements for the intended school deployment. AI reviewers can replace missing labor for technical exercises and simulated classroom reviews. They cannot turn generated labels into human observations or grant content rights and school/vendor authorization. `AI_VERIFIED` labels name the precise check and corpus, not the entire system.

Feature004 remains an inherited dependency; preserve its 36 obligations, 114 tasks and 14 child scenarios. Reopen the O21/O22 implementation-coverage claims identified in the September 13 readiness review; do not overwrite historical receipts. Complete O23–O36 inside their existing implementation paths and qualify them through this plan's integrated journeys. Feature005 is a parent roadmap and parity extension, not a replacement scoring engine.

## Technical Context

| Topic | Decision |
| --- | --- |
| Runtime | Existing Python 3.11–3.12 project and locked `.venv`; FastAPI/Pydantic, PostgreSQL/psycopg, browser JavaScript; preserve uv.lock |
| Storage | Existing revisioned domain tables, private library object storage and durable jobs; additive migrations selected by next free number at implementation time |
| Model | Existing deterministic and local semantic scoring paths; actual local weights only when available/admitted; HTTPS provider fixtures test transport only; any paid competitor/model run is separately authorized |
| Workers | Separate `khtn.worker` and `khtn.library.worker` processes, real leases and database polling; an AI operator launches them but does not stand in for execution |
| Tests | pytest, existing browser rehearsal patterns, independent CSV/XLSX/DOCX parsing, bounded hardware experiments and strict JSON receipts |
| Platform | Local Linux isolated synthetic environment first; named school deployment remains a selected external dependency, not an invented cloud account |
| Initial domain | Vietnamese KHTN grades 6–9; original synthetic corpus across physics, chemistry and biology; at least 2 units per grade per subject strand for breadth evaluation |
| Local workload target | 2 tenants, 10 classes/tenant, 40 synthetic learners/class, 20-item assignment; 100k library passages for search experiments |
| Proposed service goals | Non-generation API p95 ≤500ms at 20 concurrent sessions; submission acknowledgement p95 ≤1s; no lost or duplicate work; generation p95 ≤45s for bounded requests; score-path targets below |
| Constraints | No real learner collection, external writes, paid runs or fabricated authority; all missing external inputs isolated behind explicit gate dependencies |

All numerical service goals here are prospective engineering targets, not observed results or competitor benchmarks. Freeze hardware, concurrency, input sizes, budgets and sample plan before execution. If the target cannot be met, record failure and revise scope/policy prospectively instead of moving thresholds after seeing results.

## Constitution Check

Pre-design and post-design application of all 11 laws: observable journeys in spec; entity/control inventory in consumer research; exact oracle and negative/control per obligation; persisted source/API inputs; ingestion → worker → approval → projection/export checks; tenant/class/actor ownership; fail-first evaluators; real subprocess receipts; all sibling consumers; known escape replay; and executable planned E/I/V bindings. Product law enforcement is not established by this document.

AI simulation users may exercise a fictional teacher role only in synthetic scope. Real learner authority remains teacher-controlled. Do not introduce any confidence-based auto-promotion through this plan. Existing constitutional legal citations are project context, not a fresh legal opinion; any school-use claim needs a current applicability review for the named deployment.

No educational governance weakening is proposed. The requested AI substitution is implemented through separately typed engineering evidence, not by editing A1–A6 or reviewer registries. There are no blocking design questions for local implementation. Named school, vendor, hardware for release and genuine reviewer appointments are external execution dependencies; their local fixtures are specified now.

## Project Structure

The feature pack includes spec, research, competitor-research, consumer-research, AI-verification policy, data model, interfaces, obligations, scenario variants, quality gates, tasks, quickstart and authoring validator. Existing `src/khtn/api`, `application`, `domain`, `governance`, `library`, `persistence`, `web`, `scripts` and `tests` remain the code structure. New code paths in the ledger are explicitly proposed, not existing implementations.

```text
Original/admitted source ──> library extraction/index ──> lesson/question/rubric
                                      │                           │
                                 source revision             assignment snapshot
                                                                  │
Digital response / reviewed OCR ──> durable scoring job ──> model/rule draft
                                                                  │
                                               scoped teacher decision (AI in fixture only)
                                                                  │
                             immutable authority event ──> projection worker
                                                                  │
                       learner feedback / class analysis / next lesson / export / vendor

AI planner → builder → independent challenger → evidence reconciler
                  \\ actual browser + API + worker + artifact receipts ////
                 AI_ENGINEERING_READY   ≠   school MVC_ACCEPTED
```

## Delivery waves and independent exits

| Wave | Scope and existing touchpoints | Required exit | Dependencies / effort envelope |
| --- | --- | --- | --- |
| W0 | Freeze baseline; evidence labels; O21/O22 escapes; `compare_scoring_candidates.py`, `benchmark_scoring_runtime.py` | Invalid/missing state and nonfinite metrics reject; 1000 floor independent of CLI requested count; original controls remain valid | 3–5 engineer-days |
| W1 | Source admission/library bridge; scoped search; reusable question banks, blueprint and lesson revisions | Source → selected passage → question → assignment retains exact revision; a missing bridge cannot be declared integrated | W0; 8–14 days |
| W2 | Digital exams, paper scanning, rubric feedback, criterion editing, correction/retraction and student states | Every question receives durable status; original handwriting/OCR retained; uncertain transcription enters review; pending scores never look final | W1 and feature004 O23–O33; 12–20 days |
| W3 | Differentiated variants, longitudinal analytics, bulk feedback/export, sharing and supported LMS synchronization | Approved-only data agree across all consumers; teacher can explain/regenerate a variant without changing original objective | W2; 8–14 days |
| W4 | Tenant/security/privacy, accessibility, quotas/cost, actual load, recovery and rollback | Real local runtime evidence including denial, saturation, restart, restore and alert delivery to a local test sink | W0–W3; 8–14 days |
| W5 | Locked competitor workflow experiments and adversarial agent panel | Per-feature parity matrix reconciles all attempts; no universal superiority claim from synthetic tests | W1–W4; 5–9 days plus authorized platform access |
| W6 | Authentic dataset/reviewer, school/vendor/deployment and A1–A6 evidence | Exact-version accepted dossier, only if actual inputs/outcomes meet requirements | External calendar; no honest fixed date until owners/access exist |

Local engineering envelope: 44–76 engineer-days before reserve, overlapping only disjoint file ownership and satisfied dependencies. Three AI implementers are not assumed to deliver three times human throughput: model/hardware runs, shared migrations and integration fixes serialize. Re-estimate after W0 and one full W2 journey. Calendar promises and guaranteed positive study effects are deliberately not inferred from this estimate.

## Detailed implementation decisions

### Source, authoring and reusable content

Reuse `src/khtn/library/` and lesson/question APIs. Add an explicit bridge from library questions into assessment questions: selected source version, rubric, concept mapping, origin and allowed purpose must survive conversion. Duplicate import is idempotent; editing a library source never silently changes an already published assessment. Search/filter/sort/count/page must operate on effective persisted metadata before pagination. Test 41 matching items across a 40-item page boundary, diacritic queries, withdrawn source and same-name foreign tenant content.

Add a question blueprint UI with count, type, strand, grade, difficulty and cognitive-demand controls. A 20-item 5/5/10 blueprint must deliver those exact cell counts or an actionable incomplete result; never fill gaps with invented curriculum alignment. Lesson plans preserve selected objectives, duration and assessment links through revision and DOCX rendering. Student and answer-key artifacts are separate authorization surfaces. Shared resources retain ownership, copy lineage and version pinning; sharing a resource does not grant access to learner evidence.

Tradeoff: extend existing content stores with an explicit bridge rather than merge them now. This avoids a broad destructive migration but requires contract tests against both source and destination. Preserve old unbound rows as `LEGACY_UNBOUND`, never synthesize historical provenance.

### Digital/paper assessment and teacher feedback

Fix student draft keys to include tenant, actor and assignment revision, cancel late responses after account/class changes, poll every submitted question and measure actual response duration instead of a constant. Plan assignment scheduling/close/reopen semantics with historical snapshot protection; existing direct PUBLISHED creation is insufficient for a full exam lifecycle.

Paper import is a new workflow: image/PDF admission → rotate/segment/OCR → learner/item mapping preview → reviewer correction → response snapshot → ordinary scoring pipeline. Preserve raw artifact hash and every corrected transcription. Unknown learner mapping, missing page, low-confidence symbols/units and duplicate sheet enter review; no silent guessed marks. OMR uses an explicit printed template identifier; unsupported arbitrary sheet layouts fail clearly. Original generated worksheets and synthetic handwriting-like fixtures cover local mechanics; teacher-like AI handwriting is not authentic handwriting-quality evidence.

Teacher review adds criterion tick editors and reasons, aggregate total derived from exact ticks, reject/correct/retract controls, stale revision conflict and full-source evidence expansion. Batch actions apply per-item authorization and return a reconciled success/failure inventory; partial batch success never becomes an all-success banner. Group feedback and downloadable class feedback require correct learner association and per-learner source anchors. Provider failure stays a visible draft/manual-review condition.

### Differentiation, analytics and interoperability

Create easy/standard/stretch variants bound to the same learning objective; record accommodations separately from competency judgments. Teacher previews differences and approves assignment; unknown mastery is distinct from zero mastery. Recommendation explanations cite approved observations and their age; absent evidence produces a need-for-check recommendation, not confident diagnosis.

Class reports and longitudinal trends use the same admission predicate and submission-pinned concepts as learner feedback. Correction changes the current approved view but retains historical revision trace. Reconcile dashboard rows, totals, filters, CSV, XLSX and bulk feedback PDF/DOCX separately. Evaluate whether imported-result exports are actually connected before planning data joins; any exclusion needs a traced, hashed inventory.

LMS integration uses the existing vendor outbox/temporal mappings and proposed supported OneRoster/LTI/AGS adapters only where the destination documents them. Implement fixture receiver and protocol conformance immediately; supported sandbox credentials and destination readback are later real evidence. Do not assume Azota exposes a supported write API or scrape one as a substitute. File interchange is an explicit fallback, not gradebook-sync parity.

### Runtime, cost and operations

O22 must execute real 1/4/16/64-clause answers × 1/4/8 criteria × concurrency 1/4/8, include deterministic/hybrid/model paths separately and retain at least 1000 attempts per qualified path, balanced across cells. Use at least 30 isolated cold starts per path; report warm and cold separately, wall-clock queue and inference time, process RSS and device memory where applicable. A target CPU model budget is warm p95 ≤2s at concurrency 1 for the 4-clause × 4-criterion fixture, with every other cell reported and separately frozen before execution. A 64-clause overload cell may intentionally defer; it must not disappear from coverage or cost.

Cost reports contain provider usage, retries, failed requests, elapsed compute and declared hardware amortization assumptions. Report cost per attempt, per successful output and per approved usable output; none alone substitutes for end-to-end economics. Initial competitiveness target: no more than 1.10× the cheapest quality-qualified comparator's per-usable-output cost on matched tasks. Unknown competitor cost yields NOT_MEASURED, not a zero estimate.

Reuse 120-second worker leases and five-attempt exhaustion as current source facts; verify all job families before harmonizing. Freeze new endpoint deadlines and test timeout-after-commit. Local restore must use disposable databases; real release requires a named RPO/RTO and drill. Proposed single-school release targets are RPO ≤24h and RTO ≤4h, not HA claims. Local shared-host failure is one fault domain. Managed independent backups reduce loss risk; multi-zone failover remains an explicit deployment decision based on school requirements.

### Competitive experiment and agent operation

Run the same 12 workflow families, source versions and rubric criteria against our app and each available competitor. Freeze product plan/version/date, source packet, prompts, allowed retries and task budgets before runs. Use 30 cases per workflow family (360 total); stratify grade/strand and include malformed, ambiguous, accentless, long and adversarial items. This is workflow coverage, not a statistically powered teacher study. Scoring superiority separately inherits feature004's minimum 600 responses / 60 families / 150 zero-credit / 150 partial responses and whole-family paired intervals.

Proposed parity: ≥95% completion on each mandatory workflow family, 100% on authority/isolation invariants, no more than 5 percentage points below each comparator's completion with a prespecified interval analysis; insufficient precision is INCONCLUSIVE. Proposed advantage: ≥20% lower full-workflow interaction/time cost on the selected diagnostic-to-next-lesson journey without quality regression. AI timings are agent timings and do not close A6's teacher measurement. Avoid a blended score that hides failed core capabilities; report dimensions and paired intervals by competitor. Missing competitor credentials mark that comparison NOT_EXECUTED and keep its parity claim open while local work continues.

Agent roles: builder, Vietnamese subject critic, novice-teacher simulator, experienced-teacher simulator, adversarial student, tenant/security challenger, operations executor and independent evidence reconciler. Rotate roles between batches but never let a builder author its final approval. Agents share model priors; disagreement and consensus are diagnostic. Record model, prompt, input and raw output hashes, blind item order and changes after review. Application workers run as real subprocesses. Maximum three active specialist agents plus coordinator under the current four-slot limit; no concurrent writes to the same source or database fixture.

## Obligation ledger and executable handoff

[obligations.json](obligations.json) is the normative per-requirement E/I/V mapping; [tasks.md](tasks.md) is dependency ordered. [scenario-variants.json](scenario-variants.json) makes independently failing children explicit. Every proposed command is marked PLANNED until implemented; missing commands produce BLOCKED, never skip-to-green. External dependencies block only dependent qualification tasks.

The authoring validator checks inventory, task references, dependency acyclicity, gates and negative mutations. Its success is document validation only. Implementation must install a runtime dispatcher that verifies artifact hashes, exact selected/executed/evidenced sets, all child results, current source manifests and evidence actor/scope before any local readiness claim.

## Migration, release and stop conditions

Add tables/indexes with additive, checksum-tracked migrations after re-reading the migration directory. Backfill only values derivable from immutable source; preserve null/legacy labels otherwise. Run old-client read compatibility and current import/export fixtures before enabling new controls. Use feature flags per new paper/bridge/LMS path, default off outside isolated synthetic scope. Roll back dispatch/config to the previous approved artifact/manual workflow; never delete historical evidence or blindly downgrade a populated database.

Release owner, rollback owner, responder and destination are AI roles for local rehearsals and named responsible operators for school release. Watch the entire first submission → review → projection → export cycle and at least 24 hours for a school pilot. Stop on any unauthorized authority event, cross-tenant read/write, incorrect approved mark, missing lineage, source drift or unreconciled export. Inherit O35 failure/latency/false-award/abstention window thresholds. Missing samples report INSUFFICIENT_DATA. No exception is assumed; A1–A6 remain mandatory for MVC_ACCEPTED.

## Complexity Tracking and unresolved risks

No new microservice framework or model-training platform. New complexity is confined to evidence typing, library-to-assessment bridge, paper ingestion, interoperable delivery and richer review controls. OCR is costly and should reuse admitted extraction infrastructure; low-confidence review is safer than guessed marks but increases labor, which the benchmark must count. More provenance improves auditability but increases storage/retention obligations. AI review is scalable but correlated and cannot establish classroom validity. These tradeoffs must appear in the final scorecard rather than disappear behind a pass count.
