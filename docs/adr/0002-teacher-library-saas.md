# ADR 0002: Teacher knowledge library in the modular SaaS

Status: implementation in progress, 2026-09-07. Owner: local engineering for code/checks; assumed hosted operator for infrastructure and school policy. Scope: document library and reviewed source-grounded questions only. Upload is retrieval use, never training permission. Existing ML admission and promotion remain separate.

## Findings and forces

Current runtime is FastAPI/PostgreSQL with RLS, separate identity credentials, OIDC, command idempotency/audit and fenced durable export jobs. The fixed experimental seven-document retriever is neither an upload library nor question generation. There is no existing general-purpose generation provider. Preserve existing learner evidence and review semantics; do not make library access depend on a particular learner/class. Existing local SQL-backed storage provides transaction consistency but is unsuitable for large book originals at the target scale.

Decision: retain modular application and shared PostgreSQL metadata; implement versioned library storage, bounded asynchronous extraction and generation, permission checks at submission/execution/publication/read. Reuse durable job lease/fence primitives. Library jobs have no class association. The library owns its source/question review model and does not write learner evidence. Stateless app/worker instances share an explicitly configured object backend. Local development and production capacity are separate qualifications.

| Choice | Alternative and reason | Consequence / cost to reverse / trigger |
|---|---|---|
| Modular app with independent worker processes | Microservices add distributed authorization/transactions; synchronous extraction occupies requests | Positive: shared scope and operational simplicity. Negative: shared metadata failure domain. Split a module only when measured workload or separate release ownership requires it; medium cost, preserve contracts |
| PostgreSQL metadata and tenant-scoped full-text passages | Separate vector service adds access-filter duplication; fixed demo catalog cannot represent teacher ownership | Positive: atomic versions/access and lexical baseline. Negative: lexical paraphrase recall is limited. Add embedding adapter after reviewed recall tests justify it; medium/high reindex cost with exact source IDs preserved |
| Version-keyed object storage | Database large bytea is easy locally but increases backup/replication pressure; per-app local disks lose statelessness | Positive: scale originals separately. Negative: object/metadata reconciliation and garbage collection. Backend migration requires copy/hash audit, dual reads and restore rehearsal; medium operational effort |
| Asynchronous queued extraction/generation | Streaming and synchronous requests complicate retry/recovery without solving provider capacity | Positive: visible bounded failures and cancellation. Negative: queue waiting and polling. Revisit push notifications if measured polling exceeds 10% request load |
| Grounding verifier separate from generator | Trusting returned citations or ranking alone cannot establish support | Positive: unsupported material remains unapproved/abstains. Negative: conservative coverage. Provider replacement requires schema, adversarial grounding, language and cost regression; medium/high evaluation effort |

## Provisional targets declared before implementation

These are assumptions/targets, not measurements. Local checks use disposable PostgreSQL and synthetic original documents. Current machine: 12 logical CPUs, 23 GiB RAM, approximately 3.7 GiB available and swap occupied at inspection; avoid heavy model concurrency. Record actual OS, CPU, dependency versions and competing processes alongside final measurements.

| Metric | Provisional target / measurement scope |
|---|---|
| Ordinary metadata API | p95 <500 ms, p99 <1 s, 30 concurrent clients |
| Scoped retrieval | p95 <750 ms for 100,000 synthetic passages across tenants |
| Text PDF ingestion | >=5 pages/s per extraction worker; 100-page book <60 s excluding wait |
| DOCX/TXT ingestion | 1 MiB text <15 s excluding wait |
| Generation | <=60 s for 10 questions excluding wait; provider timeout <=45 s |
| Queue wait | normal p95 <10 s, peak <60 s; burst <120 s or explicit backpressure |
| Isolation | zero foreign tenant/private passages, including concurrent requests and revoked queued work |

The benchmark now includes a bounded local two-tenant burst: ten documents are
admitted concurrently and claimed by ten independent extraction workers. This
is useful evidence that the durable queue and tenant admission paths coordinate
under a small burst; it is not a measurement of the 600-teacher peak or
1,200-teacher five-minute burst assumptions. Hosted saturation, sustained fair
scheduling and provider capacity remain operator qualification gates.

## Capacity assumptions

100 schools ×30 registered teachers =3,000 accounts. Assume 1,500 daily active teachers. Normal 150 active/30 simultaneous requests; peak 600 active/120 requests; 5-minute burst 1,200 active/240 requests. Active means a teacher doing work during a 5-minute window, not a continuously open HTTP request. Assume 6 metadata requests per active teacher/minute: 15/60/120 requests/s normal/peak/burst, plus adaptive polling. Peak 08:00–10:00 and 13:00–15:00 school time. Ordinary API concurrency follows measured service time, not registered accounts.

Steady uploads: 2 per daily active teacher/week, 600/day over five school days, average 10 MiB/80 pages, p95 50 MiB/400 pages, hard limits initially 25 MiB/500 pages. Initial library import: 20 documents/account =60,000 documents, 600 GiB originals and 4.8 million pages, spread across scheduled school onboarding. Steady growth: 6 GiB/48,000 pages per school day, ~132 GiB/1.056 million pages per 22-day month, before retention/versioning. Assume 1.3 version multiplier. At 4 KiB extracted/index data per page: ~4.2 GiB/month; embedding option at two 384-d float32 vectors/page adds ~3.2 GiB/month before index overhead. Budget 2× originals for active version history, 1.5× for retained backup changes; verify actual compression/retention ratios.

Assume 2 generation runs/day/active teacher, 10 questions/run: 3,000 runs and 30,000 drafts/day. At 6,000 input +3,000 output tokens/run =18M input/9M output tokens/day. Spread over 8 hours:6.25 runs/min; peak4×=25/min and 225k tokens/min; burst8×=50/min and450k tokens/min. At45s/run need ~19 peak/~38 burst provider slots; enforce per-school quota and bounded concurrency instead of assuming an available provider quota. Monthly model cost formula:22×(18×input-price-per-million +9×output-price-per-million), plus retries; no vendor price assumed. Reserve20% provider quota for retries and20% capacity headroom. Configure daily token ceilings; fail visibly when exhausted.

At5pages/s, 48k pages/day needs2.7 worker-hours; peak onboarding at20k pages/hour needs>=2 dedicated extractors, with separate OCR pool if introduced. Scanned files initially fail with an explicit OCR-required outcome; no empty index. Generation and extraction never share a worker process. A hosted starting topology to benchmark is2 app replicas,2 extraction workers, separately bounded generation workers, managed PostgreSQL with connection pooling and private object storage. It is a sizing hypothesis, not evidence for3,000 teachers.

## Data and responsibility boundaries

Identity supplies a tenant/user principal; library conforms and adds owner/school/explicit-user ACL. Library owns immutable versions, locations, sharing and lifecycle. Extraction is a library customer producing bounded passage records; it cannot approve questions or call models. Retrieval is a library consumer applying source selection and live ACL before ranking. Generation adapts bounded passages to provider contracts; model output remains untrusted. Question review consumes exact citations and preserves versioned edits/decisions. Training is a separate context with no library consumer path. Telemetry consumes content-free IDs/counts/timing only.

Flow: authenticated upload → quota/type checks → immutable object + metadata/job → isolated extractor → page/paragraph anchors + index → authorized selection → queued generation/mapping → support validation → draft → teacher citation inspection/edit → revalidation → explicit approval → authoritative reload. Every async stage rechecks active user, source version/access and school external-processing policy. No document text enters logs or executable instructions. No model tools or secrets are available to uploaded text.

Fitness checks, each change: domain dependency tests reject API imports; existing request/CSRF/isolation tests preserve public contracts; library tests reject foreign/private/stale/version-swapped citations, unsupported answers and skipped review; browser rehearsal owns action/network/readback/control/screenshot evidence; benchmark records targets and actual latency and sequential queue-wait baseline separately, while `/library/usage` exposes durable queue-wait and processing percentiles. Failure blocks the affected completion claim. Local engineering owns these checks. Hosted operator owns queue-age/error/token/storage alerts, provider quota and backup restore checks.

Risks: stale permission (high impact, medium likelihood; recheck and ACL revision fences), extraction resource abuse (high/medium; process limits, no network, timeouts and bounded expansion), provider outage (medium/high; retries/cost limits/visible failure), unsafe unsupported answers (high/high; independent verifier + abstention + human review), partial object writes (medium/medium; immutable content hashes/reconciliation), single database outage (high/medium; managed backups and restore exercise). Production qualification remains pending.

## Admission window decision (2026-09-07)

Use the existing durable job journal as the shared rolling admission record,
serialized by the existing per-school transaction lock. Local counters would reset
on restart and diverge across stateless replicas; a separate rate-limit service
would add a dependency without evidence that this small journal query requires
one. An index on school and job creation time bounds the recent lookup. Revisit
when measured admission lock/pool waits materially consume the500ms API p95
budget; shard admission only with an equally strong shared limit invariant.

Operator policy defaults per60seconds: school120 ingestion/20 generation,
teacher30 ingestion/6 generation. Generation and mapping share one allowance;
ingestion and manual extraction retries share the other. Each limit must be positive. These are provisional ceilings, not throughput promises.
Existing school pending20, daily100generation and token/storage budgets still
apply; the earliest applicable limit wins. Reads and review do not consume these
job-admission allowances. Automatic bounded worker retries continue within the
already-admitted job and existing token reservation. Cancellation/terminal failure
does not refund recent admission; idempotent replay creates no extra job.

The count is accepted jobs created in the trailing60seconds, across all states.
Rejected transactions produce no job. Rate responses are429 with Retry-After60
and a visible explanation. The teacher usage view reports only their own recent
counts; school administrators can see school totals. Hosted operator tunes limits
against provider quotas and observed queue age, reserving20% headroom as above.
The local concurrent regression checks8simultaneous attempts against a3job cap,
independent-school admission, unchanged reads and deterministic expiry recovery.
It does not measure the production saturation knee, sustained fairness or HA.

## General support assessment decision (2026-09-07)

Keep deterministic citation/format checks and add a separate batched model
assessment for general questions and semantic mapping. Exact reconstruction alone
cannot serve the requested conceptual/apply/analyze questions; lexical overlap
cannot establish support. A model judge adds probabilistic failure and correlated
bias, so its result is explicitly labelled and never replaces teacher approval.
A configurable verifier model can provide diversity, but the default separate
call to the generation model is not independent evidence of model quality.
Reviewed per-slice evaluations must qualify deployment, including false-support
and adversarial cases. Local engineering owns that gate; operator owns model
configuration and school processing consent.

Bind assessment to content/settings/citations; material changes invalidate it.
Reuse the mapping worker for revision-fenced revalidation, preserving durable
retry/cancel/policy controls. Batch all candidates in one verification call so
latency is bounded by two45s calls within a120s lease; loss of the lease rejects
publication. Reserve a conservative760k token envelope per admitted external job
and cap outgoing JSON64k bytes. Cost is higher than generation-only and quotas
may therefore deny more work. Revisit after actual provider token/cost receipts,
latency and quality measurements. A real vendor adapter and model evaluation
remain necessary; the deterministic HTTPS double proves protocol/workflow only.

## Native provider wire boundary (2026-09-07)

Support OpenAI Responses beside the custom JSON bridge, selected by operator
configuration. Keep the existing bounded HTTP transport instead of adding an SDK
with its own retries: one worker attempt must not secretly multiply requests.
Use explicit strict schemas and normalize provider envelope metadata into the
internal result; generated text never supplies model identity or usage. Do not
carry conversation state between teachers/tasks and request no stored response.
The school still authorizes external processing separately. Tradeoff: the local
adapter owns schema and response-shape maintenance; official contract changes
require fixture/negative checks and live-account qualification. The custom option
preserves migration flexibility. Source and question identities do not change
when switching protocols; persisted settings record the protocol actually used.


## Object handoff consistency decision (2026-09-07)

Choose committed staging plus immutable remote objects and durable cleanup, retaining the modular application and worker structure. Direct remote writes before admission commit can orphan originals without a durable target; a cross-store transaction adds coordination without an available atomic commit protocol. Keeping every original permanently in the metadata database is simpler but increases WAL/backup pressure for the600GiB initial corpus. Direct browser uploads may reduce app memory/bandwidth later but require a separate admission/commit/orphan protocol; they are not implemented here.

| Data class | Owner and consequence | Consistency boundary |
|---|---|---|
| ACL/version/source references | Library; disclosure or wrong citations | Transactional tenant database, current authorization on reads/jobs |
| Original staging and target intent | Library; lost upload/orphan | Same upload transaction as version/job |
| Remote originals | Storage operator; availability/durability/privacy | Immutable per-installation/school/version key, conditional write and byte readback |
| Cleanup intents/deletion journal | Library + operator; resurrected content | Durable tenant-scoped records; retried physical removal, pending-first scheduling and daily repair |

| Operation | Freshness/conflict behavior | Failure visible to caller and repair |
|---|---|---|
| Upload | Read-your-write queued status; duplicate/revision conflicts rejected | Transaction rollback leaves no accepted job; staging survives remote outage |
| Handoff | Object row lock serializes deletion; exact immutable key | Lost acknowledgement retains staging; conditional retry validates existing bytes |
| Download | Authorize now, recorded namespace/config, exact bytes |503 for storage/config outage;409 for corruption; no silent fallback to unrelated data |
| Delete | Active content disappears in one database transaction; due new intents take priority over DONE rechecks | Remote physical erase eventually completes through persistent outbox; operator repairsFAILED |
| Restore | No serving before both stores and current deletion journal reconciled | Hash/identity mismatch blocks replay; drain remote cleanup and prove control hashes |

Tenant IDs partition database lookups and remote prefixes; no school hardware is involved. Multiple app/worker replicas share durable state; transaction locks and skip-locked cleanup avoid duplicate conflicting work. One school per worker round prevents an idle school waiting behind another school's entire backlog, and the provider admission coordinator adds a shared in-flight/rate/token budget with fair waiting-school turns. The local regression checks bounded fairness and expiry recovery; sustained peak fairness, failover and saturation behavior still require hosted load tests. Database replication/failover semantics remain the hosted operator's responsibility; no stale read replica is used for authorization. Remote failover is explicit configuration/location migration, not automatic rebinding. Changing backends costs staged copying, byte verification, outbox reconciliation and paired restore proof; revisit row-held network calls if measured pool contention consumes the500ms API budget. Local engineering owns these assertions; hosted operators own independent backups, public-access policy, encryption/keys, alarms and capacity qualification.


## Deletion-ledger head decision (2026-09-07)

Add a monotonic event ID to each immutable deletion tombstone and include the
head plus event count in every export. A single export query gives the event
list and watermark the same database snapshot; replay checks the complete v2
shape, event IDs, installation and target watermark before it purges anything.
The operator must provide the independently published latest hash and head
event ID. Replay rejects a missing/stale head, a target with newer deletion
events, or an existing event whose identity differs, while v1 ledgers remain
available for reviewed historical recovery. The sequence is advanced after
replay so subsequent local tombstones cannot reuse an imported ID.

This protects checkpoint freshness and completeness across a restore. The
operator CLI can publish the v2 ledger and a mode0600 `latest.json` manifest
with an atomic rename plus directory fsync, and a restore can validate that
manifest before replay. A read-only `--verify-dir` check compares the current
all-tenant head/count and installation identity with the manifest so scheduled
jobs can alert on stale or inconsistent publication. The CLI's optional
`--fail-on-nonfresh` flag turns any status other than `FRESH` into exit code 2
for scheduler integration. The destination directory
is an explicit operator boundary; the local publisher does not prove that the
directory has independent storage, key durability, retention, alert delivery or
monitoring. Those, and provider/account reconciliation, remain hosted operator
responsibilities.


## Lifecycle boundary decision (2026-09-07)

Use the UTC calendar day as the boundary for daily generation limits, token
reservations and usage reporting. These controls are shared across application
instances, so deriving the boundary from the database session timezone would let
an operator or school connection shift admission near midnight. Each query
computes the UTC midnight instant explicitly and converts it back to a
`timestamptz` for comparison. The local regression changes the session timezone
to `Pacific/Kiritimati` and proves a job immediately before UTC midnight is not
charged to the new UTC day.

Keep daily `DONE` cleanup rechecks for late completion of uncertain remote PUTs,
but order due `PENDING` deletion intents ahead of them. This preserves eventual
remote erase when a recheck backlog is large without discarding the repair
control. The transaction still locks one tenant row with `SKIP LOCKED`; hosted
worker scheduling and physical object-store guarantees remain operator gates.


## Provider usage accounting decision (2026-09-07)

Choose a per-call durable receipt with a separately committed outcome. Saving only successful job totals loses paid generation when its verifier fails; summing returned values in process memory loses them on crash/cancellation. A provider invoice import could later reconcile actual billing but cannot replace timely local operational visibility. Dispatch records precede network calls, terminal usage commits independently from draft publication, and unknown outcomes remain explicit. A cancelled or superseded job can still contribute usage without regaining publication rights.

The unit is one model call allocated to school, teacher, job attempt and operation. Rate snapshots are exact-model/version/currency data supplied by the operator; estimates remain grouped by those dimensions. No speculative savings, price guesses or smaller safety reservations are introduced. Existing provisional latency/queue targets and retry headroom remain unchanged. Extra database commits add per-call overhead; measure this against real provider latency and database contention before scaling. Unknown receipts and unpriced outcomes require operational investigation; a complete local estimate still requires external invoice reconciliation. Revisit with a provider billing-feed integration, multi-currency requirements or measured receipt contention. Local engineering owns loss/immutability/isolation regressions; operators own contract rates and billing reconciliation.


## Shared provider admission decision (2026-09-07)

Use an operator-owned PostgreSQL provider pool as the shared source of truth for
external model dispatch. A process-local semaphore resets on restart and cannot
protect a stateless multi-replica deployment; a separate rate service would add
another failure domain before measured workload justifies it. The pool row lock,
per-school/day advisory lock and durable permit journal serialize admission while
the ordinary worker lease keeps ownership of the job.

The default provisional envelope is eight global in-flight calls, two per school,
sixty calls/minute and4,560,000 reserved tokens/minute. Every call reserves
76,000 tokens and every job is limited to ten admitted calls. A permit releases
only after a known terminal usage receipt; unknown results hold the slot until
the120-second permit expiry. Rolling windows continue to count released calls,
because they consumed provider quota, and daily reservations do not refund
failed calls. These are safety ceilings, separate from per-school pending,
daily-generation, storage and760,000-token job reservations.

Admission denial is a durable backpressure state. `CapacityWait` puts the job
back into `RETRY`, clears its lease, and returns the claim attempt so waiting does
not consume retry budget or create a false usage receipt. Pending schools are
selected by least-recent grant among runnable external jobs; a school that has
waited can take the next available slot. The scheduler still cycles one job per
configured school per round, so the two fairness layers remain explicit.

The first successful generation response is checkpointed before verification.
If verification waits for capacity, a later attempt reuses that candidate only
when model, protocol and prompt versions match, then reruns current citation,
format, permission and support checks. This reduces duplicate generation cost
without trusting a stale result for publication. Revisit the single database
coordinator when lock wait materially consumes the500ms metadata target, when a
provider requires multiple independent pools, or when hosted failover needs a
region-aware admission service. Local engineering owns invariant and fairness
regressions; the hosted operator owns tuned limits, saturation tests, alerts and
provider-account reconciliation.
