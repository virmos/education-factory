# Feature 009 implementation progress

2026-09-19. Partial W0 inventory and W1 domain-core implementation. The original W0–W6 scope remains
open; no task is marked complete and no new scoring route is enabled.

The existing comparison CLI now accepts `--mode upgrade-inventory --protocol
<protocol.json> --attempts <attempts.json> --output <new-receipt.json>`. It
checks the required A/B/C/D arms (optional E), matched C/D model/prompt/context
and budget, corpus content digest, unique attempt identities, terminal outcomes,
and coverage of every planned arm/case pair. Refusals and repair attempts remain
in the recorded counts. Consumed source hashes cannot be declared a fresh
confirmation corpus. Original arithmetic and promotion modes remain supported.

`tests/integration/test_ai_upgrade_evaluation.py` executes the actual CLI on
written synthetic protocol and attempt files. It includes positive, dropped
refusal, consumed-source, duplicate-ID, unknown-case, pending-outcome, changed
context, changed-corpus, missing-arm and malformed-identity checks. Immutable
receipts use separate output destinations for each execution.

This is an inventory preflight, not an authenticated comparison or a new
acceptance gate. Input files can declare their own attempts and consumed-source
inventory: the existing trusted custody/access ledger and durable provider
receipts must supply and authenticate those inputs before qualification. An
omitted extra repair cannot yet be detected against a durable attempt ledger.
An all-refusal corpus can have a complete inventory without useful model
quality. All receipts therefore retain `execution_authenticated=false`,
`authentic_qualified=false`, `serving_authorized=false` and
`superiority_claim=false`. T001–T003 remain open until those broader obligations
are met. No synthetic source is relabeled authentic.

Next work:

1. Finish W0 frozen dispatch reachability and mixed-rubric fail-first corpus;
   bind comparison inventory to existing execution/custody records.
2. Implement W1 versioned criterion kinds, strict proposal contracts, frozen
   packet/attempt persistence, per-criterion routing and exact incomplete totals.
   The actual authoring file is `src/khtn/domain/assessment_authoring.py`.
3. Continue W2–W6 exactly as specified in plan.md, with real worker, browser,
   parsed artifact and authorized external evidence at the mapped boundaries.

Local run records are under `evidence/codex-ai-upgrade-20260919T072903Z/`.
They include the initial failing evaluator, native CLI control/rejections,
and regression logs. Prior feature receipts remain historical evidence only.


## W1 domain proposal core — 2026-09-19

`src/khtn/domain/scoring_proposals.py` now provides an executable closed
`criterion-proposal-v1` schema, explicit routing policy validation, a selected
semantic-proposer port, and exact tick composition. Ordinal levels map to
published ticks; hybrid components allocate separate exact ticks. HUMAN_ONLY
never enters a model. Unscored criteria and malformed proposals retain null
awards; known sibling ticks survive without inventing a complete total.

A proposal cannot supply authority, calibrated confidence, usage, or tick awards.
Location/hash validation is a hard finding; semantic support remains unverified
for teacher review. Omission requires a full checked-answer scope. Shared or
overlapping spans require an explicit independent-credit policy. The original
request and raw proposals are returned for future append-only persistence, and
mutation by the injected proposer cannot rewrite the frozen request.

The focused domain/legacy scoring suite exercises80 tests. This is callback-based
domain evidence, not live provider, API, database, worker, browser or artifact
qualification. No new kind is yet accepted by the legacy authoring service and
no existing worker changes behavior. Integration must use the new strict
contract and persist receipts before enabling authoring. AI-002/AI-004 and
T004–T012 remain open. The new unit evaluator supplements, rather than replaces,
the planned native integration selectors.

The published proposal schema is
[criterion-proposal-v1.schema.json](contracts/criterion-proposal-v1.schema.json).
New-policy components carry integer `ticks`, `description` and explicit
`evaluator_kind`; legacy weighted components are not implicitly migrated.
Ordinal levels carry integer `ticks`, `description` and `evidence_condition`
(SUPPORT, CONTRADICTION or OMISSION). `credit_allocation_policy` is explicit
INDEPENDENT_CRITERIA or EXCLUSIVE_EVIDENCE; absence does not authorize sharing.
All are immutable policy inputs after publication; UI authoring/readback is
pending and cannot yet be qualified.

Evidence: `evidence/codex-ai-proposal-core-20260919T073626Z/` (fail-first collection failure,
synthetic control/rejected-level projections, source hashes and focused logs).


## W1 scoped packet and attempt persistence — 2026-09-19

Migration052 adds immutable tenant-scoped packet, attempt and attempt-result
records. The application service freezes actual submitted answer/question/rubric
snapshots plus model/prompt/policy identity; identical inputs reuse one packet,
and policy changes produce a new digest. Current classroom permission and
frozen-source identity are rechecked before reads and new attempts. A newly
published rubric does not invalidate an older submission snapshot.

Attempt admission and completion are separate transactions. A missing result
remains UNKNOWN_EXECUTION with unknown usage. Invalid/refused output retains
transport usage and request identity. Concurrent identical completion replays
one result; divergent completion conflicts. A previously admitted executor may
record late usage after scope revocation, but cannot start a new attempt or read
the revoked packet. These are internal application ports; no public route exposes
raw provider diagnostics. Tenant RLS, update prohibition and cascading deletion
were exercised on disposable PostgreSQL databases.

The focused packet/submission/domain suite reports46 tests passing. Native HTTP
submission and database readback are retained under `evidence/codex-ai-packets-20260919T074509Z/`.
This is not full worker/provider or retention-restore qualification. The live
local database was not migrated; all migration runs belonged to disposable test
databases. Price/rate snapshots, gateway request signing/admission, job attempt
budgets, proposal/validation persistence, deletion-journal replay and the public
v2 run/read endpoints remain to implement. T007–T021 remain open.


Packet attempt admission now serializes a two-attempt ceiling, counting missing
responses as attempted execution. New transport is rejected after120 seconds
from packet creation, and admission returns the remaining timeout capped at30
seconds. These are application-service checks; the future worker must obey the
returned timeout, preserve job start time and not create replacement packets to
reset a job budget. Concurrency and expired-packet controls run against real
PostgreSQL. They do not establish throughput or live-provider latency targets.


## W1 gateway transport increment — 2026-09-19

`application/scoring_gateway.py` constructs a bounded custom-protocol scoring
request from the frozen packet and commits an attempt before HTTP transport.
No supplied arbitrary request replaces the frozen answer. It omits outer tenant
and submission identity, uses no model tools, caps timeout/response size, and
records provider-level usage even for refusal, malformed content and truncated
output. Empty semantic routing is rejected before transport. Successful JSON
transport still has semantic_validated=false and authoritative=false.

`test_ai_upgrade_gateway.py` uses httpx.MockTransport and a real disposable
PostgreSQL database. New semantic rubric snapshots are seeded explicitly because
new-kind authoring remains unavailable. This is protocol mechanics, not real
HTTPS/model quality. Shared gateway extraction, native Responses support,
provider admission/privacy/rate snapshots, semantic validation and worker wiring
remain open. All full task completion gates remain unclaimed.


## W1 stored-response validation — 2026-09-19

Migration053 adds immutable tenant-scoped criterion-validation projections bound
to attempt, response digest, packet digest and validator version. The application
revalidates current scope and frozen source identity before replay. Stored
responses are parsed and composed with exact existing rule adapters; valid
numeric siblings survive rejected semantic levels or provider refusal. A replay
reads the existing projection without another attempt and checks its digest.
No student evaluation or authority event is created. Cascading cleanup follows
the parent attempt result; full deletion-journal/restore qualification remains
pending. Test evidence: `evidence/codex-ai-validation-20260919T075731Z/`.

`tests/integration/test_ai_upgrade_validation.py` starts with real HTTP
submissions, explicitly seeds new-policy rubric snapshots in the disposable DB,
and records a parsed database projection. New-kind authoring and the real worker
are still pending. This does not complete AI-003/AI-004/AI-006 or their browser,
worker and external qualification obligations.


## W1 durable proposal worker — 2026-09-19

Migration054 binds each actor/packet to one existing durable job. The proposal
worker rechecks current scope, immutable inputs, absolute packet deadline and
lease before starting transport and before finishing validation. Committed
responses survive retry without another model call. An unknown execution is
blocked for review rather than assumed free to repeat. Cancellation during a
provider request retains usage but prevents a visible validation/job result.
The existing worker CLI accepts an explicit `--proposal-scoring` option; default
worker behavior is unchanged. No daemon was restarted or live database migrated.

The worker evaluator exercises real PostgreSQL jobs with an HTTP transport
double. It is not process-kill or real HTTPS/model evidence. New-kind authoring,
public v2 commands/readbacks, model compatibility/admission, bounded schema
repair, per-operation costs, complete deletion/restore and native browser proof
remain open. Existing task checkboxes remain unchecked. Local evidence:
`evidence/codex-ai-worker-20260919T080130Z/`.


## W1 v2 proposal command/read API — 2026-09-19

POST /api/v2/assessment-proposal-runs validates current teacher/class scope and
answer revision before command replay, freezes configured model identity and
queues a unique packet job. GET returns state, exact nullable ticks, criterion
findings and scoped evidence references; raw provider response bodies are not
returned. The feature flag assessment_proposal_scoring_enabled defaults OFF.
Current permission is rechecked even when an idempotency response exists.

The integration evaluator covers admission, identical replay, revision conflict,
worker execution, parsed API readback, revoked teacher and learner/unassigned
access. It uses real PostgreSQL and an HTTP transport double. New-kind rubric
fixtures remain explicitly seeded; shipped authoring/browser flow is not yet
implemented. The API does not approve grades or qualify a provider. Evidence:
`evidence/codex-ai-run-api-20260919T080453Z/`. Full task completion and readiness remain open.

Domain authoring now validates explicit semantic/hybrid policy as persisted-criterion-v3, preserving v2 legacy shape. Tick scales must agree; legacy scoring_dispatch rejects new kinds before injected/local scorers. HTTP schema/UI still require wiring.83 focused unit tests passed in evidence/codex-ai-authoring-20260919T080907Z/tests.log. No full task closure.

Feature009 authoring API increment: typed semantic levels/components accepted behind the default-off proposal flag. Migration055 preserves top-level proposal_policy; response and submission snapshots retain scale/maximum/credit allocation. HTTP create→assignment→submit roundtrip plus legacy regression:10 tests, final typed-schema roundtrip1 test. Evidence evidence/codex-ai-authoring-api-20260919T081140Z. Browser controls and legacy-submission scheduling remain incomplete; no full task closure.

Authored API loop now uses HTTP create→assignment→submit→v2 proposal→worker→read, with no substituted rubric snapshot. It exposed legacy outbox zero-fallback projection for v3; legacy worker now settles that outbox as PROPOSAL_REQUIRED without creating an evaluation and leaves submission SCORING_DELAYED for explicit proposal/manual handling.8 integration/regression tests passed. Evidence evidence/codex-ai-authored-loop-20260919T081339Z. Automatic proposal enqueue, learner status and browser experience remain incomplete; no full closure.


Feature009 automatic proposal scheduling: legacy outbox now atomically freezes/enqueues
new-kind submissions using the assignment author's current scope when proposal/model
configuration is enabled. Shared admission keeps manual and automatic commands on
the same packet/job. Disabled configuration remains PROPOSAL_REQUIRED; revoked
access and unsupported protocol enqueue nothing; injected interruption rolls back
packet/job and retries the outbox. No grade or provider attempt at enqueue.
17 integration/legacy-model checks and5 saved scheduling readbacks; evidence
`evidence/codex-ai-auto-schedule-20260919T081708Z`. Browser authoring/review, learner states, provider qualification and
remaining W0–W6 work are open. All54 task-level obligations remain unchecked.


Feature009 studio ordinal authoring increment: semantic level controls and shared-evidence policy now create/edit published criteria; browser readback confirmed version2, ticks0/200 and omission/support conditions; invalid level maximum rejected without a new version. Evidence `evidence/codex-ai-studio-20260919T082206Z`. Five API/page/domain checks. Component-policy preservation was added after browser capture and still needs browser replay. Hybrid component creation, exact-policy editors, mapped repeatable browser evaluator and teacher review remain open. No full obligation closed.


Feature009 hybrid studio increment: component editor plus exact target/numeric unit/tolerance controls, API component unit_dimension, and stale policy cleanup. Repeatable native browser evaluator scripts/rehearse_ai_upgrade_studio.py creates and edits semantic+numeric100/100 ticks, checks reopened fields, rejects a150/200 sum without advancing version2.43 focused regression tests. Evidence evidence/codex-ai-hybrid-studio-20260919. Pre-edit browser fail-first was not captured; full obligation remains open. Next: teacher proposal review and publication integration, worker validation of authored hybrid inputs, mobile and mixed sibling routing proof.


Feature009 authored hybrid worker proof: new test_ai_upgrade_routing.py authors via HTTP, submits, schedules from the legacy outbox, runs real proposal worker with protocol double and checks v2 readback. It reproduced API-null tolerances and first-sentence-only numeric selection escapes. Execution copy now removes null tolerances; unbound numeric evaluator selects only a unique numeric sentence and rejects multiple numeric sentences/examples. Correct20g gives200 ticks; wrong21g gives100; ambiguous/example givesnull.44 focused/inherited tests; evidence evidence/codex-ai-hybrid-routing-20260919. Full AI-002 still needs mixed sibling/manual browser-worker coverage; teacher review/publication and all later waves remain open.


Feature009 teacher proposal read increment: class-scoped paginated list plus frozen answer/criterion-name detail feed a separate teacher draft queue. Null scores stay unscored, criterion evidence and semantic-unverified wording shown; class-switch generation fence clears stale cards. Native browser evaluator scripts/rehearse_ai_proposal_review.py covers HTTP-authored manual+semantic submission, actual worker/protocol double, keyboard open, readback500/null, screenshot and class transition.6 API/worker/page checks. Evidence evidence/codex-ai-proposal-review-20260919. Teacher decision/publication, student approved projections, revision-specific explanation and remaining W2–W6 are still open.


Feature009 initial teacher decision publication: proposal_decisions.py and POST v2 run/decision require complete explicit criterion ticks/explanations, packet hash and expected revision; existing evaluation/event/outbox publish atomically. Incomplete and stale requests reject; identical replay reuses receipt; injected post-event failure rolls everything back. Browser explicit form publishes5 and learner API reads5. Evidence evidence/codex-ai-proposal-decision-20260919. Runtime cannot FOR SHARE identity tables; those added locks were removed instead of broadening grants. Current permission checked, but concurrent identity revocation serialization remains unqualified. Proposal-vs-current-decision display, correction concurrency, high-precision tick compatibility, exports and remaining W2–W6 pending.


Feature009 current-decision readback: v2 run GET returns current teacher decision separately from immutable model composition. Teacher card labels original proposal and published score/revision distinctly; reopen after publication verifies5/revision1 while proposal total remainsnull. API and native browser evidence evidence/codex-ai-current-decision-20260919. Remaining concurrency, precision, exports and W3–W6 work stays open.


Feature009 score precision increment: native authored scale1000 teacher decision3333 ticks reproduced total_score rounding3.333→3.33 in PostgreSQL. Migration056 removes fixed scale on evaluation total/max and rubric maximum; exact integer tick fields remain authority.9 focused/inherited tests plus saved learner readback now preserve3.333. Evidence evidence/codex-ai-score-precision-20260919. Shared DB untouched; exports/browser precision and arbitrary nonterminating-scale handling remain to verify.


Feature009 CSV publication/correction proof: extended precision test executes feedback bundle API→real export worker→download→csv.DictReader, verifies3.333 points,3333 criterion ticks, evaluation identity and authority revision1. Teacher correction produces revision2 and old download409. Evidence evidence/codex-ai-export-parity-20260919. Legacy CSV awarded_ticks/tick_scale columns retain points/max semantics; integer ticks live in criterion_ticks. No production change needed; remaining formats/browser export, concurrency and W3–W6 incomplete.


Feature009 decision concurrency increment: two runtime DB transactions using the same teacher and expected_revision1 yield one revision2 and one409, exactly2 total authority events including initial decision, and stale export409. Submission advisory lock now acquired before source row shared locks to avoid an inspected lock-order hazard; no deadlock reproduction claimed. Evidence evidence/codex-ai-decision-concurrency-20260919. Distinct-teacher and identity-revocation races remain unqualified.


Feature009 immutable decision provenance: authority event criterion_decisions now preserve proposal run/packet/attempt/validator plus teacher explanation for proposal-backed decisions. Native fail-first caught missing binding; revision1 equality after correction and revision2 provenance now verified.9 tests passed; evidence evidence/codex-ai-authority-provenance-20260919. Legacy events unchanged; no backfill or full explanation/qualification closure.


Feature009 revision explanation API: GET /api/v2/evaluations/{id}/explanation?revision=N reads immutable event fields, preserves historical3333 after corrected5000, labels historical non-actionable, returns409 missing revision and403 foreign student. Own-student response excludes proposal provenance; teacher current action hint checks instruct permission. Evidence evidence/codex-ai-revision-explanation-20260919. Browser history and full lifecycle/qualification remain open; legacy events report missing explanations.
