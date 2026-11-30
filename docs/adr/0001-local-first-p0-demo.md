# ADR 0001 — Local-first modular P0 demo

**Status:** accepted for synthetic demo; revisit before real-school data
**Owner:** user + local checks in `tests/` and `scripts/evaluate_golden.py`

## Decision question

How should the empty repository deliver a visually credible, end-to-end P0
demo while keeping evidence, teacher approval, and model use auditable?

## Forces and constraints

| Force | Why it matters |
| --- | --- |
| Fast demonstrability | The user needs a runnable, visually appealing demo now, not a stack that depends on external approvals. |
| Trust and safety | Learner-specific hypotheses and comments must stay teacher-controlled, evidence-bound, and synthetic-only until the live-data gate is signed. |
| Reversibility | The pilot scope is small; model, storage, and integrations may change after measured demand. |
| Operational simplicity | One local process should be debuggable without a cloud account, queue cluster, or GPU. |

## Alternatives considered

| Alternative | Decision | Reason |
| --- | --- | --- |
| Modular Python app + SQLite + static PWA | **Chosen** | Real persistence and API semantics with the lowest setup cost; can be replaced behind explicit service functions. |
| React/Vite + separate API + PostgreSQL | Deferred | Better production parity, but adds package/runtime setup without improving this synthetic demo's evidence. |
| Hardcoded front-end mock | Rejected | Visually fast but fails the plan's import, idempotency, audit, semantic grounding, and exact workflow requirements. |
| Generative model as the core decision-maker | Rejected | No representative labeled dataset exists. It would create a false claim of model readiness and unsafe learner inference. |

## Decision

Use a single deployable Python server with explicit modules for import,
evidence, curated graph traversal, verification, intervention, comments,
export, and audit. Use SQLite for the synthetic pilot-sized data set and a
static responsive PWA for the interface. Keep a provider-neutral model
gateway, but use deterministic typed-claim rendering for P0.

## Boundaries and data flow

```text
PWA → JSON API → SQLite transaction
                  ├─ approved evidence ledger
                  ├─ reviewed prerequisite graph
                  ├─ typed hypothesis/comment claims
                  └─ append-only audit events
```

Untrusted file content is parsed as data and never executed. Only approved
evidence can cross into hypotheses, interventions, or comments. A future model
may rank a bounded candidate list or improve wording, but its output is
non-authoritative and must pass the same validator.

## Consequences

### Positive

- Demo state survives refresh and every meaningful action is inspectable.
- No external integration, GPU, or model endpoint is required to show value.
- The front-end can later be replaced without changing the core P0 contracts.
- The explicit fallback makes safe abstention a visible product feature.

### Negative

- SQLite is not the production pilot database and does not provide the plan's
  PostgreSQL row-level-security posture.
- The static server is not an identity provider, MFA implementation, or
  Vietnam-hosted deployment.
- Vietnamese concept mapping is curated/deterministic rather than learned.

## Reversibility

Cost to undo is moderate: migrate schema/data to PostgreSQL and replace the
static server with the planned web stack while retaining API payloads and
golden fixtures. Reconsider when real concurrency, school authorization,
restore requirements, or the measured model gap makes SQLite or the fallback
insufficient.

## Fitness functions

| Property | Metric / threshold | Source / cadence | Failure response |
| --- | --- | --- | --- |
| Import contract | 42 valid + 1 rejected fixture row; repeat creates no duplicates | `tests/test_p0_workflow.py`, every change | Block demo release; fix parser/transaction. |
| Evidence direction | Unsupported evidence cannot validate a progress claim | typed-claim unit test, every change | Reject the claim and expose the missing evidence. |
| Safety boundary | Sensitive notes are quarantined; blocked comment terms are rejected | safety unit test + UI review, every change | Keep live gate NO-GO and fix quarantine path. |
| Dependency direction | Only approved evidence is read by hypothesis/comment helpers | SQLite queries and tests, every change | Treat as release blocker. |
| Public contract | API returns row-level errors, explicit state transitions, and export columns | workflow test + manual demo, every change | Fix contract before visual polish. |
| Demo latency | Ordinary local actions complete under 3 seconds | manual browser run, each demo rehearsal | Simplify or profile before adding features. |
| Isolation | All seeded records are tenant-scoped and cross-tenant queries have no route | schema/query audit, before real data | Do not deploy; migrate to production auth/RLS design. |

