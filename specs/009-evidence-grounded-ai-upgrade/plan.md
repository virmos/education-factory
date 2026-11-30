# Implementation Plan: Evidence-grounded AI upgrade

**Date:** 2026-09-19. **Readiness State:** Draft. **Git branch:** existing `master`; no branch created. **Spec Kit feature:** `009-evidence-grounded-ai-upgrade`. **Input:** [spec.md](spec.md).

## Summary

Upgrade the existing education platform by allowing capable models to interpret semantic criteria and compose grounded teaching alternatives, while deterministic code controls data access, immutable inputs, arithmetic, hard constraints and publication. Deliver an intelligible explanation and efficient teacher review, then prove the complete assessment-to-reteaching loop improves teacher work. The design does not remove the rubric, introduce automatic permanent grades, or claim to expose hidden model reasoning.

The first deliverable is a measured criterion-routing vertical slice. The second is richer lesson composition within feasibility constraints. Retrieval and workflow quality support both. Reuse existing features 004/005/006/008 rather than rebuilding their custody, review, library, correction or integration machinery.

## Four-axis contract

| Axis | Obligation |
|---|---|
| Domain | Assessment/scoring (001/004), lesson/PRE (002/003), competitive workflows (005), data/usability (006), authority/graph boundaries (008). Cross-cutting library, ML, governance and reports. Imported HR/Django domain rows do not describe this repository. |
| Change type | This turn: CT-10 documentation/review. Planned implementation: CT-02 extension, CT-03 authority/policy, CT-05 contracts, CT-07 worker, CT-09 additive migration and CT-11 evaluators. |
| Checklist | Constitution's 11 laws; source/state/action/consumer derivation; eight admission parities; exact-surface and mapped harness evidence; [review.md](review.md) records authoring limits. |
| Measurement | Authoring checks only now. Future local mechanical receipts, authorized real-provider quality and school A1–A6 acceptance remain distinct; no count of tests closes semantic quality. |

## Technical Context

**Language/Version**: Python >=3.11,<3.13; existing browser JavaScript. Project environment uses Python3.12.

**Primary Dependencies**: Existing FastAPI, psycopg, httpx, Pydantic, PostgreSQL and pytest; retain pinned dependencies. Local ML remains optional.

**Storage**: PostgreSQL authority/evidence/outbox; existing artifact/object store and scoped evidence directories. Add append-only proposal/validation records, not a parallel grade database.

**Testing**: Pure policy tests; real PostgreSQL/API/worker integration; provider protocol fixtures; authorized live-model evaluations; browser action/readback; independently parsed exports; negative controls and rollback.

**Target Platform**: Existing local Linux environment first; named hosted deployment separately qualified.

**Project Type**: Modular web application. The generic template's Django `apps/*` claim is inapplicable; use `src/khtn/{api,application,domain,governance,library,persistence}`, `ml`, `web`, `scripts`, `tests`.

**Scale / budgets:** Initial quality scope: Vietnamese lower-secondary science, typed free response plus published objective items. Load fixture: 1,000 item submissions at concurrency 1/4/8 on declared hardware. Proposed p95 queue-to-reviewable target <=30s/item, lesson composition <=90s, teacher decision API <=1s. Provider attempt timeout 30s, at most two attempts, scoring job deadline 120s, lesson job deadline 180s. These are prospective targets, not measured performance.

**Constraints:** No synthetic-to-authentic relabeling; no hidden policy relaxation; no new automatic final-grade promotion; preserve tenant/class scope, source withdrawal, grading ticks, frozen publications and existing school gates.

## Constitution Check — pre- and post-design

1. Teacher-facing explanations, corrections and next actions are observable outcomes, specified per workflow.
2. [consumer-research.md](consumer-research.md) maps entrypoints, controls, writers and sibling projections.
3. Exact values, errors, point arithmetic and example criteria appear in spec/contracts.
4. Implementation evaluators start from persisted rubric/source records and actual API submissions; pure dispatch characterization is explicitly narrower.
5. Trace source → frozen packet → worker → proposal → validation → teacher → projections/export.
6. Scope at read, model packet assembly, queued execution, review and download.
7. Every obligation has a wrong behavior and nearest control in [obligations.json](obligations.json).
8. Model doubles prove protocol mechanics only; fresh live-model and runtime journeys are separate gates.
9. Teacher, learner, diagnosis, class summary, lesson and export consumers must agree on effective revisions.
10. Inherit keyword gaming, negation, incidental numbers, Unicode, stale authority and worker replay regressions; add novel-valid-answer false rejection.
11. Each obligation has planned evaluator, implementation and verification tasks; future selectors are labeled unimplemented.

No governance weakening is required. The proposal satisfies these laws at design level; demonstrated enforcement is pending. Generic template mandates about employee rows and HRA workbooks are excluded as unrelated. Real async failure semantics are retained and specified below.

## Target architecture and data flow

```mermaid
flowchart TD
    A[Scoped published rubric, answer and curriculum evidence] --> B[Frozen context packet]
    B --> C[Criterion and operation router]
    C --> D[Exact numeric / symbolic / objective evaluator]
    C --> E[External or local semantic proposer]
    C --> F[Human-only criterion]
    D --> G[Proposal receipt]
    E --> G
    F --> G
    G --> H[Deterministic integrity and policy checks]
    H --> I[Semantic challenge / uncertainty when needed]
    I --> J[Teacher evidence, tradeoffs and decision]
    J --> K[Effective authority event and outbox]
    K --> L[Student feedback / diagnosis / class view]
    K --> M[Lesson candidates / next assessment / parsed export]
```

The model only receives scoped task data and returns bounded proposals. Tool use, if needed for unit calculation or retrieval, is read-only and allowlisted behind the packet service. The provider receives no credential, cross-student records or arbitrary URL access. A classifier or second model is a fallible challenge signal, not final authority.

### Bounded contexts and responsibility

| Context / proposed owner | Model | Upstream → downstream relationship | Translation boundary |
|---|---|---|---|
| Curriculum/content / content lead | Published source and concept revisions | Supplies packet assembler and authoring; customer/supplier | Source passage → evidence reference, with rights and withdrawal state |
| Assessment / assessment lead | Frozen question, rubric, learner response | Conforms to publication; supplies scoring | Question/answer revisions → criterion requests |
| Proposal runtime / AI engineer | Operation-specific candidate and usage receipt | Anti-corruption layer around providers; supplies validation | Provider response → internal v1 schema; no provider-owned authority |
| Validation/policy / backend lead | Hard findings, soft warnings, exact ticks | Shared kernel with authority; consumes proposals | Semantic proposals are not promoted by schema success |
| Teacher authority / assessment lead | Versioned criterion decision and effective revision | Supplies all projections; no reverse model writes | Approved proposal/override → canonical authority event |
| Diagnostics/planning / education lead | Reviewed observations, hypotheses and feasible actions | Conforms to evidence admission; supplies next tasks | Grade evidence → qualified observation; hypothesis stays distinct |
| Delivery/reporting / application lead | Revision-bound presentation/artifact | Conforms to effective authority and permissions | Same decision → role-specific UI, export and vendor payload |

### Criterion-level scoring design

Add versioned `SEMANTIC_RUBRIC` and `HYBRID_COMPONENTS` evaluator kinds to authoring, persisted validation, immutable snapshots, dispatch, model requests and UI readback together. Retain existing four kinds. Untyped legacy rubrics remain on the old route until explicit reviewed migration; do not infer a new educational policy from keywords.

Construct a routing plan from every criterion, not an intersection that selects one scorer for the whole question. HUMAN_ONLY never acquires a machine award. Objective and numeric criteria use the published exact rules. Semantic criteria receive the whole relevant answer and sibling rubric context to detect cross-criterion contradictions, but can propose awards only for their assigned criterion IDs. Hybrid components use separately declared component evidence and exact non-overlapping tick allocation. The local NLI route must not silently override HUMAN_ONLY or objective policy merely because a model checkpoint is loaded.

The model may recognize a correct unfamiliar paraphrase, valid alternative method, conceptual contradiction or missing explanation. It returns one or more anchors, proposed component support, counterevidence, uncertainties and a concise justification. Unsupported observations remain hypotheses; they do not create graph edges or learner deficiencies. A semantic rubric may use published ordinal level IDs with exact tick mappings instead of components. The model selects and justifies a level; the server checks membership and maps ticks. This retains holistic partial credit without requiring keyword components. Score composition sums criterion ticks, never averages conflicting evaluators or invents a fixed slip penalty.

**Concrete example:** rubric v3 defines method c1=100 ticks, arithmetic c2=100, units c3=50 at 100 ticks/point. A learner writes `m = n × M = 0.5 × 32 = 160 g`. A semantic proposer may support the method and an exact tool can establish `0.5 × 32 = 16`. If that published rubric permits independent method/unit credit, the draft is 100+0+50=150/250 ticks, with the incorrect arithmetic anchored. A rubric with consequential-error restrictions may produce a different draft. Do not infer a lasting arithmetic deficit from this one answer. The teacher sees the alternatives and decides. A control using `16 g` gets 250/250 under the same rubric. This is a prospective test fixture, not a newly invented universal grading rule.

### Explanation design

Provide a teacher card with five sections: source/answer highlight; proposed criterion decision; exact checks; uncertainty or competing interpretation; teacher action and downstream consequence. Include model/prompt/policy versions in expandable provenance. Show simple language by default, not internal IDs or a percentage pretending to be calibrated.

The student view displays only published teacher-approved feedback and an actionable next step, without hidden answer keys, other learners, raw provider content or internal reviewer deliberation. A teacher correction produces a new event and refreshes all derived consumers. It never rewrites the original proposal. Reopening the effective decision, source withdrawal and superseded worker responses visibly stale the affected card and disable its publication action. Merely authoring a newer rubric does not invalidate an existing attempt bound to an older published snapshot; explicit regrade/withdrawal authority is required.

Separate omission from contradiction. No quote can prove an absence by itself: an omission claim must reference the checked answer scope and required rubric component. Novel diagnostic labels can be reviewed proposal text; controlled taxonomy IDs enter persistent analytics only after a reviewed mapping. A valid quote proves location, not entailment.

### Provider gateway and execution

Extract reusable admission, transport, usage and response handling patterns from the library. Keep scoring, lesson composition, question generation, OCR and verification schemas distinct. Add per-operation model/version, protocol, prompt hash, schema version, capabilities, privacy profile and budgets; retain compatibility with legacy library settings through an explicit adapter.

Every attempt gets a durable attempt ID, actual provider request/response identifier when available, model fingerprint, finish/refusal state, usage and rate-card version. Persist usage even if validation fails. A lost response can mean the provider charged for an attempt: do not promise exactly-once external execution. Locally guarantee one effective publication by idempotency, leases and revision compare-and-swap. Cache keys bind tenant, operation, packet/rubric/answer revisions, locale, policy, model and prompt. Recheck current authorization and source validity before serving cached content.

No blind unlimited repair loop. Allow one schema/format repair within the two-attempt and job budget; retain original proposal and repair findings. Semantic disagreement enters review or returns an explicit unresolved result. Refusal, timeout, unavailable source and schema failure remain separate causes with distinct user messages and cost records.

### Retrieval and lesson generation

Unify library FTS and packet selection behind a scoped adapter; compare lexical, multilingual dense, hybrid and reranked retrieval under the same evidence corpus. Filter by tenant, rights, curriculum/version and source state **before** retrieval. Build page/section/table-aware chunks with stable offsets; carry diagrams as typed image regions only when their model/processing policy is admitted. If evidence is absent or contradictory, surface the limitation and offer a reviewable draft or a request for sources according to task policy.

Use teacher context, published objectives, selected reviewed evidence and a hard constraint envelope to ask for at most three meaningful lesson candidates. Allow analogy, sequence and differentiation diversity. Validate stage timing including transitions/cleanup, group-size conservation, equipment quantities, accessibility, content support and objective coverage. Where an existing `SelectedExecutionSpec` locks a field, the model may propose a new selection, but may not mutate the locked plan in place. Teacher selection creates the next execution-spec revision, then generation consumes it. Preserve source bindings through one-section regeneration, editor save, preview and DOCX/PDF.

A baseline template still produces a useful manual draft during outages, explicitly labeled as template output. The product must not call it an LLM-generated plan. Compare richness and teacher edit burden, not merely JSON length or number of activities.

### Diagnosis, analytics and the learning loop

Build on feature008's criterion-concept and recent-evidence rules. The model can propose hypotheses such as conceptual misunderstanding, transcription uncertainty or calculation error with counterevidence and a discriminating follow-up question. The deterministic reducer controls identity, recency, comparability, withdrawn evidence and authority. Reviewable hypotheses never become confirmed deficits merely because they are repeatedly paraphrased by models.

Add a teacher workflow linking one confirmed issue → selected intervention → administered check → observed response → follow-up decision. Separate participation, completion, score improvement and retention. Class-level narratives cite exact denominators and reviewed evidence; they do not infer treatment causality from a before/after score alone.

## Delivery sequence, owners and exit gates

Effort ranges are planning estimates in engineer-days, excluding external access and educational review calendars. Staffing assumption: two engineers with part-time product/education review; re-estimate after W0. This is incremental work on existing features, not their total cost.

| Wave | Tasks / owner | Dependencies and deliverables | Exit gate | Estimate |
|---|---|---|---|---|
| W0 baseline | T001–T004 / assessment + eval leads | Freeze current routed paths and source hashes; derive mixed-rubric/novel-valid-answer corpus; map inherited checks | Dispatch reachability inventory, blinded experiment design and runnable failing criterion-router tests; no acceptance claim | 4–6 |
| W1 proposal core | T005–T021 / backend + AI engineers | New evaluator kinds; packet/proposal/validation records; gateway adapters; criterion router and exact composition | Pure + real DB/worker tests, provider refusal/cost controls, HUMAN_ONLY control, mixed-route provenance | 10–16 |
| W2 review slice | T022–T030 / frontend + assessment engineers | Explanation card, criterion correction, revision readbacks and exports | Browser action→network→follow-up→render plus parsed artifacts; no stale authority or cross-tenant exposure | 7–11 |
| W3 grounded teaching | T031–T039 / AI + content engineers | Hybrid retrieval, scoped candidate composition, feasibility checks, section regeneration | Source-backed questions/lessons; honest unsupported state; novel feasible alternative and unsafe control | 10–16 |
| W4 learning loop | T040–T045 / application + education leads | Hypotheses, next-check workflow, observation lineage and class summaries | One full assess→review→teach→reassess journey; recovery/unknown/control cases; workload telemetry | 6–10 |
| W5 competitive qualification | T046–T048 / evaluation + product leads | Authorized external models, reviewed authentic sample, named comparison tasks | [evaluation.md](evaluation.md) statistical, review-time and cost decisions; non-success outcomes retained | 6–10 plus external review |
| W6 pilot/release | T049–T054 / operations + school owners | One LMS path, deployment/privacy/recovery, targeted teacher pilot | A1–A6 and named deployment gates; exact-version release and rollback evidence | 8–14 plus external calendar |

Total engineering envelope: **51–83 engineer-days**, before reserve. With two engineers, roughly 6–10 working weeks at full parallel efficiency is only arithmetic; sequencing, integration and reviewer availability can make the calendar longer. Deliver W0–W2 first (21–33 engineer-days); continue only if the quality/workload experiment supports investment. Do not make a school rollout date before authorization and reviewers exist.

## Migration, compatibility and rollout

1. Allocate the next available migration number at implementation time; current observed head is 051. Add versioned tables/columns with RLS and read compatibility. No destructive backfill of historical score/provenance.
2. Deploy readers accepting v1 and v2; keep old writers and routes active. New drafts explicitly opt into new rubric kinds; old publications retain their snapshots.
3. Run offline/replay comparisons, then shadow eligible authorized jobs. Shadow results cannot affect learner feedback/mastery or teacher defaults. Account for shadow usage separately.
4. Enable teacher-visible drafts per tenant/operation/model only after quality gates. Initial flags default OFF. Use a named small pilot cohort; monitor severe errors, review load, fallback, cost and latency.
5. Promote only the qualified manifest, with explicit school authority. Never let new rubric kinds fall back to a legacy scorer that cannot interpret them: queue manual review instead.
6. Roll back routing for new work; preserve committed human decisions, queued versioned jobs and all audit records. Drain old jobs with their pinned compatible executor or settle them for manual review. Do not drop data on rollback.

## Operational dependencies and fitness functions

| Property | Rule / measurement / cadence | Failure response and check path |
|---|---|---|
| Dependency direction | Domain policy imports no HTTP/provider client; AST/import check each change | Block merge; planned `tests/unit/test_ai_upgrade_architecture.py` |
| Contract compatibility | Existing frozen v1 fixtures retain exact read shape/meaning; v2 strict schema and documented errors; every contract change | Reject deployment; existing API tests + planned `tests/integration/test_ai_upgrade_contracts.py` |
| Data isolation | Zero cross-tenant/class packet, cache, explanation, download or late-response leaks in adversarial fixtures; every release | Disable affected route; scoped API/browser suites |
| Replay conservation | One effective decision for identical idempotency key; exact criterion sum and same projection hash for replay; each change | Block publication and repair; worker/database integration |
| Capability retention | Semantic criterion actually reaches selected semantic adapter while objective/HUMAN_ONLY controls keep their policy; every router change | Block routing change; planned criterion router evaluator |
| Service latency | Declared 1,000-item load p95 <=30s queue-to-reviewable; provider failures included; release and provider drift | Keep rollout blocked or reduce admitted concurrency prospectively; runtime benchmark |
| Cost | Full attempt + failed/repair + retrieval + teacher review cost recorded per completed workflow; daily pilot report | Stop new discretionary calls at configured budget; preserve manual work |
| Explanation quality | Correct anchors, claim support and teacher comprehension evaluated separately; every model/prompt revision | Withhold promotion; frozen corpus + teacher review workflow |

Provider debugging uses content-free trace IDs and restricted scoped packet/proposal access. Operators can change vendor through a versioned adapter, disable one operation, cap concurrency and continue manual work. Database recovery uses existing restore tooling; do not add a second authority store. Model outage never needs a database migration to recover.

## Risk register and change-course criteria

| Risk / likelihood / impact | Mitigation / owner | Trigger and retained record |
|---|---|---|
| Fluent unsupported diagnosis / high / high | Evidence/counterevidence and teacher review; education lead | Any severe unsupported claim blocks that model manifest; retain adjudicated case |
| Rules reject valid novel answers / high / high | False-rejection ablations and explicit semantic route; AI lead | Novel-valid-answer slice misses thresholds; retain matched baseline comparison |
| Review overhead erases benefit / medium / high | Optimize card and queue; product lead | Teacher-adjusted time fails W5; reduce scope before adding features |
| Shared-provider quota/cost spikes / medium / high | Per-operation admission, attempt budgets and receipts; backend lead | Budget exhaustion stops generation; retain every attempted charge |
| Source/rubric drift / medium / high | Frozen packets and explicit withdrawal/regrade validity recheck; backend lead | Stale update returns conflict, preserves history; retain exact readback |
| Provider changes / medium / high | Pin versions and rerun evaluation; AI lead | Quality or compatibility drift revokes qualification for new jobs |
| Sensitive data exposure / medium / critical | Scoped minimization, provider policy and no model-side writes; operations lead | Any scope violation halts rollout; incident record and deletion verification |
| Inherited assurance overstated / high / high | Current source-bound reruns and truthful scope; release lead | Missing/stale native evidence keeps gate blocked |

At most two follow-up decision reviews are needed before implementation-ready admission: educational evaluation protocol and provider/deployment privacy compatibility. They supplement this architecture; neither substitutes for runtime evidence.

## Complexity tracking and remaining gates

New gateway, criterion router and append-only proposal records add complexity justified by provider reuse and mixed-rubric semantics. No microservices, multi-agent product runtime or new training pipeline is required. The linter interoperability and formal readiness gap is recorded in [review.md](review.md); the roadmap is detailed enough to review, but this package is not declared Implementation-Ready.
