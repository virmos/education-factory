# Implementation Plan: Multi-Domain Lesson Plan Generator

**Branch**: `master` (unchanged) | **Date**: 2026-09-09 | **Spec**: [spec.md](spec.md)

**Readiness State**: Implementation-Ready design (v1 + PRE v1). **Amendment 2** (2026-09-11) is a **Draft** decision appended below; it adds mandatory tasks T056–T066 and obligations O96–O101. Planned product evaluators must be implemented and executed before acceptance; the feature-local document checks certify only this pack.

## Summary

Extend the current modular teacher workspace with a durable four-domain lesson authoring pipeline. A reviewed curriculum packet supplies scientific claims and prerequisites; the generation worker produces a closed typed candidate; deterministic and semantic gates precede an immutable DRAFT revision; a human author submits to a separate subject reviewer. The same revision powers editor, CV5512 preview, teaching sheet and DOCX/PDF. Feature001 question linkage is a separate optional dependency and never runs grading from lesson authoring.

The requested curriculum file is currently unreviewed and lacks graph/claim detail. Existing content validation is deliberately scoped to a smaller curriculum, and migration023 exists only as a001 proposal. Those facts are resolved through explicit adapters/capability gates, not presumed existing services. [research.md](research.md) records sources, alternatives, boundaries and reversal costs.

## Technical Context

**Language/Version**: Python ≥3.11,<3.13 (current lock); strict Pydantic2 request/response models; vanilla JavaScript/HTML/CSS.

**Primary Dependencies**: Existing FastAPI0.116.1/Uvicorn0.35/psycopg3.2.9/HTTPX0.28.1. Add python-docx plus a sandboxed LibreOffice headless DOCX→PDF conversion and packaged Vietnamese-capable licensed fonts; pin exact versions in T028 after platform installation checks. JSON Schema Draft2020-12 contracts; add jsonschema to dev lock for parity checks. No model/version is assumed deployed: operator chooses a pinned provider supporting exact temperature0.0 and schema-controlled generation before enabling external dispatch.

**Storage**: PostgreSQL; existing transaction-scoped RLS/runtime role; immutable JSONB revisions with normalized activity projection; durable_jobs as transactional outbox. Local document bytes in tenant-scoped manifest for bounded artifacts (maximum10MiB per artifact); no externally shared URL/token. No SQLite writes.

**Testing**: pytest unit + real PostgreSQL/HTTP integration; owned API/worker/TLS fixture browser rehearsals; independent python-docx/ZIP XML and PDF text extraction plus raster page inspection. Real model/subject review is distinct from synthetic HTTPS mechanics. All specific planned evaluators are enumerated below.

**Target Platform**: Linux API and separate worker processes with existing OIDC/session/CSRF. No standalone new service or broker. Runtime role cannot own tables or bypass RLS.

**Project Type**: Existing web service plus background workers and static client.

**Performance Goals**: NFR-001≤500ms metadata/≤1s enqueue; generation≤60s p95; export≤20s p95; total300s terminal deadline. Pool sizes and5s statement timeout stay unchanged; renderer/model never hold DB connections.

**Constraints**: Single concept;45/90 in-class minutes; reviewed corpus only; no automatic grade/mastery mutations; all activity tiers and scientific source links; lease fencing; human review; output marked draft.

**Scale/Scope**: KHTN8 chemistry/physics/biology; class1–60;4–18 activities including outside-class task; max1MiB request,10MiB artifact; max10 nonterminal jobs/tenant,2 running/tenant,100 calls/day/tenant,10 calls/job. Explicit fair round-robin configured tenants; external provider's account quota must also be configured before activation. Initial implementation uses one configured provider pool; do not claim multi-region/global quota support.

## Constitution Check

Pre-design: constitution, global memory, current project memory, feature routing, templates and sibling001 inspected this turn; absent local scripts recorded. Post-design: clauses have explicit evaluators and task bindings in the ledger. No exception to constitution requested; historical001 “passed” checklist is a style reference, not proof.

| Governance / law | Design control | Planned proof |
|---|---|---|
| HITL/non-punitive use | DRAFT→IN_REVIEW→separate approval; no student writes | O15,O16,O33 |
| Explainable education | source refs, expected evidence, misconception guards, rationale | O02–O08,O46 |
| Child protection/tenant scope | session tenant; per-resource RLS + class/owner grant; no student packet data | O17–O20,O45 |
| Adversarial/deterministic controls | untrusted text, schema,0.0, pinned metadata, explicit no tool execution | O04,O42,O43 |
| Durable async | atomic outbox/receipt, lease/deadline/cancel/replay | O21–O29 |
| Laws1–3 | exact scenarios, C01–C10, schemas and numeric oracles | O01–O64 |
| Laws4–5 | raw HTTP/persisted source→worker→revision→consumer | T019,T023,T033,T034 |
| Laws6–7 | authority matrix, fail-first mutants, nearest controls | T002,T005,T013,T014 |
| Laws8–9 | real workers + both file formats + sibling readback | T023,T026,T033,T039 |
| Law10 | injection, equations, LaTeX, units, late responses and crash replay | O04,O07,O20,O24,O43 |
| Law11 | non-null evaluator task IDs; command bindings; release requires fresh receipts | ledger + T038–T040 |

## Project Structure

### Documentation

```text
specs/002-lesson-plan-generator/
  spec.md  plan.md  research.md  consumer-research.md  data-model.md
  tasks.md  quickstart.md  agent-context.md
  contracts/{lesson-plan-authoring,activity-contract,export-cv5512,curriculum-packet}.json
  contracts/schema.sql
  examples/{lesson-45,export-45}.json
  checklists/requirements.md
  tools/validate_pack.py
  obligations.json
```

### Planned source code

```text
src/khtn/
  domain/{lesson_contracts,lesson_curriculum,lesson_planner,pedagogy_engine,lesson_editor}.py
  application/{lesson_plans,lesson_provider,lesson_worker,lesson_exports,lesson_assessments}.py
  api/lesson_plans.py
  rendering/lesson_plan.py
  persistence/migrations/{024_lesson_plan_generator,025_lesson_assessment_links}.sql
  main.py / worker.py                    # narrow registrations/dispatch
web/lesson-plans.{html,js,css}             # existing static allowlist style
scripts/{publish_lesson_curriculum,lesson_fixtures,lesson_provider_fixture}.py
scripts/{rehearse_lesson_migration,rehearse_lesson_browser,rehearse_lesson_recovery}.py
scripts/{rehearse_lesson_accessibility,benchmark_lesson_plans,evaluate_lesson_quality}.py
tests/unit/test_lesson_*.py
tests/integration/test_lesson_*.py
```

**Structure Decision**: Keep domain validation independent from HTTP and renderer. Application layer owns DB transactions and provider/render orchestration. New workers import application services, never API handlers; retain existing `test_export_application_boundary` convention.

## Implementation mechanics and error behavior

### HTTP and authorization

Bind all methods in `contracts/lesson-plan-authoring.json:x-endpoints`. `x-endpoints` is a machine-readable JSON Schema sidecar, not an OpenAPI claim. In T013 compare generated FastAPI routes/Pydantic schemas to this contract; existing app disables public OpenAPI. Register fixed paths (`/validate`, `/lesson-curriculum`) before UUID parameter routes. `StrictInt`, `StrictBool`, `ConfigDict(extra='forbid')`, bounded strings and nonblank-after-trim checks for JSON bodies; use UUID JSON validators rather than strict Python-object UUID rejection. Parse bounded query integers normally because query transport is text.

Authentication/CSRF first. Namespace object lookup must use tenant-scoped runtime RLS and map missing/unauthorized object and class access to403 LESSON_ACCESS_DENIED. Unknown IDs must not trigger a privileged existence query. `active_user` still yields401 on revoked session. Author mutates only own plan with `lesson_author`; lead/administrator + active `lesson_review` reads/reviews submitted/approved plans in assigned classes, cannot self-approve or read another author's private drafts. `read` remains required on class views/downloads. For reviewer-owned copies, clone still needs lesson_author and creates private draft in same class.

All reads validate current authority before replay/expiry response to avoid disclosing expired foreign jobs. For semantic validation errors, use DomainError with fields identifying activities.index.tiers etc and exactly defined code; per-field diagnostics are bounded strings, never echo full notes/provider text. Retry-After60 on429. `503 LESSON_PROVIDER_UNAVAILABLE` is only pre-enqueue disabled/unavailable capability; accepted jobs expose failure through200 job status. No existing global error format is replaced.

GET execution-sheet requires revision query≥1 and is a derived PlanResponse, not a second independently generated lesson. GET reviews supplies immutable history for authorized users; reviewer identities are school-scoped. Proposed curriculum and assessment query models are separate from plan-list filters. Catalog returns only reviewed valid choices; no false “no data” if register publication failed—show unavailable/source error. For valid empty concept search return200 empty list+total0.

### Transaction and lock order

Pre-authorize class outside command replay; then within transaction recheck. Shared mutation order: `idempotency_records` identity → tenant `lesson_admission` row (when quota changes) → durable job (when applicable) → lesson plan → referenced revision/question rows in sorted UUID order. Review/publication checks lock source packet row `FOR SHARE` before plan mutations; all source-aware mutation paths acquire source first, then the stated mutation order; operator revoke locks only packet and never plan, avoiding inverse nesting. Read-only snapshots do not take write locks. A transaction deadlock40001/40P01 is retried at most3 times within5s with same idempotency identity; exhaustion503 with retryable=true (add LESSON_TRANSACTION_RETRY code), no partial result.

Generation transaction writes shell statusGENERATING, frozen input, durable job, idempotency response and audit. Worker claim transaction selects eligible lesson jobs under tenant admission row lock; use existing claim(...kinds=...) and caps, then release connection. Separate preparation transaction verifies source and authority and creates per-call DISPATCHED receipt. Network call occurs outside. Persist terminal call usage before rejecting result. Verified generation output is checkpointed in job.metrics or a dedicated append-only checkpoint record keyed to input hash; choose `metrics.generation_checkpoint` JSONB containing candidate/hash/provenance, restricted to lesson kinds (never exposed in public metrics). Do not store learner data or source text in operational logs. Generation checkpoint can be reused after verifier503; no second generation charge solely because verifier failed.

Final publish transaction locks source, job, plan in consistent order, checks current source/authority/lease/deadline and expected base_revision, and writes one immutable revision plus identical activity projection and READY result. PostgreSQL deferred trigger checks aggregate equality and45 totals. A late/cancelled worker never writes. Lease expiration fencing is exact `lease_until > now`; deadline check is `now < deadline_at` for publish. Sweeper finishes unfinished due jobs at deadline with FAILED/GENERATION_TIMEOUT or EXPORT_TIMEOUT; clears lease so running response cannot win later. If cancelled initial generation has no revision, set planFAILED (job distinguishes cancellation); if a prior usable revision exists retain it. Export terminal states never alter current plan status.

### Provider verification and capacity

Provider receives only admitted concept/claim/outcome packet, requested pedagogy/class size/timing and untrusted notes. Server constructs IDs/packet hashes/header identities; model cannot choose tenant/actor/source location/approval. Disallow tools, URL retrieval and external instructions; escape display/export content; equations are typed reviewed expressions rather than arbitrary executable LaTeX. Validation references exact sent subset, not merely all selected sources.

Model generates a candidate; strict structural/deterministic gates run; a separate verifier evaluates every claim and pedagogical obligation against exact candidate+packet+settings hash. Structured verdict must include complete obligation IDs, pass/fail, evidence locations and independent provenance. Reject missing/duplicated coverage, spoofed evidence, contradiction or unknown verdict. Verifier success cannot replace human scientific review or guarantee zero hallucinations. All ready drafts need both deterministic and semantic gates; test fixture can supply known verdicts but is labeled mechanical evidence. Failed provider output is not saved as a usable draft; retain content-free category and restricted diagnostic hashes.

Two calls/attempt maximum (GENERATE,VERIFY),10 calls/job ceiling across retries.45s timeout per call means worst attempt≤90s<120s lease; if processing overhead crosses lease, requeue safely, never extend a lost lease. Admission serializes per-tenant pending/running/call reservations. Reserve one call durably before dispatch using receipt; count DISPATCHED/UNKNOWN/refused calls in UTC daily total. UTC boundary uses timestamptz explicit UTC day calculation; cancelled jobs do not refund calls. In-flight UNKNOWN holds a slot until its45s+5s uncertainty window; job cap plus provider config caps prevent dispatch overflow. Need one cross-tenant provider mutex/counter for account-wide configured limit in external adapter; if not available disable external generation. Library021 admission remains unmodified unless deliberately generalized with its full E21 regression suite.

### Export and clock

Build ExportProjection once from pinned revision and review record at request time. Body groups gather mapped activities; four unique implementation steps combine corresponding activity actions without losing IDs. Outside-class application stays separate. Add execution annex preserving every activity/tier/cue/source and total. No LLM in rendering. DOCX uses paragraph/table styles, repeat table headers, keep headings with next paragraph and page break controls. Render PDF from the same DOCX in isolated subprocess with a fresh profile/temp directory, no network,120s subprocess cap inside300s job deadline, and10MiB result cap. On conversion failure return failed job, never HTML renamed.pdf. Snapshot records tool/font/profile versions and both content/artifact hashes. Default typefaces/margins are a product profile, not a claim of Ministry-mandated typography.

Teaching mode derives activity order/minutes from selected revision and uses performance.now for current elapsed measurement. Pause excludes paused duration; persist only local session-scoped elapsed state and revision identity, pause on reload; background throttling resumes by recomputing elapsed rather than tick count. No notifications outside active page are promised. Outside-class tasks have no in-class countdown. Overrun shows0 remaining plus overrun amount; no automatic saving to official teaching records.

## Migration, release and rollback

T003 applies024 additively after current022; migration loader order/checksums remain authoritative. Planned023 may land before or after024 if no dependency; optional025 requires023. Feature flag `lesson_plans_enabled=false` initially; capability endpoint hides disabled controls and mutations409 FEATURE_DISABLED (add contract code). Enable synthetic owned rehearsal before exact deployment/profile/model authorization. Upgrade worker before enabling API job creation; old worker must continue to process only known kinds, not consume lesson jobs. On rollback disable enqueue, drain or explicitly cancel lesson jobs, deploy old API/worker; retain new tables and history. Never drop applied tables or rewind existing migrations. Existing default worker export behavior and library quotas get regression checks if touched.

Operator packet publication and role provisioning are real release steps with separately authenticated teacher/reviewer handoff. No tenant-wide grant is seeded into production by migration. Readiness gate fails with actionable missing packet/provider/font/role configuration; no fallthrough to synthetic content.

## Fitness functions and test boundaries

| Property | Metric / threshold | Source and cadence | Failure response / local check |
|---|---|---|---|
| Dependency direction | zero domain/application imports from api; no lesson write to student scoring tables | AST + DB write-set checks each change | block; T013/T030 test_no_scoring_writes |
| Contract compatibility | all endpoint models match frozen JSON schema; exact negative422/403/409 | T013 every schema/route change | block; test_contract_matrix |
| Latency/capacity | NFR-001 percentiles and2 running/10 pending/100daily/10 per-job ceilings | T036 release/config change; T014 concurrency | disable dispatch/block benchmark acceptance |
| Scientific/provenance closure | zero unresolved refs/critical errors; complete verifier/reviewer coverage | T005/T037 content/model change | prevent draft/approval/release |
| Isolation/blast radius | zero foreign tenant/owner rows, tokens or artifacts | T002/T013/T034 permission/schema/worker changes | block; session revoked probe + authorized control |
| Durable publication | exactly one visible revision/file per operation, terminal≤300s | T014/T034 async changes | retain failed run; block release |
| Projection closure | DOCX/PDF/browser same revision/IDs/minutes/tiers | T027/T033 renderer/editor changes | reject artifact/publication |

Synthetic fixture provider replaces model inference only; application, source admission, database, network transport, worker process, authorization and browser stay real. Pure scheduling tests complement raw-HTTP editor integration. Schema examples check transport structure only; they are not approved scientific lessons. Real model30-lesson corpus, teacher study and exact hosted runtime capacity are separate required qualification. Existing full MVC A1–A6 acceptance remains unchanged.

## Complexity Tracking

No constitutional waiver. A parallel lesson curriculum packet is additional schema because the existing small-graph validator intentionally rejects the supplied30-concept unreviewed register. This is lower risk than weakening existing acceptance. Optional025 linkage avoids requiring unimplemented001 for P1. Other costs/alternatives and reversal triggers are in ADR-LP-001.

## Obligation Ledger & Executable Handoff *(mandatory)*

Every row below names source, exact wrong behavior and nearest control, consumer, implementation task, fail-first evaluator task, real verification task and executable selector. Selectors are **planned**, not existing test claims. `obligations.json` is the canonical machine-readable ledger; this table is its human view. All owners default to implementing maintainer; O46/O51 require independent scientific/educator reviewers. Current product rejection evidence for every row is `NOT_EXECUTED`; binding and runtime tasks remain unchecked. The document validator checks referential/coverage consistency only.

<!-- obligations:start -->
| ID | Sources | Surface | Implementation / evaluator / verification | Planned selector | Exact oracle; nearest control; rejected mutant |
|---|---|---|---|---|---|
| O01 | FR-001 | C02 | T016 / T013 / T023 | `tests/integration/test_lesson_api.py::test_catalog_to_generation` | Authorized solution/version selected then202→one45-minute draft; catalog choice equals frozen request; **control**: Other authorized concept remains selectable; **mutant**: Use stale/default concept instead of selected ID |
| O02 | FR-002, EC-002, D-003 | C02 | T006 / T005 / T023 | `tests/integration/test_lesson_content.py::test_unreviewed_packet` | Actual ML draft and expired review give409; remove required source gives422 and0 jobs; **control**: Reviewed complete synthetic fixture admitted only locally; **mutant**: Treat concept existence as approval |
| O03 | FR-002, EC-002, ER-001 | C02 | T006 / T005 / T023 | `tests/integration/test_lesson_content.py::test_complete_prerequisites` | Remove one expected prerequisite/outcome/claim rejects admission; explicit reviewed empty list valid; **control**: Concept declared to have no prerequisites; **mutant**: Infer completeness from nonempty rows |
| O04 | FR-002, NFR-008 | C03 | T017 / T005 / T037 | `tests/integration/test_lesson_content.py::test_scientific_claims` | Unsupported fact/unbalanced equation/wrong unit/incorrect answer rejected; no READY; **control**: Balanced reviewed expression with correct unit; **mutant**: Accept provider citation label without matching claim |
| O05 | FR-003 | C03 | T009 / T008 / T023 | `tests/unit/test_lesson_pedagogy.py::test_five_e` | Five in-class stages retained in order5/12/10/10/8 and application annex; **control**: Valid six-activity sample; **mutant**: Collapse Explore/Explain into one stage |
| O06 | FR-003, FR-004 | C04 | T009 / T008 / T026 | `tests/unit/test_lesson_pedagogy.py::test_gagne_and_poe` | All9 Gagne events and ordered POE steps; missing event/step rejects; **control**: Gagne events sharing an activity valid; **mutant**: Treat POE as renamed Direct Instruction |
| O07 | FR-004 | C03 | T009 / T008 / T037 | `tests/unit/test_lesson_pedagogy.py::test_learning_supports` | Require meaningful visual/verbal link, worked solution/fading/transfer and unaided recall before feedback across lesson; **control**: Applicable documented omission on individual activity; **mutant**: Accept decorative image or prefilled answer as retrieval |
| O08 | FR-007, EC-003 | C03 | T009 / T008 / T023 | `tests/unit/test_lesson_pedagogy.py::test_tier_and_demand_coverage` | Exactly tiers1/2/3 each; Tier1 hints; Tier3 extension; lesson covers4 demands; **control**: Correct15 in-class+3 outside cards; **mutant**: Duplicate Tier2 counted as Tier3 |
| O09 | FR-005, EC-001 | C04 | T012 / T011 / T026 | `tests/unit/test_lesson_pedagogy.py::test_time_periods` | 45 total;90 split45/45; reject44/46 or44/46 split; **control**: Separate outside estimate10 excluded; **mutant**: Sum all activities including homework |
| O10 | FR-006 | C03 | T009 / T008 / T023 | `tests/unit/test_lesson_pedagogy.py::test_group_equations` | 32→8x4;30→6x4+2x3; n5→3+2; all roles covered; **control**: n1 solo and n2 pair; **mutant**: Round groups down and lose learners |
| O11 | FR-006 | C04 | T009 / T008 / T026 | `tests/unit/test_lesson_pedagogy.py::test_equipment_safety` | PER_GROUP quantities multiply only group count; unavailable item needs admitted alternative; overhead<duration; **control**: Whole-class item counted once; **mutant**: Restore cleared apparatus after unrelated edit |
| O12 | FR-008, D-004 | C08 | T028 / T027 / T033 | `tests/integration/test_lesson_export.py::test_cv5512_mapping` | Four body groups,a/b/c/d and18 tier cards; application outside45 total; **control**: All five stages retained; **mutant**: Assume five stages equal five official body groups |
| O13 | FR-009 | C04 | T012 / T011 / T026 | `tests/integration/test_lesson_editing.py::test_rebalance` | Save/reopen5/15/9/9/7; impossible locked minima422 with unchanged revision; **control**: No lock valid preview; **mutant**: Rebalance client-only and persist invalid sum |
| O14 | FR-009 | C04 | T020 / T020 / T026 | `tests/integration/test_lesson_editing.py::test_reorder_swap` | Keyboard reorder persisted IDs; invalid prerequisite order422; POE whole block replacement; **control**: Unrelated activity unchanged; **mutant**: Shallow merge keeps stale Direct Instruction fields |
| O15 | FR-010, D-001 | C05 | T015 / T013 / T023 | `tests/integration/test_lesson_api.py::test_review_handoff` | Independent reviewer approves exact revision/hash/all5 checks; self-review403; reject requires reason; **control**: Assigned reviewer succeeds; **mutant**: Role alone grants access to every class |
| O16 | FR-010, FR-012, D-001 | C05 | T010 / T013 / T026 | `tests/integration/test_lesson_api.py::test_review_history` | Edit approved revision appends draft; prior decision/hash unchanged; rejected resubmit creates next revision; **control**: No-op save does not increment; **mutant**: Carry approval onto material edit |
| O17 | FR-012, EC-004, NFR-004 | C03 | T016 / T013 / T023 | `tests/integration/test_lesson_api.py::test_plan_scope` | Read/clone/revision/history foreign,unknown and ungranted same-school IDs403; own control200/201; **control**: Own same-class clone creates new draft; **mutant**: Filter tenant only, omit owner/class |
| O18 | EC-004, NFR-004 | C06 | T016 / T013 / T034 | `tests/integration/test_lesson_api.py::test_job_scope` | Poll/cancel/retry each deny foreign/unknown job403 before expiry lookup; **control**: Own live job200; **mutant**: Opaque job ID used as authorization |
| O19 | EC-004, NFR-004 | C07 | T028 / T027 / T033 | `tests/integration/test_lesson_export.py::test_download_scope` | Every file read checks session,class,owner/reviewer and source; foreign403; **control**: Authorized artifact200 with correct hash; **mutant**: Serve bytes using unscoped token/path |
| O20 | FR-011, NFR-004 | C01 | T022 / T021 / T023 | `tests/integration/test_lesson_api.py::test_late_context` | Late A8 response cannot replace A9 or logged-out UI; original job still exists; **control**: New A9 response displays; **mutant**: Apply every resolved promise to current UI |
| O21 | FR-013, ER-002, TL-01 | C06 | T015 / T014 / T034 | `tests/integration/test_lesson_worker.py::test_lost_response_replay` | Lost202 response replay returns same IDs; changed payload409; total1job/plan; **control**: New key creates separate intent within cap; **mutant**: Enqueue before durable idempotency write |
| O22 | ER-004, D-002, TL-01 | C06 | T015 / T014 / T034 | `tests/integration/test_lesson_worker.py::test_atomic_outbox` | Rollback injection before commit leaves0 shell/job/audit-success; committed request survives API restart; **control**: Successful transaction has all records; **mutant**: Use in-memory dispatch callback |
| O23 | ER-003, TL-02, EC-005 | C06 | T018 / T014 / T034 | `tests/integration/test_lesson_worker.py::test_crash_after_commit` | Process crash after publication→1 revision and READY after restart; **control**: Crash before commit permits safe retry; **mutant**: Commit revision separately from job receipt |
| O24 | ER-003, TL-02, EC-005 | C06 | T018 / T014 / T034 | `tests/integration/test_lesson_worker.py::test_lease_fencing` | At120s lease reassignment old worker409 LEASE_LOST; new worker publishes once; **control**: Valid unexpired lease commits; **mutant**: Check token without lease expiration |
| O25 | ER-001, TL-03 | C06 | T017 / T014 / T034 | `tests/integration/test_lesson_worker.py::test_frozen_inputs` | Change unrelated content/model settings after acceptance; original input/hash unchanged; revoke selected source blocks publish; **control**: New version alone leaves old valid packet usable; **mutant**: Reread current model defaults on retry |
| O26 | TL-04, ER-001, NFR-004 | C06 | T018 / T014 / T034 | `tests/integration/test_lesson_worker.py::test_revoke_during_work` | Revoke author/class/purpose mid-call→no revision and BLOCKED; authorized control still completes; **control**: Independent valid grant; **mutant**: Authorize only at enqueue |
| O27 | FR-013, EC-005, TL-05 | C06 | T018 / T014 / T034 | `tests/integration/test_lesson_worker.py::test_cancel_race` | Cancel committed first→CANCELLED/no output; READY committed first→cancel409; late response cannot revive; **control**: Repeat same cancel receipt idempotent; **mutant**: Blind update terminal job |
| O28 | FR-013, NFR-005, EC-005, TL-05 | C06 | T018 / T014 / T034 | `tests/integration/test_lesson_worker.py::test_absolute_deadline` | At300s QUEUED/RUNNING/RETRY→FAILED timeout; attempts never>5; **control**: 299s valid result commits; **mutant**: Reset absolute deadline each retry |
| O29 | ER-002, TL-05 | C06 | T018 / T014 / T034 | `tests/integration/test_lesson_worker.py::test_expiry_retry` | At72h authorized job410; new explicit retry retains original record and checks source; stale replay cannot bypass revoke; **control**: Before expiry returns200; **mutant**: Delete idempotency receipt and create duplicate |
| O30 | FR-014, NFR-006, TL-06 | C07 | T028 / T027 / T033 | `tests/integration/test_lesson_export.py::test_frozen_export` | Revision3 queued then4 saved→parsed file still3; UI historical label; **control**: Current4 preview remains4; **mutant**: Render current revision at execution time |
| O31 | FR-014, NFR-006 | C08 | T028 / T027 / T033 | `tests/integration/test_lesson_export.py::test_docx_semantics` | Parse DOCX XML headings/cells/IDs/18tiers/45total/Unicode/units/source/watermark exactly; **control**: Long text fixture retained across pages; **mutant**: Drop content when splitting tables |
| O32 | FR-014, NFR-006 | C08 | T028 / T027 / T033 | `tests/integration/test_lesson_export.py::test_pdf_semantics` | Parse PDF same expected cells/text/math as DOCX; raster no clipping across10 boundary files; **control**: 90-minute multipage fixture; **mutant**: Return HTML with .pdf extension |
| O33 | FR-015 | C10 | T031 / T030 / T033 | `tests/integration/test_lesson_assessment_links.py::test_assessment_roundtrip` | Picker→link→001 pinned authoring read identical question/rubric/hash; scoring/mastery writes0; **control**: Active same-concept own question; **mutant**: FK rubric ID alone allows another question |
| O34 | FR-015 | C10 | T031 / T030 / T033 | `tests/integration/test_lesson_assessment_links.py::test_missing_dependency` | Without023 capability409; foreign/archived/wrong concept denied; no forged snapshot; **control**: Installed001 active permitted; **mutant**: Accept arbitrary question UUID as valid link |
| O35 | FR-015, FR-009 | C10 | T032 / T030 / T033 | `tests/integration/test_lesson_assessment_links.py::test_link_reset` | Clear next revision links; history retains old hash;001 prompt edit does not rewrite snapshot; **control**: Unrelated notes edit preserves links; **mutant**: Resolve current rubric on historical export |
| O36 | FR-011 | C01 | T010 / T013 / T023 | `tests/integration/test_lesson_api.py::test_title_search` | Renamed title matches; old title not; literal percent/underscore; blank query valid; **control**: Unchanged title control; **mutant**: Search base title instead of effective revision |
| O37 | FR-011 | C01 | T010 / T013 / T023 | `tests/integration/test_lesson_api.py::test_filters` | Each concept/status/duration/class filter selects exact ID set; change resets offset; **control**: Other authorized matching row; **mutant**: Filter after page LIMIT |
| O38 | FR-011 | C01 | T010 / T013 / T023 | `tests/integration/test_lesson_api.py::test_sort_order` | Title asc/desc and updated asc/desc exact order, UUID ties; **control**: Equal title different UUID; **mutant**: Use nondeterministic tie order |
| O39 | FR-011 | C01 | T010 / T013 / T023 | `tests/integration/test_lesson_api.py::test_count_pages` | 26 scoped rows→25+1 no overlap; total excludes foreign/private rows; shells included; **control**: Empty search returns0; **mutant**: Count unscoped rows or omit generating shells |
| O40 | NFR-001 | C06 | T018 / T014 / T036 | `tests/integration/test_lesson_worker.py::test_capacity_and_latency` | 2running/10pending cap;100 calls UTC day;10/job; other tenant reads proceed; benchmark includes failures; **control**: Below limits admitted; **mutant**: Count only successful calls |
| O41 | NFR-002 | C06 | T017 / T005 / T037 | `tests/integration/test_lesson_content.py::test_temperature_metadata` | Every generation/verifier0.0; pinned model/prompt/schema/packet; unsupported provider denied; **control**: Stored replay returns byte-identical output; **mutant**: Assume temperature alone makes fresh calls identical |
| O42 | NFR-003 | C04 | T007 / T013 / T023 | `tests/integration/test_lesson_api.py::test_contract_matrix` | All endpoint bodies/paths/queries/headers cover missing,null,blank,type,bounds,extra→exact422; oversized413; **control**: Correct raw HTTP request succeeds; **mutant**: Coerce true to1 or silently drop extra fields |
| O43 | NFR-003, FR-002 | C03 | T017 / T005 / T037 | `tests/integration/test_lesson_content.py::test_injection_and_notation` | Injected instructions cannot set source/tenant/review/tool/temperature; unsupported LaTeX/missing units rejected; **control**: Literal safe scientific notation rendered; **mutant**: Treat delimiter text as trusted instruction |
| O44 | NFR-005, ER-003 | C06 | T017 / T014 / T034 | `tests/integration/test_lesson_worker.py::test_usage_checkpoint` | Verifier503 retry reuses generation checkpoint; unknown/refusal metered; terminal receipts immutable; **control**: Valid generation+verify gives2call receipts; **mutant**: Erase failed call usage or regenerate unnecessarily |
| O45 | NFR-004 | C06 | T017 / T005 / T037 | `tests/integration/test_lesson_content.py::test_packet_privacy` | Outbound packet excludes learner ID/name/raw answer/mastery; selected-but-unsent citation denied; **control**: Admitted curriculum claims sent; **mutant**: Send class roster as personalization |
| O46 | NFR-008, SC-002 | C05 | T017 / T005 / T037 | `tests/integration/test_lesson_content.py::test_semantic_coverage` | Verifier covers every obligation and exact candidate hash; real corpus30 zero critical errors; **control**: Approved exact manifest; **mutant**: Trust forged/missing verifier evidence |
| O47 | NFR-007 | C04 | T025 / T024 / T035 | `tests/integration/test_lesson_editing.py::test_keyboard_access` | Keyboard reorder, field errors focus,390px/200% and accessible labels; no color-only status; **control**: Pointer editing same persisted result; **mutant**: Drag-only reorder |
| O48 | FR-014, NFR-007 | C09 | T029 / T027 / T035 | `tests/integration/test_lesson_export.py::test_teaching_clock` | Start/pause/resume/next excludes pause,0floor+overrun,paused reload,logout clears,visual cue without sound; **control**: Same revision resumes only on explicit action; **mutant**: Count timer ticks or include homework in class clock |
| O49 | FR-012 | C03 | T010 / T013 / T023 | `tests/integration/test_lesson_api.py::test_archive_clone` | Archive blocks further mutations; cancels pending job; same-class clone newDRAFT/owner/no approval; **control**: Original revision/history preserved; **mutant**: Clone copies APPROVED status |
| O50 | TL-06, FR-012 | C07 | T028 / T027 / T033 | `tests/integration/test_lesson_export.py::test_revoked_expired_artifact` | Revoke packet→download409; expiry72h→410 and bytes null; control hash unchanged; **control**: Valid historical artifact before expiry; **mutant**: Keep serving cached bytes after revoke |
| O51 | SC-003 | C09 | T029 / T027 / T037 | `tests/integration/test_lesson_export.py::test_teacher_study_protocol` | 10consenting adults;≥8 complete workflow≤10min; retain unsuccessful tasks separately from outages; **control**: No study result claimed from synthetic demo; **mutant**: Mark all testers complete when export failed |
| O52 | D-001 | C05 | T015 / T014 / T034 | `tests/integration/test_lesson_worker.py::test_lock_order` | Two sessions review/edit/cancel with consistent source→command→job→plan locks; no partial commit; **control**: Independent plans proceed; **mutant**: Reverse job/plan acquisition in cancel |
| O53 | NFR-004, FR-012 | C03 | T003 / T002 / T004 | `tests/integration/test_lesson_schema.py::test_rls_foreign_keys` | Runtime role cross-tenant insert/read denied; all FK chains include tenant; no owner/BYPASSRLS; **control**: Own tenant valid transaction; **mutant**: UUID-only FK connects foreign revision |
| O54 | NFR-003, FR-005 | C03 | T003 / T002 / T004 | `tests/integration/test_lesson_schema.py::test_projection_constraints` | Raw SQL child projection mismatch or44/46 rejects at commit; immutable revisions reject rewrite; **control**: Exact payload projection45 accepted; **mutant**: Check only row duration, not revision total |
| O55 | D-002 | C06 | T018 / T014 / T039 | `tests/integration/test_lesson_worker.py::test_existing_job_compatibility` | Existing EXPORT and library kinds retained and not consumed by default lesson dispatcher; **control**: Explicit lesson dispatcher processes lesson kind; **mutant**: Replace allowed kinds and orphan old jobs |
| O56 | FR-010 | C05 | T016 / T013 / T023 | `tests/integration/test_lesson_api.py::test_review_readback` | GET reviews exact actor/time/checks/reason/hash and approved revision; unrelated private history403; **control**: Owning teacher history visible; **mutant**: Render review response without persisted readback |
| O57 | FR-001, FR-012 | C02 | T022 / T021 / T023 | `tests/integration/test_lesson_api.py::test_catalog_reset` | Switch concept/version/class clears dependent selections; empty search valid; missing reviewed registry actionable; **control**: Same selection survives unrelated title edit; **mutant**: Retain source packet from previous concept |
| O58 | FR-009 | C04 | T020 / T020 / T026 | `tests/integration/test_lesson_editing.py::test_stale_writer` | Concurrent expected2 writers: one revision3, second409; no-op same revision; title response readback; **control**: Fresh expected3 accepted; **mutant**: Last-writer-wins loses first edit |
| O59 | FR-006, FR-009 | C04 | T012 / T011 / T026 | `tests/integration/test_lesson_editing.py::test_equipment_reset` | Explicit unavailable→unrelated edit→clear alternative stays invalid; sibling activity unchanged; **control**: Reviewed alternative restores validity; **mutant**: Null reset restores stale cached equipment |
| O60 | ER-001, EC-004 | C05 | T015 / T013 / T034 | `tests/integration/test_lesson_api.py::test_temporal_grants` | Membership starts_at allowed,ends_at denied; packet valid_until denied; future review cannot authorize today; **control**: Within half-open interval allowed; **mutant**: Use inclusive ends_at or trust future review |
| O61 | FR-008, FR-014 | C08 | T028 / T027 / T033 | `tests/integration/test_lesson_export.py::test_projection_identity` | Projection covers each activity once, section steps complete, equipment quantities canonical and source IDs identical; **control**: Five stages map to four groups without loss; **mutant**: Generate separate freeform export text |
| O62 | ER-002, FR-013 | C06 | T015 / T014 / T034 | `tests/integration/test_lesson_worker.py::test_retry_lineage` | Explicit terminal retry newjob/new300s but old receipt unchanged; newer usable revision rejects stale retry; **control**: Unchanged failed shell retry succeeds; **mutant**: Overwrite prior error receipt or current revision |
| O63 | FR-004, NFR-008 | C05 | T009 / T008 / T037 | `tests/unit/test_lesson_pedagogy.py::test_scaffold_crosswalk` | Modeled/guided/independent/transfer explained;4-level demand not equated to fixed learner group; **control**: Support hint independent of demand; **mutant**: Assign children permanent ability tier |
| O64 | NFR-005 | C07 | T028 / T027 / T033 | `tests/integration/test_lesson_export.py::test_renderer_failure` | No-network sandbox,120s cap,10MiB output cap; failed conversion produces no ready file; **control**: Valid renderer yields correctly typed bytes; **mutant**: Store partial or empty PDF as READY |

<!-- obligations:end -->

Selectors are authored before implementation by the listed evaluator task; the verification task executes the complementary real path and includes these assertions. T038 must route all selected selectors and rehearsals with exact artifact ownership. An absent selector at implementation time is a failure, not a skip.

# PRE architecture amendment (current design; preserves v1)

## Advisor, profiles and scope

Add `src/khtn/domain/pedagogy_advisor.py` with pure `prune(context,annotation,catalog)`, `score(candidate,context,annotation,policy)`, `solve_groups(context,structure)` and `recommend(...)`. Its exact catalog/factors/ties/resource prerequisites are in research.md; executable design vectors are `examples/pre-vectors.json` and `tools/pre_reference.py`. These are specification oracles, not product implementation. The hash of the rule source is part of `examples/pre-policy-v1.json`; release policy must additionally bind implemented rule version and reviewed catalog manifest. No inferred optimality or calibrated confidence.

`domain/classroom_context.py` validates full profile, resolves half-open validity, tenant/class scope and explicit reductions. `application/pedagogical_recommendations.py` loads verified profile/current source annotation, applies normalized overrides and persists immutable advice. `api/pedagogical_recommendations.py` handles v2 profile/advice routes; administrator+explicit classroom_profile_manage action for profile publication/revocation. Teacher lesson_author may reduce resources and set class-summary pace/variance but cannot elevate inventory, change room geometry or write shared defaults. Profile version creation is an administrator-authorized claim about real context, not automatic scientific review. Server computes verified_by/time/hash; request cannot forge them.

Concept-only: session active class must be authorized and unambiguous; sole authorized class is a fallback; otherwise409. Resolve latest current valid class profile and unique current reviewed concept version; if multiple current versions lack a configured default return409 CONTENT_REVIEW_REQUIRED, never pick lexical latest. Exact concept-name search is a separate picker→ID step. A direct v2 request `{concept_id:"solution"}` performs resolution/advice/persistence/enqueue under one idempotent command; card-first uses immutable selection ID/hash. `selection` plus `overrides` is rejected422; selection also must match supplied concept/class/curriculum when present. Request hashes include resolved versions in frozen receipt; replay returns original outcome after current authorization checks, never silently resolves new defaults.

New physical profiles are valid at most30days; inventory verified_at must be≤profile verified_at and no older than30days at profile publication. Runtime invalidates profiles at valid_until, explicit revoke or resource truth change. School templates are provenance IDs/versions copied during verified class profile publication; they are not hidden mutable defaults. An empty installation returns PROFILE_REQUIRED. A published profile update changes the head; prior advice becomes stale for future generation until re-recommended. Worker final publication rechecks exact profile head, nonrevocation and validity; any newer head during work blocks with RECOMMENDATION_STALE, while historical revision remains unchanged. This conservative rule avoids guessing whether a change was harmless; no stale profile permit crosses the handoff.

## Deterministic math and learning-science provenance

Three phases: feasibility (including provisional grouping/resource counts), weighted rank, grouping materialization from the same solver. Finite catalog6; class1–60; exact integer score0–400=35M+30C+20T+15E; tie fewer transition minutes then ID. Do not let model-generated scoring, equipment or grouping overwrite these outputs. `prior_knowledge=UNKNOWN` remains explicit; FAMILIAR permits teacher fading but does not confer a score bonus without a calibrated policy. Mandatory source annotations include explicit zero/empty arrays vs missing; no experimental ML draft auto-promotion.

Each rule has context fields, reason code and a principle ID in the policy registry. Render exactly two brief Vietnamese reasons from templates: one conditional pedagogical reason based on actual M/C inputs, one feasibility/grouping/time reason. The full drawer exposes all factors and exclusions. A model can elaborate lesson content at0.0, but cannot author constraints/scores/recommendation provenance/citations. Preserve structured claim-source grounding and human review already required by002. Individual contribution/turn/reflection checks are separate from four role labels; no elimination-of-free-riding or efficacy promise.

Time templates allocate exact45perperiod, outside-class application separate; candidate minima already include group transitions. For Gagné, multiple events may share a block; D45 template events map into five classroom blocks5/10/10/12/8 (attention/objectives/recall;present/guidance;practice;feedback/assess;transfer planning) plus outside application. F90 template periods: [5,10,20,10] and [5,20,10,10], with the8transition minutes distributed inside those durations and expert/home reassembly explicit. SHORT_SEGMENTS splits uninterrupted exposition into≤8min substeps inside those blocks without changing total or adding unbudgeted movement. Templates must contain at least one source-grounded worked/faded example and actual retrieval per original FR004; no blanket null rationale can bypass whole-lesson coverage.

Resource validity includes every essential item from per-candidate annotation, not just kit tier. Full labs require complete kit count≥simultaneous groups; fixed rows prune islands; bench partitions never cross bench capacities. Empty ingredient/resource requirements for a hands-on candidate are invalid annotation, not permission to run a material-free lab. Student and demo kit IDs can overlap; when student-kit loss also removes the only demo set, fallback must not assume a demo survives. Digital variants check projection+online/offline source capability explicitly. Spoken-only E can survive total material loss only when admitted outcome allows it.

## Fallback lifecycle, versions and stale responses

A recommendation record contains primary ranking plus fallback computed under its own resolved context and excluded primary ID. AVAILABLE requires a distinct feasible candidate; UNAVAILABLE requires candidate=null and reason. Resource-availability delta is deterministic; stored fallback context is immutable. Card validity900s; current source/profile/policy/authority still checked at every consume. After expiry GET recommendation may return200 historical record (marked expired by expires_at); POST consume409 RECOMMENDATION_STALE. This differs from72h job/file410. No TTL deletes recommendation provenance linked to a plan.

PlanB before generation picks its context and candidate with one click. For an existing draft/approved plan, switch uses expected_revision+fresh recommendation selection and starts a generation job with base_revision pinned. No editing/review transition is allowed to publish the replacement onto a different head; failed/revoked/cancelled replacement leaves original usable revision, successful replacement appendsDRAFT. Repeated same idempotency key returns one job. Primary/fallback selection does not alter shared classroom defaults. Existing assessment links are retained only after objective/source/rubric revalidation; incompatible links cause actionable replacement validation failure, not silent loss. DOCX/PDF/teaching annex records selected method, two reasons, effective profile/context hash, policy version, teacher modifications and alternate availability, preserving prior export snapshot.

## API compatibility and transactions

Original v1 schema definitions/rootIDs and examples remain byte-compatible. Add closed V2 definitions in the same schema files, with explicit `schema_version` and recommendation metadata; callers choose `/api/v2/`. v2 lists return versioned wrappers for v1/v2; v1 lists remain legacy-only. v1 body-returning read/edit/submit/clone/archive/link calls on v2 plan return409 API_VERSION_REQUIRED; do not strip recommendation data. Shared response-compatible job/review/export/assessment-picker endpoints support both internally. v2 mirrors body-returning actions and returns versioned envelopes. Existing v1 manual generation remains accepted with its original body, but when PRE is enabled backend resolves current verified context and checks requested method feasibility; no silent method change. Its output retains v1 shape, with internal advice provenance in job/plan storage. Older saved v1 plans remain readable; physical reuse after source/profile changes requires context validation. Explicit user choice remains a soft preference only after hard checks.

Lock ordering amendment: source packet FOR SHARE → profile head FOR SHARE → idempotency identity → admission row → recommendation row FOR SHARE → job → plan → revision/question rows. Profile publisher locks only its own head, never plan/job. Counterfactual and normalized payload hashes are computed before inserts; authority rechecked before replay. Advice has no network call; short transaction persists recommendation+receipt. POST advice is a bounded read-compute-write operation requiring CSRF and Idempotency-Key; UI uses fresh key per normalized chip request. No cross-tenant/user cache keys or privileged lookup for missing UUID.

Mutation races: revoke profile before job commit→409/0jobs; after job commit before publish→job BLOCKED/revision unchanged; after successful revision→historical view visibly context stale and future generation/submission/teaching activation/export denied until revalidation. Approved historical document is not deleted, but fresh delivery follows current safety/access gates. Teacher can inspect historical plan without starting teaching timers. Distinguish feasibility of declared profiles from unobserved room changes; UI gives quick unavailable-resource correction.

## Migration and operations

New additive proposed `026_pedagogical_recommendations.sql` requires024, not optional025/001; numbering to be checked at implementation. It adds immutable class-profile revisions/current head and recommendations, initial plan context/strategy fields and revision recommendation references. Existing records get null PRE fields; no fake backfill or enum rewrite. New V2 revisions must contain full metadata; v1 edits never gain synthetic scores. Enable `pedagogical_recommendations_enabled=false` until current profiles, reviewed annotations, policy manifest and operator grants exist. Turn off PRE without disabling existing legacy reads/manual lane; drain PRE jobs before downgrade; retain tables/history. Proposed DDL is `contracts/pre-schema.sql`, not an applied product migration.

Metrics content-free: advisor latency, prune-reason counts, no-feasible count, stale-card count, selected/fallback rate, declared teacher override and failed generation counts. No child text/profiles in logs. Record score differences by policy/corpus, not as student outcomes. Cached/uncached capacity tests are separate;1000requests with20sessions and100ms test RTT must meet server200ms p95/400ms p99/card500ms p95 including150ms debounce. Advice failure leaves previous card marked stale and actions disabled, never presents it as new.

## PRE obligation handoff

T041 onward extends the existing implementation plan. Existing O01–O64 remain; new O65 onward binds profile ownership, rule accuracy, paired constraint changes, fallback races, context transitions, compatibility and export provenance. Runtime selectors remain PLANNED; executable specification vectors/DDL checks below demonstrate only design consistency. Research/competitive benchmark execution is separate from static source comparison; product result cells stay NOT_RUN.

<!-- pre-obligations:start -->

| ID | Sources | Consumer | Implementation / evaluator / verification | Planned selector | Oracle; nearest control; mutant |
|---|---|---|---|---|---|
| O65 | FR-016 | C11 | T044 / T047 / T053 | `tests/integration/test_pedagogical_recommendations.py::test_admin_teacher_handoff` | Admin class profile publish then independent teacher concept-only reads exact revision/defaults; class-scope403; **control**: Authorized admin and teacher separate sessions; **mutant**: Fixture insertion substitutes for handoff |
| O66 | FR-016 | C12 | T048 / T047 / T053 | `tests/integration/test_pedagogical_recommendations.py::test_concept_only` | Only concept supplied resolves sole active class/profile/version; missing409PROFILE_REQUIRED; ambiguous409CLASS_CONTEXT_REQUIRED; **control**: Provisioned class needs no manual method; **mutant**: Invent default kit/room/30 learners |
| O67 | FR-016, EC-006 | C12 | T044 / T047 / T053 | `tests/integration/test_pedagogical_recommendations.py::test_express_context` | 3chips preserve MOVABLE default and exact enum mapping; escalation422; prior knowledgeUNKNOWN preserved; **control**: Reducing equipment safe override; **mutant**: FullLab chip creates8 kits |
| O68 | FR-016 | C12 | T050 / T049 / T053 | `tests/integration/test_pedagogical_recommendations.py::test_override_reset` | pace override→unrelated edit→omission/clear restores current profile; null422; profile hash retained; **control**: Clearing pace leaves inventory unchanged; **mutant**: Merge stale overrides into new class |
| O69 | FR-016, NFR-004 | C11 | T044 / T047 / T053 | `tests/integration/test_pedagogical_recommendations.py::test_profile_scope` | Profile list/write/revoke permission explicit admin+membership; foreign and unknown403; no child IDs allowed; **control**: Own granted class200; **mutant**: Administrator bypasses class membership |
| O70 | FR-017, EC-006 | C12 | T046 / T045 / T053 | `tests/unit/test_pedagogy_advisor.py::test_prune_before_rank` | Fixed rows/no kits prune A even at400utility; correct D320 control wins; **control**: Movable32/kits8→A400; **mutant**: Highest score overrides physical impossibility |
| O71 | FR-017, EC-006 | C12 | T046 / T045 / T053 | `tests/unit/test_pedagogy_advisor.py::test_resource_counts` | Movable31/kits4 prunes8team lab;B370 if complete demo; overlapping kit loss invalidates demo; **control**: 8complete kits permit8teams; **mutant**: Compare kit tier only |
| O72 | FR-017, EC-006 | C12 | T046 / T045 / T053 | `tests/unit/test_pedagogy_advisor.py::test_digital_availability` | No materials+no projector/internet cannot recommend simulation; E only if spoken outcome admitted; **control**: Projector+offline simulation admitsC; **mutant**: Assume digital access from NO_EQUIPMENT label |
| O73 | FR-017 | C12 | T046 / T045 / T053 | `tests/unit/test_pedagogy_advisor.py::test_utility_vectors` | Nine vectors exact factors/score/winner; B/C tie→B; reordered JSON same output; **control**: Relevant one-field change may alter result; **mutant**: Float/random tie or arbitrary model score |
| O74 | FR-017, SC-005 | C12 | T046 / T045 / T053 | `tests/unit/test_pedagogy_advisor.py::test_all_partitions` | N1–60 exact seat union;30→six4+two3;fixed31 blocks11/10/10→15pairs+singleton; no aisle crossing; **control**: Same N movable partition differs validly; **mutant**: Lose odd remainder or pair across rows |
| O75 | FR-017 | C12 | T046 / T045 / T053 | `tests/unit/test_pedagogy_advisor.py::test_bench_capacity` | Partition each bench; A pruned if any required team1/2; no move between benches; **control**: Benches4/4/4 valid; **mutant**: Treat bench total as movable whole class |
| O76 | FR-017, FR-006 | C09 | T046 / T045 / T053 | `tests/unit/test_pedagogy_advisor.py::test_cooperative_roles` | All role functions rotate, NHT private response+reporter rotation, TPS both turns, group reflection; **control**: Solo odd seat gets individual check; **mutant**: Permanent Speaker stands in for individual accountability |
| O77 | FR-017, FR-004 | C12 | T046 / T045 / T054 | `tests/unit/test_pedagogy_advisor.py::test_jigsaw_and_load` | F requires90/movement/3segments/expert-home maps;quiet prunesF;support favorsD350;POE requires actual observation; **control**: Correct prediction needs no fabricated conflict; **mutant**: Use labels instead of phases or force POE universally |
| O78 | FR-018 | C12 | T046 / T045 / T054 | `tests/unit/test_pedagogy_advisor.py::test_rationale_grounding` | Exactly2Vietnamese reasons cite actual factor/context/principle; no efficacy probability; drawer shows all exclusions; **control**: Known principle IDs resolve; **mutant**: LLM invents citations to rationalize infeasible choice |
| O79 | FR-017, FR-018, EC-007 | C13 | T046 / T045 / T053 | `tests/unit/test_pedagogy_advisor.py::test_fallback_counterfactual` | A400 fallback after kits0→B370; no surviving demo→other feasible choice; exclude primary; independent context hash; **control**: Primary kit8 snapshot unchanged; **mutant**: Take old runner-up without re-pruning |
| O80 | EC-007 | C13 | T048 / T047 / T053 | `tests/integration/test_pedagogical_recommendations.py::test_unavailable_fallback` | No distinct survivor→UNAVAILABLE/null/reason; click422FALLBACK_UNAVAILABLE/0jobs; **control**: Available B generates202; **mutant**: Return same primary as fallback or invented equipment |
| O81 | FR-018, EC-007 | C13 | T048 / T047 / T053 | `tests/integration/test_pedagogical_recommendations.py::test_switch_race` | expected1 switch202; successful newDRAFT2;failed keeps1;duplicate key1job;concurrent head change409; **control**: Original1 hash/approval retained; **mutant**: Relabel existing plan B without new content |
| O82 | FR-016, ER-001, EC-007 | C14 | T048 / T047 / T053 | `tests/integration/test_pedagogical_recommendations.py::test_profile_card_staleness` | Profile head/revoke/policy/source change after card→consume409/0jobs;queued change blockspublish; **control**: Unchanged profile before900s consumes; **mutant**: Re-resolve profile invisibly on consume |
| O83 | FR-018, EC-007 | C14 | T048 / T047 / T053 | `tests/integration/test_pedagogical_recommendations.py::test_advice_expiry` | at900s GET historical200 but consume409; job/file TTL remains72h410; **control**: 899s valid card; **mutant**: Delete history or confuse advice and job TTL |
| O84 | FR-016, FR-018, NFR-007 | C12 | T050 / T049 / T053 | `tests/integration/test_pedagogical_recommendations.py::test_late_card_ui` | Rapid chip/class/logout response ordering cannot restore old recommendation; actions disabled while pending; **control**: Latest response renders correct card; **mutant**: Use unscoped cached card |
| O85 | NFR-001 | C12 | T048 / T047 / T054 | `tests/integration/test_pedagogical_recommendations.py::test_advisor_latency` | 1000requests/20sessions/2tenants serverp95≤200ms,p99≤400ms;card≤500ms incl150debounce/100RTT;noLLM; **control**: Uncached and cached paths recorded; **mutant**: Benchmark only hot pure function |
| O86 | D-005, FR-017 | C03 | T042 / T042 / T053 | `tests/unit/test_pre_contracts.py::test_v1_compatibility` | Original v1 definitions/fixtures unchanged;v2 closed metadata;v1 list legacy-only;v2 version wrappers; **control**: Manual45/5E still usable in provisioned rollout; **mutant**: Add required PRE fields to v1 |
| O87 | FR-018, D-005 | C08 | T052 / T051 / T053 | `tests/integration/test_pre_projection.py::test_projection_parity` | Advice selection/hash/reasons/override on detail/list/review/teaching/DOCX/PDF;old exports unchanged; **control**: Original v1 projections remain parseable; **mutant**: Drop PRE metadata at export or DTO |
| O88 | FR-018, FR-015 | C10 | T052 / T051 / T053 | `tests/integration/test_pre_projection.py::test_assessment_after_switch` | Fallback objective change revalidates pinned question/rubric;incompatible fails with old revision retained; **control**: Compatible links preserve hashes; **mutant**: Silently retain mismatched assessment |
| O89 | FR-018 | C03 | T052 / T051 / T053 | `tests/integration/test_pre_projection.py::test_clone_actor` | Clone uses current actor/profile newrecommendation/newDRAFT;old history untouched; **control**: Own original still readable; **mutant**: Copy expired/other actor advice authority |
| O90 | FR-016, NFR-004 | C11 | T043 / T043 / T053 | `tests/integration/test_pre_schema.py::test_profile_immutability` | Composite tenant/classFK,exact seats,≤30days,immutable revision;legacy-null PRE fields valid; **control**: Valid profile revision commits; **mutant**: Cross-tenant link or future forged validity |
| O91 | FR-018, NFR-003 | C14 | T043 / T043 / T053 | `tests/integration/test_pre_schema.py::test_recommendation_binding` | V2 recommendation full snapshot/class/choice/context matchesDB;forged binding rejected; **control**: Exact stored primary binds; **mutant**: Trust client metadata with unrelated recID |
| O92 | FR-016, FR-017, EC-006 | C12 | T044 / T047 / T053 | `tests/integration/test_pedagogical_recommendations.py::test_annotation_completeness` | Missing PRE annotation/source/resource family409;explicit admitted empty spoken resources valid; **control**: v1 packet still readable in manual lane; **mutant**: Neutral score for missing scientific metadata |
| O93 | FR-018, NFR-008, A2.3 | C12 | T058 / T057 / T065 | `tests/unit/test_pedagogy_advisor.py::test_research_calibration` | Weights are expert-elicited and versioned (`pre-policy-v2`, `CR<0.10`, recorded dissent); independent30lesson context corpus;benchmarkNOT_RUN until actual outputs; **control**: Recorded primary-source documentation findings; **mutant**: Present hand-tuned or model-authored weights as calibrated, or report competitor failure/learning benefit without trial |
| O94 | FR-017, FR-005 | C04 | T046 / T045 / T053 | `tests/unit/test_pedagogy_advisor.py::test_transition_timing` | Candidate minimum includes movement/setup;45/90period exact;SHORT_SEGMENTS≤8min with no addedtime; **control**: Outside application separate; **mutant**: Ignore transitions to force feasible timing |
| O95 | FR-018, FR-009 | C04 | T052 / T051 / T053 | `tests/integration/test_pre_projection.py::test_teacher_override` | Feasible manual edit recordsTEACHER_MODIFIED+reason but original score remains history; new context needs newrec; **control**: No-op retainsAS_RECOMMENDED; **mutant**: Change original score/context from echoed JSON |

<!-- pre-obligations:end -->

---

# Amendment 2 (2026-09-11): Expert-calibrated policy, verified AI rationale, deferred learned calibration

**Status:** Draft decision. Supersedes the *calibration and learning posture* of the PRE amendment in this plan while preserving every v1 control (O01–O95). No functional-requirement text changes: this tightens implementation of FR-017 (pruning/ranking) and FR-018 (explainable recommendation) and records program-level scope containment.

**Inputs:** teacher/curriculum review, assessment/evidence review and technical-lead review of this repository; the policy-calibration, rationale-faithfulness and data-availability analyses recorded in the authoring session.

## A2.1 Findings incorporated

| # | Finding (evidence) | Plan consequence |
|---|---|---|
| F1 | The four-factor `35/30/20/15` model is a hand-tuned additive linear function of a non-additive phenomenon; the repo labels it `UNCALIBRATED_PRODUCT_HEURISTICS` and documents a coupled "bridged" model (`docs/pedagogical-relations-and-calibration.md:216-225,229-324`). | Calibrate weights with an expert panel; keep relations/feasibility deterministic; add explicit friction relations. |
| F2 | No public dataset trains context-dependent pedagogical-strategy preference; the nearest transfer (OpenBookQA) measured ~28.6–30.2%, near chance, and all repo checkpoints were rejected (`docs/implementation/production-ml-readiness-20260906.md`). | Do **not** train learned L2 now; never repurpose public/derived data as labels. |
| F3 | ~30 teachers will not produce deliberate labels and want a complete system. | Passive override telemetry only; no labeling burden; learning deferred and evidence-gated. |
| F4 | An LLM that scores and self-explains produces unfaithful post-hoc rationales; `research.md:227` already forbids model-authored scores/citations. | AI may phrase reasons only from computed factors; a verifier rejects ungrounded clauses. |
| F5 | This feature is unbuilt while adjacent `library/**` and `specs/001` (LLM auto-scoring) exist; spec 001 claims (65% grading / 85% precision) contradict the no-auto-grading boundary. | Contain scope; quarantine auto-grading language; no runtime AI scorer. |
| F6 | A1–A6 as a concept-demo precondition over-scopes the implementation. | Reclassify A1–A6 as field-phase gates; the synthetic-demo acceptance is the feature's evaluator/verifier, benchmark and role-separated review. |

## A2.2 Decision (the best option)

**Deterministic, expert-calibrated selection + verifier-grounded AI rationale + deferred, evidence-gated learned calibration.**

| Layer | Responsibility | Implementation |
|---|---|---|
| L0 feasibility | Hard CSP; authoritative; never approximated | `prune` (unchanged) |
| L1 relations | Explicit, versioned, monotonic; deterministic classroom-management friction terms | `score`/policy registry |
| L2 selection | **Expert-elicited (AHP) weights** in `pre-policy-v2`; frozen-vector + monotonicity tested; no model/learned weights at runtime | `pedagogy_advisor.py` + policy loader |
| L3 rationale | Optional model **phrases** exactly two Vietnamese reasons from computed factor contributions, prune codes and principle IDs; verifier rejects ungrounded clauses; deterministic fallback | new rationale service + verifier |
| L4 content generation | Unchanged model generation with independent semantic verifier | existing 002 controls |
| L5 perception | Optional model proposes curriculum annotations as untrusted draft; schema-validated; human fallback | `lesson_curriculum.py` admission |

Explicit non-decisions: no runtime LLM scoring or AI-selected strategy; no training on public/derived data; no learned L2 until the A2.4 gate is met; promotion only via `governance/acceptance.py` + `ml/promotion_registry.py`.

## A2.3 Expert-calibration scope (Tier 1)

Panel of 5–7 KHTN teachers + 1 pedagogy specialist. AHP pairwise criteria and factor tables; `CR < 0.10` per matrix; geometric aggregation with recorded dissent. `pre-policy-v2` binds panel/method/date/matrices/CR/aggregation/dissent/hashes and replaces `UNCALIBRATED_PRODUCT_HEURISTICS` with `EXPERT_ELICITED_POLICY_V2`. Invariants: `w_M ≥ w_E`; higher ICL never demotes Strategy D; **feasibility can never be compensated by score** (`validate_pre.py:56`, O70). All frozen vectors (`examples/pre-vectors.json`, `build_pre_examples.py`) recomputed and `validate_pre.py` regenerated passing. One-off compensated workshop, not ongoing labeling.

## A2.4 Data and learning gate

- **Now:** passive, content-free telemetry — selected/fallback rate, declared teacher override + reason, prune-reason counts (`plan.md:261`); no child text or profiles.
- **Learned-L2 gate (all required):** ≥N independent override events across ≥M distinct contexts, plus a time-split holdout never used in calibration; constrained Bradley-Terry/ordinal model with edge-constrained monotonicity and the expert policy as prior; promotion only through the acceptance registry.
- **Public data:** may inform priors/literature only, never labels. The measured ~chance transfer blocks any transfer-based claim.

## A2.5 Program scope containment

- `library/**` and sibling specs stay behind flags and **cannot write learner evidence**.
- Auto-grading (spec 001) language quarantined; no surface may claim automatic scoring, root-cause diagnosis, 65% grading-time or 85% precision.
- A1–A6 are field-phase gates; this feature's synthetic-demo acceptance is its evaluator/verifier set, benchmark and role-separated review.
- A3 vendor remains a required *field* integration, not a demo dependency.

## A2.6 Phased roadmap (maps onto T001–T066)

| Phase | Weeks | Content | Exit gate |
|---|---|---|---|
| 0 | 0–2 | Baseline freeze; move legacy `server.py`/`app.js`; flag `library/**` + specs 001/002; publish honest status (MVC UNMET, ML NO-GO) | Reproducible baseline; `test_boundaries` + `test_application_boundary` green |
| 1 | 2–8 | PRE advisor + `pre-policy-v2` (AHP) + L3 rationale verifier + template CV5512 assembly + override telemetry | O96–O101 pass; frozen vectors/monotonicity; 4/5 teachers unaided; `<5ms` |
| 2 | 8–16 | One reviewed unit; import-burden reduction; paired time study incl. coding time; override accrual | Capture <30s median; honest time report; no fabricated completion |
| 3 | conditional | Learned L2 only if A2.4 gate met | Holdout + registry promotion |
| 4 | conditional | Field A1–A6 | Real partners/vendor/legal |

## A2.7 New obligations (append to the ledger)

Selectors are **planned**, not existing test claims. Owners default to the implementing maintainer; panel/educator decisions are owned by accountable reviewers.

| ID | Sources | Consumer | Implementation / evaluator / verification | Planned selector | Oracle; nearest control; rejected mutant |
|---|---|---|---|---|---|
| O96 | FR-017, SC-005, A2.3 | C12 | T058 / T057 / T065 | `tests/unit/test_pedagogy_advisor.py::test_expert_policy_provenance` | Policy v2 binds panel/method/date/matrices/`CR<0.10`/dissent/hashes; weights integer and versioned; **control**: valid AHP record with recorded dissent; **mutant**: accept model-authored or undocumented weights |
| O97 | FR-017, O93, A2.3 | C12 | T058 / T057 / T065 | `tests/unit/test_pedagogy_advisor.py::test_policy_invariants` | All frozen vectors recomputed; `w_M≥w_E`; ICL monotonicity; feasibility never compensated by score; stable ties; **control**: Movable32/kits8→A400; **mutant**: a weight change silently alters an immutable stored score |
| O98 | FR-018, SC-005, A2.2 | C12 | T060 / T059 / T065 | `tests/unit/test_pedagogy_advisor.py::test_rationale_faithfulness` | Each of the two reasons maps to a computed factor/context/principle; invented citation/efficacy probability rejected; deterministic fallback when model absent; **control**: valid factor-grounded reason passes; **mutant**: LLM rationalizes an infeasible or ungrounded choice |
| O99 | NFR-004, A2.4 | C12 | T061 / T061 / T065 | `tests/integration/test_pedagogical_recommendations.py::test_override_telemetry` | Content-free selected/fallback/override events; no child text/profiles; teacher not required to label; **control**: override stores declared reason; **mutant**: store learner prose or block advice until labeling |
| O100 | A2.4, NFR-008 | C12 | T062 / T062 / T065 | `tests/unit/test_pre_contracts.py::test_learning_gate` | Training/reflection refuses without gate+holdout; public/derived transfer rejected; promotion only via acceptance registry; **control**: expert policy remains default; **mutant**: promote a model without independent holdout |
| O101 | A2.5, NFR-004 | C03/C12 | T063 / T063 / T065 | `tests/integration/test_application_boundary.py::test_scope_containment` | No runtime model scoring path; `library/**`/sibling cannot write learner evidence; auto-grading language absent from surfaces; **control**: approved deterministic advisor path; **mutant**: mount a model scorer or library evidence write |

## A2.8 Amendment 2 handoff

T056–T066 extend PRE Phases A–D. Semantics of O01–O95 are unchanged except O93, which now reads: weights are **expert-elicited and versioned**, not "uncalibrated," and the benchmark remains `NOT_RUN` until executed. Product acceptance stays blocked for any unexecuted evaluator, failed outcome, missing authorization or live qualification.
