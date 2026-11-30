# Checklist Index

Status: routing index (2026-09-12). Owner: product/domain maintainer and harness
maintainer.
Authority: general document. Details and acceptance remain in the referenced
canonical sources.

Every checklist and gate document relevant to this repository, with its trigger,
output and authority. Paths were verified with `test -e` on 2026-09-12; dead
paths are marked `missing` and not linked. Classification of the change itself is
in [change-taxonomy.md](change-taxonomy.md).

This file is the routing/gate **index**. The spec-authoring **process** (stage
order, obligation co-location rule, back-edge rules, obligation-ledger schema)
is owned by [authoring-pipeline.md](authoring-pipeline.md); the sections below
keep the trigger/output/authority rows and route to that pipeline for the rule
text.

## Checklist and gate inventory

| Path | Applies to | When to use (trigger) | Output/artifact | Authority |
|---|---|---|---|---|
| `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` | Every feature-pack task | Before authoring, reviewing, repairing or certifying any pack | Universal knowledge, risk-selection, challenge and evidence contract; SHA-256 parity evidence | Repo mirror; installed canonical outranks it |
| `/home/ubuntu/.config/reasonix/docs/knowledge-first-feature-pack-authoring-checklist.md` | Every feature-pack task | Canonical policy source for the repo mirror | Canonical baseline text | Installed canonical |
| `/home/ubuntu/.config/reasonix/docs/guides/reasonix-ai-feature-pack-admission-checklist.md` | Any new, adopted, registered, approved, executed or certified pack | Before admission in any domain or product kind | Fresh evidence per item; admission record | Installed canonical |
| `/home/ubuntu/.config/reasonix/docs/guides/reasonix-ai-domain-scenario-authoring-checklist.md` | Scenario added or changed | A domain bug, regression preservation, batch failure semantics, source precedence, architecture direction or artifact schema is involved | Scenario model, exact assertions, controls | Installed canonical |
| `/home/ubuntu/.config/reasonix/docs/guides/reasonix-ai-capability-and-adapter-generation-checklist.md` | Capability, binding, adapter, fixture, Playwright trust, evidence adapter, cleanup, browser closure | Generating or reviewing reusable contracts, bindings or adapters | Conformance, execution/evidence envelopes, cleanup | Installed canonical |
| `/home/ubuntu/.config/reasonix/docs/guides/reasonix-ai-repository-and-feature-pack-guide.md` | Any AI-authored or AI-reviewed pack | Starting a feature-pack task | Startup order, ownership, source-to-consumer tracing, contract/fixture/evidence/lifecycle model | Installed canonical |
| `/home/ubuntu/.config/reasonix/workspaces/web-server/.reasonix/docs/feature-pack-contract-authoring-guide.md` | web-server pack contract model | Creating, changing, reviewing or certifying a web-server pack | Contract model, legacy feature boundaries, authoring workflow, green semantics | External product workspace overlay (canonical) |
| `/home/ubuntu/.config/reasonix/workspaces/web-server/.reasonix/docs/new-feature-pack-contract-checklist.md` | Every new or extended pack in every worktree | Mandatory admission of a web-server pack | NF001-NF214 items (current revision; includes NF129A..NF214) and approval record | External product workspace overlay (mandatory) |
| `docs/agent-memory/document-writing-checklist.md` | Design, spec, plan and standards documents | Before declaring a design/spec implementation-ready | Assumption/forcing-case challenge, cross-document consistency | Repo |
| [spec-tightness-parity.md](spec-tightness-parity.md) | Every spec / feature pack, at admission and on any status, requirement, consumer or evaluator change | Before declaring `Implementation-Ready`, `Implemented-Unverified`, green, or flipping the registry status | Eight-parity gate (status, requirement IDs, obligation evaluators, consumers, authority, field contract, receipt, index freshness) with exact commands | Repo standards; `.specify` gate and pack index |
| [spec-lint.md](spec-lint.md) | Every spec / feature pack, at authoring, pre-tasks, ready and admission | Running or repairing the deterministic machine check (`python3.12 scripts/lint_spec.py`); guides in [docs/spec-lint/](../spec-lint/README.md) | Versioned rule catalog (`spec-lint-rules.json`), manifest schema (`spec-lint.schema.json`), stage verdict, JSON report and exit 0/1/2 | Repo standards; rule catalog, `spec-lint-engine.lock.json`, `spec-lint-requirements.lock` |
| `docs/agent-memory/harness-validation-checklist.md` | Feature harness design | Generating a feature checklist, edge families, source-family matrix or evidence gate | Harness validation index, bucket and edge-family rules | Repo |
| `docs/agent-memory/srs-design-to-feature-pack.md` | SRS/Figma intake to executable pack | Intake, specify, clarify, plan, checklist/tasks, analyze, implement/verify, admit | Clause ledger, authority ledger, obligation ledger; stage table and obligation-ledger schema owned by [authoring-pipeline.md](authoring-pipeline.md) | Repo |
| `docs/agent-memory/rbac-escape-knowledge.md` | RBAC changes and RBAC pack reviews | Any authorization, role, scope or account-lifecycle work | Reusable escape lessons, mandatory journeys, enforcement facts | Repo |
| `docs/agent-memory/feature-knowledge-index.md` | New feature, extension or feature-pack review | After global memory and before code | Knowledge manifest routing, fact IDs, hidden-dependency warning | Repo |
| `docs/general_harness/harness.md` | Repository-wide harness policy | Feature routing, evidence, fixture design, failure triage | Routing algorithm, risk classes, bug escape contract, output rules | Repo |
| `docs/harness/checklists/paid-leave-time-range-requirements.md` | Paid leave time-range requirement | Paid-leave feature or requirement-quality review | Requirement completeness/clarity/consistency and acceptance-quality checks | Repo |
| `docs/harness/source-family-matrix.md` | Source-family coverage | Generating a source-family matrix, control selection or deleted-employee cutoff | Matrix shape, evidence bundle shape, review checklist | Repo |
| `docs/harness/ui-interaction-matrix.md` | UI interaction contracts | Browser-required UI change or contract selection | Control/action/request/rendered-state taxonomy, feature interaction matrix | Repo |
| `.specify/memory/constitution.md` | Spec Kit authored features (`spec.md`, `plan.md`, `consumer-research.md`, `tasks.md`) | Every Spec Kit feature | 11 Authoring Laws | Repo |
| `.specify/templates/*` (`spec`, `plan`, `tasks`, `checklist`, `consumer-research`, `constitution`) | Spec Kit artifacts | Drafting or reviewing the linked artifacts | Artifact skeletons and mandatory sections | Repo |
| `docs/harness/rbac-jira-review-20260905.md` | RBAC review window (2026-09-05) | RBAC reviews and enforcement-ledger evidence | Jira-derived RBAC enforcement ledger | Repo (authoritative for its review window only) |
| `docs/standards/escape-register.md` | Known production escapes, regression preservation and closure | Bugfix, escaped bug, regression, or any task touching a recorded escape's code cause or consumer | Escape rows (code cause `file:line`, spec/harness gap, missing control) plus the fail-first replay obligation and negative control | Repo standards; canonical checklist `KFP1100`-`KFP1103` and `harness.md` Bug Escape Contract |
| `docs/standards/measurement-rubrics.md` | Acceptance/verification questions, pack status, risk, evidence, coverage and closure claims | Judging a pack status, harness risk class, blast radius, evidence strength, per-obligation coverage or compliance level | Ordinal scales and the reviewer scoring rubric; count is not a scale | Repo standards; canonical checklist "Lifecycle", "Universal pass contract" |

## Which checklist for which symptom

| Symptom / request | Start with | Then add |
|---|---|---|
| New feature-pack | `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` | Repo guide + admission + contract authoring guide + new-feature-pack contract checklist + `.specify/memory/constitution.md` |
| Feature extension | Knowledge-first baseline + the owning `/home/ubuntu/.config/reasonix/workspaces/web-server/.reasonix/source/features/<id>/feature.yaml` | Contract authoring guide + new-feature-pack contract checklist (changed surface) |
| Generating or editing any obligation (requirement, consumer, coverage entry, scenario cell) | [authoring-pipeline.md](authoring-pipeline.md) "Obligation co-location rule" | [requirements-taxonomy.md](requirements-taxonomy.md) §3.1 + [scenario-generation.md](scenario-generation.md) "Derive scenarios before choosing tests" |
| New or changed scenario | `/home/ubuntu/.config/reasonix/docs/guides/reasonix-ai-domain-scenario-authoring-checklist.md` | Capability/adapter checklist when an adapter, fixture or artifact is involved; update `feature.yaml`/routing |
| Domain / business-rule change | `docs/general_harness/harness.md` Domain-Change rule | Knowledge-first + admission for every overlapping pack; update semantic source, consumers, scenarios, routing, harness docs |
| RBAC change or review | `docs/agent-memory/rbac-escape-knowledge.md` | `docs/harness/rbac-jira-review-20260905.md` + `factory-scoped-authorization` pack + admission enforcement-ledger gate |
| Design/spec ready | `docs/agent-memory/document-writing-checklist.md` | `docs/agent-memory/srs-design-to-feature-pack.md` + `.specify/memory/constitution.md` |
| New or changed harness/runner | `docs/agent-memory/harness-validation-checklist.md` | `docs/harness/source-family-matrix.md` + new-feature-pack contract checklist K/L + capability/adapter when adapters change |
| UI/browser change | `docs/harness/ui-interaction-matrix.md` | Capability/adapter checklist + `docs/general_harness/harness.md` browser/risk rules + UI contract validator |
| Paid-leave time-range requirement | `docs/harness/checklists/paid-leave-time-range-requirements.md` | `docs/agent-memory/srs-design-to-feature-pack.md` clause ledger + domain-scenario checklist |
| Spec Kit artifact authoring | `.specify/memory/constitution.md` | `.specify/templates/*` + [authoring-pipeline.md](authoring-pipeline.md) "Spec Kit stage mapping" + `docs/agent-memory/srs-design-to-feature-pack.md` |
| A downstream finding (plan/data-model/contracts/tasks/analyze/test/escape) asserts new or changed behavior | [authoring-pipeline.md](authoring-pipeline.md) "Back-edge rules" | gate `G-BACKEDGE-01` in this file + stable-ID/append-only + supersession trace + [spec-tightness-parity.md](spec-tightness-parity.md) |
| Escaped bug / new defect pattern | [escape-register.md](escape-register.md) | [change-taxonomy.md](change-taxonomy.md) CT-04 + `harness.md` Bug Escape Contract + fail-first replay |
| New/changed field or entity | [consumer-matrix.md](consumer-matrix.md) | [requirements-taxonomy.md](requirements-taxonomy.md) field/type/units/mutability contract |
| Mixed-role / dual-role / branchless / superuser actor | [requirements-taxonomy.md](requirements-taxonomy.md) Authorization / ownership row (identity-composition fixture matrix) | `docs/agent-memory/rbac-escape-knowledge.md` + [consumer-matrix.md](consumer-matrix.md) per-mutated-field closure contract |
| Batch import / error envelope | [requirements-taxonomy.md](requirements-taxonomy.md) "Error envelope / frontend coherence" row (Validation and i18n) | [scenario-generation.md](scenario-generation.md) partial-failure and boundary families + [consumer-matrix.md](consumer-matrix.md) per-mutated-field closure contract |
| Cross-cutting include/exclude attribute (audit-only, archived, tenant flag) added or changed | [requirements-taxonomy.md](requirements-taxonomy.md) "Cross-cutting attribute parity" | [consumer-matrix.md](consumer-matrix.md) + [impact-matrix.md](impact-matrix.md) aggregate-scope rows |
| Derived calculation with ambiguous unit or source interval | [requirements-taxonomy.md](requirements-taxonomy.md) "Derived-value units and source interval" | [authority-ledger.md](authority-ledger.md) decision row + [scenario-generation.md](scenario-generation.md) boundary family |
| Derived value/entitlement or new/changed terminal state whose population can lack a required parent/master fact (no department/schedule/assignment/contract/price book) | `.specify/templates/spec-template.md` "Input Contract" (authored before requirements) + [requirements-taxonomy.md](requirements-taxonomy.md) "Applicability scope & missing-parent fallthrough" | gate `G-INPUT-01` in this file + [scenario-generation.md](scenario-generation.md) Empty family (required-parent absence) + authority-ledger decision row + absent-parent and in-scope controls |
| Declaring a spec/pack implementation-ready, green, or flipping registry status | [spec-tightness-parity.md](spec-tightness-parity.md) | [checklist-index.md](checklist-index.md) inventory row + `.specify/memory/constitution.md` admission parity gate + `docs/feature-packs/README.md` status reconciliation |
| Spec authoring lint / deterministic parity diagnostics | [spec-lint.md](spec-lint.md) | [docs/spec-lint/README.md](../spec-lint/README.md) + [spec-tightness-parity.md](spec-tightness-parity.md) + `docs/standards/spec-lint-rules.json` + `lint-manifest.json` |
| Spec Kit stage transitions / workflow action gate | `.specify/scripts/bash/spec-lint-gate.sh` | [docs/spec-lint/04-workflow-ci-and-integration.md](../spec-lint/04-workflow-ci-and-integration.md) + `scripts/lint_spec.py --action <workflow>` |
| Spec lint escape controls & test coverage | [docs/spec-lint/05-enforcement-coverage-ledger.md](../spec-lint/05-enforcement-coverage-ledger.md) | `specs/006-spec-lint-enforcement/README.md` + 121 engine pytest tests |

## Pre-requirement input-contract gate (mandatory)

`G-INPUT-01` is the gate that must be satisfied **before any requirement is
written** for a derived value, entitlement or new/changed terminal state. It
exists because the Spec Kit flow is one-way (`spec.md → plan.md/data-model.md →
tasks.md → code`): anything discovered in `data-model.md` is produced *after*
requirements are frozen and can never become a requirement or a coverage entry.

| Gate | Trigger | Required before requirements |
|---|---|---|
| `G-INPUT-01` input contract & state dictionary | Any derived value/entitlement, or any new/changed terminal state, whose member population can lack a required parent/master fact, or whose states are named after a user-visible effect. | The `spec.md` "Input Contract" section authored first: population/required-parent facts + resolution precedence, units, temporal window, and a **cause-based state dictionary** (one state per cause, each with rendering + operator action). The conformance test must pass: no state may be entered by both an applicable and a not-applicable member (if it can, split it). Every state maps to a Functional Requirement (or a reviewed N/A); every state's failure case is defined at its generation surface (coverage `wrong_implementation`, scenario `forbid`/`control`). Sources: `.specify/templates/spec-template.md` "Input Contract"; [requirements-taxonomy.md](requirements-taxonomy.md) §2.4. Owner: [authoring-pipeline.md](authoring-pipeline.md) Stage 2 and gate catalog. |

## Obligation co-location rule (mandatory)

Canonical owner: [authoring-pipeline.md](authoring-pipeline.md) "Obligation
co-location rule" (full rule and generation-surface table). This index keeps only
the routing for `.specify/templates/spec-template.md`, which points here:
`obligation = spec x consumer x failure case`, and the failure case is defined at
the site that generates the obligation in the same edit/record, never deferred;
an empty, generic ("must not error") or deferred failure case blocks admission.
Contract: [requirements-taxonomy.md](requirements-taxonomy.md) §3.1; derivation:
[scenario-generation.md](scenario-generation.md).

## Back-edge gate (mandatory)

`G-BACKEDGE-01` closes the one-way Spec Kit flow: a finding produced downstream
must be promoted upstream before the work continues, because `plan`/`tasks`
regenerate whole artifacts and never feed back into `spec.md`.

The canonical statement of this rule — the three mandatory back-edges
(design→spec, task/analysis→spec, verify→spec), stable/append-only IDs,
never-silently-regenerate, authority + supersession trace, trigger checkpoints
and the stopping condition — is owned by
[authoring-pipeline.md](authoring-pipeline.md) "Back-edge rules". This index
keeps only the gate id and its trigger.

| Gate | Trigger | Full contract |
|---|---|---|
| `G-BACKEDGE-01` back-edge promotion | A behavioral finding appears in `plan.md`/`data-model.md`/`contracts/`/`tasks.md`; `/speckit.analyze` reports a spec↔plan↔tasks inconsistency or orphan obligation; a test/evaluator/escaped bug reveals a spec gap. | [authoring-pipeline.md](authoring-pipeline.md) "Back-edge rules" (owner; `docs/agent-memory/srs-design-to-feature-pack.md` links to it); `.specify/templates/plan-template.md` and `.specify/templates/tasks-template.md`. |

## Escape-derived authoring gates (AITIMELOG-1753..1757, attendance-bonus FR-064)

These gates distil the 2026-09-11 Box13 escapes plus the 2026-09-16
attendance-bonus applicability-scope escape. They are mandatory for any
new feature or extension that touches the same shapes, and each is satisfied by
an authored scenario plus a checked-in fail-first evaluator with its nearest
control, not by prose. Owner: [authoring-pipeline.md](authoring-pipeline.md)
Stages 2, 3, 4, 5 and 7 (see the gate catalog).

| Gate | Trigger | Required before code |
|---|---|---|
| `G-1753` cross-cutting attribute parity | Adding/changing a flag that decides which rows a consumer includes. | Consumer table + aggregate-scope set per count/aggregate + non-member control ([requirements-taxonomy.md](requirements-taxonomy.md) Cross-cutting attribute parity). |
| `G-1754` field contract | Every new/changed serializer/API field, including computed/read-only. | Type/units/mutability/post-back tuple plus a rendered field-error oracle ([requirements-taxonomy.md](requirements-taxonomy.md) Field contract). |
| `G-1755` identity composition | Any authorization guard on a shared endpoint. | Mixed-role/dual-role/superuser/branchless fixture matrix; the guard is scoped to the write context it protects ([requirements-taxonomy.md](requirements-taxonomy.md) Authorization / ownership). |
| `G-1756` batch error identity | Any bulk import or partial-failure response. | Per-row line+column+stable code+localized message and a rendered non-empty toast; envelope shape bound to the frontend unpacker ([requirements-taxonomy.md](requirements-taxonomy.md) Batch / error envelope rows). |
| `G-1757` derived-value authority | Any calculation with an ambiguous input interval or unit. | Authority-ledger row fixing unit and source interval before code, plus boundary and control rows ([requirements-taxonomy.md](requirements-taxonomy.md) Derived-value units). |
| `G-SCOPE-01` applicability scope / missing-parent fallthrough | Any derived value or entitlement whose population can lack a required parent/master fact (no department shift, no assignment, no contract, no price book, no class), so a natural `0`/empty default could be read as a valid result. | Scope predicate + required-parent facts + a distinct out-of-scope state (not `0`, not pending, not no-match) + precedence against not-configured/pending, proven by an absent-parent fixture with in-scope and assigned-without-parent controls ([requirements-taxonomy.md](requirements-taxonomy.md) Applicability scope & missing-parent fallthrough; [scenario-generation.md](scenario-generation.md) Empty family). |

## Admission parity gate (mandatory)

Before a spec or pack is declared `Implementation-Ready`, `Implemented-Unverified`,
green, or its registry status is flipped — and in the same change that adds or
removes a requirement, consumer or evaluator — run the eight-parity gate in
[spec-tightness-parity.md](spec-tightness-parity.md): status, requirement IDs,
obligation↔evaluator binding, consumer families, derived-value authority, field
contract, receipt↔docs and index freshness. It is enforced by
`.specify/memory/constitution.md` (admission parity gate) and by the spec
template's mandatory parity section, not by prose alone. The 2026-09-14 audit of
packs 004/005 found P1/P2/P3/P4/P5/P7/P8 violations; those classes must not reach
a "ready" claim again. The same classes are checked deterministically by
[spec-lint.md](spec-lint.md) (`python3 scripts/lint_spec.py --spec <dir> --stage ready`);
a static pass certifies its declared checks only and never substitutes for the
runtime acceptance gate.

## Byte-identical mirror rule

`docs/harness/knowledge-first-feature-pack-authoring-checklist.md` must stay
byte-identical to the installed canonical copy
`/home/ubuntu/.config/reasonix/docs/knowledge-first-feature-pack-authoring-checklist.md`.
Parity was verified on 2026-09-12 with matching SHA-256
`c5e0b7550b18e542638448b533503a9e87dd6c3311226de620eb8da3c7099b4d`. Compare exact
bytes and record both digests in validation evidence; a symlink, partial excerpt,
generated summary or stale copy is not a valid mirror. Apply the stricter rule on
drift and repair it in the same change. Do not restructure the checklist; route
to it.

## Path status notes

- Repo-relative `.reasonix/docs/` is `missing` in this checkout; only
  `.reasonix/source/` exists. The contract authoring guide and new-feature-pack
  contract checklist are read from the registered external workspace paths above.
- Standards siblings referenced by `docs/standards/README.md` are delivered
  (verified `test -e` 2026-09-12), not missing: `domains.md`,
  `change-taxonomy.md`, this `checklist-index.md`, `consumer-matrix.md`,
  `impact-matrix.md`, `requirements-taxonomy.md`, `scenario-generation.md`,
  `measurement-rubrics.md`, `escape-register.md`, `glossary.md`,
  `authority-ledger.md` and `open-blockers.md`, plus `spec-lint.md`,
  `spec-lint-rules.json`, `spec-lint.schema.json`, `spec-lint-engine.lock.json`,
  `spec-lint-requirements.lock`, and the `docs/spec-lint/` guide hub (the hub `README.md`
  completes the layer; the gate-access domain checklist moved to
  `docs/harness/gate-access.md`). Link them directly; do not
  route to them as `planned`.
- `docs/agent-memory/srs-design-to-feature-pack.md` records (observed
  2026-09-07) that `.specify/` was absent; `.specify/memory/constitution.md` and
  `.specify/templates/*` now exist and are authoritative, so that statement is
  stale for this checkout.

## Detail references

- Authoring baseline and mirror contract:
  `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` sections
  "Source, mirror, and compatibility contract" and "Required authoring artifacts".
- Routing and authority: `docs/standards/README.md`,
  `/home/ubuntu/.config/reasonix/docs/README.md`,
  `/home/ubuntu/.config/reasonix/docs/guides/README.md`.
- Change classification and artifact matrix:
  [change-taxonomy.md](change-taxonomy.md).
- Startup sources of truth: `AGENTS.md`, `CLAUDE.md`.
