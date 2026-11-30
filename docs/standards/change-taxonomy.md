# Change Taxonomy

Status: standards (2026-09-12). Owner: product/domain maintainer and harness
maintainer.
Authority: general document. Details and acceptance remain in the referenced
canonical sources.

This hub classifies a change before any edit, then selects the required startup
reads, gates, artifacts, evidence surface and blocking condition. It routes to
the detail documents; it does not replace any canonical checklist, feature pack,
harness document or release receipt. Companion index:
[checklist-index.md](checklist-index.md).

## Baseline startup reads (B)

`B` means the startup sources of truth in `AGENTS.md` "Startup sources of truth"
plus any change-specific addition; read that section and
`docs/standards/README.md` rather than restating the list here. For a new
feature, extension or feature-pack review also read
`docs/agent-memory/feature-knowledge-index.md` and record before code: sources
actually read, fact IDs, conflicts, overlapping packs/consumers, risk selection
and planned oracles. A path list or document-validator pass is not behavior
proof.

## Change types — definitions and gates

| ID | Change type | Definition | Required startup reads | Required checklists / gates |
|---|---|---|---|---|
| CT-01 | New feature / new feature-pack | A stable user/business outcome not yet owned by any pack. | B + feature-knowledge-index + the pack inventory under `.specify/specs/` and `specs/` for this repository. | Knowledge-first, admission, repo guide, contract authoring guide, new-feature-pack checklist, domain-scenario, capability/adapter (if adapter/UI), constitution. |
| CT-02 | Feature extension | New behavior that changes the same outcome as an existing pack. | B + the overlapping pack `feature.yaml`, journeys, scenarios, harness doc. | Extend the existing pack (no duplicate); same gates as CT-01 for the changed surface. |
| CT-03 | Domain / business-rule change | Business rule, classification, date/ownership boundary, source precedence, calculation, total or user-visible output. | B + every overlapping pack's semantic source and harness doc. | Domain-Change Feature-Pack Synchronization Rule; all overlapping packs updated in the same change. |
| CT-04 | Bugfix / escaped bug | A defect or a green harness that still let a user-visible failure through. | B + the Jira ticket description and latest 2 comments + the pack that should have caught it. | Bug Escape Contract + Read-Latest-Comments Rule + escape analysis in the harness doc. |
| CT-05 | API / contract / payload change | Request/response shape, status, enum, validation, pagination or field semantics. | B + `docs/harness/api-payload-conventions.md` + affected UI contracts. | Admission contract-fidelity gate; API payload conventions; UI contract validation. |
| CT-06 | UI-only change | Frontend control, route state, request builder, filter, picker, upload/download, rendered output; backend unchanged. | B + `docs/harness/ui-interaction-matrix.md` + applicable UI contract JSON. | Browser-required classification; UI interaction contract update. |
| CT-07 | Async / worker / task change | Task, queue, beat/Faust schedule, provider, poll/download or generated artifact. | B + worker/export harness doc + runtime provenance source. | Async-side-effect-reliability gate; worker provenance and parsed-artifact closure. |
| CT-08 | Authorization / RBAC change | Role, permission, branch/group scope, visibility or account lifecycle. | B + `docs/agent-memory/rbac-escape-knowledge.md` + `docs/harness/rbac-jira-review-20260905.md`. | RBAC enforcement ledger; every material Jira comment gets its own consumer obligation. |
| CT-09 | Data migration / backfill | Repair or repush persisted source/derived rows (outbox intents, projections, evidence rollups). | B + the source-data repair path and recompute/materialization owner. | Source-data repair proof; idempotent, generation-safe rerun. |
| CT-10 | Documentation-only change | Prose, standards, checklist or routing text; no runtime behavior change. | B (for the domain the doc describes). | Document-writing checklist; preserve all content when reformatting. |
| CT-11 | Harness / runner change | Runner, fixture, probe, adapter, validator or harness ownership change. | B + `docs/general_harness/harness.md`, `docs/agent-memory/harness-validation-checklist.md`. | New-feature-pack checklist K/L; capability/adapter checklist when adapters/fixtures change. |

## Change types — artifacts, evidence, blockers

| ID | Mandatory artifacts | Evidence surface | Blocking condition |
|---|---|---|---|
| CT-01 | `spec.md`, `plan.md`, `consumer-research.md`, `tasks.md`, `checklist.md`, `feature.yaml`, harness doc, scenarios, `feature_list.json` routing. | Feature-pack runtime proof across every consumer; admission receipt. | A directory, registered source, runner, HTTP 200, task id or isolated test is not green without source-to-consumer evidence. |
| CT-02 | `plan.md`, `tasks.md`, `checklist.md`, extended `feature.yaml`, harness doc, scenarios, routing update. | Same consumer path plus the changed edge; negative control. | Extending without updating the owning pack's consumers/journeys/scenarios. |
| CT-03 | Canonical semantic source, consumers/journeys/scenarios, `feature_list.json` routing, harness doc for every overlapping pack. | Same-surface proof on every affected consumer; no stale derived row. | Code-only edit, missing pack, or blocked external stage without the exact rerun command. |
| CT-04 | Harness escape analysis + fail-first regression + negative control. | Reproduced failing route/request/artifact before fix, passing after; same run window. | Closing before the escape analysis is written and the old green proof is invalidated. |
| CT-05 | `spec.md`/`plan.md` as applicable, `consumer-research.md`, UI contract update, routing update. | Exact request/response semantics and field-level 4xx; frontend control parity. | API/UI agreement alone preserving the same wrong contract, or a body-bearing `204`. |
| CT-06 | UI interaction contract JSON, harness doc, scenarios for the changed control. | Browser action, network request/response, rendered state, readback; refresh/recovery. | `partial-controls-not-found` or screenshot-only proof for a browser-required route. |
| CT-07 | Harness doc, scenarios, worker provenance, parsed artifact, cleanup ledger. | Trigger -> task id -> poll -> download -> parsed artifact, plus a control row. | List-state pass, task acceptance or direct task/SQL proof substituted for the live worker path. |
| CT-08 | RBAC enforcement ledger, tenant-scope scenarios per requirement. | Executable consumer assertions per rule; cross-tenant negative controls. | Written rules, validator passes or historical receipts certifying missing executable assertions. |
| CT-09 | Repair action record, recompute/materialization evidence, post-repair live proof. | Source rows repaired and downstream page/API/artifact agree. | Code-only evidence while the shared or live environment still holds wrong data. |
| CT-10 | Updated document(s); link, do not duplicate canonical rule text. | Document validator pass; no silent content deletion. | Deleting content, duplicating a canonical rule in full, claiming runtime behavior, archiving/removing a document that still has inbound references, or moving a routed document into the gitignored `.assets/` (see `legacy/README.md`). |
| CT-11 | Runner/fixture/validator changes, `feature_list.json` `runWhenChanged` update. | Selectors collect tests, failures propagate, stages execute in one window. | Declared-but-unselected stage, zero-collected, skipped mandatory, or status zero with partial output. |

## When to generate which artifact

`R` = required, `C` = conditional, `·` = not applicable. Column IDs map to the
change-type table above. Reasons are short; the canonical text is in the source.

| Artifact | CT-01 | CT-02 | CT-03 | CT-04 | CT-05 | CT-06 | CT-07 | CT-08 | CT-09 | CT-10 | CT-11 | Canonical source |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `spec.md` | R | C: only if outcome/contract changes | R | · | R | C: only if requirement text changes | R | R | C: if scope changes | · | C: if pack outcome changes | `.specify/templates/spec-template.md`; constitution Law 1 |
| `plan.md` | R | R | R | C: escape plan folded into harness | R | C | R | R | R | · | C | `.specify/templates/plan-template.md` |
| `consumer-research.md` | R | C: only if a mutated field moves | R | C: if mutated fields shift | R | C: control inventory | R | R | C | · | C | Constitution Law 2; `.specify/templates/consumer-research-template.md` |
| `tasks.md` | R | R | R | C | R | C | R | R | R | · | C | `.specify/templates/tasks-template.md`; constitution Law 11 |
| `checklist.md` | R | R | R | · | R | C | R | R | C | · | C | `.specify/templates/checklist-template.md` |
| Canonical `feature.yaml` update | R | R: extend existing pack | R: every overlapping pack | C: only if a new escape enlarges the pack | R | C: if a pack owns the UI | R | R | C | · | C: if pack outcome changes | `docs/standards/domains.md`; authoring guide |
| Harness doc `docs/harness/<name>.md` | R | R | R | R: Hard Rule requires escape analysis | R | R | R | R | R | C: if doc is the artifact | R | `docs/general_harness/harness.md` Hard Rule + Routing Algorithm |
| Scenarios YAML | R | R | R | C: bug-derived contract | R | C | R | R | C | · | C: replay of an escape | domain-scenario checklist; authoring guide |
| UI interaction contract JSON | C: only if UI surface | C | C | C | C: if UI consumes | R | C | C | · | · | C | new-feature-pack checklist NF098; harness Routing Algorithm |
| `feature_list.json` routing entry | R | R | R | C: if a new bug-derived feature appears | R | C: if a new route/action is added | R | R | C | · | C: update `runWhenChanged` | authoring guide "Required Routing And Executability" |
| Codex evidence JSON (`codex_harness_run_id`) | R | R | R | R | R | R | R | R | R | · | R | AGENTS "Runtime boundaries"/"Non-negotiable process"; new-feature-pack NF004, NF089 |
| Jira comment obligation | C: only if ticket-driven | C | C | R: read latest 2 comments; each material comment is its own obligation | C | C | C | R: every material comment | C | C: if the doc answers a ticket | C | `harness.md` Read-Latest-Comments; AGENTS "Other rules" |
| Per-mutated-field consumer closure contract | R | C: if a mutated field moves | R | C: if the fix mutates a field | R | C: if a UI control reads it | C | C | C | · | · | `docs/standards/domains.md`; `.specify/memory/constitution.md` Law 2, Law 9; [consumer-matrix.md](consumer-matrix.md), [requirements-taxonomy.md](requirements-taxonomy.md) |
| Error-envelope -> frontend message mapping | C: if a new error appears | C | R | R: bug-derived error contract | R | C: if the UI renders it | C: per-row async errors | C | · | · | · | `docs/harness/api-payload-conventions.md`; [requirements-taxonomy.md](requirements-taxonomy.md) "Error envelope / frontend coherence" |

Sub-case — **new/changed field or entity on an existing model** (an instance of
CT-03, often also CT-05): the artifact matrix above is not satisfied by the
migration/serializer/UI edit alone. The change must additionally enumerate every
consumer family via [consumer-matrix.md](consumer-matrix.md) with concrete
entrypoints, and supply a per-field contract (type, units, mutability, UI
post-back) plus the error-envelope mapping via
[requirements-taxonomy.md](requirements-taxonomy.md). A boolean, classification or
scope flag is the highest-risk instance; see the consumer-matrix deterministic
rule and the `TENANT-SCOPE-001` invariant in
`tests/architecture/test_invariants.py`.

## Decision flow (request to admitted change)

1. Classify the request against the change-type table; if two apply, the stricter
   blocking condition governs.
2. Read B and the change-specific sources; select every overlapping pack from
   `feature_list.json` and the pack directory under `specs/` or `.specify/specs/`
   for this repository.
3. Select checklists from [checklist-index.md](checklist-index.md) for the
   classified type(s) and record the reading order.
4. Record the knowledge manifest before code: sources actually read with
   revisions/digests, fact IDs, conflicts/unknowns, overlapping packs/consumers,
   risk profiles, planned oracles (`feature-knowledge-index.md`).
5. Reuse an existing pack when the outcome is already represented; create a new
   pack only for a genuinely new outcome (authoring guide NF014/NF015).
6. Walk the Spec Kit stages: Intake -> Specify -> Clarify -> Plan -> Checklist
   and tasks -> Analyze (`srs-design-to-feature-pack.md` stage table).
7. Author the artifact matrix for the classified type; keep one canonical source
   per rule and link instead of copying.
8. Implement fail-first from real persisted source events, with the nearest
   negative control and every affected consumer family.
9. Execute every mapped check in one post-change window: backend, browser, worker,
   provider, artifact and cleanup; propagate failures, never downgrade.
10. Admit only with independent review, a current public feature audit and the
    controller receipt; otherwise mark the pack `blocked` with the exact rerun
    command.
11. Close with a structured `codex_harness_run_id` evidence note (phases,
    commands, fixtures, routes, request/response, screenshots, artifacts,
    deployment, failures, blockers); commit only intended changes.

## Detail references

- Universal baseline:
  `docs/harness/knowledge-first-feature-pack-authoring-checklist.md`.
- Repository-side authoritative guides live under `docs/standards/` in this repo;
  this hub links them rather than duplicating canonical rule text.
- Spec Kit: `.specify/memory/constitution.md` (11 Authoring Laws),
  `.specify/templates/*`; stage table in `docs/agent-memory/srs-design-to-feature-pack.md`.
- Harness: `docs/general_harness/harness.md`, `docs/harness/*.md`,
  `docs/harness/contracts/ui-interaction-contracts-*.json`,
  `docs/harness/ui-interaction-contracts.json`.
- Knowledge routing: `docs/agent-memory/feature-knowledge-index.md`,
  `docs/agent-memory/document-writing-checklist.md`,
  `docs/agent-memory/harness-validation-checklist.md`.
- RBAC: `docs/agent-memory/rbac-escape-knowledge.md`,
  `docs/harness/rbac-jira-review-20260905.md`.
