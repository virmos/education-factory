# Education Platform Spec Kit Constitution

Version: 1.0.0 (2026-09-09). Non-negotiable engineering laws, educational governance constraints, and specification authoring standards.

## Foundational Educational & AI Governance Principles

1. **Human-in-the-Loop & High-Risk AI Classification**: Under educational AI regulations (including Vietnam Decision 33/2026/QĐ-TTg, Decree 142/2026/NĐ-CP, and Circular 22/2021/TT-BGDĐT), automated evaluation of learner competency is treated as high-risk. Automated scoring outputs are pedagogical drafts until confirmed by a teacher or auto-promoted under strict, teacher-authorized confidence thresholds. The system must never assign permanent punitive academic standing without teacher review capability.
2. **Pedagogical Explainability & Non-MCQ Rigor**: Free-response assessments must be evaluated against explicit, structured, multi-criterion rubrics. Every awarded or deducted point must reference concrete student evidence and identify specific conceptual masteries or misconceptions.
3. **Child Data Protection & Multi-Tenant Isolation**: Strict isolation by school tenant (`tenant_id`) and classroom scope. Minor learners' personal data and response logs are governed under privacy legislation (Law 91/2025/QH15); responses and diagnostic profiles must never be leaked across students (IDOR prevention) or across school tenants.
4. **Resilience Against Adversarial Inputs & Non-Determinism**: Student inputs must be treated as untrusted user data. The system must defend against prompt injection attacks, keyword gaming, and scoring non-determinism. Scoring inference must run with temperature `0.0` and strict schema enforcement.
5. **Durable Asynchronous Processing**: Background evaluation workers must use the transactional outbox pattern, durable per-submission receipts, and idempotent replay. Crashes or network drops must never lose student work or produce duplicate evaluations.

---

## The 11 Authoring Laws for Specifications, Plans, and Tasks

Every feature authored with Spec Kit (`spec.md`, `plan.md`, `checklists/requirements.md`, `tasks.md`) must satisfy these 11 Laws:

1. **Law 1: Define by Outcome**: Features and scenarios are defined by end-user observable states, visible controls, exact UI cards, and delivered artifacts—never internal code mechanisms.
2. **Law 2: Consumer & Control Inventory**: Every entity field mutated must be mapped to backend queries and frontend user controls (inputs, rubrics, heatmaps, filters, overrides).
3. **Law 3: Exact Assertions**: Check exact mathematical point values, status codes, dates, and JSON schema structures. Prohibit vague "truthy" assertions.
4. **Law 4: Real Source Events**: Tests must start from persisted database records or raw HTTP inputs, never pre-baked mock dicts.
5. **Law 5: Every Transformation Boundary**: Assert state across every layer: Raw Answer Text → Ingestion & Sanitization → DB Snapshot → Outbox Worker → LLM Schema Output → Mastery Graph → Dashboard Rollup.
6. **Law 6: Identity & Ownership Invariants**: Scope tenant, class, and actor explicitly. Poll/status endpoints must verify `submission_id` ownership (prevent IDOR).
7. **Law 7: Fail-First & Negative Controls**: Derive explicit negative controls and failure boundaries: malformed headers/params (exact 4xx), prompt injection containment, foreign tenant access denial (HTTP 403), and worker crash recovery.
8. **Law 8: Complete Execution Integrity**: No untested gaps or mock-only pipelines between student answer submission and final teacher dashboard delivery.
9. **Law 9: Behavior & Data Closure**: Every sibling consumer (student feedback view, teacher review queue, class mastery heatmap, export report) must be verified.
10. **Law 10: Escape Replay Defense**: Known scoring failure patterns (e.g. prompt injection, LaTeX escape, missing units) must have automated regression replay test suites.
11. **Law 11: Demonstrated Machine Enforcement**: Every requirement must map to executable test evaluators with real verification commands.

## Admission parity gate (mandatory, complements Law 11)

Authoring completeness is not artifact parity. Before declaring a spec or pack
`Implementation-Ready`, `Implemented-Unverified`, green, or flipping the registry
status — and in the same change that adds/removes a requirement, consumer or
evaluator — run the eight-parity gate in
`docs/standards/spec-tightness-parity.md`: **P1** status reconciliation across
registry/harness/pack/index/open-blockers/implementation-status; **P2** every new
requirement ID present in all ledgers and the external canonical source, or
recorded as a blocker; **P3** no undispositioned `"evaluator": null` obligation;
**P4** every consumer family enumerated with entrypoint/worker/writer/artifact;
**P5** authority-ledger row for every ambiguous derived value; **P6** field-contract
tuple per representation; **P7** receipt↔docs consistency (no stale "not passed");
**P8** index/range/link freshness. A document-validator pass or `test -e` is not
parity evidence.

---

## Version 1.1.0 Addendum (2026-11-28): Multi-Agent Factory Governance Laws (Laws 12–15)

To scale Spec Kit safely across parallel autonomous coding agents, every planning, implementation, verification, and merge workflow in this repository must satisfy Laws 12–15 in addition to Principles 1–5 and Laws 1–11:

12. **Law 12: Inverse Pyramid & Deterministic Constraint Promotion**: Mechanically checkable invariants (architectural layer boundaries, anti-slop hygiene, scoring determinism, and recurring defect patterns) must be enforced at the base of the Inverse Pyramid—deterministic linters, AST/import checks, and executable tests—rather than left solely as prompt prose. Every repeatable agent mistake that escapes verification or merge must be promoted, via `/correct`, into a Layer 1 product API, a native tool config (`pyproject.toml`, `eslint.config.mjs`), or a test in `tests/architecture/test_invariants.py`, and that test must carry both a fail-first positive sample and a clean negative control in the same file.
13. **Law 13: Non-Self-Approval & SHA-Bound Verification Receipts**: No authoring agent may approve or merge its own changes (`author_agent_id != verifier_agent_id`). Every branch merged to `main` via `factory-gate.sh land` must carry an integrity-hashed `APPROVED` verification receipt emitted by an independent verifier (`.specify/scripts/bash/factory-gate.sh verify`) bound to the exact `branch`, `commit_sha`, `tree_sha`, and `diff_sha256`. Any subsequent commit invalidates the receipt and requires fresh independent verification.
14. **Law 14: Isolated Worktree Execution & Serial K=1 Landing**: Parallel `[P]` tasks in `tasks.md` must declare disjoint repository-relative file ownership and execute in isolated `git worktree` checkouts. Verified branches integrate one at a time through serial `K=1` verify-then-merge via `.specify/scripts/bash/factory-gate.sh land` under a single `merge.lock`, which fast-forwards `main` only after the receipt matches live Git. Batch validation, bisection, and stacked carry-over are deliberately deferred until multi-contributor scale, not part of this workflow.
15. **Law 15: Anti-Tamper Linter & Governance Immutability**: Feature-implementation agents must never weaken, disable, bypass, or silently modify protected governance and verification files (the `GOV-001` set: `pyproject.toml`, `.specify/memory/constitution.md`, `.specify/scripts/bash/factory-gate.sh`, `tools/`, `tests/architecture/test_invariants.py`, `tests/integration/test_schema_governance.py`, `tests/unit/test_factory_gate.py`, and the database harness). `GOV-001` is deterministic and path-based; it has no brace or `**/` globs and no override flag. Legitimate governance updates require an explicit human `--human-approved` confirmation on `factory-gate.sh land`. Unjustified suppression comments and rationalization markers are rejected by the deterministic lint gate.
