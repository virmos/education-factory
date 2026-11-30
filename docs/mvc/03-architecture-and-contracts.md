# Architecture, storage, and API contracts

**Status:** proposed for implementation. Paths and endpoints below are target artifacts unless explicitly identified as existing. Responsibility defaults to the engineer implementing the named module, with acceptance owned jointly by the technical lead and the named checks.

> Current implementation note (5 September): export contracts and use cases live
> in `src/khtn/application/exports.py`, shared by HTTP handlers and the worker.
> This realizes the intended transport-independent boundary without changing the
> approval, source-validity or publication contract. See the current supervisor
> review for implementation evidence; the target architecture below remains the
> acceptance design.

## ADR MVC-02: deploy a modular application with trained AI and vendor integration

**Status:** proposed; supersedes MVC-01's local-only runtime choice after the user made all six capabilities/evidence mandatory. See [document 08](08-mandatory-mvc-capabilities.md).

**Question:** which deployable architecture supports actual trained inference, authorized vendor exchange, reliable teacher decisions and verifiable school operations?

| Force | Implication |
| --- | --- |
| Learner-specific claims and approvals must remain correct | Explicit scoped contracts, immutable evidence and deterministic claim compilation |
| Real cohort/vendor work requires production security | Real identity, PostgreSQL policies, private storage, TLS, secrets and operational controls before live use |
| Trained inference and vendor calls can fail or take time | Bounded inference adapter, durable outbox/jobs, explicit retry/reconciliation and manual fallback |
| Customer benefit needs actual outcome evidence | Stable versioned product, measurement data and authorized study deployment |
| Team/scope are still small | Modular monolith and one worker; avoid unnecessary microservices or Kubernetes |

**Decision:** retain Python/FastAPI/Pydantic and the current visual system with modular JavaScript. Use PostgreSQL as the acceptance database, real OIDC-compatible identity, private artifact/model storage and managed secrets/keys. Add a trained concept-relevance inference boundary and one school-selected vendor adapter. Use durable jobs/outbox for vendor delivery and any slow inference/batch processing. Keep deterministic domain commands bounded/synchronous and all external calls outside database transactions.

| Alternative | Decision | Consequence |
| --- | --- | --- |
| Existing server/global state | Reject | Known scope/approval defects and insufficient runtime security |
| SQLite and fictional identities as final MVC | Reject | Useful for developer fixtures; cannot meet the expanded deployment/field-validation requirement |
| Full frontend rewrite plus distributed services | Defer | Adds complexity without a demonstrated need; retain current UI assets and explicit module contracts |
| Production modular monolith + worker + bounded inference/vendor adapters | Choose | Actual acceptance surfaces with limited operational complexity and replaceable integrations |

Positive consequences: one domain authority, real identity/data controls, auditable training/deployment, resilient vendor exchange and reproducible outcome evaluation. Negative consequences: more infrastructure and specialist work, vendor access dependency, training/data costs, security/legal verification and a longer field-validation schedule.

**Reversal/cost:** database/schema migration is now required, not optional. Isolate vendor mapping and model serving so either can be replaced with contract/evaluation reruns; preserve evidence, approvals and receipts. Manual/deterministic fallback maintains safe operation during an outage but does not satisfy A1/A3 acceptance. Revisit module/service splits only for measured load, independent release or isolation needs. Owner: technical lead, with T02/T03/T18–T25 and E14–E17 verification.

## System and trust boundaries

```mermaid
flowchart LR
  T[Teacher browser] --> A[Typed API and real scoped principal]
  ID[Identity provider] --> A
  A --> D[Domain services and authorization gate]
  D --> DB[(PostgreSQL: evidence, claims, audit, jobs)]
  D --> C[Published curriculum and reviewed content]
  D --> M[Trained concept model: bounded inference]
  D --> R[Deterministic claim compiler and renderer]
  DB --> W[Worker and integration outbox]
  W --> V[Authorized vendor adapter]
  V --> S[Vendor supported interface and readback]
  W --> O[Private artifact and model storage]
  D --> E[Redacted telemetry and study metrics]
```


Trust rules: browser identifiers and imported content are untrusted; principal and allowed scope are resolved server-side; published content is reviewed input, never model authority; only current approved assertions feed claims; export is another protected read, not a bypass; model output is untrusted; operational telemetry excludes observation/learner text.

## Target repository structure

```text
server.py                    # compatibility launch shim only
pyproject.toml + lockfile     # pinned Python runtime dependencies and dev tools
src/khtn/
  main.py                    # app factory, static allowlist, bounded configuration
  api/                       # request/response schemas and thin routers
  domain/
    scope.py                 # principal, membership and policy
    imports.py               # validation, preview revision, result identity
    evidence.py              # review, assertion revisions, supersession
    trends.py                # canonical class-result projection
    collaboration.py         # groups, assignment and handoff
    curriculum.py            # reviewed snapshots and paths
    instruction.py           # hypotheses, checks, activities, results
    claims.py                # predicates, comparability and clause compilation
    exports.py               # scoped approved revision selection and manifests
  persistence/               # PostgreSQL repositories, scoped transactions and migrations
  rendering/                 # canonical comment, worksheet/key, CSV/XLSX renderers
  ai/                        # trained concept ranker, model registry client; no domain writes
  integrations/              # vendor contracts, ID mapping, outbox/reconciliation
  governance/                # purpose/cohort/version authorization gate
  worker.py                  # leased jobs and duplicate-safe publication
  telemetry.py               # content-free events and audit helpers
web/
  api.js, state.js, routes.js # request client and explicit query keys
  views/                     # class, student, review, assignments, comments, exports
  components/                # evidence drawer, clause editor, result grid, dialog
ml/                          # dataset/model cards, training/evaluation and split manifests
infra/                       # deployment, identity, secrets and backup configuration
studies/                     # protocol and analysis code; no raw learner data in Git
demo/mvc-v1/                 # synthetic manifest, content, source files and independent oracles
tests/{unit,contracts,integration,e2e,evals}/
scripts/                    # seed, migration, verification, rehearsal and restore tools
docs/general_harness/harness.md
feature_list.json           # requirement/fixture/check routing
```

Move incrementally: first extract existing logic with characterization cases, then enforce the new contracts. Keep one canonical renderer for screen, print and export. Remove old endpoints after the frontend and contracts move together; do not leave a permissive legacy approval/export route available.

## Bounded contexts and dependency direction

| Context / owner | Model and language | Upstream relationship | Downstream relationship / translation |
| --- | --- | --- | --- |
| Scope / backend | Principal, tenant, class membership, sharing grant | Identity adapter via an anti-corruption layer translating session subject into internal principal | All school-data contexts conform to shared scope policy; they cannot invent actors |
| Capture / backend | Preview, source row, assessment attempt, supplied outcome | Scope and published assessment contracts; conformist | Evidence is downstream customer; adapter translates profile codes into only the predeclared assertions |
| Evidence / backend | Reviewed assertion, revision, provenance | Capture and teacher review; customer/supplier relationship | Trends, instruction, claims consume immutable assertion references; no reverse dependency |
| Curriculum / curriculum specialist + backend | Published node/edge/template/rubric version | Human review and authorized source metadata | Capture and instruction conform to published versions; curriculum has no dependency on learners |
| Collaboration / frontend + backend | Group snapshot, assignment, acknowledgment | Scope and trends as suppliers | Instruction consumes selected member snapshot; teacher response creates evidence through evidence service |
| Instruction / backend + curriculum specialist | Candidate, check, administered attempt, teacher result | Evidence and curriculum suppliers; explicit adapter converts assertions into candidate reasons | New reviewed results are submitted to evidence through its contract; no direct ledger writes |
| Reporting / backend + administrator reviewer | Typed clause, approved comment revision, export manifest | Evidence and teacher-selected next steps as suppliers | UI and export conform to canonical rendered revision; they cannot alter meaning |
| Model assistance / ML engineer | Observation/concept relevance, trained checkpoint, suggestion feedback | Reviewed content and rights-cleared dataset as suppliers; adapter translates model scores into candidate suggestions | Capture consumes suggestions as untrusted drafts; model has no evidence/approval write authority |
| Vendor integration / integration engineer | External IDs, contract version, delivery attempt and receipt | Scoped approved export/domain outbox as supplier | Vendor uses an anti-corruption layer; destination readback translated into reconciliation state, never into invented learner evidence |
| Governance / legal owner + backend | Authorized purpose, deployment, cohort, recipient and expiry | School/legal decisions and control evidence as suppliers | Domain/inference/integration conform to an enforced gate; policy text cannot bypass checks |
| Telemetry/audit / technical lead | Action, result, elapsed time, scope, revision IDs | Domain events in the transaction; conformist consumer | Evaluation/operations read summaries; telemetry never changes evidence or decisions |

No domain module imports API handlers or browser/model code. Avoid circular imports between instruction and evidence by defining a small result-to-evidence command contract, owned by evidence and called within the same transaction.

## Data model: implementable minimum

Use internal UUIDs for new records; migrate existing text IDs as stable legacy identifiers if fixtures need them. Every school-owned row has `tenant_id`; every cross-table school reference includes tenant in the foreign key. A global curriculum snapshot may be shared read-only; school-specific content overrides carry tenant ownership.

| Table/group | Essential columns and invariants |
| --- | --- |
| `tenants`, `users`, `classes`, `students`, `enrollments` | Unique student external ID within tenant; enrollment has school-year/class and valid interval; do not overload ID with current class. No implicit teacher access from role label alone |
| `teaching_memberships`, `sharing_grants` | User, tenant, class, subject, start/end, permitted actions and cross-subject scope; grant changes invalidate scoped caches |
| `assessment_versions`, `question_versions`, `assessment_attempts` | Immutable assessment/question/rubric version; class, administered time and teacher-scoring contract. Retest creates a new attempt |
| `import_previews`, `import_row_revisions` | Tenant, attempt, profile/parser version, source SHA-256, canonical row hash, preview version, state, errors/warnings, counts, expiry; corrections retain old/new value and reason |
| `result_keys`, `result_revisions` | Logical key `(tenant, attempt, student, question, criterion)`; immutable revised outcome/answer/unit/source; one explicit current revision per key; no duplicate “new evidence” from reupload |
| `evidence_events`, `evidence_revisions`, `evidence_assertions` | Student/class-at-observation, actual `observed_at`, captured/approved times, source event identity, author/reviewer, text revision, status; assertion has concept, direction, predicate/rubric code, task family, conditions and reviewed flag |
| `evidence_dependencies` | Derived object/revision → evidence assertion/revision; used for stale marking and audit after correction, deletion or revocation |
| `curriculum_snapshots`, `nodes`, `edges`, `content_reviews` | Published snapshot hash, stable concept codes, subject/grade/source pointer, directed prerequisite edge, rationale, reviewer(s), published time; node and edge must both be published in that snapshot |
| `groups`, `group_members`, `assignments` | Source scope/query hash, explicit learner snapshot, owning/assigned user, due time, purpose and state. Membership is not recomputed silently after approval |
| `hypothesis_runs`, `hypothesis_candidates`, `hypothesis_evidence` | Student, target, evidence cutoff, graph/algorithm versions, role of each assertion, reason codes, band and teacher decision. “Missing check” references content, not a fake evidence event |
| `check_attempts`, `check_items`, `item_reviews` | Selected candidate/group, purpose, template and item versions, parameters/hash, state/version, approved/administered times; response, teacher outcome, condition/assistance and reviewer per item |
| `intervention_attempts`, `exit_tickets` | Learner/group target, purpose, selected template, owner, version, lifecycle; item-level follow-up refs; no default improvement value |
| `comment_revisions`, `comment_clauses` | Student, class context, reporting window, typed clauses, rendered canonical text/hash, evidence fingerprint, status/version, reviewer and approval time |
| `export_profiles`, `export_manifests`, `export_manifest_rows` | Profile fields/length/encoding/version; requested scope; exact approved comment revisions; exclusions, validation, SHA-256, actor/time; downloadable artifact state |
| `model_versions`, `suggestion_runs`, `training_manifests` | Artifact/checkpoint/dataset/split hashes, release status, approved purpose, candidate IDs, execution mode, latency and teacher feedback; no raw training/learner text in ordinary logs |
| `vendor_connections`, `vendor_id_mappings`, `outbox`, `delivery_attempts` | Tenant/vendor contract and credential reference, scoped external IDs, approved revision/payload hash, retry state, receipt and destination readback; unique external operation identity |
| `authorization_gates`, `obligation_records`, `study_protocols` | Versioned approved purposes/cohort/deployment/recipients/expiry and evidence references; raw study data stays restricted outside source control |
| `idempotency_records`, `audit_events`, `product_events` | Unique actor/tenant/operation/key with payload hash and saved response; audit transition plus request ID in same transaction; metrics contain no learner prose |

Separate lifecycle metadata from immutable payloads. Correcting an approved event creates a replacement revision and marks the old revision superseded; it must not overwrite its text, assertions, observed time or approval. The old version remains inspectable within retention/access policy. Latest/current status is not inferred from timestamp ties.

Illustrative PostgreSQL-compatible constraints for result identity (use UUID-typed internal identifiers in the full migration):

```sql
CREATE TABLE result_keys (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  attempt_id TEXT NOT NULL,
  student_id TEXT NOT NULL,
  question_id TEXT NOT NULL,
  criterion_id TEXT NOT NULL,
  current_revision_id TEXT,
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, attempt_id, student_id, question_id, criterion_id),
  FOREIGN KEY (tenant_id, student_id) REFERENCES students(tenant_id, id)
  -- Add analogous composite FKs for attempt and question/version scope.
);
```

Referenced parents must first have the corresponding composite primary/unique keys. A separate parent-scoped revision table stores payloads; service checks and composite constraints ensure `current_revision_id` belongs to the same logical key. Define the complete migration, including that ownership constraint, before enabling writes. SQL above illustrates identity, not a ready-to-run full migration.

## Transactions, retries, and concurrency

For PostgreSQL writes, start a short transaction with validated transaction-local tenant scope. Use row locks for mutable attempt/current-pointer records and unique constraints for logical identity/idempotency. Configure statement/lock timeouts; return a controlled retryable error on transient conflict. No network/model/large rendering call runs while holding a transaction. API/UI/worker retries reuse the original idempotency key; retry the whole transaction after serialization/deadlock failures when appropriate, never a partially applied command.

Every mutation follows this order:

1. Parse and validate bounded request; resolve session principal; authorize full referenced scope.
2. Begin transaction; claim the unique `(tenant, actor, operation, idempotency_key)` record with a conflict-safe insert, then lock/read it. Concurrent identical requests serialize on that identity; the loser replays the committed result or retries after rollback, rather than executing a second mutation.
3. Same key + same canonical payload hash returns the saved response. Same key + different payload returns `409 IDEMPOTENCY_CONFLICT`.
4. Read current state and version; require expected version and legal transition. Check all source/evidence fingerprints are still current.
5. Write data, current-pointer changes, dependent stale markers, audit, and idempotency result atomically. Commit once.
6. Return resource ID, actual state/version, request ID and result counts. Lost response does not mean a second write.

For optimistic transitions use an update such as `... WHERE tenant_id=? AND id=? AND state=? AND version=?`; require exactly one affected row. Zero rows is a conflict or scoped not-found response, never success. Repeated approvals with the original key replay the original response; a fresh contradictory command gets a conflict.

Imports validate the whole source and assemble a bounded staging preview before the write transaction. Commit rechecks assessment/profile/membership versions and current-result conflicts. New content for an existing logical result uses an explicit correction command with reason; ordinary import cannot silently overwrite it. Rollback after publication is supersession/revocation with dependency invalidation, not deletion of history.

## API conventions

Prefix target routes with `/api/v1`. Datetimes are timezone-aware RFC 3339, persisted in UTC. Reporting dates are interpreted in the configured school timezone (`Asia/Ho_Chi_Minh` for fixtures) as a half-open interval from local start-of-day through day after `period_end`; SQL filters compare normalized instants, not arbitrary date strings.

Reject unknown enum values, unsupported fields, impossible dates, oversized strings and foreign references. Suggested initial bounds: 5 MiB CSV/XLSX input, 10,000 result rows, 500-character observation, 100 learners per batch, and 1–3 selected concepts. Tune only from measured inputs. Reject macro files, formulas in scored-input fields, encrypted workbooks, ZIP expansion beyond 50 MiB or supported-cell limits, and ambiguous sheet/header matches. Never execute workbook content or infer scores from cached formula values.

Error body:

```json
{
  "error": {
    "code": "PREVIEW_HAS_ERRORS",
    "message": "Sửa 1 dòng lỗi trước khi xác nhận.",
    "request_id": "request-uuid",
    "fields": [{"row": 12, "field": "recorded_unit", "code": "UNIT_NOT_ALLOWED"}],
    "retryable": false
  }
}
```

Use 401 for no session, 403 for denied actions where resource existence is public to that user, consistent 404 for inaccessible entity lookup, 409 for state/version/idempotency conflicts, 413 for size limits, 422 for supported-schema semantic validation errors, and 503 for temporary capacity/unavailable dependencies. Log internal error details under request ID, not in the user response.

| Target route | Request essentials | Response / hard invariant |
| --- | --- | --- |
| `GET /session` | Session cookie | Server-resolved principal, allowed classes/actions, explicit synthetic mode |
| `GET /classes/{id}/students` | Search, cursor, school year | Scoped paginated roster, no global latest student state |
| `POST /imports/results/previews` | File, attempt ID, profile version | Preview/version/hash, valid/error/warning/missing counts; no result writes |
| `POST /imports/results/previews/{id}/revisions` | Expected version, corrections + reason | New immutable preview; revalidation of complete file |
| `POST /imports/results/previews/{id}/commit` | Version/hash, confirmation, idempotency header | 164 new or replayed records, zero unresolved errors; exact reconciliation |
| `GET /classes/{id}/concept-trends` | Attempt IDs, period, concept | Distinct learners, observed/missing/eligible counts, result cells, query hash |
| `POST /groups` / `POST /assignments` | Query fingerprint, explicit members, owner, due time, purpose | Persisted snapshot; authorize every member and assignee |
| `POST /assignments/{id}/decision` | Accept/decline, expected version, reason | In-app handoff state and audit; no implicit communication externally |
| `POST /evidence` | Student, observed time, text, suggested assertions | Saved NEEDS_REVIEW or QUARANTINED item; no downstream availability |
| `GET /evidence?status=...` / `GET /evidence/{id}` | Scope/filter/version | Durable inbox and full allowed provenance |
| `POST /evidence/{id}/approve` / `/revisions` | Assertion controls, expected version, redaction/correction | Approved immutable payload or replacement; dependent outputs become stale |
| `GET /students/{id}/timeline` | Period, cursor | Only this student and allowed scope; review items through separate inbox |
| `POST /hypotheses` | Student, target, evidence cutoff, graph version | Versioned candidates and reason codes, including explicit abstention |
| `POST /checks` / `/{id}/approve` / `/{id}/administer` | Candidate or exploratory group, template/version, expected state/version | State-controlled check attempt; complete rendered content |
| `POST /checks/{id}/results` / `/decision` | Per-item teacher review; separate candidate decision | Linked evidence; supported requires sufficient reviewed matching items |
| `POST /interventions` / `/{id}/approve` / `/{id}/administer` / `/{id}/exit-tickets` | Purpose, content version, learner/group attempts, per-item results | No skipped administration, no default outcome, one result per reviewed attempt/item |
| `POST /comments/batches` | Class, period, selected learners | Row-level ready/insufficient results with IDs; no global hardcoded Minh |
| `POST /comments/{id}/revisions` / `/approve` | Structured clauses, expected version, rendered hash | Canonical validated meaning bound to approval; arbitrary text rejected |
| `POST /concept-suggestions` | Student/observation scope, approved purpose and content version | Actual trained checkpoint run, bounded candidate IDs and abstention; no evidence approval |
| `POST /integrations/{id}/deliveries` / `GET /deliveries/{id}` | Explicit approved export manifest, authorized destination and operation key | Durable delivery state and real receipt/readback; ambiguous remote commit requires reconciliation |
| `GET /jobs/{id}` | Authorized job ID | Scoped status, safe error and result reference; no raw secret/data payload |
| `POST /exports` | Profile, class, period, exact comment revisions | Immutable selection, current approvals, validation and manifest ID |
| `GET /exports/{id}/download?format=...` | Authorized manifest | Recheck revocation/staleness/access before download; matching CSV/XLSX rows |

Keep sub-second deterministic commands synchronous. Implement a durable worker/outbox now for required vendor delivery and slow/batch model work. Lease jobs with `FOR UPDATE SKIP LOCKED` in a short transaction, commit, perform remote work, then recheck scope/source freshness and publish idempotently. A small model suggestion may use a bounded direct request with timeout/manual fallback. Avoid polling fanout: one scoped job-status poll with backoff is sufficient at this scale. Streaming is unnecessary until latency/use patterns justify it. See documents 07 and 08 for recovery and ambiguous vendor-write handling.

## Frontend state contract

Use keys such as `student:{tenant}:{student_id}:{period}` and `trend:{tenant}:{class}:{attempt}:{concept}`. Separate selected entity IDs from fetched resource payloads. Abort obsolete requests or discard a response whose key no longer matches the active selection. An open modal includes immutable target IDs and expected version; switching profiles clears stale controls. After mutation, refetch that resource and affected views, not a misleading universal “latest” record.

Persist navigation identifiers only. Clear caches on session/role change. Pending review is server-persisted. Source chips use a protected evidence detail route; loaded evidence must belong to the clause's learner and scope. No placeholder percentages or completion badges survive an empty response.

## Architecture fitness functions

| Property | Metric / rule | Measurement and cadence | Failure response / proposed check path |
| --- | --- | --- | --- |
| Dependency direction | Domain imports no API, UI or provider module | Static import check each change | Block merge; `tests/unit/test_boundaries.py` |
| Contract compatibility | All current frontend payloads conform; no legacy permissive routes | OpenAPI/schema tests on every API change | Update API + client + fixtures together; `tests/contracts/` |
| Student and class scope | Zero foreign learner/tenant references across read/write/export cases | API negatives + browser rapid-switch case each release | Block demo; `tests/integration/test_scope.py`, E03 |
| Approval integrity | Every exported clause matches current approved payload/hash and evidence revisions | Generated export manifest audit every export, regression each change | Reject/stale output; E06–E08 |
| Import identity | Repeat or changed-content conflict creates zero duplicate logical results | Concurrent/retry fixtures each import change | Rollback/block; `tests/integration/test_import_transactions.py` |
| Latency budget | P95 ordinary requests <1 s local, UI action <3 s; 100-comment batch <5 s; 100-row export <10 s | Declared machine + warm/cold timing each release | Profile or cap work; T16/T17; thresholds are targets |
| Failure isolation | Model outage preserves manual input; vendor outage preserves approved state and exposes pending delivery | Timeout/offline/invalid-schema/remote-commit ambiguity tests each model/connector release | Labeled fallback/reconciliation; E10/E14/E16; required capabilities cannot be marked accepted while unverified |
| Recovery | Fresh scenario restored and replayed with identical business counts in <2 min | Synthetic restore rehearsal each candidate release | Block rehearsal release; E11 |

PostgreSQL/real identity/vendor/model gates are required at MVC acceptance, including E14–E19 in document 06. The production server choice is supported by Python's warning that `http.server` offers only basic security checks and is not intended for production. This supports replacing the current server for the required MVC deployment; it does not establish security of the replacement. [Python documentation](https://docs.python.org/3/library/http.server.html).
