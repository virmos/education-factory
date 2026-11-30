# MVC harness

`feature_list.json` routes E01–E30 and, as of feature 005, also carries
`feature005_routes` with explicit CM01–CM34 dispatcher routes. `docs/implementation/tracker.json` records
T00–T29, R01–R16 and A1–A6 separately. Empty command lists are explicit gaps and
make the runner return nonzero. A partial API route cannot close a scenario
requiring browser, independent artifact parsing, vendor or field evidence.

E22–E30 implement the W0 remaining-gap routing proposals (RG-003) as
`HarnessRouteProposal v1` objects. Each carries `source_obligations`,
implementation/evaluator/verification IDs, argv-array commands, `artifact_types`,
`scope`, `owner`, `cadence`, `refresh_triggers`, `failure_response` and a
`readiness` value. E01–E21 remain intact and are never overwritten. A browser
route is not closed by TestClient output: E24 must run the real browser rehearsal
and retain its screenshot/network artifacts. Performance runners (E27) stay
`PLANNED` until `scripts/benchmark_pre.py` and `scripts/benchmark_diagnostics.py`
emit real `BenchmarkReceipt v1` samples. Lineage/retraction (E26) stays `PLANNED`
until the HTTP lineage readback and canonical replay verifier exist. LMS routes
E28–E30 stay `BLOCKED_EXTERNAL`: an offline LTI/AGS/OneRoster fixture proves
mechanics only and a real authorized sandbox receipt is required before any green
claim. Readiness is not acceptance; a `BLOCKED_EXTERNAL` route can never be
reported as verified.

Run with the locked project interpreter:

```bash
bash scripts/setup.sh
.venv/bin/python scripts/verify_mvc.py --mode local --environment isolated-local-synthetic --run-id UNIQUE_RUN_ID
```

Do not reuse run IDs. Do not reset a user's demo or live tenant. Use a dedicated
database/tenant and save source, fixture, configuration and schema fingerprints.
For UI changes, preserve action/request/response, a subsequent authoritative
read, rendered state, unaffected control, screenshot, console and network log.
For CSV/XLSX changes, parse both independently and compare exact manifest rows.
For the worker path, exercise the actual worker and destination reconciliation.

Record startup/global memory/project memory/harness reads and phases through
`exact_verification` in the run note. Generated checks.json is check evidence,
not a replacement for that context and exact-surface record. Past evidence only
applies to its frozen versions; changed routes require fresh focused runs.

Acceptance additionally requires `scripts/verify_acceptance.py` with exact
release configuration, designated reviewer registry and restricted artifact
mount. The empty checked-in templates fail intentionally. Never use the
fictional test dossier from unit tests as acceptance evidence. Registry ownership
belongs to the accountable school/product operator; submitted evidence cannot
assign itself reviewer authority. Reviewers determine scientific validity,
legal applicability and actual operating authorization.

Missing evidence, expiry, failed or inconclusive outcomes keep acceptance unmet.
No exception waives A1–A6. Preserve failed records. Each feature's routing states
its owner, cadence, refresh trigger, positive control and wrong-behavior assertion.

## Fresh artifact ownership

The routed runner supplies a separate artifact destination for each browser or
recovery command under the unique run directory. Do not put `--evidence-dir` or
`--output` in those route commands; the runner rejects destination overrides.
`checks.json` records the actual arguments and artifact hashes, plus a source,
fixture, test, dependency and migration manifest. A source change during the run
makes `technical_success` false even if individual commands passed.

E11 also routes readiness failure/positive behavior, fresh artifact ownership and
concurrent disposable-database migration regressions. Local role provisioning
locks on the shared PostgreSQL maintenance database because roles are cluster-wide.

E20 is the synthetic algorithm-observatory route. Its benchmark owns a fresh
output artifact and its browser rehearsal verifies the explicitly installed
source-matching `.local/algorithm-lab.json`. Refresh that local display artifact
with the benchmark command documented in the gauntlet guide after source/model
changes. It cannot close E14 model acceptance or any A1–A6 requirement.

E21 routes the teacher-library work. Its original fixtures cover deterministic
cloze reconstruction and conservative mapping only, not open-ended model quality.
The browser owns disposable application/database/worker processes; benchmark owns
a separate two-tenant 100k-passage corpus and records durable sequential and
controlled two-tenant burst queue-wait measurements. `/api/v1/library/usage`
exposes queue-wait and processing percentiles, while the authorized job read
provides exact content-free claim metrics for burst samples. The burst is a bounded local
coordination check, not hosted peak capacity evidence. The scenario remains PARTIAL until the
full requested source-grounded SaaS surfaces are implemented and qualified.

E21 also owns a synthetic HTTPS-provider rehearsal (`--external-fixture`). It
proves real app→worker→TLS-adapter→draft/citation→browser mechanics, canonical
source metadata and rejection of invented locations. The fixture is a deterministic
test double, not a model evaluation. Unit negatives cover selected passages omitted
from the actual bounded model packet. Packet IDs/hashes are persisted with drafts.

E21's HTTPS fixture now generates an original general question and exercises
semantic mapping plus a separate batched support-assessment operation. A wrong
answer edit is saved as draft, fails async review, and cannot be approved; the
corrected edit is rechecked before source confirmation/approval. Unit/runtime
negatives cover verdict coverage/evidence/strict booleans, content/settings binding,
revision fencing, policy denial and cancellation. Fixture verdicts are deterministic
mechanical controls, not real-model quality evidence. Native vendor integration
and independently reviewed semantic/pedagogical evaluations remain required.

E21 also routes `--external-fixture --native-responses`. This owns a TLS Responses
endpoint, checks strict schema/store/tools/context fields, and runs the complete
teacher workflow through the native adapter. Unit negatives cover incomplete,
refusal, unexpected tool output, missing/model-authored usage, ambiguous output
and recursively closed schemas. Real provider credentials and model quality are
separate unqualified surfaces; fixture success must not be reported as live API
success.


E21 also requires the owned `rehearse_library_retention.py --local` restore path:
backup before deletion → live API deletion → separate current journal publication →
restore off traffic → assert old-source resurrection baseline → trusted CLI replay
→ API 404/source-free question + exact retained control hash → repeat replay.
It retains ACLs, checks parsed original/passage/revision/job cleanup, rejects wrong
hash/installation, missing or stale monotonic ledger head and a newer restore
target before writes, and records duration. Runtime tests cover journal
RLS/immutability, malformed-later-event atomic rejection, global event-id
collision, event-head completeness and legacy receipt scrub. The operator
publisher fsyncs the mode0600 ledger and `latest.json` manifest before replay;
`--verify-dir` readback compares the current all-tenant head/count and installation
identity with that manifest and emits a freshness status for scheduler alerting.
Schedulers may add `--fail-on-nonfresh` to receive exit code 2 for any status
other than `FRESH`; the default remains a read-only status check.
The checkpoint directory must still be hosted outside the database failure domain.
All three browser variants require actual delete action, response/readback, rendered
source tombstones and retained control preview. Hosted journal durability, latest
checkpoint independent trust, scheduled alert delivery and backup expiry are still
external qualification gaps.


E21 object-storage changes add real owned compatible-service runtime tests and
`rehearse_library_browser.py --local --s3-fixture` plus
`rehearse_library_retention.py --local --s3-fixture`. They require committed staging,
verified worker handoff, browser download hash, actual cleanup worker remote404,
retained control, copied object+database restore and replay removal. Negative controls
cover lost PUT acknowledgement/conditional retry, tampered bytes, wrong namespace
or config, hidden bucket-version retention, five cleanup failures and operator repair,
and late PUT recheck, plus a due-PENDING-versus-DONE cleanup backlog priority
control. Daily generation/token/usage boundaries must be exercised against a
non-UTC session timezone. Existing PostgreSQL-only routes remain mandatory. A live
compatible local service is not proof of hosted durability, encryption, retention or
provider account policy. Restore must include both stores and the latest deletion
journal; database-only recovery is insufficient for remote originals.


E21 accounting checks require per-call receipts across rejected output, timeout/retry,
native refusal, cancellation and source deletion. Both external browser fixtures
fail a verifier call with503 and require the real worker retry; their final usage
read equals the fixture call count and preserves one unknown/unpriced call. Exact
synthetic cost sums use dispatched rate snapshots. Terminal receipt immutability,
teacher/school visibility and administrator totals are runtime gates. Unknown or
unpriced counts must not be presented as zero billing. Actual invoices/rates,
global provider quotas and runtime-day reservation policy remain separate work.


E21 admission checks now exercise the shared provider coordinator in migration021.
The focused route covers operator-only pool configuration, concurrent global and
per-school in-flight caps, rolling call/token windows, daily reservation rollover,
the ten-call job envelope, fair waiting-school turn-taking, unknown-permit expiry,
and durable capacity waits that preserve attempts and reuse a saved generation
checkpoint. The coordinator is PostgreSQL-backed so independent worker
connections share the same invariant. Local controls do not qualify hosted
provider quotas, monetary caps, multi-region failover or sustained peak/burst
capacity; those remain external qualification surfaces.

## Feature 005 competitive MVC routes (E31–E34 scoped addendum)

`feature_list.json` now also carries `feature005_routes` (34 explicit CM01–CM34
routes). E01–E30 and feature 004 O01–O36 remain authoritative and are not
overwritten. Feature 005 adds a fail-closed dispatcher and per-child receipts:

```bash
.venv/bin/python scripts/verify_competitive_mvc.py --self-test
.venv/bin/python scripts/verify_competitive_mvc.py --obligation CM05 --output evidence/competitive-mvc/<run>/CM05.json
.venv/bin/python scripts/verify_competitive_mvc.py --scope LOCAL --output evidence/competitive-mvc/<run>/scope_LOCAL.json
.venv/bin/python scripts/verify_competitive_mvc.py --scope COMPETITIVE --output evidence/competitive-mvc/<run>/scope_COMPETITIVE.json
.venv/bin/python scripts/verify_competitive_mvc.py --scope SCHOOL --output evidence/competitive-mvc/<run>/scope_SCHOOL.json
```

Each child runs its exact parametrized selector under JUnit XML; a missing,
absent or skipped child is `BLOCKED` (exit 4), never a pass. `--output` refuses to
overwrite. Scope selection is explicit: LOCAL (CM01–CM24, CM26, CM27, CM34),
COMPETITIVE (adds CM25), SCHOOL (adds CM28–CM33). CM25 and CM28–CM33 are
external-gated: in COMPETITIVE/SCHOOL scope they are reported `BLOCKED_EXTERNAL`
unless genuine comparator/vendor/school evidence exists. A local engineering pass
never sets `authentic_qualified`, `serving_authorized`, `superiority_claim` or
school acceptance. All AI claims are `LOCAL_SYNTHETIC` with `dataset_origin`
`SYNTHETIC` under `specs/005-competitive-mvc/contracts/ai-claim.schema.json`.

## Feature 006 data, correctness and usability routes (Q01–Q21 addendum)

`feature_list.json` also carries `feature006_routes` (21 explicit Q01–Q21
routes). E01–E30, O01–O36, CM01–CM34 and RM01–RM16 remain authoritative and are
not overwritten. Feature 006 adds a fail-closed dispatcher, per-child isolated
artifact directories and strict boundary validation:

```bash
.venv/bin/python scripts/verify_data_correctness_usability.py --self-test
.venv/bin/python scripts/verify_data_correctness_usability.py --obligation Q01 --run-id UNIQUE_RUN_ID
.venv/bin/python scripts/verify_data_correctness_usability.py --obligation Q20 --run-id UNIQUE_RUN_ID
```

Each child runs its exact parametrized selector under JUnit XML with a nonce
sidecar; a missing, absent, skipped or failed child is `BLOCKED` (exit 4), never a
pass. Evidence is written under `evidence/data-correctness-usability/<run-id>/`.
Boundary evidence must satisfy every mandatory artifact type for the declared
profile with explicit `native: true`; an empty or unknown profile, an
`ALL_DECLARED_PROFILES` request without declared profiles, a manifest-only
substitution and sibling-child artifact reuse are rejected. LOCAL selects
Q01–Q19 and Q21; Q20 is the final frozen qualification and additionally requires
its dependencies. External scopes remain explicit blockers: a local pass never
sets `authentic_qualified`, `serving_authorized`, `superiority_claim` or school
acceptance. All claims are `LOCAL_SYNTHETIC`.

### Q19 actionable mapped-check routing

Q19 executes `tests/integration/test_data_correctness_usability.py::test_gate_routing`
through the feature 006 dispatcher under the CLI+SUBPROCESS profile. The real
inventory builder `scripts/build_route_inventory.py` reads `feature_list.json`
(E01–E30, feature005 CM01–CM34, feature006 Q01–Q21) plus the feature006
obligations and derives owner, failure response, selector, command, scope and
release-blocking classification for every route. It resolves pytest selectors,
including the dynamically registered Q and CM parameter cases, and reports missing
or unresolvable selectors as explicit blockers instead of silently dropping them.
A critical missing-selector, unactionable or quarantined route without a
deterministic replacement blocks release; a silently skipped selected child and a
first-run failure rerun to pass are rejected, and the first failure is retained.
The nearest control executes the complete deterministic dependency-closed selected
inventory (Q19 plus its mapped dependencies).

```bash
.venv/bin/python scripts/build_route_inventory.py --check
.venv/bin/python scripts/verify_data_correctness_usability.py --obligation Q19 --run-id UNIQUE_RUN_ID
```

## Feature 008 system-boundary routes (OB-001–OB-022)

`feature_list.json` carries the `feature008_routes` route contract. The source
obligation and child inventories are read from
`specs/008-system-boundary-remediation/`; the dispatcher is deliberately
fail-closed:

```bash
.venv/bin/python scripts/qualify_boundary.py \
  --evidence evidence/codex-boundary-008-<run-id>
```

Create a source-bound release manifest only from observed runtime and rollback
values; the builder refuses missing values and never creates obligation
receipts:

```bash
.venv/bin/python scripts/boundary_release.py manifest \
  --output evidence/codex-boundary-008-<run-id>/release-manifest.json \
  --run-id <run-id> --environment LOCAL_SYNTHETIC \
  --postgres-version '<observed version>' --runtime-role khtn_runtime \
  --transaction-isolation serializable \
  --fixture-provenance '<fixture origin>' --rollout-json rollback.json
```

Use the rollout gate after qualification. It returns `DISABLED` for incomplete
receipts, a stale or mismatched environment, or any missing rollback assertion;
rollback must disable new diagnosis, pause graph imports, preserve audit and
graph guards, keep pending workers compatible, and preserve open attempts.

The taxonomy crosswalk is exercised separately through
`/api/v1/curriculum-graph/taxonomy-crosswalk`. It records source namespace and
identifier revisions, requires curriculum-owner review before activation, and
leaves a source unmapped when its canonical target is retired. The graph audit
reports invalid active targets rather than substituting a same-named concept.

Book graph extraction is exercised through
`/api/v1/curriculum-graph/proposals/queue` and the `LIBRARY_GRAPH` worker. The
job/import readback must show a durable lease-fenced `REVIEW` proposal before
owner review; only accepted high-confidence learning prerequisites may change
the active graph. Equation associations and uncertain directions remain in the
proposal record.

```bash
.venv/bin/python scripts/boundary_release.py decision \
  --evidence evidence/codex-boundary-008-<run-id> \
  --environment LOCAL_SYNTHETIC
```

Tenant activation is maintenance-only. `enable` requires an `ENABLED` release
decision and records the manifest hash; `rollback` clears all three serving
switches and writes an audit event while leaving graph guards, attempts, jobs,
and audit history in place:

```bash
.venv/bin/python scripts/boundary_activation.py --local \
  --database <disposable-database> --tenant <tenant-uuid> \
  --action rollback
```

The disposable rollback rehearsal exercises that switch with the application
runtime, including a real open learner attempt and the committed graph guard:

```bash
.venv/bin/python scripts/rehearse_boundary_rollback.py --local \
  --output evidence/codex-boundary-008-<run-id>/rollback-rehearsal.json
```

Qualification requires the current source inventory, a matching run identity and
environment, every declared phase, one receipt per obligation, every scenario
child, fail-first rejection evidence, and each obligation's required native proof
types. Missing, extra, skipped, stale, or mock-only evidence leaves the scope
unqualified. Local synthetic receipts never set `authentic_qualified` or
`serving_authorized`; the first failing artifact remains part of the run record.
The current remediation run is `codex-boundary-008-20260917` and remains
intentionally incomplete while migration/rollback rehearsal, operational worker
failure schedules, consumer parity, and release evidence are still pending.

The current implementation also keeps generated Python/test/build caches out of
the source inventory, applies the tenant concept-scope probe to queued book-graph
nodes, and preserves the generic TRUE_FALSE learner contract by publishing the
two boolean choice IDs when a rubric has no MCQ choices. These checks are local
regressions only; they do not relax the native receipt or rollout requirements.

Integrated criterion routing is covered by a current fail-first and rerun pair:
when the mapped-primary guard is disabled, a navigation-only question concept
incorrectly receives a mastery row; the fixed path skips that row and consumes
the reviewed criterion observations for diagnosis and variant assignment. The
same boundary suite checks that generic assignment status rejects a question ID
outside the authorized assignment inventory. These checks pass in the current
61-test integration run, but the feature remains unqualified until every
declared child has its required native proof.

The repository-wide rerun after these changes recorded 1,230 passes and one
`J1_keyboard` timeout in the batched accessibility harness; the exact child
passed when rerun in isolation. Keep that distinction in the run evidence and
do not use the isolated retry to claim the full suite is green.

### OB-010 grounded scoring continuation (2026-09-17)

The scoring boundary now scopes numeric evidence to the reviewed quantity and
containing sentence before anchor validation. This prevents a sibling criterion
from being cited as numeric evidence while preserving the exact Unicode answer
span. Teacher review explicitly labels a missing quote as review-needed rather
than fabricating a citation. The seven OB-010 children run through
`tests/integration/test_boundary_008.py::test_ob010`, including the shipped
scoring worker/readback path and the unaffected chemistry control. Current local
receipts are `ob010-grounded-current.xml` (18 passed),
`boundary-grounded-routing-current.xml` (79 passed), and
`grounded-adjacent-current.xml` (21 passed). These are mapped local checks only;
qualification remains fail-closed until the other obligation receipts and the
complete 22-obligation/173-child evidence set exist.

The current OB-010 receipt includes a same-surface browser rehearsal. A
synthetic wrong and correct submission are created through the API and scored
by the shipped worker; the teacher review page then records an unavailable
evidence decision and is read back. The browser artifact proves the rendered
empty-quote review message, exact override/readback statuses, screenshot, and
the unaffected correct control. `OB-010.json` and its native artifacts are
current for this run, but they do not qualify the other obligations or enable
rollout.

### OB-002 unknown-state continuation (2026-09-18)

The current OB-002 receipt covers all three declared children with disposable
PostgreSQL evidence and a same-surface browser rehearsal. Missing and explicit
null evidence both remain `UNKNOWN` and request a diagnostic check; reviewed
history can reach teacher review without becoming a confirmed gap; replay is
stable. The instructional planner browser proof renders `Chưa có bằng chứng`,
keeps progress out of a fabricated `0%`, records the learning-path response,
and filters only the known session/CSP console messages. T007–T009 are checked;
the qualifier remains fail-closed for the other obligations.

OB-001 and OB-007 now have explicit parametrized integration evaluators and
per-child PostgreSQL output. Their browser tasks remain open until current
source-bound native rehearsals are available, so no broader acceptance claim
is made. The current authored source inventory is 586 files.

### OB-007 MCQ consumer continuation (2026-09-18)

The current OB-007 receipt adds the same-surface student assessment proof.
`rehearse_boundary_ob007_browser.py` creates a disposable published MCQ,
selects `A` on `student_exam.html`, records the draft and submit requests,
runs the shipped scoring worker, and reloads the page to read the scored
status and bounded `A` evidence quote. The learner projection contains the
ordered choices and no answer key; invalid choices, missing keys, replay, and
the free-response sibling remain covered by the seven-child evaluator.

The native receipt and screenshot are under
`evidence/codex-boundary-008-20260917/OB-007-native/`. T022–T024 are now
checked. Qualification remains fail-closed: the current manifest has 587
source files, but the remaining obligations and native child receipts are
still missing, so rollout stays `DISABLED`.

### OB-001 integrated mapping continuation (2026-09-18)

The current OB-001 receipt adds a real authoring consumer rehearsal.
`rehearse_boundary_ob001_browser.py` seeds chemistry and pressure mappings,
opens `question_studio.html`, saves a new question version, reloads it, and
checks both mapped selectors plus the API rubric readback. The fail-first
navigation-primary mutation remains recorded, while criterion mappings remain
the evidence authority for integrated questions.

The native receipt and screenshot are under
`evidence/codex-boundary-008-20260917/OB-001-native/`. T004–T006 are now
checked. The current manifest has 588 source files, but the remaining
obligations and native child receipts are still missing, so qualification and
rollout stay fail-closed.

### OB-004 projection dispatch and OB-005 feedback export continuation (2026-09-18)

OB-004 now has a seven-child evaluator covering stale retraction admission,
normal confirmation, replay, expired leases, commit-before-ack retry, late old
revisions and the real retraction API. Each child runs the shipped worker and
records the projection watermark/readback; T013–T015 are checked. The
projection-order fail-first receipt remains attached to the current OB-004
source-bound evidence.

OB-005 now has a ten-child evaluator plus the existing four-format regression.
The real durable `FEEDBACK_EXPORT` worker renders CSV, XLSX, PDF and DOCX,
revalidates pinned revisions before publish, and denies stale or revoked
downloads. The focused run has fourteen passes. Current native evidence binds
each child to a worker trace and parsed artifact; PDF render pixels cover the
visible output, while the correction-during-render hook and revocation cases
prove the race and authorization fences. T016–T018 are checked; qualification
and rollout remain fail-closed for the unfinished obligations.

### OB-003 correction conservation continuation (2026-09-18)

The current OB-003 receipt covers all six declared children with PostgreSQL
evidence and the real teacher correction consumer. The focused evaluator log is
`ob003-integration-current.log` (10 passed): it rejects an unallocated total
edit, checks 25/100 ticks for a quarter point, fences stale revisions, and
compares SQL state with canonical event replay. The pre-fix rejection is
`fail-first-authority.log`.

`rehearse_boundary_ob003_browser.py` seeds and scores a synthetic two-criterion
submission with the shipped worker, opens `teacher_review.html`, submits
`[1, 0]`, and reads the result back through the authenticated submission and
review-queue APIs at effective revision 2. The browser trace and screenshot are
under `evidence/codex-boundary-008-20260917/OB-003-native/`; T010–T012 are
checked. Qualification and rollout remain fail-closed until the remaining
 obligations have equivalent current receipts.

### OB-006 variant authorization continuation (2026-09-18)

The variant boundary now has a ten-child fail-first/evaluator pair. The
membership fixture records the durable projection prerequisite and invokes the
shipped worker before variant admission, preventing a pending projection from
producing an empty assignment. The evaluator then checks assigned learner
membership for generic list/detail, drafts, submission, polling and delivery
readback, with same-class and foreign-tenant negative controls.

The focused API run is `ob006-integration-current.log` (13 passed), and the
native data-correctness run is `ob006-browser-current.log` (2 passed). Browser
traces, network and console captures, database readbacks and screenshots live
under `evidence/codex-boundary-008-20260917/OB-006-native/`. `OB-006.json` is
source-bound to the current manifest and records all ten children. The full
boundary file passes 112 tests with one dependency warning; the release gate
still stays `DISABLED` until the remaining receipts exist.

### OB-008 assignment immutability continuation (2026-09-18)

The assignment publication boundary now has a seven-child fail-first/evaluator
pair. Question and rubric snapshots are captured while publication locks the
authoring rows; post-publish edits are delivered only by a new publication, and
the database trigger rejects direct snapshot tampering. A legacy publication
without recoverable lineage returns `ASSIGNMENT_REPUBLICATION_REQUIRED` before
new attempts can start.

The focused evaluator is `ob008-integration-current.log` (7 passed). The native
student-page rehearsal is `ob008-browser-current.log`; it reads the old prompt
before and after an edit and then reads the new prompt from a new assignment.
Request traces and before/after screenshots are under
`evidence/codex-boundary-008-20260917/OB-008-native/`, and `OB-008.json` binds
all seven children to the current source manifest. Qualification remains
fail-closed and rollout remains `DISABLED` until the remaining receipts exist.

### OB-011 human regrade admission continuation (2026-09-18)

The human regrade boundary now has a six-child evaluator. Fallback scoring is
kept out of both mastery and aggregate admission until every criterion carries
an explicit reviewed replacement; unchanged approval and partial replacement
remain excluded. Idempotent full replacement creates one effective authority
event and preserves the original fallback provenance.

The focused run is `ob011-integration-current.log` (8 passed with the existing
fallback regression). Child JSON records contain direct PostgreSQL evaluation,
event and mastery/aggregate readback under
`evidence/codex-boundary-008-20260917/OB-011-native/`; `OB-011.json` will bind
those results to the current manifest. T034–T036 are checked, while the pack
qualification and rollout gate remain fail-closed for unfinished obligations.

### Feature 008 native routing continuation — OB-012 (2026-09-18)

Route OB-012 through `tests/integration/test_boundary_008.py::test_ob012` with
all seven children and the nearest unselected/mixed evidence controls. Require
`ob012-integration-current.log` plus its JUnit XML, product Ruff/compile logs,
per-child JSON under `OB-012-native/`, and `OB-012.json` source hashes. The
recovery child must show five full successes as `RECOVERED` and
`CONTINUE_LEARNING`; incomparable, revoked and equal-timestamp children must
remain visible with deterministic reducer output. The focused evaluator passes
7; no native browser surface is required by this obligation, and pack
qualification stays fail-closed until all later receipts exist.

### Feature 008 native routing continuation — OB-013 (2026-09-18)

Route OB-013 through `tests/integration/test_boundary_008.py::test_ob013` with
six children covering stale display/selection, replay, active control and the
revoke/apply race. Require the API integration log/XML and per-child records,
then run `scripts/rehearse_boundary_ob013_browser.py --local` on
`instructional_planner.html`. The browser receipt must bind the candidate read
before revoke (`ELIGIBLE`) and after revoke (`STALE`), the stale action response,
planner render, request trace, screenshot and expected-console filter. Current
focused API and browser runs pass; `OB-013.json` is the source-bound receipt.

### Feature 008 native routing continuation — OB-014 (2026-09-18)

Route OB-014 through `tests/integration/test_boundary_008.py::test_ob014` with
all eleven children and the existing expired-attempt regression. Require the
focused integration log/XML and per-child records for pre-start disclosure,
inclusive start, exclusive deadline, frozen accommodation, no-deadline replay,
assignment-end truncation and accepted retry semantics. Then run
`scripts/rehearse_boundary_ob014_browser.py --local` against the shipped
`student_exam.html` consumer. The native receipt must show zero questions before
start, a rendered question after the start transition, browser-originated draft
and submit `409 ASSIGNMENT_EXPIRED` responses after deadline, an accepted
idempotency replay, the request trace, screenshot and expected-console filter.
The focused evaluator passes 11 and the browser rehearsal passes; `OB-014.json`
binds all artifacts to the current manifest. Qualification and rollout remain
fail-closed until the remaining obligations have equivalent receipts.

### Feature 008 native routing continuation — OB-015 (2026-09-18)

Run `tests/integration/test_boundary_008.py::test_ob015` with all ten
scenario children and the direct PostgreSQL control. Require the focused log,
JUnit XML, per-child database readbacks and a non-zero fail-first record for
the legacy cycle write. The receipt must include the `database` proof type and
bind every child to the current source inventory.

### Feature 008 native routing continuation — OB-016 (2026-09-18)

Run `test_ob016` with the serializable two/three-writer, weaker-isolation,
retry-exhaustion and disjoint-tenant children. Require concurrent database
readbacks, focused log/XML and fail-first contention output; the receipt must
include `database` proof and successful command logs.

### Feature 008 native routing continuation — OB-017 (2026-09-18)

Run `test_ob017` through the queued book-graph worker. Require API and worker
readbacks for SCCs, missing references, long chains, atomic rollback, replay
and direction adaptation, with focused log/XML and fail-first batch-cycle
output. The receipt must carry both `api` and `worker` native proof types.

### Feature 008 native routing continuation — OB-018 (2026-09-18)

Run `test_ob018` with equation quantity/unit validation, reciprocal separation,
diagnostic exclusion and the explicit temporal-edge control. Require API and
database readbacks, focused log/XML and the invalid-equation fail-first record.

### Feature 008 native routing continuation — OB-019 (2026-09-18)

Run `test_ob019` through the migration audit/quarantine path. Require the
read-only audit, quarantine, reviewed repair, tenant control and write-fence
readbacks, focused log/XML and fail-first quarantine output. The receipt must
include `migration` and `database` proof types.

### Feature 008 native routing continuation — OB-020 (2026-09-18)

Run `test_ob020` and the shipped `teacher_review.html` rehearsal. Require API
readbacks for authority/projection/diagnostic/aggregate/export consumers, the
101-row pagination trace, parsed CSV, teacher-page network/console capture and
screenshot. The receipt must include `api`, `browser` and `artifact` proof
types; mock-only browser output is insufficient.

### Feature 008 native routing continuation — OB-021 (2026-09-18)

Run `test_ob021` and the shipped curriculum page rehearsal. Require API
readbacks for foreign/unknown/injection/limit cases, a rendered curriculum
snapshot, request trace, console filter, screenshot and fail-first malformed
input output. The receipt must include `api` and `browser` proof types.

### Feature 008 native routing continuation — OB-022 (2026-09-18)

Run `test_ob022_release_gate` plus migration/rollback readbacks. Require
forward migration head, pending-worker and open-attempt preservation, focused
log/XML and a fail-first qualifier refusal. The receipt must include
`migration`, `worker` and `database` proof types. The current local synthetic
inventory qualifies; production/shared-runtime serving remains unauthorized.
