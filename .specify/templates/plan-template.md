# Implementation Plan: [FEATURE]

**Branch**: `[###-feature-name]` | **Date**: [DATE] | **Spec**: [link]
**Readiness State**: Draft <!-- Draft | Implementation-Ready | Implemented-Unverified | Accepted -->

**Input**: Feature specification from `/specs/[###-feature-name]/spec.md`

## Four-axis contract (mandatory)

Carry the spec's four-axis answers into the plan and resolve each into concrete
work; the axes are owned by `docs/standards/README.md`:

| Axis | Plan obligation |
|---|---|
| Domain | Domain(s) and every overlapping pack from `docs/standards/domains.md`; blast radius from `docs/standards/impact-matrix.md`. |
| When to use which | Confirmed change type/gate from `docs/standards/change-taxonomy.md`; artifact matrix for that CT row. |
| Checklist | The checklist(s) from `docs/standards/checklist-index.md` that gate this plan. |
| Measurement | Target evidence level and closure conjunction from `docs/standards/measurement-rubrics.md`. |

This repository uses the Django `apps/*` layout; replace generic template trees
with the real paths from `docs/standards/domains.md`.

**Note**: This template is filled in by the `__SPECKIT_COMMAND_PLAN__` command; its definition describes the execution workflow.

## Summary

[Extract from feature spec: primary requirement + technical approach from research]

## Technical Context

<!--
  ACTION REQUIRED: Replace the content in this section with the technical details
  for the project. The structure here is presented in advisory capacity to guide
  the iteration process.
-->

**Language/Version**: [e.g., Python 3.11, Swift 5.9, Rust 1.75 or NEEDS CLARIFICATION]

**Primary Dependencies**: [e.g., FastAPI, UIKit, LLVM or NEEDS CLARIFICATION]

**Storage**: [if applicable, e.g., PostgreSQL, CoreData, files or N/A]

**Testing**: [e.g., pytest, XCTest, cargo test or NEEDS CLARIFICATION]

**Target Platform**: [e.g., Linux server, iOS 15+, WASM or NEEDS CLARIFICATION]

**Project Type**: [e.g., library/cli/web-service/mobile-app/compiler/desktop-app or NEEDS CLARIFICATION]

**Performance Goals**: [domain-specific, e.g., 1000 req/s, 10k lines/sec, 60 fps or NEEDS CLARIFICATION]

**Constraints**: [domain-specific, e.g., <200ms p95, <100MB memory, offline-capable or NEEDS CLARIFICATION]

**Scale/Scope**: [domain-specific, e.g., 10k users, 1M LOC, 50 screens or NEEDS CLARIFICATION]

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

[Gates determined based on constitution file]

## Project Structure

### Documentation (this feature)

```text
specs/[###-feature]/
├── plan.md              # This file (__SPECKIT_COMMAND_PLAN__ command output)
├── research.md          # Phase 0 output (__SPECKIT_COMMAND_PLAN__ command)
├── consumer-research.md # Phase 0 output: consumer surfaces & UI controls inventory (__SPECKIT_COMMAND_PLAN__)
├── data-model.md        # Phase 1 output (__SPECKIT_COMMAND_PLAN__ command)
├── quickstart.md        # Phase 1 output (__SPECKIT_COMMAND_PLAN__ command)
├── contracts/           # Phase 1 output (__SPECKIT_COMMAND_PLAN__ command)
└── tasks.md             # Phase 2 output (__SPECKIT_COMMAND_TASKS__ command - NOT created by __SPECKIT_COMMAND_PLAN__)
```

### Source Code (repository root)
<!--
  ACTION REQUIRED: Replace the placeholder tree below with the concrete layout
  for this feature. Delete unused options and expand the chosen structure with
  real paths (e.g., apps/admin, packages/something). The delivered plan must
  not include Option labels.
-->

```text
# [REMOVE IF UNUSED] Option 1: Single project (DEFAULT)
src/
├── models/
├── services/
├── cli/
└── lib/

tests/
├── contract/
├── integration/
└── unit/

# [REMOVE IF UNUSED] Option 2: Web application (when "frontend" + "backend" detected)
backend/
├── src/
│   ├── models/
│   ├── services/
│   └── api/
└── tests/

frontend/
├── src/
│   ├── components/
│   ├── pages/
│   └── services/
└── tests/

# [REMOVE IF UNUSED] Option 3: Mobile + API (when "iOS/Android" detected)
api/
└── [same as backend above]

ios/ or android/
└── [platform-specific structure: feature modules, UI flows, platform tests]
```

**Structure Decision**: [Document the selected structure and reference the real
directories captured above]

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| [e.g., 4th project] | [current need] | [why 3 projects insufficient] |
| [e.g., Repository pattern] | [specific problem] | [why direct DB access insufficient] |

## Obligation Ledger & Executable Handoff *(mandatory)*

Apply `docs/harness/knowledge-first-feature-pack-authoring-checklist.md#scenario-derivation-and-implementation-handoff` and the 11 Authoring Laws in `.specify/memory/constitution.md`. Base entrypoints and interactive UI controls directly on `consumer-research.md`.

### Mandatory Obligation Mapping Rules

1. **Complete Clause Inventory**: The ledger MUST map every independently failing obligation from:
   - Functional Requirements (`FR-###`)
   - Edge & Reliability Requirements (`ER-###`, including frozen inputs, idempotent retries, durable receipts)
   - Architectural & Domain Decisions (`D-###`, including lock ordering and outbox intent)
   - Implementation Contract Sections (transport metadata, retention windows, race schedules)
   - Every independent consumer identified in `consumer-research.md` (list/picker, preview, normal export, tabular export, audit, mobile, etc.)
   - Applicable Failure Timelines (`TL-01` through `TL-06`)
2. **Prohibit Keyword Association**: Keyword mentions in task descriptions (e.g., a task mentioning the word "recovery") do NOT count as coverage. Every obligation must explicitly map:
   `Source Clause → Exact Scenario → Implementation Task → Evaluator Task → Verification Task`
3. **No Null Evaluators**: Every obligation must have an executable fail-first evaluator task ID (`evaluator: null` blocks transition to `Implementation-Ready`).
4. **Readiness Lifecycle & Evidence Invalidation**:
   - `Draft`: Authoring in progress; obligations partially mapped.
   - `Implementation-Ready`: Complete ledger with 100% clause mapping, valid task IDs, zero null evaluators, semantic gate exits 0.
   - `Implemented-Unverified`: Code and local assertions complete; real boundary execution (workers, downloads, browser readback) pending.
   - `Accepted`: All verification tasks complete with fresh machine-executed receipts.
   - **Invalidation Rule**: A document-validator pass only certifies document structure. Any subsequent change to source clauses, consumers, or code immediately invalidates existing acceptance evidence and reverts readiness state.
5. **Back-edge Promotion (no behavioral rule lives only downstream)**: Any behavioral rule discovered in `plan.md`/`data-model.md`/`contracts/`/`tasks.md` that is not present in `spec.md` MUST be promoted to a fact + FR (or a reviewed N/A) before tasks are generated. Use stable, append-only IDs (add `FR-064`, never renumber) and record superseded decision IDs plus affected clause/scenario/fixture/consumer IDs. Run `/speckit.analyze` (read-only) after plan, after tasks and after implement as the loop detector. See `docs/agent-memory/srs-design-to-feature-pack.md` "Back-edges (loops)" and gate `G-BACKEDGE-01`.

### The Obligation Ledger

| Obligation ID | Source Clause (FR/ER/D/Contract §) | Exact Scenario (Failure / Edge / Happy) | Consumer Surface (consumer-research.md) | Implementation Task ID | Evaluator Task ID (Fail-First Test) | Verification Task ID (Real Boundary Proof) | Exact Oracle / Negative Control |
|---|---|---|---|---|---|---|---|
| `OBL-001` | `ER-001` (Frozen Inputs) | Inputs change while export job is queued | Background Celery worker / Report export | `T014` | `T010` (`tests/test_snapshots.py`) | `T016` (Worker run + parsed artifact) | Mutated live config does not alter export cells |
| `OBL-002` | `ER-002` (Idempotent Retry) | Client resubmits identical import payload | Import API endpoint (`/api/v1/import/`) | `T022` | `T018` (`tests/test_idempotency.py`) | `T025` (Network replay) | Identical task ID returned; payload divergence returns 409 |
| `OBL-003` | `ER-003` (Durable Receipts) | Worker crashes after committing row N | Bulk profile batch task | `T030` | `T028` (`tests/test_worker_crash.py`) | `T033` (SIGKILL simulation + resume) | Replay skips row N, processes N+1, zero duplicate creations |
| `OBL-004` | Contract §12 (Retention) | Job polled 72h + 1s after completion | Status polling endpoint (`/task-status/`) | `T038` | `T036` (`tests/test_retention.py`) | `T040` (Clock advancement query) | Polling returns HTTP 410 Gone with error envelope |
| `OBL-005` | `FR-001` (Search Control) | Filter employees by overridden department | Employee list filter dropdown | `T044` | `T042` (`tests/test_list_filter.py`) | `T048` (Browser E2E readback) | Overridden employee visible; non-matching excluded |

Trace sibling repositories, writers, workers, and frontend interactive controls (search inputs, filter dropdowns, pickers). Plan per-consumer real-path checks; synchronous workers cannot prove queues/polling. Record selected risk profiles, exclusions, material conflicts and independent reviewer findings. Do not equate planned evaluators with executed evidence.

## Lint manifest declarations *(additive; mirrors lint-manifest.json)*

Carry the spec's machine declarations into the plan and resolve each into concrete
work. The authoritative values live in
[lint-manifest.json](../../specs/[###-feature-name]/lint-manifest.json), schema
[`spec-lint-manifest/v1`](../../docs/standards/spec-lint.schema.json); run
`python3 scripts/lint_spec.py --spec <dir> --stage ready --format json`.

### Consumer instances (per-consumer real-path plan)

| Instance | Family code (`consumer-matrix.md`) | Entrypoint | Worker / writer | Artifact | Independent | Same-consumer verification |
|---|---|---|---|---|---|---|
| `[HRA-generic-workbook]` | `HRA` | `[POST /api/.../download/]` | `[task / writer]` | `[workbook]` | `[true/false]` | `[trigger -> task -> poll -> parsed artifact + control]` |
| `[HRE-workbook]` | `HRE` | `[route]` | `[writer]` | `[workbook]` | `[true/false]` | `[live path assertion]` |
| `[CBNV-list-export]` | `L` | `[GET route]` | `[service]` | `[xlsx]` | `[true/false]` | `[blob parse + column assertion]` |

### Field contract

| Field | Representation | Type | Units | Mutability | UI post-back | Rendered error oracle |
|---|---|---|---|---|---|---|
| `[field]` | `stored` | `[integer]` | `[days]` | `[read-only]` | `false` | `[n/a]` |
| `[field]` | `displayed` | `[string]` | `[localized label]` | `[read-only-display]` | `false` | `[exact rendered message]` |
| `[field]` | `imported` | `[string]` | `[characters]` | `[read-write]` | `false` | `[n/a]` |

### Failure lenses

| Lens id | Applicable | Rationale | Reviewer | Linked obligations |
|---|---|---|---|---|
| `transport` | `[true/false]` | `[why]` | `[role]` | `[OB-...]` |
| `temporal` | `[true/false]` | `[why]` | `[role]` | `[OB-...]` |
| `cascade` | `[true/false]` | `[why]` | `[role]` | `[OB-...]` |
| `query` | `[true/false]` | `[why]` | `[role]` | `[OB-...]` |
| `async` | `[true/false]` | `[why]` | `[role]` | `[OB-...]` |

### Authority and conservation

| Declaration | Manifest key | Plan obligation |
|---|---|---|
| Authority decisions | `authority.decisions` | Link each decision to its unit/boundary/control evaluator task. |
| Conserved clauses | `sourceConservation.clauseIds` | Keep every original clause ID; no silent rewrite. |
| Conserved digests | `sourceConservation.digests` | Record a supersession before a source digest changes. |
| Scoped placeholders | `placeholders` | Resolve before the ready stage. |

- Lint manifest: [`lint-manifest.json`](../../specs/[###-feature-name]/lint-manifest.json)
- Linter policy and commands: [docs/standards/spec-lint.md](../../docs/standards/spec-lint.md)
