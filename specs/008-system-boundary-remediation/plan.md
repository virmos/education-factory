# Implementation plan: system boundary remediation

**Readiness State: Draft.** Planning date: 2026-09-17. [Specification](spec.md), [tasks](tasks.md), [ledger](obligations.json).
Current Git branch is master; Spec Kit resolves feature008 using its feature pointer. Suggested implementation branch: `codex/008-system-boundary-remediation`. No product code is changed by this planning task.

## Summary

Resolve all13 review findings and the three added graph defenses through22 independently verifiable obligations. Fix authority and trust boundaries before activating broader diagnosis. Retain local error observations separately from longitudinal prerequisite attribution; use teacher-reviewed criterion mappings and active revisions. Deliver database-enforced DAG integrity, complete batch validation and independent equation associations.

## Technical context and actual structure

**Language/Version**: Python>=3.11,<3.13

**Primary Dependencies**: FastAPI0.116.1; psycopg3.2.9; PostgreSQL; plain browser JavaScript; pytest; existing outbox worker. `src/khtn/api/` owns transport/auth, `src/khtn/domain/` rules, `src/khtn/persistence/migrations/` schema, `src/khtn/worker.py` dispatch, `web/` learner/teacher surfaces. The generic plan template's Django `apps/*` sentence does not describe this repository. Preserve pinned dependencies; no new graph library is necessary for iterative SCC traversal.

Proposed graph acceptance fixture:10000 vertices/50000 edges maximum, admission<=5 seconds on recorded CI hardware, 30-second lock/statement cap, safe rejection on timeout. These are initial engineering budgets to verify, not measured claims. Preserve current diagnostic traversal caps; exceeding a cap returns INCOMPLETE, never a definitive gap. Runtime environment/version/pool isolation must be recorded before database gate qualification.

## Four-axis contract

| Axis | Applied scope |
|---|---|
| Domain | Education scoring/evidence, assessment delivery, curriculum graph, reporting and ownership; inherited003/004/005/006 packs remain historical inputs. |
| When | Remediation plus schema, API field, authority, concurrency and worker changes; require migration, contract and real-path gates. |
| Checklist | Constitution11 laws; spec-tightness P1–P8; local scenario/evidence checklist; existing harness routing. HR-specific checklists are inapplicable. |
| Measurement | Authoring validated locally now; implementation requires fail-first rejection, real PostgreSQL/worker/browser/artifact proof and environment-qualified qualification. |

## Architecture and data flow

```mermaid
flowchart TD
  P[Published immutable assessment] --> A[Scoped learner answer]
  A --> S[Criterion scoring draft with grounded spans]
  S --> T[Teacher review and criterion allocation]
  T --> R[Effective authority revision + outbox]
  R --> W[Real worker and idempotent projection]
  W --> E[Admitted concept observations]
  E --> D[Comparable recent evidence policy]
  D --> C[Version-bound recommendation candidate]
  W --> U[Teacher / learner / aggregate / export]
  G[Reviewed prerequisite DAG] --> D
  Q[Equation associations] --> F[Formula exploration only]
```

One authority revision is committed with its outbox intent. Projections expose their applied revision. Publishing an assignment freezes all grading inputs before learner delivery. Criteria map to a reviewed taxonomy version; question primary concept remains navigation metadata, not evidence routing authority. Class/tenant/learner membership is checked at every entrypoint including existing generic routes.

## Delivery phases

1. **Baseline and foundations (T001–T003).** Reopen affected inherited gates without rewriting old receipts. Allocate migrations from current head, inventory production roles/pool isolation and establish deterministic tenant/learner fixtures. Add shared effective-revision/admission interfaces. Capture original13 reproductions, then invert assertions.
2. **Authority and containment (US2, early US3/US5).** Conserve criterion totals, admit reviewed fallback corrections consistently, dispatch missing worker intents. Block variant bypass and install database graph mutation gate after existing-data audit. Release no widened automatic diagnosis yet.
3. **Frozen input and scoring (US3/US4).** Publish immutable assessment versions, deliver MCQ choices, enforce times; fix quantity-specific scoring and zero-score grounded explanations. Route teacher allocation UI through criterion-level correction.
4. **Graph and evidence (US5/US1).** Stage whole packets, report SCC paths, create separate equation storage and reviewed crosswalk; emit criterion evidence. Apply unknown/recovery policy and stale candidate action guards. Gate cross-concept activation on these dependencies.
5. **Consumer closure (US6).** Run every same-surface journey and all export formats after correction/retraction, worker crash and late publish races. Update routing and qualify only complete current source manifests.

## Migration, rollout and rollback

Run read-only inventory first: cycles/self-links/dangling endpoints, concept namespaces, unmapped criteria, assignments whose historical rubric cannot be recovered, inconsistent totals and fallback decisions. Keep totals and audit unchanged during inventory. No automatic repair of a cyclic edge direction or taxonomy mapping is allowed.

Expand schema with nullable immutable snapshots/mapping metadata and graph guard/version/equation tables; add safe indexes and tenant policies. Audit existing prerequisite rows before activation. Quarantine invalid graph versions with an owner-facing SCC report and deny diagnosis for that version. Valid tenants continue. Install isolation guard plus cycle trigger before reopening graph writes; briefly fence graph administration during migration so a cycle cannot arrive between audit and trigger installation. Use a maintenance serializable transaction for cutover; validate the final graph again.

Backfill only reconstructable published snapshots and evidence with exact source lineage. Legacy ambiguous assessments must be closed to new attempts and republished after teacher review, preserving existing submissions. Unmapped evidence stays unmapped; never infer math IDs from display text. Dry-run produces counts and examples, then bounded idempotent batches retain checkpoints and source revision. Shadow new projections against old with explicit explained differences; compare affected and unaffected cohorts. Activate per tenant only after all applicable receipts, reviewed mappings and teacher communication. No percentage ramp substitutes for correctness gates.

Rollback disables new diagnostic/recommendation activation and pauses new graph imports; retain equation data, audit history, old snapshots and DAG guards. Do not roll back to a worker unable to dispatch queued new event types: drain or keep compatible worker first. Do not reverse-drop populated columns/tables. Restore application readers via compatibility adapter and mark pending projections honestly. Rehearse rollback with queued jobs, an open attempt and a corrected export; prove no previously rejected cycle becomes admissible.

## Constitution check, before and after design

| Law / principle | Design disposition |
|---|---|
| Teacher review / explainability | Draft classifications; reviewed mappings/regrades; grounded evidence and no automatic chronic diagnosis. |
| Privacy / untrusted input | Scope all mutations, polls and downloads; reject foreign references; numeric/MCQ schema validation. |
| Durable async | Outbox, revision fencing, idempotent consumer receipts and crash schedules. |
| 1 outcome; 2 consumers | User stories and consumer-research.md enumerate observable results and controls. |
| 3 exact; 4 real events | Exact values/errors and persisted two-tenant fixtures in ledger; no fabricated receipt. |
| 5 transformations; 6 ownership | Contracts trace source→snapshot→worker→projection→UI/artifact; explicit actor checks. |
| 7 fail-first; 8 execution | Separate evaluator/implementation/verification task for every obligation; real worker and database concurrency tests. |
| 9 siblings; 10 escapes | Export formats, generic/variant paths, SQL/replay and zero/partial/full score closure. |
| 11 enforcement | Planned selectors in ledger; currently no runtime proof or Accepted claim. |

No product-policy exception is requested. Admission remains Draft until semantic linter/parity blockers in review.md are resolved. Imported external-canonical rules are recorded as a scoped authoring conflict, not silently satisfied. Project source and user Codex memory govern this work; Reasonix is optional.

## Handoff and dependencies

Each FR has an explicit OB row with exact oracle/control, evaluator task, implementation task, verification task and selector. All planned selectors must be implemented before execution, never counted as existing tests. See tasks.md for story phases and dependency graph, contracts/interfaces.md for binding rules, quickstart.md for verification commands, and review.md for readiness. A change to clauses, consumers or implementation hashes invalidates prior qualification.

## Complexity and tradeoffs

Serializable graph transactions add retries but avoid an unproven advisory-lock snapshot scheme. The database trigger rejects direct weaker writes, preserving the invariant even outside the API. Separate formula storage costs migration/UI work but prevents algebraic equivalence being mistaken for learning order. Explicit unknown/pending states add interface states but prevent false remediation and stale certainty. Immutable snapshots consume storage; reference versioned blobs with content hashes while retaining reproducibility rather than copying mutable IDs only.
