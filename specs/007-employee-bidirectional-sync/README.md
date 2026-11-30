# 007 — Bidirectional employee synchronization

Status: **Implementation handoff complete**, extending `005-audit-employee-update`. Product implementation, deployment, and runtime certification remain pending.

- [Specification](spec.md): confirmed behavior and scenarios.
- [User journeys & scenarios](user-journeys-and-scenarios.md): complete scenario walkthroughs and negative controls.
- [Architecture and implementation plan](plan.md): command boundary, lock order, migration and verification.
- [Decisions](decisions.md): authority and explicit supersession of 005.
- [Research](research.md), [data model](data-model.md), [interfaces](contracts/interfaces.md), [consumer inventory](consumer-research.md).
- [Acceptance contract](acceptance-contract.md) and [implementation tasks](tasks.md).
- [Planned obligations](enforcement-ledger.json), [source clauses](source-clause-ledger.json), [routing inventory](routing-inventory.json).
- [Review checklist](checklists/requirements.md), [implementation status](implementation-status.md), [quickstart](quickstart.md), [agent handoff](agent-context.md).

Confirmed: both directions include creation/lifecycle; HRE and each HRA group retain independent start dates; HRA can rename employee codes; HRA profiles remain separate per group. Proposed architecture uses one transaction and common lock ordering. A deadlock-free implementation still requires complete writer review and concurrent runtime evidence.
