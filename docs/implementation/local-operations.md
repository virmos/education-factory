# Local MVC engineering runtime

This runtime is incomplete and not an accepted MVC. It is separate from the
preserved legacy prototype while workflows are migrated. No shared production
deployment or real learner collection is authorized.

```bash
bash scripts/setup.sh
.venv/bin/python scripts/dev_database.py
.venv/bin/python scripts/migrate.py --local
.venv/bin/python scripts/seed_mvc.py
.venv/bin/python -m khtn --local
```

Open `http://127.0.0.1:8872`. Select an explicitly fictional account. KHTN is
assigned two classes, Math is explicitly shared 8A1, the unassigned teacher and
administrator have no learner read grant, and the control teacher belongs to a
separate fictional school. No actor header grants access. The 84 original names
are imported from an isolated temporary instance of the legacy seeder, with two
additional cross-tenant control learners. No existing demo database is modified.

Docker container `education-mvc-postgres-dev` is labeled for this task and binds
PostgreSQL only to loopback port 55439. Data persists in its own named volume.
`scripts/dev_database.py` is repeatable and never deletes existing data. Local
credentials are generated in mode-0600 `.local/database.json`, outside Git and
the static allowlist. Stop only this container with
`docker stop education-mvc-postgres-dev` when desired. Do not prune Docker or
delete unrelated containers/volumes.

Migrations 001–013 run as an explicit owner; request code uses non-owner,
non-BYPASSRLS `khtn_runtime`. `khtn_identity` can read account mappings and manage
opaque sessions but cannot read learner tables. Runtime cannot read sessions.
Every scoped transaction sets transaction-local tenant/actor context and bounded
statement/lock timeouts. Class memberships are checked separately on every read.
Audit permits insert/select only. Shared infrastructure encryption, external
OIDC/MFA, independent assessment and backup/key operations remain unverified.

Run foundation verification:

```bash
.venv/bin/python -m pytest -q tests/unit tests/integration
```

Each integration test creates a uniquely named `khtn_test_*` database and drops
only that database afterward. Missing PostgreSQL is a failing prerequisite, not
a skipped required test. Re-running seed preserves existing rows; it is not a
reset or a substitute for a restore rehearsal. Current migrations reject any
checksum change to an already applied SQL file. Add a new migration to change
schema; never edit an applied migration to hide an incompatibility.

The local restore rehearsal uses the labeled PostgreSQL container, creates a
uniquely named temporary database, streams a custom-format `pg_dump` through
the container's matching PostgreSQL client, restores it, replays the migration
checksum check, compares key business-table counts, and performs a scoped read
through the non-owner runtime and identity roles. The temporary database is
dropped with `FORCE` in a `finally` block; the source database and its volume
are never modified. Save a JSON record when an evidence artifact is needed:

```bash
.venv/bin/python scripts/rehearse_recovery.py --local \
  --output evidence/<codex-run>/recovery-rehearsal.json
```

This proves a disposable local restore only. Acceptance still requires a
deployment-qualified backup/restore, process restart during a live mutation,
and a fresh browser cache/reload route.

Before moving live: obtain approved environment/region, TLS, OIDC client and
provider, scoped account provisioning, privileged MFA policy, secrets/private
storage/backups, operational owner and independent assessment; satisfy exact
purpose/cohort authorization. Production mode requires explicit configuration
and never loads the local synthetic credentials. The legal gate table is
operator-writable only; an empty, expired or mismatched authorization denies
processing. A record/template is not proof of completed legal obligations.

Dependency intake records are kept as fill-only templates: [vendor-intake.json](../../integrations/vendor-intake.json), [deployment-security-intake.json](deployment-security-intake.json), [legal-operational-intake.json](legal-operational-intake.json), and [evaluation-intake.json](evaluation-intake.json). They are all `PENDING_INPUT`; public product pages, textbook availability, synthetic tests, or a blank template do not authorize external writes, real learner processing, training reuse, or study recruitment.

The export workflow now requires a separate durable worker:

```bash
.venv/bin/python -m khtn.worker --local --tenant 4cda9f51-39c6-5667-a911-a20f54875386
```

This explicit tenant is the fictional school only. Production operators must
configure only authorized tenant UUIDs. The worker uses the same non-owner RLS
role and checks the originating user's current action grants and processing
purpose before preparing and again before publishing. No implicit worker
superuser grant exists. Jobs survive app/worker restarts. A 120-second lease and
fencing token prevent a delayed worker from publishing after reassignment.

The class workspace also exposes the result-ingestion path. Choose the
administered assessment and a CSV, inspect the scoped row/error table, enter a
reason for each correction, and save a new preview version. The commit control
appears only when the server revalidation is clean and the teacher confirms the
source was scored. A successful commit reports created/replayed counts and
refreshes the same class evidence/trend views; no client-side result is treated
as committed before the API response. The instructional shortcut scrolls to this
single canonical import surface; it does not open a second importer. A read-only
team lead can see the class attempt list, but the server-provided `can_import`
capability disables the file and preview controls and explains that a teacher
grant is required.
Rendering runs outside a database transaction. Publication and READY state
commit atomically, and downloads still revalidate every approved source.

QUEUED/RUNNING/RETRY jobs appear in the teacher's export history. Internal failures
retry at bounded delays (2–60 seconds), at most five attempts. A lost final lease
becomes FAILED. Invalidated sources or revoked authorization become BLOCKED and
produce no file. Resolve the cause and submit a newly reviewed selection; do not
change a blocked job's original payload. Operator logs contain IDs/error codes,
not source text or tokens. Historical approved files may become unavailable
following a correction; regenerate from newly approved comments. Stored export
profiles remain internal examples until a named school/vendor approves one.

Experimental trained inference is opt-in and loopback-only. Install its pinned
CPU dependencies with `.local/tooling/bin/uv sync --locked --extra ml`. Ordinary
`--local` starts with manual concept choice. After generating the explicitly
unreviewed development dataset and training, the local deployment record selects
seed 17 in `.local/inference/deployment.json`; its secret token is mode 0600.

```bash
.venv/bin/python -m ml.serve --checkpoint .local/models/experimental-relevance-v1/seed-17 --experimental --token-file .local/inference/token
.venv/bin/python -m khtn --local --with-inference
```

Both run on loopback, app 8872 and ranker 8873. Save a fictional observation, open
its review form and request concept suggestions. The model can rank the eight
configured concepts or abstain. It cannot select a direction, confirm evidence
or approve a comment. A missing model, invalid provenance/output, busy service
or 1.5-second timeout returns visibly manual choice. The app rechecks current
scope and evidence after inference and records content-free mode/checkpoint/
latency audit. The service permits one inference at a time and no remote model
code; checkpoints load from local safetensors after hash verification.

This is experimental integration only: generated training-only records, no
independent labels, no held-out performance or rights-verified book corpus, no
production model promotion. Preserve every seed/checkpoint. Do not select the
best apparent test run or represent decreasing training loss as useful learning.

Production startup is a separate fail-closed path. It requires `ml/serve.py`
with `--release <operator-promoted-registry.json>` and a policy whose status is
`PROMOTED_MARGIN_POLICY` or `PROMOTED_CONFORMAL_POLICY`; the registry binds the
exact checkpoint, manifest and policy hashes and carries the independently
verified acceptance record with a present, hash-matching dossier. Development-
only policies and candidate manifests are rejected. No such registry exists in
this workspace, so the current checkpoints must remain `--experimental` and
manual teacher confirmation stays authoritative.

Candidate and follow-up workflow

The class workspace can open a learner profile and start “Đối chiếu ứng viên
tiền đề”. The API records a candidate run with the selected class, assessment,
learner, graph snapshot, lookback policy and evidence revision fingerprint. It
walks only published graph edges (three edges maximum), counts distinct
`source_event_id` values, and reports `INSUFFICIENT`, `PRELIMINARY`,
`CORROBORATED` or `CONFLICTED`. Positive-only evidence is deliberately
insufficient. A teacher must explicitly select, dismiss or abstain; no candidate
decision is inferred from a rank or badge.

Selecting a candidate creates an immutable, candidate-specific check. Its
server-enforced lifecycle is `DRAFT → APPROVED → ADMINISTERED → REVIEWED`.
Administration requires a per-learner attendance state. Present learners need
one teacher outcome for every item; absent or unadministered learners cannot
receive an item result. A reviewed check can be explicitly marked as supporting
the candidate, after which a separate `TARGETED_PRACTICE` template may be
created. The exit ticket is accepted only after administration and is forced to
`NEUTRAL` for absent learners. All mutations use idempotency keys and expected
versions; correction of a linked evidence revision marks the returned task
stale while preserving its historical membership and contribution.

Example API sequence (synthetic fixture only):

```text
POST /api/v1/candidate-runs
POST /api/v1/candidate-runs/{run}/candidates/{candidate}/decision
POST /api/v1/instructional-checks
POST /api/v1/instructional-checks/{check}/approve
POST /api/v1/instructional-checks/{check}/administer
POST /api/v1/instructional-checks/{check}/review
POST /api/v1/instructional-checks/{check}/support
POST /api/v1/instructional-checks/{check}/exit
```

`tests/integration/test_instructional_workflows.py` exercises the complete
state machine, stale/unpublished and positive-only boundaries, missing results,
support gating, and duplicate exit replay. These fixtures do not constitute
curriculum review, field study, legal approval or MVC acceptance.

Vendor outbox and receipt readback

The only adapter available in local mode is the explicit
`local-synthetic-receiver`. It writes a JSON receipt under
`.local/vendor-receipts/`, reads that receipt back, compares the request hash,
destination hash and accepted/rejected row counts, and only then marks the
durable delivery `RECEIVED`. Lease fencing and bounded retries handle a worker
restart or a mismatched receipt. The worker can process one vendor row after
the export queue with:

```bash
.venv/bin/python -m khtn.worker --local --vendor --once \
  --tenant 4cda9f51-39c6-5667-a911-a20f54875386
```

The API accepts only the synthetic connection in this environment:
`POST /api/v1/vendor-connections`, then `POST /api/v1/vendor-deliveries` with a
READY export and that connection ID. `GET /api/v1/vendor-deliveries/{id}`
returns the state, event history and readback path. A production or sandbox
vendor adapter, supported interface, destination account, receipt evidence
and school authorization are still required for A3; this loopback path is
development evidence only.

External identifiers can be prepared explicitly through
`/api/v1/vendor-connections/{id}/mappings`. Each mapping records entity type,
internal UUID, external ID and validity dates. The endpoint checks the caller's
class/learner scope and never performs fuzzy name matching. The synthetic
delivery keeps the internal export identifier as a fallback until a school
vendor supplies the authoritative mapping; production delivery must require a
current mapping and an approved secret-manager reference.

Study analysis preparation

The frozen study template is [study-protocol-template.md](study-protocol-template.md).
The guarded analyzer accepts de-identified JSON for the instructional (A2) or
paired teacher-time (A6) design, retains incomplete/abandoned denominators and
prints the estimate and uncertainty. It marks the result descriptive unless
the input explicitly carries `data_kind=AUTHORIZED_REAL_STUDY`; the flag is
not proof and must be backed by the restricted protocol, approvals and raw
records.

```bash
.venv/bin/python scripts/analyze_study.py --kind instructional --input /secure/a2-results.json
.venv/bin/python scripts/analyze_study.py --kind teacher-time --input /secure/a6-times.json
```

`--require-authorized` is available for a release job and exits nonzero for a
fixture or unclassified file. No real participant data is stored in this
repository and no A2/A6 outcome is asserted by the local examples.


Approved-check worksheet downloads are available through
`GET /api/v1/instructional-checks/{id}/worksheet?version={current_version}&audience=student`
and the separate `audience=teacher` variant. They are scoped, read-only HTML
attachments. The version is required and the default audience is student.
`X-Artifact-SHA256` identifies the returned bytes; content/template hashes are
embedded in the HTML. The application service reads the check's pinned snapshot
and validates current source revisions before rendering outside the transaction.
These small deterministic materials do not use the export worker.

### Teacher/model response compatibility

The teacher adapter accepts the serving response's optional `catalog_id` and
`catalog_sha256` fields. Both must match the configured `model_catalog_id` and
`model_catalog_hash`; a deployment without a catalog accepts only absent/null
catalog identity. A non-null catalog requires both an ID and a lowercase SHA-256.
Local inference loads the pair from the explicit deployment record. Unknown
response fields and mismatched model/content/catalog identities still fall back
to manual selection.

`rehearse_teacher_ai_browser.py --local --evidence-dir UNIQUE_DIRECTORY` owns
separate loopback app/model processes, runs the pinned trained checkpoint through
the teacher form, terminates its own model process, checks manual fallback, and
restarts the same model to check recovery. It does not interrupt the main demo
or promote the model. E10 now routes this actual outage/recovery rehearsal in
place of the older script that only exercised a runtime configured without a
model. The fixture may legitimately abstain; assertions require explicit
abstention and unchanged teacher authority in that case, never a forced label.
