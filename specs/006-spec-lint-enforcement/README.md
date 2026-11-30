# Spec-lint enforcement planning package

**Status:** Draft — engine enforcement implemented and locally verified; admission and registry promotion are not claimed. **Date:** 2026-09-15. **Scope:** detailed Spec Kit plan for the reviewed lint-system escapes.

Start with [plan.md](plan.md). The package preserves the distinction between existing checks, proposed enforcement, independently reviewed sources and trusted runtime evidence. The external engine repairs are implemented with regression tests ([validation.md](validation.md)); real admission still requires the unresolved trusted provider (OP-01), so no admission or registry-status promotion is claimed.

| Artifact | Purpose |
|---|---|
| [spec.md](spec.md) | User outcomes, FR-001–FR-018, ER-001–ER-004 and NFR-001–NFR-004. |
| [plan.md](plan.md) | Ten ordered work packages, architecture, 11-law check, acceptance, migration, rollout and rollback. |
| [research.md](research.md) | Eight design decisions and six named operational/readiness dependencies. |
| [consumer-research.md](consumer-research.md) | C01–C09 surfaces, controls, transformations and test boundaries. |
| [data-model.md](data-model.md) | Source/graph/review/receipt entities, field contracts, cardinality and digest model. |
| [contracts/cli.md](contracts/cli.md) | Existing versus proposed CLI, stage/exit/report and adapter contracts. |
| [contracts/source-graph.md](contracts/source-graph.md) | Root-qualified source refs, typed binding, exclusion and migration rules. |
| [contracts/review-provider.md](contracts/review-provider.md) | Independent reviewer identity, authorization, revision and revocation contract. |
| [contracts/receipt-provider.md](contracts/receipt-provider.md) | Read-only trusted provider, exact admission conjunction and fixture boundary. |
| [scenario-catalog.json](scenario-catalog.json) | SCN-001–SCN-064: exact mutation, oracle, control and consumer. |
| [handoff-matrix.md](handoff-matrix.md) | OB-001–OB-064 and reserved T001–T192 implementation/evaluator/verification handoff. |
| [acceptance-contract.md](acceptance-contract.md) | Requirement-to-scenario acceptance mapping. |
| [source-clause-ledger.json](source-clause-ledger.json) | Interpreted planning requirement mappings; original review separately preserved. |
| [enforcement-ledger.json](enforcement-ledger.json) | Written-only planned evaluators; no false execution claims. |
| [knowledge-manifest.json](knowledge-manifest.json) | Source digests/read states, facts and conflicts. |
| [routing-inventory.json](routing-inventory.json) | Registry snapshot and per-subject migration source paths. |
| [lint-manifest.json](lint-manifest.json) | Current-engine v1 planning declarations only. |
| [checklists/requirements.md](checklists/requirements.md) | Document quality, parity and remaining readiness gates. |
| [validation.md](validation.md) | Actual checks for this planning delivery. |
| [quickstart.md](quickstart.md) | Existing commands, next task-generation step and recovery. |
| [agent-context.md](agent-context.md) | Portable manual handoff for missing updater. |
| [evidence/review.md](evidence/review.md) | Preserved preceding review and original proof references. |

The next Spec Kit phase is tasks generation, then ready lint and independent cross-artifact analysis. This plan does not create tasks.md or change HR pack status. The original architectural proposal is [machine-spec-linters-implementation-plan.md](../../docs/architecture/machine-spec-linters-implementation-plan.md); this package adds the observed escape repairs and stronger trust/coverage contracts.
