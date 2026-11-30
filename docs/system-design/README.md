# Intelligent Assessment & Knowledge Gap Diagnostic System
## Architecture & Technical Design Suite

This directory is the normative technical specification for a closed-loop formative
assessment platform. It is written for engineers who will build, review, or operate the
system, and for architects who must judge whether its claims are defensible.

The suite is **speculative and aspirational** with respect to the current repository: it
describes the target platform, not a line-by-line map of the code that exists today. Where
the design commits to a number, a formula, or an invariant, that commitment is stated as
such and is intended to be falsifiable by test, measurement, or review.

---

## 1. What the system does

The platform turns a classroom assessment into four linked artifacts:

1. **A structured question item** with an explicit curriculum mapping and an analytic
   rubric (`01`).
2. **A resilient student response** captured without data loss on unreliable networks
   (`02`).
3. **A criterion-level evaluation** that is deterministic for objective items and
   evidence-quoted for open-ended items (`03`).
4. **A probabilistic mastery estimate and a root-cause prerequisite hypothesis** that is
   actionable as a short remediation sprint (`04`, `07`).

The system is explicitly **teacher-in-the-loop**. No automated evaluation is authoritative
until a teacher confirms it; no diagnostic statement is presented as causal fact
(`04` §7, `08` §6).

---

## 2. Reading order

The documents form a dependency chain. Reading them in index order is supported; the
following order is optimal for a reviewer.

| Stage | Documents | Why |
|---|---|---|
| Framing | `00` | Quality attributes, capacity model, failure model, ADR index. Everything downstream cites these. |
| Input | `01` → `05` | Ingestion produces the entities that the schema persists. |
| Runtime | `02` → `06` | The client protocol and the API contract are two views of the same state machine. |
| Cognition | `03` → `04` | Scoring emits the observations the diagnostic engine consumes. |
| Action | `04` → `07` | Remediation is the consumer of diagnostic gaps. |
| Cross-cutting | `08` | Threat model, tenancy, compliance, AI governance, audit. |

A reviewer validating a single claim should start at the owning document, then follow the
`→` references, which are always to a numbered section (`04 §5.2`).

---

## 3. Document index

| # | Document | Normative content |
|---|---|---|
| **00** | [System Overview & Architecture](00-system-overview.md) | Quality-attribute scenarios with numeric targets, C4 context/container/deployment, worked capacity model, consistency and failure model, ADR log, risk register, document map. |
| **01** | [Question Authoring & Ingestion](01-question-authoring-ingestion.md) | Item taxonomy, block-segmentation state machine, OMML→LaTeX transform, PDF layout analysis, embedding retrieval and LLM re-ranking for concept tagging, rubric synthesis under constraints, formal validation predicates. |
| **02** | [Student Assessment Runtime](02-student-assessment-runtime.md) | Offline-first write protocol, conflict resolution (per-item LWW with version fencing), server-authoritative timer with skew compensation, deterministic submit, answer-autosave state machine, integrity telemetry with privacy bounds. |
| **03** | [Hybrid Scoring Engine](03-hybrid-scoring-engine.md) | Symbolic equivalence and dimensional analysis, partial-credit models, deterministic inference, prompt-injection threat model with defense-in-depth, schema-constrained decoding, confidence calibration, queue delivery semantics. |
| **04** | [Knowledge Gap Diagnostic Engine](04-knowledge-gap-diagnostic-engine.md) | Curriculum DAG invariants, Q-matrix construction, DINA/DINO likelihood with EM fitting, BKT parameter estimation, weighted prerequisite backtracking with complexity and uncertainty propagation, causality caveats. |
| **05** | [Data Models & Schemas](05-data-models-schemas.md) | Full PostgreSQL 16 DDL, tenancy and RLS, bitemporal versioning, JSONB contracts, partition and index strategy with query plans, HA/replication, backup and PITR, retention and deletion. |
| **06** | [API Specifications](06-api-specifications.md) | Authn/authz flows, idempotency and concurrency control, pagination and filtering, SSE with resume tokens, RFC 7807 error catalog, rate limiting, versioning, webhooks. |
| **07** | [Adaptive Remediation & Learning Paths](07-remediation-learning-paths.md) | ZPD item selection under IRT, ability estimation, spaced-repetition scheduling, masterly stopping rules, cohort clustering, intervention-plan generation, efficacy measurement. |
| **08** | [Security, Privacy & Governance](08-security-privacy-governance.md) | STRIDE threat model, RBAC/ABAC matrix, key management and crypto-shredding, de-identification, DPIA, Vietnam and international regulatory mapping, AI governance, tamper-evident audit, fairness auditing, incident response. |

---

## 4. Notation and conventions

- **MUST / MUST NOT / SHOULD / MAY** follow RFC 2119. A `MUST` that is violated is a
  defect, not a preference.
- Deterministic identifiers are lowercase UUIDv7 unless a document states otherwise.
  UUIDv7 is chosen for time-ordered index locality (`00 §9`).
- `$...$` and `$$...$$` delimit LaTeX. All symbols are defined at first use.
- Code blocks are illustrative specifications, not shipping code. They carry no comments;
  each block is introduced by prose that defines its inputs and outputs.
- A claim tagged **[assumption]** is not yet verified and MUST be validated before it is
  used to justify a production commitment. A claim tagged **[measured]** has a defined
  measurement procedure in the owning document.
- Cross-references are written `doc §section`, e.g. `04 §5.2`.

---

## 5. How to falsify this suite

Each document ends with a *Verification* section listing the tests, measurements, or
reviews that would confirm or refute its central claims. The suite is considered healthy
only when:

1. Every numeric target in `00 §3` has an owning test in the document that produces the
   measured value.
2. Every `MUST` invariant has at least one negative test (a test that fails when the
   invariant is violated).
3. Every **[assumption]** has either been validated or is quarantined behind a feature
   flag and named in the `00 §12` risk register.
