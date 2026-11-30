# Authoring Pipeline

Status: standards (2026-09-16). Owner: product/domain maintainer and harness
maintainer. Authority: general document. Details and acceptance remain in the
referenced canonical sources.

## Purpose

This is the single process home for spec authoring: **one home per pipeline
stage, not one home per concern.** Process rules had been scattered across many
documents because each escape appended a rule to the nearest document; every
rule below now has exactly one owning stage, and every other document is a
catalog, a log, a template or a thin router to this pipeline.

Read the four-axis hub [README.md](README.md) first for domain, change type,
checklist index and measurement scale. Catalogs ([requirements-taxonomy.md](requirements-taxonomy.md)
FR/NFR categories, [consumer-matrix.md](consumer-matrix.md) consumer families),
logs ([escape-register.md](escape-register.md), [authority-ledger.md](authority-ledger.md))
and templates (`.specify/templates/*`) stay in their own documents; this document
owns the process that connects them. The eight stages run in order; each stage
names the artifact it produces, its template/schema path, its owner role, the
gate(s) that must pass before the next stage, and the anti-pattern it prevents.

## Routing table

Each stage has exactly one **Rule owner** — the single document that owns that
stage's normative rule. Templates, canonical external guides and designated
detail documents are named separately under **Template / detail sources**. The
**Gate catalog** below is the single source of the stage↔gate mapping; each gate
cell here is the union of that stage's catalog rows.

| # | Stage | Artifact produced | Rule owner | Template / detail sources | Gate before the next stage |
|---|---|---|---|---|---|
| 1 | Source evidence (SRC) | Source-clause ledger + design inventory + read status; stable clause IDs; source snapshot/reference digest | `docs/agent-memory/srs-design-to-feature-pack.md` | `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` "Source, mirror, and compatibility contract"; in-repo `sourceConservation.*` declarations in `.specify/templates/spec-template.md` and `docs/standards/spec-lint.schema.json` | — (no gate id; source-clause conservation) |
| 2 | Input contract | `spec.md` "Input Contract": data model + population/required-parent facts + cause-based state dictionary + units + temporal window; field-contract tuples | [requirements-taxonomy.md](requirements-taxonomy.md) §2.1–2.4 | `.specify/templates/spec-template.md` "Input Contract" + "Lint manifest declarations"; `docs/standards/spec-lint.schema.json`; this document Stage 2 (process overview) | `G-INPUT-01`, `G-SCOPE-01`, `G-1753`, `G-1754`, `G-1757` |
| 3 | Facts | Source-anchored fact ledger + authority decisions (`AL-...`) | [authority-ledger.md](authority-ledger.md) | `docs/agent-memory/srs-design-to-feature-pack.md` "Resolve intent with an authority ledger" | `G-1757` |
| 4 | Requirements | FR/ER/NFR rows with stable, append-only IDs | [authoring-pipeline.md](authoring-pipeline.md) (Stage 6 obligation-ledger schema + co-location rule) | `.specify/templates/spec-template.md` "Requirements"; category catalog [requirements-taxonomy.md](requirements-taxonomy.md) Part 1 | `G-1755` |
| 5 | Consumers / journeys | Consumer-research map + consumer-instance rows (families) | [consumer-matrix.md](consumer-matrix.md) | `.specify/templates/consumer-research-template.md`; `.specify/templates/spec-template.md` "Consumer instances"; [impact-matrix.md](impact-matrix.md) | `G-1753`, `G-1755` |
| 6 | Obligations | Obligation-ledger rows (`OB-...`) = requirement × consumer × failure case | [authoring-pipeline.md](authoring-pipeline.md) | `docs/agent-memory/srs-design-to-feature-pack.md` "Turn every accepted clause into a discriminating obligation" | `G-BACKEDGE-01` |
| 7 | Scenarios | Scenario cells with exact `then:` / explicit `forbid:` / nearest `control:` | [scenario-generation.md](scenario-generation.md) | canonical `reasonix-ai-domain-scenario-authoring-checklist.md`; this document Stage 7 "Derive scenarios before choosing tests"; corpus `apps/entries/tests/scenarios/` | `G-SCOPE-01`, `G-1755`, `G-1756` |
| 8 | Evaluators / oracles | Scenario↔evaluator binding, oracle class per surface, current evidence | [spec-tightness-parity.md](spec-tightness-parity.md) | [scenario-generation.md](scenario-generation.md) "Oracle types per surface"; `docs/harness/knowledge-first-feature-pack-authoring-checklist.md`; capability/adapter checklist | `G-BACKEDGE-01` |

Stage checks that carry no gate id (source-clause conservation, authority
resolution, consumer-family trace guard, scenario derivation gate, eight-parity
admission gate and the `spec-lint` pre-check) are named in each stage section
below.

---

## Stage 1 — Source evidence (SRC)

- **Artifact produced:** source-clause ledger (each independently falsifiable
  statement gets a stable clause ID and a disposition: accepted into a
  requirement, conflicted pending a named decision, explicitly superseded, or
  excluded with an owner-approved scope reason), plus a design inventory with a
  truthful read status and an approved source snapshot/reference with digest,
  owner and observation date.
- **Template / schema path:** `docs/agent-memory/srs-design-to-feature-pack.md`
  "Preserve the source before summarizing it"; universal baseline
  `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` "Source,
  mirror, and compatibility contract"; in-repo conservation keys
  `sourceConservation.clauseIds` / `sourceConservation.digests` in
  `.specify/templates/spec-template.md` "Authority, source conservation and
  placeholders" and `docs/standards/spec-lint.schema.json`.
- **Owner role:** product/domain owner for intent (source custodian);
  independent reviewer challenges read status.
- **Gate(s) before the next stage:** source-clause conservation (canonical
  baseline; no dedicated repo gate id yet). Every source/section/frame has a
  truthful read status and no clause is silently discarded; inaccessible frames
  are marked unread, not reviewed. Proceed only when source → clause → fact
  conserves every clause in both directions.
- **Anti-pattern / failure mode:** summarizing before preserving; dropping a
  detail because a general CRUD, permissions or "matches Figma" requirement
  appears to cover the screen; comparing only IDs on refresh (an existing
  comment can change body without a new ID); treating a Closed ticket, the newest
  timestamp or the current implementation as authority.

## Stage 2 — Input contract

Data model + population/required-parent facts + cause-based state dictionary +
units + temporal window.

- **Artifact produced:** the `spec.md` "Input Contract" section, authored
  **before requirements**: the data model; the population/required-parent facts
  and their resolution precedence; the cause-based state dictionary; units; and
  the temporal window. Field-contract tuples (type/units/mutability/post-back)
  are declared in the same section.
- **Template / schema path:** `.specify/templates/spec-template.md` "Input
  Contract" and "Lint manifest declarations" ("Field contract");
  `docs/standards/spec-lint.schema.json`.
- **Owner role:** product/domain maintainer (spec author); authority-ledger owner
  for unit/source-interval decisions.
- **Gate(s) before the next stage:** `G-INPUT-01` (input contract & state
  dictionary) and `G-SCOPE-01` (applicability scope / missing-parent
  fallthrough); `G-1753` cross-cutting attribute parity, `G-1754` field contract
  and `G-1757` derived-value authority when those shapes apply. Full gate
  contracts in [checklist-index.md](checklist-index.md).
- **Anti-pattern / failure mode:** a natural `0`/empty default renders the
  best/ordinary result for a member that lacks a required parent/master fact; a
  state named after the user-visible effect (`*_PENDING`, `*_MISSING`) instead of
  the cause; "missing", "zero", "empty", "not applicable" and "not computed yet"
  collapsed into one state; declaring eligibility over source rows without the
  applicable population.
- **Detail owner:** the four input-contract design patterns are owned by
  [requirements-taxonomy.md](requirements-taxonomy.md) §2.1–2.4 (large tables and
  worked examples); this stage owns the process and links to them:
  - §2.1 Field Interface Contract (wire, units, mutability, UI post-back —
    AITIMELOG-1754);
  - §2.2 Boolean Scope Discriminator (cross-cutting attribute parity —
    AITIMELOG-1753);
  - §2.3 Derived-Value Resolution (source interval & unit contract —
    AITIMELOG-1757);
  - §2.4 Applicability Scope & Missing-Parent Fallthrough (attendance-bonus
    FR-064 / `AL-ATT-BONUS-06`).

## Stage 3 — Facts

Source-anchored knowledge/decisions.

- **Artifact produced:** the source-anchored fact ledger (facts kept distinct
  from interpreted requirements) and the authority-ledger decisions (`AL-...`
  rows) with conflicting source IDs, exact disputed behavior, owner/decision
  reference, environment and release, effective date, supersedes, affected
  facts/consumers/test expectations and unresolved scope.
- **Template / schema path:** [authority-ledger.md](authority-ledger.md) decision
  row; `docs/agent-memory/srs-design-to-feature-pack.md` "Resolve intent with an
  authority ledger".
- **Owner role:** product/domain owner for intent; authority-ledger owner for the
  recorded decision.
- **Fact definition & non-overlap rule:** A Fact (`F...` / `AL-...`) is an
  epistemic, human-readable domain truth or architectural decision that answers
  *"what is true about the real world, user intent, or foundational design choices?"*
  Facts govern *which* requirements are selected, rather than duplicating them.
  For example, in concurrency, the domain fact establishes: *"Users must be able
  to open and inspect records simultaneously; concurrent write conflicts are
  resolved at submission time, never by preemptively hiding the page or taking
  an exclusive checkout lock."* This human-readable fact decides that optimistic
  concurrency is chosen over pessimistic locking, dictating what downstream FRs
  are authored.
- **Gate(s) before the next stage:** authority resolution — every clause carries
  an authority state (confirmed/assumed/conflicted/superseded) and no unresolved
  material intent blocks the affected implementation/admission decision;
  `G-1757` for every derived-value unit or source-interval ambiguity.
- **Anti-pattern / failure mode:** treating a Closed ticket, the newest
  timestamp or the current implementation as sufficient authority by itself;
  treating facts as 1:1 duplicate boilerplate of requirements (e.g., copying
  requirement statements verbatim into facts to pass schema linting);
  separating derived engineering questions from original requirements without
  recording a decision; silently weakening an invariant (for example
  last-administrator protection) to button hiding; asserting global scope where
  the SRS defines per-widget/action scope.

## Stage 4 — Requirements

Normative obligations.

- **Artifact produced:** FR/ER/NFR rows with stable, **append-only** IDs
  (`FR-###`, `ER-###`, `NFR-###`) and the requirement-minimum fields in the
  obligation-ledger schema below.
- **Template / schema path:** `.specify/templates/spec-template.md`
  "Requirements"; category catalog [requirements-taxonomy.md](requirements-taxonomy.md)
  Part 1 (FR categories; NFR categories); obligation-ledger schema below.
- **Owner role:** product/domain owner authors; independent reviewer challenges
  completeness before the next stage.
- **Requirement definition & non-overlap rule:** A Requirement (`FR-...`,
  `ER-...`, `NFR-...`) is a normative software contract that operationalizes
  the facts. It answers *"what must the software system calculate, validate,
  render, or reject to uphold the facts?"* Requirements do not duplicate human-readable
  domain facts; they are derived from them. Following the concurrency fact above,
  the resulting requirement is not "users can open the page", but the concrete
  normative obligation: *"The update endpoint MUST validate `mutation_revision`
  and return `HTTP 409 Conflict` on mismatch, and the UI MUST prompt the user to
  refresh and reconcile differences."*
- **Gate(s) before the next stage:** `G-1755` identity composition (see the Gate
  catalog); the obligation co-location rule (below) — every requirement row
  carries its failure case on the same generation surface; the category's
  required oracle from the catalog.
- **Anti-pattern / failure mode:** a requirement whose failure case is empty,
  generic ("must not error") or deferred; duplicating or overlapping domain facts
  verbatim instead of specifying software contracts; choosing or authoring
  requirements without a governing domain fact / authority decision (e.g. guessing
  concurrency or boundary behavior during implementation); reading requirement
  strength or coverage as a count/scale (use [measurement-rubrics.md](measurement-rubrics.md));
  a sentence that names three consumers producing only one obligation.

## Stage 5 — Consumers / journeys

Surfaces that must satisfy the requirements.

- **Artifact produced:** the consumer-research map and consumer-instance rows
  enumerating every independently observable surface (list/picker, preview,
  normal + tabular export, email, dashboard/history, audit/HRA workbook and each
  derived column) that must satisfy each requirement.
- **Template / schema path:** `.specify/templates/consumer-research-template.md`;
  `.specify/templates/spec-template.md` "Consumer instances"; family catalog
  [consumer-matrix.md](consumer-matrix.md); blast radius
  [impact-matrix.md](impact-matrix.md).
- **Owner role:** implementation owner for the map; harness maintainer for the
  consumer-family trace.
- **Gate(s) before the next stage:** `G-1753` aggregate-scope set per
  count/aggregate for cross-cutting attributes and `G-1755` identity composition
  (see the Gate catalog); consumer-family trace guard (no `pending` at closure
  and no promotion because a helper/serializer is shared).
- **Anti-pattern / failure mode:** starting the matrix at a derived row; one
  consumer silently standing in for siblings (Authoring Law 4, Law 9); a changed
  transformed output (report, export, dashboard, history, projection, upload)
  backed by only a single source-row fixture.

## Stage 6 — Obligations = requirement × consumer × failure case

The coverage join.

- **Artifact produced:** the obligation ledger — every requirement × consumer ×
  failure case as a stable obligation ID (`OB-...`) with the ledger fields below.
  A requirement or coverage entry whose obligation has no failure case is
  incomplete, not a documentation nit.
- **Template / schema path:** the obligation-ledger schema below;
  `docs/agent-memory/srs-design-to-feature-pack.md` "Turn every accepted clause
  into a discriminating obligation"; the coverage entry's
  `wrong_implementation`.
- **Owner role:** product/domain owner authors; independent reviewer owns
  challenge and acceptance.
- **Gate(s) before the next stage:** the obligation co-location rule (below);
  `G-BACKEDGE-01` (see Back-edge rules below) for any obligation first
  discovered downstream.
- **Anti-pattern / failure mode:** generating a specification cell and leaving
  the failure case to a later scenario step; an obligation with no evaluator; a
  deferred or generic wrong behavior.

### Obligation-ledger schema

Every requirement row and its obligation-ledger row must contain all fields
below; a missing field is a blocker, not a documentation gap (`DS058`; ledger in
`docs/agent-memory/srs-design-to-feature-pack.md`).

| Field | Required content | Source ref |
|---|---|---|
| Identity | Clause ID, fact ID, requirement ID and stable obligation ID. | Ledger `Identity`; `DS001`-`DS003` |
| Source | SRS section or Figma frame/control/revision; Jira issue/comment ID; digest. | Ledger `Source`; `SRS` source-clause conservation |
| Authority | Confirmed, assumed, conflicted or superseded; environment; owner and decision. | Ledger `Authority`; constitution Law 1 |
| Consumer | Exact route/control, API/read model, worker/artifact or delivery channel. | Ledger `Consumer`; Law 2, Law 9 |
| Fixture | Actor/grants, branch/group/date context, unequal positive and control identities. | Ledger `Fixture`; `KFP700`-`KFP705` |
| Oracle | Independently computed expected value/state and exact observable comparison. | Ledger `Oracle`; Law 3; `DS030` |
| Rejection | Concrete wrong behavior that must fail and nearest valid/forbidden control, defined at the same site that generates the obligation (never deferred). | Ledger `Rejection`; `KFP604`, `KFP605`; `DS031`, `DS032` |
| Evaluator | Owning scenario plus runner/assertion location; written/manual/partial/automated status. | Ledger `Evaluator`; Law 11; `KFP802` |
| Evidence | Current source/adapter/fixture/runtime digest, command, exit code and evidence path. | Ledger `Evidence`; `KFP1003`, `KFP1005` |
| Gap | Missing assertion, unresolved decision or inaccessible source; owner and next action. | Ledger `Gap`; `KFP509`, `DS058` |

## Stage 7 — Scenarios (then / forbid / control)

- **Artifact produced:** scenario cells with an exact expected `then:`, an
  explicit forbidden outcome `forbid:` matching the escaped behavior, and a
  nearest `control:` fixture/assertions; plus the source/state/consumer matrix,
  query/type/dependency traces, test-boundary ledger and per-obligation
  implementation/verification handoff.
- **Template / schema path:** derivation steps are in "Derive scenarios before
  choosing tests" below; [scenario-generation.md](scenario-generation.md) is the
  stage detail owner for the five failure lenses, case families,
  identity/fixture matrix, batch-error oracle, negative controls and scenario
  YAML corpus; canonical
  `/home/ubuntu/.config/reasonix/docs/guides/reasonix-ai-domain-scenario-authoring-checklist.md`;
  corpus under `apps/entries/tests/scenarios/`.
- **Owner role:** harness maintainer with the feature/domain owner.
- **Gate(s) before the next stage:** `G-SCOPE-01` empty family (required-parent
  absence) before choosing tests, `G-1755` identity composition and `G-1756`
  batch error identity (see the Gate catalog); the scenario derivation gate
  (canonical baseline "Scenario derivation and implementation handoff").
- **Anti-pattern / failure mode:** choosing tests before deriving scenarios; a
  scenario with only positive expectations and no forbidden outcome; a negative
  control that differs by more than the smallest meaningful fact; a fail-first
  branch caused by an unrelated setup/import failure; a `0` input with a
  valid-looking output treated as proof the member was in scope.

### Derive scenarios before choosing tests

For each outcome, build the matrix from authoritative rules **and** current
implementation; keep intent in the spec and concrete routes/queries/selectors in
the plan/pack sidecar. Every selected cell has an obligation ID, exact expected
result, nearest control, owner and stage. **Every cell is
`spec x consumer x failure case`: the failure case (the concrete wrong behavior
that must fail plus its nearest control) is recorded in the same cell that
generates the obligation, not left to a later scenario step.** A reviewed N/A is
required for inapplicable mechanisms (checklist "Derive scenarios before choosing
tests"; `DS056`-`DS058`; constitution Law 7; obligation co-location rule below).

| Step | Required output | Rejection condition |
|---|---|---|
| Source/state/consumer matrix | Earliest source fact -> persistence -> projection -> API/worker -> UI/artifact, one row per independently observable consumer; each row carries its failure case and nearest control. | Starts at a derived row; one consumer silently stands in for siblings (Law 4, Law 9). |
| Query/type/dependency traces | Entrypoint -> query/adapter -> transformation -> output, with real stored/runtime types, units, nullability and interval semantics. | Filename-only trace or a convenient mock's inferred type. |
| Test-boundary ledger | Obligation, real components, mocked components, bypassed boundaries and the complementary real-path check. | A precomputed result is presented as end-to-end coverage. |
| Per-obligation handoff | Each obligation maps to an evaluator task, an implementation task, a verification task and an owning dependency, and names the wrong behavior it rejects. | Required tests made optional, no owner, a consumer update with no verification, or an obligation with no failure case (checklist Spec Kit stage table, "Tasks" row). |
| Stage gates | Intake/specify -> clarify -> plan -> tasks -> analyze -> implement -> admit/release, each with its rejection condition. | "All resolved" while a material child decision or null evaluator remains open. |

## Stage 8 — Evaluators / oracles

- **Artifact produced:** each obligation bound to an owning scenario plus
  runner/assertion location and written/manual/partial/automated status; the
  oracle class per surface; and current evidence (source/adapter/fixture/runtime
  digest, command, exit code and path).
- **Template / schema path:** [scenario-generation.md](scenario-generation.md)
  "Oracle types per surface"; [spec-tightness-parity.md](spec-tightness-parity.md)
  (eight-parity admission); `docs/harness/knowledge-first-feature-pack-authoring-checklist.md`;
  the capability/adapter checklist for reusable contracts, bindings or adapters.
- **Owner role:** harness maintainer; independent reviewer for admission.
- **Gate(s) before the next stage:** the eight-parity admission gate
  ([spec-tightness-parity.md](spec-tightness-parity.md) P1–P8); the
  [spec-lint.md](spec-lint.md) deterministic pre-check; `G-BACKEDGE-01` stopping
  condition (no downstream rule without an upstream clause, no upstream clause
  without coverage).
- **Anti-pattern / failure mode:** a weaker substitute oracle (HTTP 200, a task
  id, file existence, a toast, or API/UI agreement on the same wrong contract); a
  "pass on retry" counted as green; a partial or manual check promoted as
  automated; an undispositioned `evaluator: null`.

---

## Obligation co-location rule

`obligation = spec x consumer x failure case`. The failure case is defined **at
the site that generates the obligation**, in the same edit/record, not deferred
to a later scenario or test step. Whichever surface generates it — a canonical
fact/requirement, the coverage entry, a scenario cell, a harness assertion or an
in-repo spec obligation — must also carry the concrete wrong behavior that must
fail and its nearest valid control:

| Generation surface | Where the failure case is defined in the same edit/record |
|---|---|
| Clause ledger / obligation row | `Rejection` field (obligation-ledger schema above), with the nearest valid/forbidden control |
| Requirement / fact | The paired coverage entry's `wrong_implementation` (one per oracle) |
| Consumer / journey obligation | The checkpoint's wrong outcome and nearest control |
| Scenario cell | The `forbid:` block plus `control:` fixture/assertions in the same scenario YAML |
| Harness obligation | A fail-first assertion row with its nearest negative control |
| In-repo spec obligation | The spec's rejection/wrong-behavior obligation for the same requirement ID |

An empty, generic ("must not error") or deferred failure case makes the
obligation incomplete and **blocks admission**, not just documentation. The
routing record is `docs/agent-memory/srs-design-to-feature-pack.md` "Turn every
accepted clause into a discriminating obligation"; derivation is in
[scenario-generation.md](scenario-generation.md).

## Back-edge rules

**No behavioral rule lives only downstream.** The authoring flow is one-way
(`spec.md -> plan/data-model -> tasks -> code`) and its commands regenerate whole
artifacts, so a downstream discovery has no natural way back into `spec.md`. That
is a defect, not a design choice: it let a correct design note ("missing
assignment cannot silently produce zero") stay in `data-model.md` and never
become a requirement.

Three back-edges are mandatory. Each is triggered by a finding, and each is
closed only when the finding exists upstream with an ID and a failure case.

| Back-edge | Trigger | Required action before continuing |
|---|---|---|
| design→spec | `plan.md` / `data-model.md` / `contracts/` / `tasks.md` surface a **behavioral** rule not present in `spec.md`. | Promote it to a fact + FR (or a reviewed N/A) in the same change, with its input-contract consequence, then re-derive coverage/scenarios. |
| task/analysis→spec | `/speckit.analyze` reports a spec↔plan↔tasks inconsistency or an orphan obligation. | Fix the upstream artifact first (usually `spec.md`), then regenerate only the affected downstream section. |
| verify→spec | A test, evaluator or escaped bug reveals a spec gap. | File the escape row, then add/update the FR + scenario before claims of completion (constitution Law 10; escape-register replay obligation). |

Rules that make looping safe instead of destructive:

- **Stable IDs, append-only.** Add `FR-064`; never renumber an existing FR, fact,
  OB or CV. Renumbering loses the trace on the next loop.
- **Never silently regenerate.** Treat the external `feature.yaml` as the
  canonical contract and `spec.md` as its view; when a command would overwrite a
  hand-authored section, merge deliberately.
- **Authority + supersession trace.** A back-edge that changes behavior needs
  product authority and must record the superseded decision IDs plus the affected
  clause/scenario/fixture/consumer IDs.
- **Trigger checkpoints.** Run `/speckit.analyze` (strictly read-only,
  repeatable) after plan, after tasks and after implement; use it as the loop
  detector, then fix by `/speckit.clarify` or a targeted edit — not by re-running
  `plan`/`tasks` wholesale.
- **Stopping condition.** The eight-parity gate in
  [spec-tightness-parity.md](spec-tightness-parity.md): no downstream rule
  without an upstream clause, no upstream clause without coverage.

Gate `G-BACKEDGE-01` in [checklist-index.md](checklist-index.md) and the template
clauses in `.specify/templates/plan-template.md` and
`.specify/templates/tasks-template.md` enforce these back-edges.

## Spec Kit stage mapping

The stage names below describe workflow responsibilities, not commands executed
by a review. If `.specify` is absent, prepare these artifacts using the
tool-neutral procedure in `docs/agent-memory/srs-design-to-feature-pack.md` and
record setup as pending.

| Stage | Required input and output | Exit condition |
|---|---|---|
| Intake | Original sources → clause inventory, design inventory and authority ledger | Every source/section/frame has a truthful read status; no silently discarded clause |
| Specify | Approved intent → `spec.md`, acceptance examples and source/fact references | Every accepted clause is represented; unknowns/conflicts remain explicit |
| Clarify | Material ambiguities → owner decisions with supersession/environment | Affected contract has an approved answer before dependent implementation |
| Plan | Spec plus architecture → `plan.md`, contracts, data/state design and consumer map | Dependencies, failure states and all overlapping packs identified |
| Checklist and tasks | Requirement-quality challenge → checklist and `tasks.md` | Each task names its requirement, consumer, exact oracle and evidence obligation |
| Analyze | Source ledger, spec, plan, tasks and pack requirements/scenarios | Bidirectional trace has no orphan, unexplained omission or contradictory expectation |
| Implement and verify | Fail-first evaluator plus whole workflow implementation | Exact action/readback, nearest controls and mapped checks execute on current manifests |
| Admit | Independent review, current public audit and controller receipt | No required unresolved decision, missing assertion or stale evidence |

## Gate catalog

Gate ids that exist today. Full trigger/required-action contracts remain in
[checklist-index.md](checklist-index.md); this catalog routes each gate to the
pipeline stage it guards. This catalog is the **single source of the stage↔gate
mapping**: the routing table's gate cells are the union of each stage's rows
here, and stage sections must not assign a gate id outside its row(s).

| Gate | Stage(s) | Trigger summary | Full contract |
|---|---|---|---|
| `G-INPUT-01` | 2 | Any derived value/entitlement or new/changed terminal state whose population can lack a required parent/master fact, or whose states are named after a user-visible effect. | [checklist-index.md](checklist-index.md) "Pre-requirement input-contract gate (mandatory)" |
| `G-SCOPE-01` | 2, 7 | Any derived value/entitlement whose population can lack a required parent/master fact, so a natural `0`/empty default could be read as a valid result. | [checklist-index.md](checklist-index.md) "Escape-derived authoring gates" row |
| `G-BACKEDGE-01` | 6, 8 | A behavioral finding downstream or a spec↔plan↔tasks inconsistency/orphan obligation. | [checklist-index.md](checklist-index.md) "Back-edge gate (mandatory)" |
| `G-1753` | 2, 5 | Adding/changing a flag that decides which rows a consumer includes. | [checklist-index.md](checklist-index.md) "Escape-derived authoring gates" row |
| `G-1754` | 2 | Every new/changed serializer/API field, including computed/read-only. | [checklist-index.md](checklist-index.md) "Escape-derived authoring gates" row |
| `G-1755` | 4, 5, 7 | Any authorization guard on a shared endpoint (identity composition). | [checklist-index.md](checklist-index.md) "Escape-derived authoring gates" row |
| `G-1756` | 7 | Any bulk import or partial-failure response (per-row error identity). | [checklist-index.md](checklist-index.md) "Escape-derived authoring gates" row |
| `G-1757` | 2, 3 | Any calculation with an ambiguous input interval or unit (derived-value authority). | [checklist-index.md](checklist-index.md) "Escape-derived authoring gates" row |

## Detail references

- Four-axis hub and layer model: [README.md](README.md).
- Gate inventory, admission parity and mirror rule:
  [checklist-index.md](checklist-index.md).
- Requirement and per-field contracts; FR/NFR category catalog:
  [requirements-taxonomy.md](requirements-taxonomy.md).
- Scenario derivation, failure lenses, case families and oracle types:
  [scenario-generation.md](scenario-generation.md).
- SRS/Figma intake, authority-ledger shape and clause conservation:
  `docs/agent-memory/srs-design-to-feature-pack.md`.
- Pre-admission artifact parity: [spec-tightness-parity.md](spec-tightness-parity.md).
- Machine specification linter: [spec-lint.md](spec-lint.md) and
  `docs/spec-lint/README.md`.
- Consumer families and blast radius: [consumer-matrix.md](consumer-matrix.md),
  [impact-matrix.md](impact-matrix.md).
- Universal authoring baseline:
  `docs/harness/knowledge-first-feature-pack-authoring-checklist.md`.
- Recorded decisions and known escapes: [authority-ledger.md](authority-ledger.md),
  [escape-register.md](escape-register.md).
