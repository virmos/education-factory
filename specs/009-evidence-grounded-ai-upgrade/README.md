# Feature 009 — Evidence-grounded AI upgrade

Date: 2026-09-19. **Status: Draft architecture and product plan; partial W0 inventory and W1 domain-core implementation; no runtime or release acceptance.** Actual Git branch: `master`. Spec Kit feature identifier: `009-evidence-grounded-ai-upgrade`.

**Recommendation:** preserve deterministic authority, arithmetic, provenance and safety boundaries; expand model freedom in semantic interpretation and candidate generation. Measure the capability lost to each constraint before changing it.

Read [the system review](system-review.md), then [the detailed implementation plan](plan.md).

- [Product specification](spec.md): outcomes, requirements, states and failure contracts.
- [Research and decisions](research.md): alternatives, tradeoffs and competitive evidence.
- [Consumer inventory](consumer-research.md): existing paths and proposed user experiences.
- [Data model](data-model.md) and [interface contracts](contracts/interfaces.md).
- [Evaluation protocol](evaluation.md): controlled comparisons, teacher workload and release criteria.
- [Obligation/task handoff](tasks.md), [machine-readable obligations](obligations.json), [source clauses](source-clauses.json).
- [Verification and rollout guide](quickstart.md), [authoring review](review.md).

Existing features 001–006 and 008 remain authoritative for implemented behavior. This proposal does not reopen historical bugs as if their remediation were absent. Feature 008 has historical local synthetic qualification recorded on 2026-09-18; that is not current-turn deployment or school acceptance evidence. A1–A6 remain separate gates.

Current implementation progress and remaining gates: [implementation status](implementation-status.md).
