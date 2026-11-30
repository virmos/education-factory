# Cập nhật thông tin nhân viên tài khoản Audit — Specification and Feature-Pack

This feature allows users of Audit (HRA) accounts to update employee attributes and create compliance-specific employees without modifying the primary HRE employee records, without altering operational HRE shift assignments, and without dispatching facial recognition updates to edge camera hardware at factory gates.

## Four-axis contract

| Axis | This spec |
|---|---|
| Domain | HRA/audit group + employee lifecycle; see `docs/standards/domains.md` (HRA/audit group, Employee lifecycle). Overlapping packs: `audit-employee-update` (`blocked`), `api-payload-conventions`, `factory-scoped-authorization`, `hra-audit-group`. |
| When to use which | `docs/standards/change-taxonomy.md` CT-01/CT-02 (new pack/extension) with CT-03/CT-05/CT-08 facets for the `is_audit_only` flag, payloads and admin dual-role behavior. |
| Checklist | `docs/standards/checklist-index.md` (knowledge-first authoring + admission + RBAC enforcement ledger), plus `docs/harness/audit-employee-update.md`. |
| Measurement | `docs/standards/measurement-rubrics.md`: registry `runtime-certified` for the 2026-09-14 scenario set (receipt `run-1789353862728-485455dc152b`, 17/17); the `FR-016` audit-workbook consumer addition is an uncertified delta until the [parity gate](#parity-status-gate-output-2026-09-14) P2/P3/P7 items close. |

## Document Directory

1. **Specification & Requirements**:
   - [acceptance-contract.md](acceptance-contract.md): Reviewed exact assertions, failure/recovery, independent consumers and runtime budget.
   - [spec.md](spec.md): Comprehensive feature specification, user scenarios (US1–US5), functional requirements (FR-001–FR-016), derived engineering requirements (ER-01–ER-09), and non-functional requirements (NFR-01–NFR-06).
   - [checklists/requirements.md](checklists/requirements.md): Specification quality checklist and validation gates.
2. **Architecture & Design**:
   - [plan.md](plan.md): Architectural implementation plan, 4-way alternative approach evaluation, system shape, and forcing function analysis.
   - [data-model.md](data-model.md): Detailed database schema (`HraEmployeeOverride` and `Employee.is_audit_only`), indexes, unique constraints, and migrations.
   - [contracts/interfaces.md](contracts/interfaces.md): REST API contracts, request/response bodies, HTTP statuses, and behavior matrices.
   - [decisions.md](decisions.md): Architecture Decision Records (D00–D10) and clarification ledger.
   - [design-inventory.md](design-inventory.md): Catalog of web UI surfaces, actions, and controls across HRE and HRA modes.
3. **Research & Traceability**:
   - [consumer-research.md](consumer-research.md): Consumer analysis across APIs, UI, tasks, reports, and camera integrations.
   - [research.md](research.md): Research findings and domain boundary confirmations.
   - [analysis.md](analysis.md): Non-destructive cross-artifact consistency analysis.
   - [source-clause-ledger.json](source-clause-ledger.json): Bidirectional requirement and clause mapping ledger.
   - [enforcement-ledger.json](enforcement-ledger.json): Obligations, evaluators, and test assertions ledger.
   - [employee-override-cases.json](employee-override-cases.json): Concrete test cases with realistic fixture data and expected values.
   - [pack-routing-inventory.json](pack-routing-inventory.json): Analysis of 18 overlapping registered packs.
   - [independent-review.md](independent-review.md): Adversarial independent review and challenge.
4. **Reasonix Feature Pack**:
   - [feature-pack.md](feature-pack.md): Reasonix feature-pack review document, boundaries, and risk profile.
   - [pack-authoring-research.md](pack-authoring-research.md): Reasonix authoring commands, validation outputs, and admission status.
   - [pack-proposal/](pack-proposal/): Candidate Reasonix semantic source definitions (`feature.yaml`, `consumers/`, `journeys/`, `scenarios/`).
   - [quickstart.md](quickstart.md): Developer and QA verification guide.
   - [tasks.md](tasks.md): Phased, dependency-ordered implementation tasks (Phase 1–Phase 7).


Review status 2026-09-08: D00–D10 answered; 8 journeys / 17 scenarios /
59 authored obligations. Start with [implementation-contract.md](implementation-contract.md),
[consumer-inventory-review.md](consumer-inventory-review.md), and
[analysis.md](analysis.md). Runtime certification for that scenario set was
issued 2026-09-14 (receipt `run-1789353862728-485455dc152b`); the `FR-016` delta
remains uncertified per the [parity status](#parity-status-gate-output-2026-09-14).

Final-pass additions: [field/consumer matrix](field-consumer-matrix.md), [completed call traces](consumer-trace-completion.md), and [source-version receipt](consumer-trace-source-receipt.json). Current blockers and independent-review limitations remain in analysis.md. Registry runtime certification covers the 2026-09-14 scenario set; the `FR-016` consumer delta and P2/P3/P7 items in the [parity status](#parity-status-gate-output-2026-09-14) are not green by inheritance.

## Current implementation tracking

Product schema, profile services, Audit upload routing and isolation coverage now exist. [implementation-status.md](implementation-status.md) separates implemented source, authored tests and pending acceptance.

## Parity status (gate output, 2026-09-14)

Applied `docs/standards/spec-tightness-parity.md` to this spec. Registry status is
`runtime-certified`; current admission receipt
`run-1789361410624-1ffeafb83171` (17/17 scenarios, `closure_eligible=true`,
`feature admit` approved, 2026-09-14), re-certifying `run-1789353862728-485455dc152b`
on the current revision. `reasonix feature audit --feature audit-employee-update`
returns `passed` with no blocker codes. Open items, each with owner and rerun:

| Parity | Open item | Owner | Rerun / close |
|---|---|---|---|
| P2 | `FR-016`/`ER-09`/`NFR-01..06` present in the repo ledgers but absent from the external canonical `audit-employee-update/feature.yaml` (15 requirements, no NFR). Editing the external source would change its semantic digest and invalidate the current receipt, so it is recorded as a repo-vs-external delta that must be folded in at the next external authoring window. | spec owner | Sync the external source, then re-plan/run/admit. |
| P3 | [enforcement-ledger.json](enforcement-ledger.json): 59 pre-existing obligations are `enforcement_state: written-only` with `evaluator: null`; the controller receipt covers the 17 scenarios but is not reflected as executable bindings. 8 `FR-016`/`ER-09`/`NFR` rows were added 2026-09-14 (`OB-FR016` bound as `partial`; the rest `written-only`). Non-blocking for the authoritative audit (which is green). | spec owner | Bind each to an executable evaluator. |
| P7 | Resolved: `docs/harness/audit-employee-update.md`, `docs/feature-packs/audit-employee-update.md`, `docs/standards/open-blockers.md` (CG-11) and [implementation-status.md](implementation-status.md) now cite `runtime-certified` and the receipt; the audit is `passed`. | harness maintainer | `reasonix status --run-id run-1789361410624-1ffeafb83171`. |
| — | Residual implementation gap (recorded, not fixed): audit `Chuyên cần` schedule/profile resolution still uses HRE assignment/base `Employee`, not `HraShiftAssignment`/effective override. Non-blocking for the audit. | product + implementation owner | `apps/audit/tests/unit/test_audit_report_bonus_consumer.py` plus the harness "Known gaps". |
