# Implementation Plan: Correctness, performance and competitive teaching workflows

**Branch**: `master` (preserved) | **Date**: 2026-09-11 | **Spec**: [spec.md](spec.md)
**Readiness State**: Draft. Product implementation and semantic acceptance are NOT claimed.
**Input**: User gauntlet report, current source, [fresh review](review.md), 001/002 artifacts and 002 Amendment 2.

## Summary

First make the recommended method control the actual lesson, and make the harness reject a mismatch. Then complete the teacher's recommendation→generation→review→teaching→download workflow. Improve trusted evidence, graph diagnosis and item selection before connecting classroom mastery to ranking. Measure application performance and pedagogical usefulness independently. LMS interoperability follows a complete local workflow and approved grade provenance.

This is a new feature pack, not a rewrite of the uncommitted 002 plan. It carries forward O01–O101 without certifying their present bindings. [obligations.json](obligations.json) maps the new clauses to planned implementation/evaluator/verification work. The future `speckit-tasks` phase expands those IDs into tasks.md; absence of executed evaluators and semantic review keeps this pack Draft.

## Technical Context

- Language: locked Python >=3.11,<3.13; vanilla JavaScript/HTML/CSS.
- Dependencies: existing FastAPI 0.116.1, psycopg 3.2.9, PostgreSQL, durable_jobs and worker; pytest and JSON Schema Draft 2020-12. The current .venv lacks jsonschema despite declared dependencies: preflight is mandatory.
- Storage: additive PostgreSQL migrations following 026; reserve actual migration numbers at implementation to avoid concurrent collisions. Immutable source/revision records; derived state versioned separately.
- Platform: modular local-first web application, later qualified Linux deployment. No service split or extra queue broker proposed.
- Scale: PRE catalogue six strategies, classes 1–60 students; graph fixtures 100/1,000/10,000 nodes; profile pages 25 of 10,000; diagnostic history up to 100,000 events per synthetic student/concept.
- Performance targets: [performance-and-evaluation.md](performance-and-evaluation.md). They are proposed budgets, not measured results.
- Constraints: no named learner data in PRE payloads; no runtime model scoring under this feature; no generated data labeled as teacher-reviewed; no silent coercion between schema versions; immutable v1 replay.

## Architecture decision / ADR-003 (proposed)

Question: how do we improve competitiveness without extending an internally inconsistent execution pipeline?

Forces: (1) users need material changes when selecting Plan B, so provenance must constrain activities; (2) six strategies are cheap to enumerate, so approximation adds risk without demonstrated benefit; (3) untrusted scoring must not become classroom authority; (4) the dirty modular application already contains useful durable infrastructure.

Decision: retain the modular application and durable worker, introduce a closed SelectedExecutionSpec at the PRE→generation boundary, use one revision-bound projection for all consumers, and maintain separate trusted-evidence/algorithm adapters. Keep synchronous PRE, asynchronous generation/export, bounded polling with backoff; events update derived mastery through durable idempotent intents. Polling is simpler for current scale; evaluate push only if measured polling traffic breaches budgets.

| Alternative | Why not the default | Reconsideration trigger |
|---|---|---|
| Add PRE UI and trust metadata binding | Fresh probe proves metadata can disagree with execution | Never acceptable without execution validation |
| Replace deterministic PRE with an LLM or learned ranker | No independent labels/calibrated outcomes; violates current containment | Evidence-gated follow-on proposal and valid acceptance registry |
| Split recommendation, mastery and export into services now | Adds distributed failure and authorization boundaries without measured scaling need | Independent saturation/isolation need demonstrated after query work |
| Implement all LMS connectors before local parity | Exports current inconsistencies into external gradebooks | Local semantics accepted and one target platform selected |

Positive consequences: exact replay, shared consumer semantics, cheap exhaustive ranking, smaller failure domains. Negative consequences: contract migration and independent validators cost work; trusted-data admission delays personalization; external certification remains separate. Reversal: keep additive columns/versioned adapters and default-off flags; reverting rollout restores old reads while retaining new revisions. Estimated reversal cost is one release plus projection backfill, not destructive schema rollback. Owner: implementing maintainer; educator approval belongs to separately designated reviewers.

## System boundaries and ownership

| Context / owner | Model | Upstream relationship and translation | Downstream relationship |
|---|---|---|---|
| Curriculum/profile / content maintainer | reviewed packet, class profile revision | authoring input admitted into immutable schemas | PRE consumes published versions; separate raw drafts remain untrusted |
| PRE / domain maintainer | feasible candidates, integer factors, SelectedExecutionSpec | conforms to admitted curriculum/profile; anti-corruption adapter accepts only aggregate mastery | generation conforms to selected execution contract |
| Lesson authoring / application maintainer | immutable revision, review, job | validates PRE execution and generated content independently | UI/export share projection contract; assessment links use pinned adapter |
| Trusted evidence / assessment maintainer | teacher confirmation, criterion anchors, evidence revision | excludes pending/rejected/model fallback as authority | graph/item diagnosis and aggregate projection consume admitted revisions |
| Teacher consumers / frontend maintainer | context epoch, versioned view DTO | conforms to API capabilities; never supplies trusted score/provenance | actions return through scoped APIs; no direct evidence mutation |
| LMS adapter / integration maintainer | deployment/context/line-item/receipt | anti-corruption mapping from approved teacher results | external provider is separate authority; readback reconciliation required |

Runtime dependency adoption: PostgreSQL diagnostics include query plans, lock waits and pool telemetry; transaction rollback preserves old revisions on error. A unavailable DB means explicit retry/unavailable, never cached authorization. Provider calls have pinned input/output hashes and bounded retries outside transactions; absent provider permits only explicitly labeled deterministic template mode. PDF converter is sandboxed with timeout/no network; converter failure leaves DOCX available and PDF explicitly failed. LMS failures retain delivery intents and expose reconciliation status. Each adapter can be disabled independently; no dependency may silently convert failure into success.

## Delivery sequence and stop conditions

Effort ranges are planning estimates for one experienced implementer with review support, excluding teacher recruitment and external platform qualification. Revise estimates after W0; no deadline is promised.

| Wave / estimate | Concrete implementation | Dependencies and exit |
|---|---|---|
| W0: truthful baseline and containment, 2–4 days | Audit O01–O101 semantics, repair strict validator/locked preflight, add E22+ routing, persist fail-first R01, enforce no-model scoring in API and worker | First prerequisite for rollout; every inherited obligation classified honestly and zero forbidden scoring dispatch/evidence writes in configured negative controls |
| W1: strategy-to-execution correctness, 4–7 days | SelectedExecutionSpec compiler; selected fallback context, resource quantities, seating, framework, phases and timing; validate generated content; revalidate question links; fence publish/expiry/revocation races | W0. A→B produces 16 pairs and demo-only resources, no per-group kits; lost response one job; wrong method rejected; previous approved revision preserved on failure |
| W2: v2 authoring and export parity, 5–8 days | Closed request/response models, explicit v1 adapter, UI PRE card/chips/pruned reasons/Plan B, list controls and context fencing, real review checkboxes, shared preview/teaching/DOCX/PDF projection | W1. Browser actions, worker polling, reopened revision, independently parsed artifacts and control class agree. No approval by pre-filled checks |
| W3: performance and deterministic algorithms, 4–7 days | Instrument baseline before changes; paginated joined profiles, bounded evidence query, graph BFS, attempt-aware item selection; per-period time allocator | W0; graph/evidence changes depend on W4 admissibility for release. Exact oracle parity plus query/latency budgets and cold/mixed-load traces |
| W4: trustworthy rubric and mastery foundation, 5–8 days | Answer-bound criterion anchors, finite scores, confirmation/retraction lifecycle, versioned recompute; no inferred score promotion | W0; precedes mastery-informed rollout. Pending→no change, teacher confirmation→one change, correction/retraction→correct replay; all sibling views agree |
| W5: policy evidence and aggregate bridge, 4–7 engineering days plus reviewer availability | Expert policy loader, independent feasible enumeration, robustness and held-out evaluation; explicit UNKNOWN/coverage; opt-in classroom aggregate into a new policy version | W1/W4. V1 replay unchanged; real panel provenance required for expert label; no learned L2 by default. Shadow first; quality and privacy gates mandatory |
| W6: interoperability, 7–12 days for one platform sandbox | LTI launch/deep link then AGS durable delivery/readback of teacher-approved grades; OneRoster staging/mapping adapter where the selected platform requires it | W2/W4 and platform registration. Fake provider proves mechanics only; target LMS sandbox proves roundtrip. Google Classroom uses a separate API adapter, not a claim of universal LTI support |

Critical path for the next implementation round: W0 → W1 → W2. Do not wait for new ML labels or an LMS account to fix the reproduced fallback defect. Performance instrumentation can start with W0. W3/W4 integration precedes W5. W6 is separately gated and cannot delay the local workflow.

## Constitution Check (before research / after design)

| Law | Design mapping and remaining gate |
|---|---|
| 1 Outcome | Spec defines visible Plan B, review, feedback, downloads and exact failure states |
| 2 Consumers | consumer-research.md maps all six categories, controls and mutated fields |
| 3 Exact assertions | Integer score/time/seat assertions, exact error/status and artifact field equality in obligations |
| 4 Real sources | PostgreSQL/API fixtures required; pure oracles supplement real-path proof |
| 5 Transformations | Source→selection→job→activity→revision→projection→artifact; teacher confirmation→aggregate→advice |
| 6 Identity | tenant/class/actor scope, revision binding, account/class transition and external deployment mapping |
| 7 Fail-first | Every planned obligation names rejected behavior plus nearest control; R01 already has a failing probe |
| 8 Execution | Separate process worker/browser/download proof mandatory; this review's direct worker invocation is narrower |
| 9 Siblings | detail/list/editor/review/teaching/DOCX/PDF and mastery/feedback/LMS readback mapped |
| 10 Replay | Existing escape catalogue retained; known R01 and graph/evidence defects become mandatory regression fixtures |
| 11 Enforcement | IDs/commands/owners mapped in ledger; executables mostly planned and semantic reviewer not yet executed: Draft only |

No educational governance waiver. Phase 0/1 design mapping is complete, but this does not satisfy the Implementation-Ready semantic/task gate. Named-learner adaptation remains outside 002; only separately authorized aggregate inputs enter the new policy. Detailed privacy/legal application and educational outcomes remain field acceptance work. No tasks.md or successful helper-script execution is fabricated.

## Project Structure

New documentation: this directory contains spec, review, plan, research, consumer-research, data-model, performance-and-evaluation, contracts, obligations, quickstart and agent-context. Runtime work targets existing `src/khtn/{api,application,domain,persistence,rendering}`, `web/`, `tests/` and `scripts/`; new modules are listed in the ledger. Do not modify legacy root server.py/app.js merely to tidy architecture.

## Fitness functions, rollout and risk

Each ledger row names owner, evaluator, real verification and rejected behavior. Run changed contracts and independent negative controls on every PR; full mapped suite before each wave's acceptance. A source/config/schema/fixture hash change invalidates prior acceptance. Daily qualification is useful only after a deployment exists and has an owner.

Mandatory invariants: no model grading dispatch; no direct PRE/library writes to learner evidence; v1 frozen compatibility; selected execution equals content; tenant/class isolation; immutable history; timing/query budgets in performance-and-evaluation.md. Failure blocks the affected flag. Domain dependency check forbids network/SQL imports in the pure selector/compiler and requires API calls through application adapters.

Rollout: additive schema → dual-read adapter → synthetic tenant → controlled teacher pilot → qualified release. All new flags default off and server/worker enforce them. Do not dual-write untrusted legacy mastery into the new projection. Rebuild with a manifest/checkpoint, compare counts/hashes, and cut reads over only after equality/admissibility checks. Rollback disables flags and restores prior read path; new immutable records remain intact. Never relabel an old revision with a new policy hash.

| Risk | Likelihood / impact | Mitigation and stop condition |
|---|---|---|
| Decorative metadata survives generation | observed / high | Independent content validator plus browser/export oracle; block publication |
| Old selectors give false assurance | observed / high | Semantic audit and mutant receipt per obligation; presence alone never closes a row |
| Unreviewed evidence affects children | source-indicated / high | Dispatch containment and admission filter; block bridge until correction/retraction replay |
| Shared-host timings misleading | high / medium | Fixed manifests, paired baselines, three repetitions, retain outliers; no capacity claims |
| Contract migration drops history | medium / high | Additive versions, immutable old fixtures, schema/DB/API/renderer parity |
| Policy weights overfit reviewed examples | high / high | Separate panel/selection/holdout, family grouping, uncertainty; baseline until evidence |
| External synchronization ambiguity | medium / high | Durable revision-keyed receipts, timeout reconciliation, explicit manual-review conflicts |

## Obligation ledger and executable handoff

[obligations.json](obligations.json) is the complete new-clause inventory and contains planned I/E/V task IDs, exact oracles, controls, commands, ownership and evidence status. The table in [spec.md](spec.md) provides readable clause coverage. [quickstart.md](quickstart.md) distinguishes runnable review checks from future product commands. Existing O01–O101 must be audited at W0, not silently renumbered or replaced.

## Algorithm detail amendment (2026-09-11)

The user requested deeper scoring, curriculum-generation and model-training review. This adds AR-001–AR-020 and leaves the original29 clauses intact. Algorithm contracts are now normative design references for the implementation handoff:

| Design | Implementing work and algorithm choice | Exact contract |
|---|---|---|
| Scoring and trusted evidence | W0 containment; W4 replace keyword scoring authority with teacher-confirmed typed criteria, exact ticks/anchors, controlled UNKNOWN; preserve recent weighted statistic as a labeled baseline | [scoring.md](algorithms/scoring.md) |
| Curriculum and generation | W1 admitted CurriculumIR→prerequisite closure→bounded source coverage→PRE compiler→integer scheduling→grounded text→independent validation; W2 shared projection | [curriculum-generation.md](algorithms/curriculum-generation.md) |
| Retrieval training and release | New W7 shared admission, declared task/loss, serving-catalog selection/calibration, full policy replay and family custody; retain existing model promotion separation | [model-training.md](algorithms/model-training.md) |

W7 engineering estimate:4–7 days excluding dataset review, compute experiments and external qualification. Start with shared preflight and ScoreContract before another training run. W7's corpus/custody/parity gates precede any future retraining or model promotion; it is not permission to train a grader or generator. W5 expert PRE policy remains a separate deterministic-policy track. Existing W0→W1→W2 critical path is unchanged.

```mermaid
flowchart LR
  C["Admitted curriculum and source snapshot"] --> P["PRE and execution compiler"]
  P --> G["Constrained lesson assembly"]
  G --> V["Independent validation and teacher review"]
  V --> O["Editor, teaching view and exports"]
  A["Student answer and frozen rubric"] --> T["Teacher-confirmed criterion evidence"]
  T --> M["Trusted mastery and scoped aggregate"]
  M --> P
  D["Reviewed retrieval dataset"] --> R["Train, select and calibrate retriever"]
  R --> S["Qualified relevance suggestions"]
  S --> C
```

The final arrow means a relevance suggestion assists source/concept selection; it cannot admit or certify a curriculum source. No arrow grants a model permission to assign grades. Generation does not silently inherit training or scientific authority from the retriever.

Architecture choices: restricted typed scoring helpers versus lexical or unconstrained model grading (teacher authority retained); exact bounded scheduling DP versus equal division (per-period bounds and locks enforced); greedy source coverage with hard completeness versus unbounded retrieval stuffing (small-fixture optimality comparison); shared score-decision function versus separate offline/live policies (exact emissions must match). Each algorithm document records alternatives, data dependencies and limits. The new contracts expand review depth; they do not raise Draft readiness.

## Post-gauntlet resolution amendment

[Resolution plan](resolution-plan.md) now provides the remaining-wave algorithms, staged implementation sequence, exact controls, owners and field handoff. [Resolution contracts](contracts/resolution-contracts.md) fix proposed record/API semantics for review, retraction/lineage, aggregates, labels, retrieval decisions and release admission. [Data program](data-program.md) specifies online discovery or generated diagnostic intake, distinct classification/validation agents, independent human admission, feasible split arithmetic and preregistered sample sizing.

The complete authored inventory is now the original [49 obligations](obligations.json) plus [29 supplemental obligations](resolution-obligations.json); original O01–O101 still require semantic audit. The structural tool validates the original ledger and local links only; supplemental IDs/parents/controls require separate structural inspection. Neither check establishes semantic or runtime acceptance. RI/RE/RV IDs and their commands are proposed implementation handoffs, not delivered tests or tasks. Keep Draft until schema/task expansion and independent semantic review.
