# Design Decisions

Status: proposed implementation decisions, not product authority approvals. Full rationales, alternatives and operational dependencies are in [research.md](research.md).

- **D-01**: Trusted read-only provider; never trust receipt-supplied keys or invoke mutable admission.
- **D-02**: Immutable controlled bundle; protected trust/policy for CI; actual distribution endpoint remains OP-02.
- **D-03**: Independent reviewed source baseline and explicit supersession.
- **D-04**: Strict v1 adapter and versioned v2 graph sidecars.
- **D-05**: Stage-specific accounting versus eligibility, with no task-generation cycle.
- **D-06**: Controller window freshness and bounded parser/provider work.
- **D-07**: Registry subject union and narrow legacy debt without promotion waivers.
- **D-08**: Evidence-backed rule coverage, with independent semantic challenge.
