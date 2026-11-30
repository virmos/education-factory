# Teacher library: implementation and operating record

Status: in progress, 7 September 2026. This is a working first slice, not full Phase 1 acceptance or a hosted deployment. [ADR 0002](../adr/0002-teacher-library-saas.md) contains forces, alternatives, boundaries and provisional capacity targets. Current bounded run: `evidence/codex-library-20260907-14-burst/run.json`.

## Current implementation

`/library.html` extends the current FastAPI app, linked from the class workspace. The existing OIDC/session/CSRF boundary remains authoritative. Migrations 015–022 add document identities, immutable content versions, passages, private/school/explicit-teacher sharing, presets, question revisions, retention tombstones, object handoff state, provider accounting/admission and library-specific kinds in the existing fenced job table. Class IDs are optional for library jobs; existing export workers claim EXPORT only.

Uploads use bounded JSON/base64 (25 MiB file,35 MB body), with ~33% encoding overhead and transient copies. PostgreSQL remains the default transactional original store. An optional S3-compatible backend now uses committed staging intents and independently verified immutable remote copies; extraction workers release staging bytes only after exact remote readback. The API stays stateless and authorized downloads remain proxied through it. Direct upload admission is still unimplemented. The adapter and local object-service/paired-restore rehearsal exist; hosted bucket durability, encryption, retention and capacity remain operator qualification work. See the object handoff section below.

Extraction uses `bubblewrap`, private filesystem/network namespaces, no inherited credentials, CPU/memory/file/FD limits and a 50-second wall deadline. The sandbox sees system runtime libraries and one parser file, not host home/configuration. PDF extraction uses Poppler. Any empty PDF page produces OCR_REQUIRED, including mixed scans; teachers must OCR and replace the file. This is conservative and also flags intentionally blank pages. DOCX enforces ZIP expansion/entry limits, rejects encryption/macros/DTD/entity XML and extracts headings/paragraphs. TXT requires UTF-8. Stable PDF positions are 1-based physical PDF pages; printed page is explicitly unknown. DOCX/TXT have paragraph/offset anchors, never invented page numbers. Preview is paginated and citation lookup resolves the correct batch.

Selection pins document/version and optional PDF page range, heading or passage IDs. Library search now ranks in the PostgreSQL full-text index after checking each selected source and range; it returns at most20 passages. The local generation baseline still uses token overlap within at most5,000 authorized selected passages. Embedding adapters remain unfinished. No global/private text cache is used; responses are no-store and session changes clear browser selections/results.

Local generation supports exact source reconstruction and conservative matching. External generation now requests general questions and semantic mappings, then uses a separate batched source-support assessment plus deterministic citation/format checks. Grade, language, difficulty and cognitive depth are included in generation and assessment, but their educational quality still needs real-model evaluation. Settings and model/prompt/verifier versions are retained. The fixed HTTPS contract is exercised through an owned deterministic provider fixture; no actual provider account has been qualified; the native Responses adapter is implemented and fixture-tested. See the general workflow and evaluation gate below.

Question editing creates a new draft revision, clears approval and mapping confirmation, and revalidates. Confirming a source and approving are separate commands. Regeneration creates a new one-item job and preserves the old draft. Teacher/AI additions are labeled separately. Sources are never automatically admitted to training or any shared model.

## Lifecycle and permission semantics

All application reads/mutations are tenant-scoped through RLS and active-teacher checks. Owner is required for document mutation. Private is default; sharing must name school or active same-school teachers. Jobs check current permissions at preparation and publication, with document locks during publication. Permission revocation hides linked question content as well as citation passages. Replacement preserves old versions/citations but marks linked questions stale; old citations are never pointed at new bytes. Approval requires current active source versions. Archiving disables new retrieval/generation and stales linked questions; authorized historical inspection remains available.

Deletion removes active original references/staging bytes, passages and source-derived question/revision content in the same transaction; remote objects enter a durable cleanup outbox; it cancels related jobs and removes their source-bearing payloads. Non-content tombstones/version hashes and audit records remain. No embedding store or distributed cache currently exists. Backup deletion is not immediate: proposed hosted policy is encrypted daily backups retained30days, with a restricted deletion ledger reapplied before any restored database can serve traffic. Local restore-after-deletion is now exercised with an actual PostgreSQL backup and trusted ledger replay (see below). Hosted retention enforcement and independent ledger durability remain unfinished. Shared source deletion also removes corresponding derived question text for other teachers.

Queues persist in PostgreSQL, use120-second leases and fencing, bounded five attempts, cancellation and explicit terminal states. Dedicated extraction/generation/mapping processes cycle configured tenants one job per tenant per round. Admission serializes per-tenant pending/storage/day limits; all daily job and token boundaries use the UTC calendar day, independent of the database session timezone. External jobs reserve a conservative760k token envelope covering five attempts with at most two model calls/attempt (64k request bytes and12k reported output tokens/call); actual successful usage is recorded. Per-call retry/failure usage, configured rate estimates and shared provider admission are now persisted (see below). Invoice reconciliation and a complete alert dashboard still need work. `/api/v1/library/usage` exposes content-free daily counts, queue age, historical queue-wait p95, processing p95 and tokens; `/api/v1/library/jobs/{id}` exposes the authorized job's content-free metrics for exact queue-wait reconciliation. Administrators see school totals, teachers their own jobs.

## Local running and verification

Install/check `bwrap`, `pdfinfo`, `pdftotext`, and the locked Python environment. Migration role only:

```bash
.venv/bin/python scripts/migrate.py --local
.venv/bin/python -m khtn --local
.venv/bin/python -m khtn.library.worker --local --tenant SCHOOL_UUID --kind extract
.venv/bin/python -m khtn.library.worker --local --tenant SCHOOL_UUID --kind generate
.venv/bin/python -m khtn.library.worker --local --tenant SCHOOL_UUID --kind map
```

Use only an explicitly configured tenant list. Do not run migrations against a shared environment without its approved deployment context. Current development validation owns disposable databases, not the existing demo tenant.

```bash
.venv/bin/python scripts/verify_mvc.py --mode local --environment isolated-local-synthetic --run-id UNIQUE_RUN --scenario E21
```

E21 deliberately remains PARTIAL. The runner's nonzero status for incomplete surfaces must not be relabeled as a command failure or full acceptance. Existing E03/E07/E11/E12/E17/E18 cover shared identity/request/worker/schema boundaries.

## Measurements and limits

First local benchmark:100,000 passages,50 TXT documents across two synthetic schools, plus a separate100-page PDF;30 concurrent HTTP clients,300 requests. Metadata p95=493.67ms, retrieval p95=643.99ms,100-page PDF extraction including process startup=0.542s, local single-question generation including worker startup=0.517s. All100 cross-school denial requests returned404 and retrieved IDs matched each teacher's selected document. Full details, platform and dependencies are in `evidence/codex-library-20260907-01/load-first/benchmark.json`.

These are one warm, short, local synthetic run with small generated paragraphs, two active identities and a local extractive engine. PDF pages contain one short text line;184.5pages/s does not describe real textbook/image/OCR throughput. Metadata has little headroom under the500ms target. No actual external AI latency,3000-account onboarding,100-school peak/burst, sustained fairness, cost or hosted failover claim follows. Initial full existing+new suite recorded279tests; subsequent changes require fresh routed evidence.

The current replacement-version checkpoint run added a focused all-version
remote-cleanup regression and leaves the full suite at339passed with one
existing warning. Its in-sequence route10 benchmark recorded metadata p95
529.62ms and retrieval p95 610.98ms; an immediately isolated rerun of the same
100k-passage/2-tenant/30-client fixture recorded metadata p95 389.51ms,
retrieval p95 491.07ms,100-page PDF throughput168.57pages/s and local
generation0.543s. The route keeps the 500ms metadata target and records both
samples because this shared development host is not a controlled capacity
environment; neither sample qualifies100schools,3,000teachers, hosted
durability or a real provider.

The benchmark now reads the durable `queue_wait_ms` claim metric through
`/library/usage` for two scopes: a sequential upload/claim baseline and a
controlled ten-document, two-tenant upload burst drained by ten independent
workers. The local run is a bounded coordination check; it does not qualify
the declared 600-teacher peak, 1,200-teacher five-minute burst, sustained
fairness, or hosted worker saturation.

## Hosted migration and operational responsibility

Proposed centrally hosted topology: HTTPS load balancer →2 stateless app replicas →managed PostgreSQL/pool and private object storage; extraction and generation workers scale independently. Schools need only browsers. Start with controlled school onboarding and provision tenant/user OIDC mappings; synthetic login must remain disabled outside loopback development. Explicit school policy denies external AI by default. Provider endpoint/key/model/timeout/context limit come from operator secrets/config; uploaded text cannot choose any of them.

Hosted operator owns TLS/OIDC/secrets, private buckets, DB backup/PITR,30-day retention/deletion ledger, capacity reservations and alerts. Local engineering owns schema checksums, contract/sandbox/regression tests and benchmark artifacts. Migration order: snapshot manifest/schema/data hashes →restore a private staging copy →apply additive migrations →copy originals to target storage and verify hashes →rebuild passage indexes →test tenant isolation and deletion-ledger replay →run real textbook and provider workload →verify restore/RPO/RTO →authorize limited tenant rollout. Rollback before writes uses original configuration; after writes retain new immutable versions and reconcile jobs rather than dropping new tables. No automatic production rollout is implemented.

Provisional RPO15minutes/RTO4hours must be demonstrated in the selected hosted environment. Alert on extraction failure >2%, provider failure >5%, queue p95 exceeding target for10minutes, storage80%, token budget80%, and any access/grounding regression. Budget and alarm values are assumptions awaiting production measurement. Capacity model includes normal/peak/burst teacher counts, uploads/pages, storage growth and provider quota formulas in the ADR.

## Later-phase roadmap (plan only)

| Priority | Later capability | Phase1 reuse and additional gate |
|---|---|---|
| 1 | Lesson plans and differentiated worksheets | Selected versions/passages, presets, provider jobs and review; add pedagogical structure and level-specific evaluations |
| 2 | Rubrics, assessment blueprints and question banks | Question revisions, approval, citations and organization; add rubric criteria/blueprint distributions and reviewed bank publication |
| 3 | Curriculum/learning-objective mapping | Scoped retrieval and confirmed/no-match mapping; add independently reviewed curriculum versions and mappings |
| 4 | Department libraries | Existing explicit grants, school scope, immutable versions and stale propagation; add designated reviewers and publication workflow |
| 5 | Teacher style/instruction profiles | Presets and provider contract; keep preferences lower priority than source/permission/system rules and separate from uploaded instructions |
| 6 | Source-grounded teaching assistants | Selection, citation inspection, abstention and policy controls; add conversation isolation and grounded follow-up evaluation |
| 7 | LMS integrations | Approved questions and versioned source references plus existing durable outbox patterns; add authorized vendor contracts and readback reconciliation |
| 8 | Usage administration and subscriptions | Tenant quotas and content-free job metrics; add billing ledger, plan entitlements, reconciliation and operator UI |

None of these later teaching products is implemented. Current extension points are only library selection, immutable source references, generation settings/provider contract and durable job dispatch.

Verification follow-up: the second routed run had an unchanged source manifest
and all three E21 commands completed successfully, including14browser checks
and another100k-passage load run (metadata p95=492.23ms, retrieval p95=639.28ms).
E21 remains PARTIAL. The broader run exposed existing inline-style CSP errors,
a missing export worker in the old local demo and the expected restore checksum
mismatch before applying the new local migrations. Static CSS classes replace
inline styles; a new isolated reporting wrapper owns its worker; additive015/016
are now applied to the local main database. Route03 is the follow-up evidence;
check its actual results before making any compatibility claim.

A separate persistent synthetic demonstration is running at
`http://127.0.0.1:44659/library.html`. Its database is
`khtn_library_demo_20260907`; owned app/extract/generate/map process IDs and origin
are in the mode0600 `.local/library-demo/runtime.json`. This does not replace or
reset the existing class demo. Use the clearly synthetic teacher account picker.

Final first-slice evidence: `evidence/codex-library-20260907-route05/checks.json` has an unchanged source manifest and all three E21 commands exit0, while retaining E21 BLOCKED for its declared PARTIAL implementation. Latest100k-passage measurement: metadata p95=101.57ms, retrieval p95=111.39ms; no foreign results. Earlier indexed run was467/504ms on the same shared development machine; background load is not controlled, so do not attribute the entire difference to indexing. `manifest-verification.json` independently checks272source files and13artifacts/logs with zero mismatches. Broader route03 verified E03/E07/E11/E12 with all their commands exit0; E17/E18 remain declared external acceptance blockers.

Current-source full unit/integration suite:292tests passed, one existing dependency deprecation warning,81.21seconds. Bounded evidence gate is `evidence/codex-library-20260907-01/first-slice-checkpoint.json`; full user goal remains ACTIVE with the implementation gaps above.

## Exact provider context and citation integrity

The provider adapter now ranks authorized selected passages into a bounded packet,
keeping whole passages. A response may cite only IDs from that exact packet,
including the selected document and version. The server derives stable location,
passage hash and document revision from the packet; any supplied conflicting
location/hash is rejected. Exact excerpts remain mandatory. Draft settings retain
a packet manifest containing IDs, hashes, locations, selected/included/omitted
counts and retrieval version. Regeneration constructs a fresh packet. A stored
historical `supported` result does not override current citation integrity when
reading a saved question.

A deterministic loopback HTTPS provider fixture exercises the actual worker,
TLS adapter, draft, citation, editing and approval path. It is a protocol and
provenance test, not evidence of an external model's educational quality. The
custom provider contract was subsequently expanded with general generation and
separate support assessment, described below. Real-model quality and native vendor
integration remain unfinished. Full Phase 1 remains incomplete.

Current context-integrity evidence: `evidence/codex-library-20260907-02-context/run.json`
records all seven phases for this bounded change. Final routed E21 commands all
exit 0:21 focused tests,14 local browser checks,17 HTTPS-fixture browser checks
and concurrent-tenant benchmark. Source manifest unchanged;274 source files and
24 artifacts/logs independently matched. The final benchmark measured metadata
p95 103.35ms and retrieval p95 116.31ms on100,000 synthetic passages,2 tenants,
30 clients and300 requests, with zero foreign results. The full suite passed294
tests before one final regression was added; that regression passed separately
and within the final routed21. E21 remains PARTIAL, and the full goal is active.

## Shared admission configuration

Migration017 adds operator-managed school/teacher limits for ingestion and
generation per trailing60seconds. Defaults are120/30 ingestion and20/6 generation
(school/teacher). Policy rows and no-row defaults match; limits must be positive.
Only the operator can change `library_policy`. Apply the additive migration before
starting the new application code. The owned verification databases use the new
schema. After the routed checks, the persistent `khtn` database and the separate
synthetic library demo were also migrated through021 and the library demo
processes were restarted; this does not constitute a hosted deployment.

All accepted library jobs count, including cancelled and failed jobs. Generation
and mapping share one bucket; upload/replacement/manual retry share ingestion.
Worker retry attempts use the original job. Replaying the same command is free;
rejected commands roll back. The existing tenant admission lock makes concurrent
checks and enqueues atomic across application instances. `/library/usage` now
includes scoped60second admission counts and limits; no source content is exposed.
HTTP429 includes `Retry-After: 60`, and the browser explains the wait while saved
questions/documents remain readable. Queue depth and daily/token/storage limits
remain independent controls. This is not a general read API or public-edge limiter.

Admission evidence: `evidence/codex-library-20260907-03-admission/run.json` records
all seven phases for this bounded change. Final route02 has25 focused tests,
15 local browser checks,18 HTTPS-fixture browser checks and benchmark all exit0;
275 source files/26 artifacts and logs match the unchanged manifest. Full suite
298 passed before the final positive-only constraint regression; the final25
include that additional regression. Metadata p95=105.22ms and retrieval p95=108.14ms
on the same100k synthetic passages/2tenant/30client/300request fixture, no foreign
results. E21 remains PARTIAL; full Phase1 and production qualification are unfinished.

## General questions, semantic mapping and asynchronous revalidation

The external contract now supports `GENERATE`, `MAP` and `VERIFY`. Generation
requests general questions suited to topic, student level, language, count,
format, difficulty and cognitive depth. Mapping must preserve the submitted
question/answer verbatim; changed content is rejected. Both use only the bounded
selected-source packet. Local extraction mode remains a conservative cloze option.
The external path is no longer restricted to cloze, but no actual model's
pedagogical quality has yet been evaluated.

All structurally valid external candidates receive a separate batch support
assessment. Exact IDs/version/location/hash/excerpt checks run first; format
structure is also checked deterministically (choice count/uniqueness/answer
membership; true/false answer vocabulary). `VERIFY` receives only candidate
content, generation settings and canonical cited excerpts, with no tools or
retrieval access. It must return every candidate index exactly once, strict
booleans for question/answer/explanation support and settings match, rationale,
and exact evidence quotes from those citations. Missing/duplicate indices,
string booleans or invented positive evidence reject the response. Any false
support dimension abstains. A model assessment is probabilistic, not a proof of
source truth; the UI says that AI assessed support and requires teacher review.

`KHTN_LIBRARY_VERIFIER_MODEL` selects the verifier. Empty uses the generation
model in a separate call; that does not provide independent-model diversity.
Both operations use the configured fixed HTTPS endpoint/key. An operator-owned
custom endpoint must implement these operations and the response schemas in
`provider.py`; the optional native Responses adapter below avoids requiring this custom bridge. The request is capped
at64k UTF-8 bytes, response at200k bytes, and each call at45seconds. One generation
and one batch verification fit within the existing120second lease, subject to
fence rejection if other work consumes the remaining time. No per-question
sequential model loop is used. School policy/access are rechecked before the
verification call and again before publication.

The server binds assessments to a hash of exact content, citations and settings.
Saved reads/approval check that binding and current citation integrity. Editing
an external question clears approval/mapping confirmation and queues a
`LIBRARY_MAP` job that verifies the edited content on the existing question
revision. It does not generate a replacement question. Later edits fence out old
verification results. Unsupported checks cannot enable approval; a correction
requires another check and renewed source confirmation. Policy/quota denial
preserves the edit and exposes the reason without pretending a job was queued.
Cancellation and terminal worker failure preserve an unsupported state with an
actionable reason. The new work uses existing job types and needs no migration
beyond017.

Verification boundaries: deterministic protocol fixtures include a supported
paraphrase, unsupported answer, no-match, forged/missing evidence, changed
content/settings, superseded edits, policy denial and cancellation. The HTTPS
browser exercises real workers and the general question/mapping/edit workflow.
These checks establish mechanics and invariant enforcement. They do not measure
semantic accuracy, learning-level adaptation or robustness against adversarial
source instructions in a real model.

Before model-backed release, local engineering must run an independently reviewed
case set across both languages, three formats, four cognitive depths, grade bands,
answerable/unanswerable questions, negation, units/numerical reasoning, conflicting
sources and prompt injection. Provisional blockers: any cross-source citation,
unauthorized exposure or invented verifier evidence; any supported label on a
reviewed unanswerable/adversarial case. Provisional quality target:>=95% teacher-
reviewed answer/explanation support and>=90% requested-setting compliance in each
slice; report counts/uncertainty and do not close small slices by aggregate score.
Compare judge verdicts against blinded teacher labels, report disagreement and
false support separately, retain rejected runs, and qualify the chosen model and
prompt versions together. Dataset/real model evaluation and live-account qualification
remain unfinished release work.

Final general-workflow evidence is `evidence/codex-library-20260907-04-semantic/run.json`.
E21 route02 has34 focused tests,15 local browser checks,20 HTTPS-fixture browser
checks and benchmark all exit0, with unchanged source manifest and277source/27
artifact-log hashes matched. The full suite passed307 tests before final lifecycle
and format additions; the final34 include current relevant checks. Metadata p95
114.26ms/retrieval126.27ms on100k synthetic passages,2tenants,30clients,300requests;
zero foreign results. Actual semantic/pedagogical quality and vendor configuration
are still unqualified. E21 and the full goal remain incomplete.

## Native OpenAI Responses configuration

Set `KHTN_LIBRARY_PROVIDER_PROTOCOL=openai_responses` and
`KHTN_LIBRARY_PROVIDER_URL=https://api.openai.com/v1/responses`. Supply
`KHTN_LIBRARY_PROVIDER_KEY` through the runtime secret environment and set
`KHTN_LIBRARY_PROVIDER_MODEL` to an explicit model ID supporting structured
outputs. Prefer a pinned snapshot: the returned model identity must exactly match
configuration. `KHTN_LIBRARY_VERIFIER_MODEL` optionally selects a different
compatible verifier model. Custom endpoints retain protocol `custom` (default).
No library source can change these settings or the destination URL.

The adapter converts GENERATE/MAP/VERIFY to Responses requests with privileged
fixed instructions, one user data message, strict closed JSON schemas, no tools,
no conversation/previous-response context, `stream:false` and `store:false`.
These use the [official structured-output contract](https://developers.openai.com/api/docs/guides/structured-outputs)
and [Responses request fields](https://developers.openai.com/api/reference/cli/resources/responses/methods/create).
`store:false` requests no stored response; it is not a claim about every provider
retention policy. The operator must qualify account retention and school policy
before real teacher materials are sent.

Only a completed assistant message with one structured text result is accepted.
Reasoning items are ignored; tool calls, refusals, incomplete responses, missing
usage, ambiguous text and model-authored usage fields are rejected. Model identity
and token usage come from the API envelope, not generated JSON. Existing byte,
timeout, retry, citation, policy and teacher-review controls apply. Persisted
question settings identify the provider protocol; regeneration strips this
provenance from generation input, preserving old questions.

School `external_ai` remains denied by default. Enabling a real school also
requires deliberate token/day budgets: the conservative760k reservation means
at least1.52M tokens of allowance for a generation plus one edited revalidation.
Reservation is not a forecast of actual billed tokens. Successful actual usage
is reported separately; failed/retry cost reconciliation remains unfinished.

No key-provisioning tool was available in this session. The current environment
had neither `OPENAI_API_KEY` nor `KHTN_LIBRARY_PROVIDER_KEY`, and the project had
no `.env*` files. This observation does not claim that no key exists elsewhere.
No live provider call was made. The owned native HTTPS fixture validates the wire
request and returns deterministic Responses envelopes through the real workers;
it does not demonstrate OpenAI account access or model quality. Run the reviewed
quality suite with the configured account before school deployment.

Native adapter evidence: `evidence/codex-library-20260907-05-responses/run.json`.
Full suite317 passed; E21 focused43 tests,15 local/21 custom-HTTPS/21 native-HTTPS
browser checks and benchmark all exit0. Source manifest unchanged;279sourcefiles
and40 artifacts/logs matched independently. Metadata p95=99.11ms and retrieval
p95=108.17ms for100k synthetic passages/2tenants/30clients/300requests, no foreign
results. Screenshots and Responses protocol records are fixture evidence;
actual account access/model quality remain unverified. Full goal stays active.


### Deletion checkpoint and restore replay (migrations 018 and 022)

Active deletion and an immutable, tenant-scoped `library_deletions` tombstone now commit together. Each tombstone also receives a monotonic `event_id`; the content-free journal retains installation, school, document and deletion timestamp identity. Shared-source purge removes originals, passages, linked question content/settings/validation history, source-bearing job payloads and defensive legacy question response receipts in one transaction. No embeddings or external cache currently exist. Audit hashes and version tombstones remain, including original filename, format, byte/page counts, IDs and content hash; filenames can themselves contain sensitive information, so their retention must be included in the school policy. This change does not claim erasure of all historical metadata. Replaying a record absent from an older backup is safe and retains the record; replaying twice leaves the document deleted.

Operators publish the complete current journal with `PYTHONPATH=src:. .venv/bin/python scripts/library_retention.py --dsn-env KHTN_RETENTION_EXPORT_DSN --publish-dir /secure/deletion-checkpoints`. The command requires a role that can see all tenants, writes a mode0600 immutable-head ledger plus an atomically replaced mode0600 `latest.json` manifest, fsyncs both the file and directory, and reports the SHA256, event count and monotonic head. A read-only `--verify-dir /secure/deletion-checkpoints` compares the live all-tenant head/count and installation identity with the manifest and emits `FRESH`, `STALE`, `DATABASE_BEHIND`, `INCONSISTENT` or `INSTANCE_MISMATCH`; add `--fail-on-nonfresh` to make a scheduler exit 2 for every status except `FRESH`. A restore can consume that separately stored checkpoint with `--replay-checkpoint /secure/deletion-checkpoints`; the CLI verifies the manifest, ledger hash, installation, head and event count before replay. The directory must be a restricted store outside the database backup failure domain. This local publisher and verifier make the handoff reviewable, but hosted independent storage, key durability, alert delivery and retention integration remain operator deployment gates. The journal in the application database alone cannot survive that database's loss.

Keep restored application and workers off traffic. Preserve PostgreSQL ACLs when dumping/restoring: the existing migration runner repairs core grants but does not recreate every module's grants after a `--no-acl` restore. Restore roles/config first, restore with `--no-owner` while retaining ACLs, then run checksummed migrations. A new deployment baseline backup must include migration018 and its installation identity. Backups predating that identity require a separately reviewed reconciliation; never alter the ledger identity merely to bypass a mismatch.

Replay with `PYTHONPATH=src:. .venv/bin/python scripts/library_retention.py --dsn-env KHTN_RETENTION_REPLAY_DSN --replay /secure/deletions.json --expected-sha256 TRUSTED_LATEST_SHA256 --expected-head-event-id TRUSTED_LATEST_EVENT_ID`. The expected hash and monotonic head must come from the separately trusted **latest** journal checkpoint. A hash computed from the same supplied file proves neither authenticity nor freshness. V2 exports include `head_event_id`, `event_count` and event IDs; replay rejects missing/stale heads, a restored target that is newer than the checkpoint, conflicting identities (including an event ID already assigned to another document), wrong installations, malformed events and duplicate identities before mutation. V1 ledgers remain readable for reviewed historical recovery. Replay commits the entire ledger transactionally. Verify unavailable deleted originals/citations, scrubbed derived content and intact control hashes before enabling traffic; the CLI does not automatically manage deployment ingress.

`rehearse_library_retention.py --local --evidence-dir NEW_DIRECTORY` owns two disposable databases, real extraction/generation processes, an actual custom-format backup taken before deletion, scoped runtime reads, CLI publication/freshness/replay-checkpoint, negative hash/installation checks, repeat replay and exact storage/control hashes. It measures local restore+validation duration and deletions lost against its synchronously published checkpoint; `--verify-dir --fail-on-nonfresh` returns exit 2 for a non-fresh handoff so a scheduled operator run can alert without mutating data. These two-source measurements do not demonstrate hosted RPO15minutes/RTO4hours, scheduled export freshness, separate account/key durability,30-day backup expiry or production-scale journal replay. Hosted operator owns those gates; local engineering owns this regression. Re-run after storage schema, purge or restore changes.


### Shared object storage handoff (migration019)

Configure `KHTN_LIBRARY_OBJECT_BACKEND=s3`, `KHTN_LIBRARY_S3_BUCKET`, `KHTN_LIBRARY_S3_REGION`, `KHTN_LIBRARY_S3_ACCESS_KEY` and `KHTN_LIBRARY_S3_SECRET_KEY` in app, extraction and cleanup workers. `KHTN_LIBRARY_S3_ENDPOINT` is optional for the native cloud endpoint; custom endpoints require HTTPS except owned synthetic loopback. Credentials are explicit secrets and never part of source records. Rotate credentials without changing endpoint/bucket/region. Existing records pin those location fields; changing them fails closed rather than silently rebinding old documents. This first adapter supports one configured store at a time; moving between remote providers requires copied/hash-verified objects and a reviewed location migration, not a config toggle.

Use a private **unversioned active bucket**, with immutable application version keys `installation/school/document/version/hash`. Both enabled and suspended bucket versioning are refused: a delete marker must not leave hidden old originals. Backup retention belongs in a separate restricted backup store. Operator permissions require bucket versioning inspection and object conditional PUT/GET/HEAD/DELETE; public access must remain disabled, access restricted to the installation prefix, TLS and encryption/key recovery qualified. The application currently requires explicit access/secret keys; workload identity and temporary-session credentials are not implemented. Local tests own an isolated digest-pinned compatible server; they do not qualify an actual cloud account or its policies.

1. Upload validates access/quota/content and atomically commits database staging bytes, immutable version metadata, remote target intent and the extraction job. No remote PUT occurs inside upload admission.
2. Extraction locks that committed original row, writes with `IfNoneMatch=*`, reads the original back and verifies length/SHA256, then clears staging bytes in the same metadata transaction. A lost acknowledgement or transaction rollback leaves staging and the exact target intact. Retry accepts an already-existing key only after verifying its bytes. Immutable keys never contain a filename/title. SDK retries are disabled; explicit durable job retries own recovery. Remote connect/read limits are3/15seconds per call.
3. Downloads first authorize the document/version, verify the recorded installation/school/version key and configured store, then read bounded bytes and verify SHA256. Staged sources remain downloadable during handoff failure. A corrupt remote source returns a content mismatch; unavailable storage returns503; neither is silently served as source content.
4. Deletion locks the original row and atomically queues every immutable remote version for its document (including uncertain staged PUTs), removes active references and purges source-derived outputs. API content becomes unavailable immediately. The separate `python -m khtn.library.worker --kind cleanup --tenant SCHOOL_UUID` process deletes and checks remote absence for each queued version. A failed remote deletion leaves a persistent intent; five consecutive failures becomeFAILED. Successful cleanup retains a content-free daily recheck to remove late completion of an uncertain PUT, while due `PENDING` deletion intents are selected before routine `DONE` rechecks so physical erasure cannot be starved by repair backlog. Cleanup therefore has eventual physical deletion semantics, not a cross-store atomic erase. A missing/stopped worker or permanent error requires operator action.

Operator migration: use `scripts/library_object_admin.py --dsn-env OPERATOR_DSN_ENV --tenant SCHOOL_UUID --action status`, then `--action stage --limit 25`, then `--action transfer --limit 25`. Run with `PYTHONPATH=src:.` and the configured environment. Staging commits before any remote mutation, each transfer locks its document and commits separately, re-running skips already transferred rows, and old immutable version IDs/citations remain unchanged. Inspect status and parsed download hashes between batches. To repair a failed remote deletion, correct storage configuration/availability, run `--action retry-cleanup`, and run the cleanup worker. Status and `/api/v1/library/usage` expose staged/remote counts, bytes and cleanup states (teacher-owned or school-wide for administrators). Never reset failures without addressing their cause.

Recovery requires both metadata and every referenced immutable remote original; a database dump alone no longer backs up remote content. Restore off traffic, copy and verify object hashes, replay the **current trusted** deletion journal, drain cleanup and check deleted/control objects before enabling traffic. `rehearse_library_retention.py --local --s3-fixture` takes an actual database dump and copies both test originals to temporary0600 files, deletes via runtime+cleanup worker, restores both stores, reproduces old-source resurrection, replays the journal and removes the restored copy through the real cleanup worker. The snapshot is local and temporary; independent backup/journal/key durability and hosted RPO/RTO remain unqualified.

Remaining capacity costs: temporary duplicate staging/remote bytes, WAL/backup churn until handoff, bounded remote calls holding one database row/connection, daily cleanup journal growth, and proxied25MiB downloads. The provisional600GiB corpus should be onboarded in bounded batches; measure pool waits/staging age/cleanup failure age and storage request costs before increasing concurrency. No3,000-teacher capacity claim follows from these fixtures.

Protocol basis: conditional creation and checksum parameters follow [S3 PutObject](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/put_object.html); independently verified downloads use [S3 GetObject](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/get_object.html). ETags are not treated as source hashes.


### Provider call accounting (migration020)

Every real worker provider call commits a content-free receipt before HTTP dispatch: school/teacher/job/attempt, operation, protocol/model, request byte count/hash and an optional rate snapshot. If this commit fails, the worker does not send the request. The transport finishes the receipt in its own transaction before content/citation validation or publication. A rejected citation, refusal, verifier outage, cancelled job or deleted source therefore cannot erase earlier provider work. Generation and verification are separate receipts; automatic retry creates new receipts for new calls. Job metrics aggregate reported usage across attempts instead of overwriting it with the final attempt. Terminal receipts and their identity/rates cannot be rewritten by the runtime.

A native response records usage from its API envelope, even if its output is refused/incomplete or fails validation. The custom adapter uses its trusted service contract usage fields. Missing/malformed usage, network timeout, non200 response, oversize body or a crash with an unfinishedDISPATCHED receipt counts as **unknown usage**, never zero cost. A crash after receipt commit but before actual network send may conservatively overcount unknown attempts. If recording the outcome fails after a call, its initial receipt remains unknown. This is an application observation ledger; the provider invoice remains the reconciliation authority.

Optional `KHTN_LIBRARY_PROVIDER_RATES` JSON maps exact model IDs to `{input_per_million,output_per_million,currency,version}`. For example a **synthetic test-only** entry is `{"fixture-model":{"input_per_million":"2","output_per_million":"4","currency":"USD","version":"synthetic-v1"}}`. These are not vendor prices. Configure actual contract rates separately for generation and verifier models. Rates must be finite/nonnegative and are captured at dispatch. Changing configuration does not reprice historical calls. Unexpected reported models, absent rates and unknown usage remain unpriced.

`/api/v1/library/usage` now includes `provider_accounting`: all recorded calls started in the currentUTC day, known input/output totals, unknown-usage and unpriced counts, and decimal-string cost estimates grouped by currency/rate-version/model. Teachers see their own calls; administrators see their school's calls. Currencies are never summed together. `complete_estimate=false` signals at least one unpriced call. Estimates use uncached input/output token rates and exclude discounts, taxes and non-token charges; they are not invoices or a currency budget. Source deletion preserves these content-free operational receipts.

Existing worst-case760k token reservations, rate/pending/day limits, five job attempts and two provider calls per attempt remain in force. Accounting and shared provider admission improve observability and dispatch safety without reducing that headroom or claiming a monetary spend cap. Actual account reconciliation and peak workload behavior still require work/qualification. Local engineering owns receipt/tenant/immutability tests; the operator owns rate provenance, unknown-call alerts and invoice reconciliation. Investigate any unknown or unpriced count before relying on the displayed subtotal.

The custom and native HTTPS browser fixtures each fail the first verifier call with503. Real worker processes retry, retain both generation calls, save/review the question and then delete its source. The final browser-origin usage read must equal fixture call counts, retain one unknown call and sum the configured synthetic rate estimates exactly. Runtime negatives separately cover native refusal, changed model, timeout, cancellation, source deletion, immutable terminal records and school/teacher scope. No real provider bill or model quality is qualified by these fixtures.


### Shared provider admission and backpressure (migration021)

Every external GENERATE or MAP call now asks the shared PostgreSQL coordinator
for a permit immediately before dispatch. The `default` pool is operator-owned
and starts with eight global in-flight calls, two per school, sixty calls per
rolling minute and4,560,000 reserved tokens per rolling minute. Each permit
reserves76,000 tokens, matching the bounded request/output envelope; the
reservation is deliberately conservative and is not a provider invoice. A
school's configured daily token allowance is checked against these reservations,
and a job may receive at most ten permits across all its attempts. These limits
are separate from the existing per-school queue, daily-generation and760,000
job-reservation controls.

The coordinator locks the pool row and a tenant/day advisory key, so separate
worker processes and app instances cannot race past the same global limit. It
counts released permits in the rolling call/token window because a completed
call still consumed provider quota. A known terminal receipt releases the
in-flight slot; an unknown timeout or crash keeps it occupied until the
120-second permit expiry. The expiry is a bounded recovery mechanism, not proof
that a provider stopped processing the late request.

Waiting work is durable. A school that cannot obtain a permit receives a
`CapacityWait` outcome, is returned to `RETRY` with its lease cleared, and has
the claim attempt put back so capacity waiting does not burn the five-attempt
retry budget or create a usage receipt. Pending schools are ordered by least
recent grant time, then first-seen time, and a runnable waiting school can take
the next released slot; this prevents a continuously busy school from holding
all global capacity. Rechecks remain authoritative when the worker resumes, so
revoked sources or changed policy still fail closed.

Generation output is checkpointed in the durable job payload after the first
successful GENERATE call and before VERIFY. If VERIFY is deferred for capacity,
the retry reuses that exact candidate set only when the model, protocol and
prompt version still match. It therefore does not regenerate or charge a
second generation call while waiting. The checkpoint is untrusted data and is
still passed through current citation, format, permission and support checks
before any question is saved.

Admission evidence is recorded in
`evidence/codex-library-20260907-09-provider-admission/run.json`. The focused
runtime controls cover operator-only pool configuration, concurrent global and
school caps, fair two-school turn-taking, rolling tokens and daily rollover,
the ten-call job envelope, unknown-slot expiry, and deferred generation
checkpoint reuse. The local fixture demonstrates coordination across database
connections; it does not qualify provider account quotas, monetary caps,
multi-region behavior, or sustained production peak/burst capacity. Those
remain hosted-operator checks alongside invoice reconciliation and real-model
quality evaluation.


### UTC daily boundaries and cleanup priority (migration021 follow-up)

Daily generation quotas, token reservations and the usage readback now derive
the day start from `now() AT TIME ZONE 'UTC'`, then convert it back to a
timestamp with time zone. A database session configured for a school or operator
timezone therefore cannot move work across a quota boundary. The lifecycle
regression sets a non-UTC session timezone and places a completed job one second
before the UTC boundary; it remains eligible for the next UTC day.

The cleanup worker keeps content-free `DONE` tombstones for a daily recheck, but
orders due `PENDING` intents first. New deletion work is consequently serviced
before late-upload repair even when many rechecks are overdue. The regression
seeds both states with the same due time and verifies the deletion intent wins;
the S3 browser and paired-restore routes continue to verify actual remote 404,
control-object retention and journal replay. This is scheduling protection for
the durable outbox, not a claim of cross-store atomic deletion or hosted worker
availability.

Lifecycle evidence is recorded in
`evidence/codex-library-20260907-10-lifecycle/run.json`; the local checks do not
qualify backup-journal publication/freshness, object-store retention or
production cleanup throughput.
