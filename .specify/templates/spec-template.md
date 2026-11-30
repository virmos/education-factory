# Feature Specification: [FEATURE NAME]

**Feature Branch**: `[###-feature-name]`

**Created**: [DATE]

**Status**: Draft <!-- Draft | Implementation-Ready | Implemented-Unverified | Accepted -->

**Input**: User description: "$ARGUMENTS"

## Four-axis contract (mandatory)

Answer every axis before authoring; the axes are owned by `docs/standards/README.md`:

| Axis | This feature's answer |
|---|---|
| Domain | Which domain(s) in `docs/standards/domains.md`, and every overlapping canonical pack? |
| When to use which | Change type and gate from `docs/standards/change-taxonomy.md` (e.g. CT-01/CT-02/CT-03) and why. |
| Checklist | Applicable checklist(s)/gate(s) from `docs/standards/checklist-index.md`. |
| Measurement | The acceptance scale and closure conjunction in `docs/standards/measurement-rubrics.md`; which evidence level must be reached. |

Domain business rules belong to the owning domain docs; link them, do not restate
them here. A path list or document-validator pass is not behavior proof.

## User Scenarios & Testing *(mandatory)*

<!--
  IMPORTANT: User stories should be PRIORITIZED as user journeys ordered by importance.
  Each user story/journey must be INDEPENDENTLY TESTABLE - meaning if you implement just ONE of them,
  you should still have a viable MVP (Minimum Viable Product) that delivers value.

  AUTHORING LAWS COMPLIANCE:
  - Define by Outcome (Law 1): Define what the end-user observes (visible state, exact cell, 4xx code), not backend code.
  - Consumer & Control Coverage (Law 2 & 9): Every interactive control (search inputs, filter dropdowns, pickers)
    inventoried in consumer-research.md must have an explicit scenario proving it finds and displays the effective/overridden data.
  - Exact Assertions (Law 3): Acceptance criteria must specify exact mathematical values, status codes, dates, and coordinates.

  Assign priorities (P1, P2, P3, etc.) to each story, where P1 is the most critical.
-->

### User Story 1 - [Brief Title] (Priority: P1)

[Describe this user journey in plain language]

**Why this priority**: [Explain the value and why it has this priority level]

**Independent Test**: [Describe how this can be tested independently - e.g., "Can be fully tested by [specific action] and delivers [specific value]"]

**Acceptance Scenarios**:

1. **Given** [initial state], **When** [action], **Then** [expected outcome]
2. **Given** [initial state], **When** [action], **Then** [expected outcome]

---

### User Story 2 - [Brief Title] (Priority: P2)

[Describe this user journey in plain language]

**Why this priority**: [Explain the value and why it has this priority level]

**Independent Test**: [Describe how this can be tested independently]

**Acceptance Scenarios**:

1. **Given** [initial state], **When** [action], **Then** [expected outcome]

---

### User Story 3 - [Brief Title] (Priority: P3)

[Describe this user journey in plain language]

**Why this priority**: [Explain the value and why it has this priority level]

**Independent Test**: [Describe how this can be tested independently]

**Acceptance Scenarios**:

1. **Given** [initial state], **When** [action], **Then** [expected outcome]

---

[Add more user stories as needed, each with an assigned priority]

### Edge Cases & Failure Scenarios *(mandatory)*

<!--
  MANDATORY: Derive explicit scenarios using the 5 Scenario Derivation Lenses (Law 6 & 7):
  1. Type & transport boundaries: omitted, blank, string, or malformed headers/params; require exact 4xx responses, never unhandled 500s.
  2. Temporal isolation: past, current, and future event facts; verify future lifecycle events (e.g. future rejoin_date) cannot alter historical calculations.
  3. Relationship & cascade reset: setting a ForeignKey to null/reset must restore default cascade behavior, never create orphan or no-shift states.
  4. Query & search semantics: filter, sort, and paginate at the database level on effective/overridden fields, not post-fetch in memory.
  5. Async ownership & IDOR: poll/status endpoints must verify tenant/branch/actor ownership of task_id.
-->

- **EC-001 (Transport Boundary)**: What happens when [malformed/omitted header/param]? (Must assert exact 4xx response)
- **EC-002 (Temporal Isolation)**: What happens when [future lifecycle event occurs]? (Must prove historical period unchanged)
- **EC-003 (Cascade Reset)**: What happens when [relational field set to null]? (Must verify fallback default cascade)
- **EC-004 (Query Semantics)**: What happens when [searching/filtering by overridden attribute]? (Must assert DB query match)
- **EC-005 (Async Ownership/IDOR)**: What happens when [foreign tenant requests task status]? (Must assert HTTP 403/404)

## Input Contract *(mandatory, authored before requirements)*

<!--
  MANDATORY (gate G-INPUT-01 in docs/standards/checklist-index.md; design
  pattern 2.4 in docs/standards/requirements-taxonomy.md).

  Every derived value, entitlement or terminal state MUST declare its applicable
  population and a cause-based state dictionary HERE, before any FR is written.
  A natural 0/empty default from a missing required parent must never render the
  best/ordinary result; "missing", "zero", "empty", "not applicable" and "not
  computed yet" are different states.
-->

| Declaration | Required content |
|---|---|
| Population / required-parent facts | [who receives a result; the parent/master facts a member must resolve (department shift, assignment, contract, price book, class); resolution precedence (effective fact wins) and effective date/window] |
| Units | [the unit thresholds and stored values are expressed in, and how it differs from any displayed unit] |
| Temporal window | [the exact date range inputs are drawn from; event time vs processing time; ongoing-month cutoff] |

### State dictionary *(mandatory)*

One state per **cause**, named after the cause, never after the user-visible
effect. Enumerate every reason a member can have no/special result.

| State | Cause (why) | Applicable? | Rendering + operator action | Nearest control |
|---|---|---|---|---|
| [e.g. `ELIGIBLE_MATCHED`] | [cause] | yes | [tier cell + nothing] | [nearest valid control] |
| [e.g. `NOT_APPLICABLE` / `OUT_OF_SCOPE`] | [required parent absent: no department shift and no assignment] | no | [blank cell + assign a shift / do not pay] | [in-scope member with a legitimate 0 input] |
| [e.g. `SOURCE_STALE`] | [in scope, attendance not computed yet] | yes | [blank cell + retry after recompute] | [fresh in-scope member] |
| [e.g. `INELIGIBLE`] | [unexcused absence / unapproved late-early / partial month per policy] | yes | [no tier + reason] | [clean member] |
| [e.g. `ELIGIBLE_UNMATCHED`] | [computed, hours above the top tier] | yes | [no tier + reason] | [member inside a tier] |

**Conformance test (fail the spec if it fails):** can both an *applicable* and a
*not-applicable* member enter the same state? If yes, the state is
mis-categorized — split it into one state per cause. A state named after an
effect (`*_PENDING`, `*_MISSING`) is presumed mis-categorized until proven
otherwise, because distinct causes share one effect.

**Cascade (same edit):** in the Requirements section below, every state MUST
become its own Functional Requirement (or a reviewed N/A), and every state's
failure case MUST be defined on the same surface it is generated (coverage
`wrong_implementation`, scenario `forbid`/`control`) per the obligation
co-location rule in docs/standards/checklist-index.md.

## Requirements *(mandatory)*

<!--
  ACTION REQUIRED: The content in this section represents placeholders.
  Fill them out with explicit requirements. Every requirement MUST be mapped to tasks in plan.md and tasks.md.
-->

### Functional Requirements (FR)

- **FR-001**: System MUST [specific capability, e.g., "allow users to create accounts"]
- **FR-002**: System MUST [specific capability, e.g., "validate email addresses"]
- **FR-003**: Users MUST be able to [key interaction, e.g., "reset their password"]
- **FR-004**: System MUST [data requirement, e.g., "persist user preferences"]
- **FR-005**: System MUST [behavior, e.g., "log all security events"]

*Example of marking unclear requirements:*

- **FR-006**: System MUST authenticate users via [NEEDS CLARIFICATION: auth method not specified - email/password, SSO, OAuth?]
- **FR-007**: System MUST retain user data for [NEEDS CLARIFICATION: retention period not specified]

### Edge & Reliability Requirements (ER)

<!--
  MANDATORY: Define non-functional and reliability invariants.
  Include frozen inputs, idempotent retries, crash recovery, and durable receipts.
-->

- **ER-001 (Frozen Inputs)**: Asynchronous tasks MUST read frozen snapshot inputs captured at submission time, never mutating live state across retries or replays.
- **ER-002 (Idempotent Retries)**: Resubmitting identical requests with the same idempotency key MUST return the existing task/result without duplicate creation or execution; divergent payloads MUST return HTTP 409 Conflict.
- **ER-003 (Durable Row Receipts)**: Batch workers MUST commit durable per-row receipts; worker crashes or re-executions MUST replay from uncommitted rows without duplicating committed rows.
- **ER-004 (Transactional Publication)**: Background task intentions MUST be persisted in the same database transaction as the triggering mutation (outbox pattern) before dispatch.

### Non-Functional Requirements (NFR) *(mandatory)*

<!--
  MANDATORY: Define falsifiable non-functional obligations using the NFR
  categories in docs/standards/requirements-taxonomy.md: authorization/ownership
  (incl. mixed-role/dual-role/superuser/branchless fixtures), temporal isolation,
  idempotency/retry/generation-safety, concurrency/locking, performance/scale,
  observability, compatibility/versioning, i18n/localization, error-envelope/
  frontend coherence, accessibility/UX cleanup, data retention/history, and
  failure/timeout/partial-failure/restart. "Non-functional" is not "best effort".
-->

- **NFR-001 (Authorization / ownership)**: [tenant/branch/group scope and task_id ownership obligation]
- **NFR-002 (Error envelope / frontend coherence)**: [4xx and HTTP 200 per-row shape + rendered non-empty message]
- **NFR-003 (Failure / timeout / partial-failure / restart)**: [terminal state, rollback/failure set, cleanup]

### Architectural & Domain Decisions (D)

<!--
  MANDATORY: Explicitly record key domain rules, lock orderings, supersessions, and transactional boundaries.
-->

- **D-001**: [e.g., "Lock order: Branch lock MUST be acquired before AuditEmployeeJob row lock"]
- **D-002**: [e.g., "Outbox intent replaces transaction.on_commit for broker dispatch resilience"]

### Key Entities *(include if feature involves data)*

- **[Entity 1]**: [What it represents, key attributes without implementation]
- **[Entity 2]**: [What it represents, relationships to other entities]

## Failure Timelines & Distributed Lifecycle Invariants *(mandatory)*

<!--
  MANDATORY: For every feature involving background workers, asynchronous jobs, message brokers,
  distributed transactions, or multi-step processing, define concrete failure timelines.
  Simple synchronous features (e.g. pure in-memory calculation) must record a justified exclusion.

  Each timeline requires:
  1. Sequence of Events (trigger and failure point)
  2. Observable Outcome (client/API visible response, status code, error envelope)
  3. Retained State (database rows, outbox intents, durable receipts, idempotency keys)
  4. Recovery Owner (watchdog task, Celery beat reconciler, retry mechanism)
  5. Deadline / Timeout (numerical TTL, time limit)
  6. Nearest Control (negative test proving failure isolation)
-->

### Mandatory Failure Timelines Matrix

| Timeline ID | Trigger & Sequence of Events | Observable Outcome | Retained State | Recovery Owner | Deadline / Timeout | Nearest Control |
|---|---|---|---|---|---|---|
| **TL-01** | **Commit succeeds; publication fails**: Database transaction commits but broker publish raises exception or network drops. | HTTP 202/200 with job ID; polling shows `QUEUED` / pending | Durable outbox/intent record persisted in same DB transaction | Background watchdog / outbox reconciler (`reconcile_*`) | Publication retry within 30s; job deadline 300s | Mock broker exception on publish; prove watchdog drains and executes task |
| **TL-02** | **Row commits; worker dies before acknowledgement**: Worker executes and commits row N receipt, then crashes (SIGKILL, OOM, power loss) before message ACK. | Partial progress queryable; no duplicated row mutations on worker replay | Committed row receipt rows in DB with row number and mutation status | Worker replay reads existing receipts, skips committed row N, resumes N+1 | Worker soft time limit (290s), hard limit (300s) | Injected worker crash after row commit; verify re-execution processes subsequent rows without duplicating row N |
| **TL-03** | **Submission succeeds; response is lost**: Client submits job, server enqueues, but network drops before client receives HTTP response. | Identical retry with same `idempotency_key` returns existing task ID without re-executing | Durable job record keyed by `(owner, branch, operation, idempotency_key)` and payload digest | Idempotent submission handler; mismatching payload returns HTTP 409 conflict | Job retention window (e.g. 72 hours / 259200s) | Resubmit identical payload with same key → HTTP 200/202 with same task ID; resubmit altered payload → HTTP 409 |
| **TL-04** | **Inputs change between task deliveries**: Base entity, global configuration, or rates change while asynchronous task is queued or retrying. | Executed job uses frozen input parameters captured at submission time, not live mutated state | Frozen input payload or snapshot table (`payload` column or snapshot model) | Worker task deserializer reads exclusively from snapshot payload | Task completion | Mutate live configuration while job is queued; assert worker output reflects submission snapshot |
| **TL-05** | **Group or permission changes while work is pending**: Actor permissions revoked or employee group deactivated while job is queued or mid-execution. | Job terminates with `FAILURE`; uncommitted rows abort; no unauthorized mutations committed | Terminal job state with error details; pre-existing committed receipts retained | Per-row or per-step authorization check (`_authorize`) | Next row iteration | Revoke user permission mid-job; assert subsequent rows abort and job finishes as `FAILURE` |
| **TL-06** | **Timeout, cancellation, expiry, and restart occur**: Job exceeds deadline, user requests cancellation, or job passes retention window. | In-flight: marks `CANCELLED` or `TIMED_OUT`; Post-expiry: polling returns HTTP 410 Gone | Job record marked with terminal state; temporary files purged; safe receipts retained for TTL | Watchdog settlements; status reader raises `*JobExpired` (HTTP 410) | Task deadline (300s); Retention TTL (259200s / 72 hours) | Poll expired task (>72h) → assert HTTP 410 Gone, not 200 or 500 |

*Justified Exclusions (if applicable)*: [State "N/A - feature is purely synchronous in-memory logic with no background tasks, async queues, or distributed state" only if strictly true].

## Exact Constants & Response Contracts Inventory *(mandatory)*

<!--
  MANDATORY: Every named policy constant, timeout, TTL, error code, and HTTP status code
  must be explicitly inventoried here before implementation.
  Prohibit unresolved placeholders (TODO, TBD, ???, <placeholder>).
-->

| Parameter / Policy Constant | Exact Value | Unit / Format | Scope / Placement | Verification Oracle / Contract Check |
|---|---|---|---|---|
| `[NAME]_RETENTION_SECONDS` | `259200` | Seconds (72 hours) | Backend model / task service | Polling after 259201s raises HTTP 410 Gone |
| `[NAME]_TIMEOUT_SECONDS` | `300` | Seconds (5 minutes) | Worker soft/hard time limits | Worker watchdog terminates unacknowledged job after 300s |
| `IDEMPOTENCY_KEY_MAX_LENGTH` | `128` | Characters | API request header validation | Keys > 128 chars rejected with HTTP 400 |
| `HTTP_STATUS_PRECONDITION_FAILED` | `400` / `409` | HTTP Status Code | Request validation / Stale context | Missing headers return 400; stale revision returns 409 |
| `HTTP_STATUS_EXPIRED` | `410` | HTTP Status Code | Polling / Status endpoint | Expired job returns HTTP 410 Gone with error envelope |
| `ERROR_ENVELOPE_SCHEMA` | `{"code": str, "detail": str}` | JSON Schema | All 4xx/5xx API responses | Assert exact dictionary shape on all non-2xx responses |


## Success Criteria *(mandatory)*

<!--
  ACTION REQUIRED: Define measurable success criteria.
  These must be technology-agnostic and measurable.
-->

### Measurable Outcomes

- **SC-001**: [Measurable metric, e.g., "Users can complete account creation in under 2 minutes"]
- **SC-002**: [Measurable metric, e.g., "System handles 1000 concurrent users without degradation"]
- **SC-003**: [User satisfaction metric, e.g., "90% of users successfully complete primary task on first attempt"]
- **SC-004**: [Business metric, e.g., "Reduce support tickets related to [X] by 50%"]

## Assumptions

<!--
  ACTION REQUIRED: The content in this section represents placeholders.
  Fill them out with the right assumptions based on reasonable defaults
  chosen when the feature description did not specify certain details.
-->

- [Assumption about target users, e.g., "Users have stable internet connectivity"]
- [Assumption about scope boundaries, e.g., "Mobile support is out of scope for v1"]
- [Assumption about data/environment, e.g., "Existing authentication system will be reused"]
- [Dependency on existing system/service, e.g., "Requires access to the existing user profile API"]

## Admission parity receipt (mandatory)

Run and paste the command output for the eight-parity gate in
`docs/standards/spec-tightness-parity.md` before setting this spec to
`Implementation-Ready`, `Implemented-Unverified` or green:

- [ ] **P1 Status** reconciled across `feature_list.json`, harness, pack doc,
  pack index, `open-blockers.md` and `implementation-status.md`; pass cites its
  receipt id/date.
- [ ] **P2 Requirement IDs** present in spec, source-clause ledger, acceptance
  contract, tasks, enforcement ledger and external canonical `feature.yaml` (or
  recorded as a blocker).
- [ ] **P3 Obligation ↔ evaluator** has no undispositioned `evaluator: null`.
- [ ] **P4 Consumer families** enumerated with entrypoint/worker/writer/artifact;
  HRA/audit workbooks and derived columns are separate rows.
- [ ] **P5 Authority** row exists for every ambiguous derived value.
- [ ] **P6 Field contract** tuple exists for every new/changed field.
- [ ] **P7 Receipt ↔ docs** — no stale "not passed"; blocked evidence names its
  rerun command.
- [ ] **P8 Index freshness** — counts/ranges/links regenerated; no stale README.

## Scenario derivation receipt (mandatory)

Apply the canonical baseline's “Scenario derivation and implementation handoff” section through `docs/harness/knowledge-first-feature-pack-authoring-checklist.md`.

- Record source clauses and current decision/supersession IDs; distinguish derived engineering obligations from user testimony.
- Build source × state × action × consumer obligations using valid behavior, invalid input/boundaries, authority/identity and lifecycle/dependencies; explain N/A exclusions.
- Define expected source completeness, valid empty versus missing/stale/future, time applicability, reset/inheritance dependencies and bounded terminal recovery when relevant.
- Every obligation names exact expected behavior/data, nearest control and minimal wrong implementation. List/search/filter/order/count/pagination/export are separate when independently implemented.
- Keep implementation selectors in plan/pack bindings. Unresolved material choices remain blocking; no zero-bug promise.

## Lint manifest declarations *(additive; mirrors lint-manifest.json)*

Declare the machine-readable values in `lint-manifest.json` (schema
[`spec-lint-manifest/v1`](../../docs/standards/spec-lint.schema.json)) beside
this spec; the tables below are the readable mirror. Run
`python3 scripts/lint_spec.py --spec <dir> --stage ready --format json`.

### Consumer instances

| Instance | Family code (`consumer-matrix.md`) | Entrypoint | Worker / writer | Artifact | Independent | Reviewed exclusion |
|---|---|---|---|---|---|---|
| `[HRA-generic-workbook]` | `HRA` | `[POST /api/.../download/]` | `[apps/.../tasks.py:...]` | `[workbook name]` | `[true/false]` | `[none or reason]` |
| `[HRE-workbook]` | `HRE` | `[route]` | `[writer]` | `[workbook name]` | `[true/false]` | `[none or reason]` |
| `[CBNV-list-export]` | `L` | `[GET /api/.../export/]` | `[services/...]` | `[xlsx]` | `[true/false]` | `[none or reason]` |

### Field contract

One tuple per representation (stored, displayed, imported); units are explicit
even when dimensionless.

| Field | Representation | Type | Units | Mutability | UI post-back | Rendered error oracle |
|---|---|---|---|---|---|---|
| `[field]` | `stored` | `[integer]` | `[days]` | `[read-only]` | `false` | `[n/a]` |
| `[field]` | `displayed` | `[string]` | `[localized label]` | `[read-only-display]` | `false` | `[exact rendered message]` |
| `[field]` | `imported` | `[string]` | `[characters]` | `[read-write]` | `false` | `[n/a]` |

### Failure lenses

| Lens id | Applicable | Rationale | Reviewer | Obligations / reviewed exclusion |
|---|---|---|---|---|
| `transport` | `[true/false]` | `[why]` | `[role]` | `[OB-...]` |
| `temporal` | `[true/false]` | `[why]` | `[role]` | `[OB-...]` |
| `cascade` | `[true/false]` | `[why]` | `[role]` | `[OB-...]` |
| `query` | `[true/false]` | `[why]` | `[role]` | `[OB-...]` |
| `async` | `[true/false]` | `[why]` | `[role]` | `[OB-...]` |

### Authority, source conservation and placeholders

| Declaration | Manifest key | Content |
|---|---|---|
| Authority decisions | `authority.decisions` | `[AL-... / D-...]` |
| Conserved clauses | `sourceConservation.clauseIds` | `[CL-...]` |
| Conserved digests | `sourceConservation.digests` | `[repo-relative path -> sha256]` |
| Scoped placeholders | `placeholders` | `[{artifact, pattern}]` |

- Lint manifest: [`lint-manifest.json`](../../specs/[###-feature-name]/lint-manifest.json)
- Linter policy and commands: [docs/standards/spec-lint.md](../../docs/standards/spec-lint.md)
