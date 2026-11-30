# Competitive MVC consumer and control research

Date: 2026-09-13. Status: **planning / current-source inspection by AI**. No browser, worker, model or acceptance run was executed for this document. Existing routing status and historical evidence are inventory, not fresh completion evidence. This file complements feature 004 rather than replacing its O01–O36 obligations.

## Scope and evidence boundary

The targeted competing workflows are MagicSchool lesson/rubric/feedback preparation, Wayground differentiated assessment delivery and reporting, and Azota Vietnamese assessment/grading/export workflows. The competitor research document supplies externally sourced feature claims; this file establishes what our own consumers actually require. A UI button or endpoint alone establishes neither parity nor educational quality.

An AI agent may act as a fictional teacher, learner, reviewer, school administrator or external receiver operator in an isolated synthetic tenant. Each such result must say `verified_by=AI` and `evidence_scope=synthetic_mechanics`, bind the actor, model, fixture and executed surface, and retain failure evidence. That label cannot mean an authentic teacher reviewed content, a child learned, a school authorized use, a provider accepted production traffic or a human saved time. The actual application worker must be a separately started process using real database/outbox transactions. Calling a helper directly or asking an agent to narrate processing is insufficient.

Read for this inventory: `.specify/memory/constitution.md`, feature 004 `consumer-research.md`, `feature_list.json`, `docs/general_harness/harness.md`, and the API/domain/application/web files cited below. Constitutional references to legislation are project policy context, not newly verified legal advice.

## Existing and missing consumer inventory

### C005-01 — Source library, citations and question reuse

**Present:** `web/library.html` and `web/library.js` expose upload, metadata, search, archive inclusion, source selection, generation settings, saved presets, cancellation and draft decisions. Actual controls include `upload-form`, `upload-title`, `upload-file`, `search`, `archived`, `topic`, `level`, `language`, `count`, `format`, `difficulty`, `depth`, `provider`, `existing-question`, `existing-answer`, `preset`, and `questions`. Native upload accepts PDF/DOCX/TXT; the page tells teachers to OCR scans before upload. Local generation is explicitly extractive cloze. External-provider mechanics already exist.

**Write/read chain:** `api/library.py::upload/change/generate/revise_question/decision` → `library/contracts.py` → `library/service.py`, `library/questions.py` → document/version/passage/job/question/revision rows → `library/worker.py` → scoped document/job/question reads → browser previews and citation drawers. Mutated fields include title, metadata subject/grade/course/book/edition/chapter/topic/tags, visibility, `shared_with`, document state/revision/current version, passage locations/hashes, generation selections/settings, question content/answer/explanation/choices/additions, citations, validation, mapping decision and approval state. Selection pins `document_id`, `version_id`, page/section/passage constraints; downstream question consumers must preserve these exact bindings.

**Missing or unqualified:** no demonstrated end-to-end promotion from `library_questions` into assessment `questions`/rubric revisions. Source-bound lesson reuse must also be explicitly traced rather than assumed. OCR is not currently integrated. Extractive mode does not substantiate open-ended generation parity; real provider quality and actual provider account behavior remain unqualified.

**Planned controls:** “Use in assessment” with target concept/rubric editor and an explicit preview of source lineage; “Use in lesson”; publication warning for stale/deleted/restricted sources. Add an explicit bridge entity/receipt, never copy only question text. Stable mapping must bind source version, library question revision, assessment question/rubric version, content hash, actor, scope and evaluation policy.

**Exact cases:** generate 3 questions from selected passage P1; all three emitted citations must belong to the packet and index exact original text. Invented P2 citation rejects the entire unsupported approval; a genuine P1 citation survives. Change only source visibility from SCHOOL to PRIVATE: unauthorized colleague loses preview/download, owner remains authorized. Delete source S: dependent new publication is denied, S's originals/passages are removed according to policy, unrelated source T hash remains identical. Promote approved revision 2 twice with one idempotency key: one assessment question and one bridge receipt; draft/stale/foreign revision promotion creates zero assessment questions.

### C005-02 — Lesson preparation and source-to-class handoff

**Present:** `web/lesson-plans.html` / `.js`: `class-select`, `concept-select`, `lp-title`, `lp-duration`, `lp-size`, `generate`, `plan-actions`, `review`, `exports`, `teaching`, `plan-list`. `api/lesson_plans.py::create_plan/edit_plan/submit/review/link_assessment/create_export`; v2 `create_bound_plan/review_v2/get_projection_v2`. `application/lesson_worker.py`, `lesson_provider.py`, `lesson_assessments.py`, `lesson_exports.py`; domain `lesson_planner.py`, `lesson_editor.py`, `lesson_contracts.py`.

**Mutations/consumers:** class/concept/title/duration/class size and source/selection context → queued generation → structured objectives/activities/materials/assessment links and revision → edit/review decision → v2 projection → plan list/detail, instructional handoff and downloaded plan. `expected_revision` and rendered content/source hash must survive the editor and approval handoff; export must consume the approved pinned revision.

**Gap:** one supported KHTN workflow needs coherent navigation from source to lesson to reusable assessment. Class context, selected pedagogical strategy and source citations must survive all revisions. Merely producing plausible lesson prose cannot qualify lesson usefulness or curricular alignment. Add keyboard-accessible structured editing and an explicit explainable differentiation choice before claiming competitive preparation parity.

**Exact cases:** select class A/concept X and 45 minutes; verify persisted and rendered activity durations sum to 45 (the exact activity shape will be frozen in the fixture). Switch to class B while A's generation GET is delayed: final detail/list/assessment picker contains only B context. Edit revision 2 after another session publishes revision 3: old review returns 409, no new approval/export. Valid revision 3 control succeeds. Export student-facing material without teacher answer key and verify parsed document sections independently.

### C005-03 — Question bank, formats and structured rubrics

**Present:** `web/question_studio.html` / `.js`: `concept`, `difficulty`, `title`, `prompt`, `outcome`, `criteria`, `add-criterion`, `question-form`, `questions`. `api/questions.py::QuestionCreate/RubricCriterion/create_question/list_questions/get_question/update_question` → `domain/assessment_authoring.py` → versioned question/rubric → bank and assignment reads. API exposes evaluator kind, targets, unit/tolerance information, tick scale, maximum ticks and allowed tick values; visible authoring must be checked for complete coverage of these fields.

**Mutations/consumers:** question concept/title/prompt/outcome/difficulty/status/version; rubric criterion IDs/names/descriptions/exemplars/misconception codes/max points and evaluator/tick policy → question list/filter → question detail/version → assignment snapshot → scoring input → teacher criterion editor → student feedback/report. Catalog values are not trusted until form save and API readback match.

**Gap:** library supports MCQ/true-false/short answer content, while the student assessment UI is a textarea per question and the authoring API is structured free response. Shared labels do not prove playable format parity. Plan an explicit question-type contract, separate renderers, validated answer schemas, scoring behavior and revision migration. Preserve source-grounded free-response rigor as the differentiator. Do not promise all question types a competitor offers without a scoped inventory.

**Exact cases:** two criteria at 100 and 50 maximum ticks, allowed ticks [0,50,100] and [0,25,50], scale 100; save/load/edit/reload preserves all values; 75 ticks for the first criterion rejects 422 with zero revision write. Duplicate criterion IDs reject. MCQ answer key is never included in student launch response; teacher key control contains it. Editing live prompt/concept/rubric does not change a previously submitted snapshot or its evaluation.

### C005-04 — Assignment publishing, learner work and recovery

**Present:** `api/submissions.py::AssignmentCreate/create_assignment/student_assignment/save_draft/submit/assignment_status/submission_status`; `domain/assignments.py::create_assignment/get_student_assignment`; `student_drafts.py`, `student_submissions.py`. `web/student_exam.js::renderQuestion/saveDraft/pollStatus/loadAssignment`: assignment picker, text answers, immediate save and submit, 15-second autosave and formula preview. API stores class/title/question IDs/start/due/time limit/late policy/auto-approval; `create_assignment` currently inserts `PUBLISHED` directly and demands ACTIVE questions.

**Chain:** published question selection → assignment → enrollment-scoped student GET → raw answer/draft → immutable question/rubric/answer snapshot and idempotency receipt → scoring outbox → `worker.py::run_scoring_once` → evaluation → status/feedback UI. Add the missing teacher-facing assessment composer as a coherent control surface, preserving existing collaboration task APIs: `/assessment/assignments` and `/assignments` (team handoff) are different concepts and must not be conflated.

**Observed source risks to reproduce first:** local draft keys contain assignment/question IDs but no actor or tenant; dirty edits are indexed only by question ID; changing assignment can leave old dirty entries; GET response fencing is absent; the periodic loop polls only the first rendered question; duration is hardcoded to `30` seconds in submission payload. These are source findings, not reproduced runtime bug claims.

**Planned controls:** teacher question picker, draft/publish confirmation, deadlines/time zone, per-learner accommodation preview; learner reconnect/retry/queued/review-pending labels and correct per-question polling; actor-scoped draft persistence and explicit logout cleanup. Timing must be measured from actual interaction with interruption policy, or labeled unavailable; remove invented duration.

**Exact cases:** submit same answer/key twice returns same submission ID and one outbox intent; changed payload with reused key rejects and leaves initial answer unchanged. Offline save → reconnect → GET returns exact Vietnamese text; another learner on same browser never sees it. Switch assignment A to B with dirty A response: A data remains in A and B remains byte-identical to control. Two questions complete in reverse order: both show correct status without reload. Due at 10:00:00+07:00: 09:59:59 accepted and 10:00:01 denied under the frozen no-late policy, with explicit boundary equality test. Kill the separate worker after claim and before commit: restart finishes once with no duplicate evaluation.

### C005-05 — Teacher scoring review, correction and student feedback

**Present:** `api/evaluations.py::review_queue/approve/override/correct/retract/lineage/batch_approve`; `domain/evaluation_review.py::_apply_criteria/_apply_score/approve/correct`; `domain/evidence_events.py`. `web/teacher_review.js::renderItem/refresh` shows answer evidence anchors, criterion results, numeric total override (`step='0.5'`), reason input and approve. Student status renders `Điểm` and diagnostic confidence; it does not currently render an explicit authority-state distinction.

**Mutations/consumers:** evaluation criteria/ticks/total/confidence/reason/state/review flags → approved authority revision/event → projection outbox/watermark → student status, review queue, lineage, diagnostics and applicable exports. The actual model artifact/config/policy execution identity must match feature 004 O33.

**Gap:** total-only UI does not expose criterion tick edits supported by API. Correction/retraction endpoints need browser controls and lineage readback. Queue filters/pagination need controls and scoped identity assertions. Draft probability-like confidence and final score labels need redesign. Old class responses can replace new queue contents without request fencing.

**Exact cases:** criterion ticks [100,25], scale 100 → total 1.25 in queue/API/student/report; total-only 1.50 with unchanged criteria rejects 422 REVIEW_VALUE and zero authority events (planned feature 004 obligation). Approve → separate projection worker → authority readback; then correct to [50,25], expected revision → total .75 and next watermark; retract → evidence absent from authoritative aggregates while immutable history persists. Neighbor learner stays unchanged. Pending model score never changes mastery. Foreign tenant and unauthorized same-school teacher get 403 on mutation with zero writes. Unicode evidence offsets must select exact original substring containing combining characters and emoji. A different late class response must never overwrite current class queue.

### C005-06 — Differentiation and instructional follow-through

**Present:** `api/analytics.py::instructional_plan/learning_path`; domain `instructional_planner.py::class_plan`, `adaptive_recommender.py`, `knowledge_diagnostics.py`; `web/instructional_planner.html` / `.js`: class selector, heatmap, deficiencies, actions, student UUID input, load-path. Broader workspace `instructional_planner`, `instruction.py`, `workflows.js` and `pre_card_logic.js` support diagnostic/instructional workflows; `team.js` supports teacher handoff.

**Mutations/consumers:** approved evidence and scoped class roster → concept gaps/severity/coverage → recommended intervention/group → selected activity/check → immutable administered membership → reviewed results → exit check and updated projection. A differentiated assignment needs a separately versioned child form, parent relation, objective/rubric equivalence and assigned learner membership. This is a proposed extension; difficulty dropdown alone is not equivalent.

**Gap:** replace raw student UUID entry with authorized roster search and selected learner context. Add inspectable scaffold choices (reading simplification, hints, practice amount, time allowance) with original objective retained. Accessibility variants must be evaluated on actual rendered and downloaded forms. Do not infer disability labels from results.

**Exact cases:** freeze 4 fictional learners: S1/S2 need support, S3 succeeds, S4 has no observation. Group includes exactly S1/S2, no “failed” S4. Produce base and scaffolded forms with same objective and maximum ticks; answer key remains hidden in both. Assignment preview and server readback preserve exact member set. Correct S1 source evidence before assignment: stale group requires refresh; already administered historical membership stays unchanged. Exit success for S2 updates S2 only; absent S1 stays unobserved rather than improved.

### C005-07 — Class analytics, evidence explanations and progress

**Present:** `api/analytics.py`, `api/trends.py`, `domain/aggregate_snapshot.py::_evidence_rows/_concept_snapshot/build_snapshot`, `knowledge_diagnostics.py`; `web/overview.js`, `partition-model.js`, `curriculum.js`, `instructional_planner.js`. Imported result projections and model-evaluation projections coexist; they must be inventoried separately.

**Query chain:** selected tenant/class/student/period/concepts → enrollment identity set → admitted evidence revisions → latest-per-student → numerator/denominator/coverage/uncertainty → chart/card → drilldown → source detail → instructional action. Every filter and pagination boundary must preserve the same identity set. Cache/query hashes and projection watermark must be visible in evidence, not necessarily normal product copy.

**Gap:** coherent teacher-readable “why this group / what changed / what is missing” across imported results and confirmed assessment evidence. Avoid silently merging unlike rubric/time/assessment conditions. Feature 004 O28/O32 must close pending-admission and pinned-concept consistency before progress claims.

**Exact cases:** preserve existing E02 control: q3=11/42, q1=3/42, overlap=2, union=12, q4=38/42. Missing observations do not increment failures; empty second class returns zero coverage with no fabricated percentage. Approve/correct/retract the assessment path and independently recompute both learning-path and aggregate results from recorded events. Change live question concept X→Y: old submission stays X. Delayed old-period response cannot overwrite current-period chart or its drilldown target.

### C005-08 — Comments, exports and destination integration

**Present:** `api/reporting.py::batch/queue/revise/approve` → `domain/reporting.py`; `web/reporting.js` supports drafting, structured edits, approval and export. `api/exports.py::create_export/export_manifest/download` → `application/exports.py` → `worker.py::run_once`. Lesson exports are a separate pipeline. `api/vendor.py::register/enqueue/get_delivery` → `domain/vendor.py` → `worker.py::run_vendor_once`; connection registration currently names `local-synthetic-receiver` and `SYNTHETIC`.

**Mutations/consumers:** selected learners/period → comment clauses/evidence/version/rendered hash → approval → export manifest/revision/profile → real export worker → CSV/XLSX bytes → independent parsing → delivery mapping/receipt → destination readback. Vendor mappings contain entity type/internal ID/external ID/validity interval and cannot default-match display names.

**Gap:** assess exactly whether confirmed free-response evaluations feed comments/export or remain a separate model. Do not claim feature 004 O29 closure using imported-result exports only. Plan an explicit grading export profile if needed. Native LTI/AGS/OneRoster routes E28–E30 are external-blocked; a local receiver can close synthetic mechanics only. Native provider authorization, profile contract and receiver receipt are separate from a successful file download.

**Exact cases:** approved current comment for S1 exports once; DRAFT/LOW/STALE/foreign class/wrong period S2–S6 excluded. CSV and XLSX parse to identical ordered student IDs, revision IDs and exact score/text values; formula-like names are safe string cells. Correct source after manifest dispatch: contract specifies either immutable pinned historic export or blocked stale delivery, never silent mixing. Lost delivery acknowledgment and retry produces one destination record with identical payload digest; wrong mapping validity or unsupported destination profile rejects before queueing. Reconcile actual synthetic receiver readback and label it synthetic.

### C005-09 — School administration, collaboration and trust

**Present:** `api/auth.py`, `oidc.py`, `roster.py::classes/students/student`; `domain/scope.py`, governance authorization; `api/collaboration.py`, `domain/collaboration.py`; `web/team.js::refreshTeam/openAssignment/openTask/completionForm`. Library policy/accounting/admission enforce provider and scope controls. Source deletion/retention/object recovery already have substantial E21 routes.

**Mutations/consumers:** actor role/grants/enrollment/validity → classes/student picker and API authorization; handoff assignee/purpose/due/member snapshot/state/version/contributions → inbox/detail/source drawer/completion/audit. Provider configuration/quotas/call receipts → worker admission → usage and administrator summaries. A coherent school-admin interface remains to be inventoried/implemented rather than inferred from operational settings.

**Planned controls:** scoped school roster/role lifecycle and provider-policy screen, usage/unknown-cost counts, audit lookup, deletion request state and restore rehearsal result; all model/AI-review labels unambiguous. Read-only school admin views should avoid exposing raw child answers when unnecessary. Operator-only pool configuration is not delegated to classroom teacher accounts.

**Exact cases:** grant expires at T: T−1 allowed and T+1 denied; unchanged authorized teacher succeeds. Revoke role during active session: next sensitive request denied. Handoff accepts exactly assigned member set; unknown member completion rejects atomically; ABSENT remains absent. Set two-tenant in-flight capacity 1: actual concurrent workers cannot exceed it; waiting jobs preserve attempts and resume. Inject one failed/unpriced provider call: admin totals include the attempt and show unknown cost, never zero. Delete→backup restore→trusted deletion journal replay removes deleted content while control source bytes remain unchanged.

## Planned executable route contracts

These names are **proposals**, not installed routes or executed tests. Preserve E01–E30 and feature 004 O01–O36. Implementation must add declared routes with owners, complete argv commands, positive/negative controls, fresh artifact destinations, expiry/refresh triggers and nonzero failure behavior. A proposed script becoming present does not change its verdict automatically.

| Proposed route | Existing route dependency | Planned evaluator(s) | Wrong behavior and nearest control | Required proof / owner |
|---|---|---|---|---|
| CMVC-C01 | E21, O16–O18 | `tests/integration/test_competitive_source_bridge.py`; `scripts/rehearse_competitive_source_bridge.py --local` | stale promotion denied; approved exact revision accepted | real library worker, browser, publication/lineage reads; Source integration agent |
| CMVC-C02 | E16–E18 | `tests/integration/test_competitive_lesson_handoff.py`; `scripts/rehearse_competitive_lesson_handoff.py --local` | stale review conflict; current review/export accepted | real generation/export workers, parsed documents; Lesson workflow agent |
| CMVC-C03 | E13, O23–O33 | `tests/integration/test_competitive_question_formats.py`; `scripts/rehearse_competitive_question_formats.py --local` | leaked key/invalid ticks denied; valid type+rubric round trip | teacher and learner browser/network/DB snapshots; Assessment agent |
| CMVC-C04 | E12–E13, O23–O27 | `tests/integration/test_competitive_submission_recovery.py`; `scripts/rehearse_competitive_submission_recovery.py --local` | cross-actor draft and duplicate evaluation rejected; legitimate retry preserved | separately owned scoring subprocess kill/restart and browser readback; Runtime agent |
| CMVC-C05 | E13, E26, O24–O33 | `tests/integration/test_competitive_review_consumers.py`; `scripts/rehearse_competitive_review_consumers.py --local` | total mismatch/pending authority denied; tick-valid confirmation accepted | real projection subprocess, all sibling consumers, parsed scoring export; Scoring integration agent |
| CMVC-C06 | E04–E05, E24 | `tests/integration/test_competitive_differentiation.py`; `scripts/rehearse_competitive_differentiation.py --local` | unobserved learner labeled failed rejected; supported group exact | actual assignment variants and completion reads; Pedagogy simulation agent |
| CMVC-C07 | E02–E03, E25–E27, O28/O32 | `tests/integration/test_competitive_analytics_lineage.py`; `scripts/rehearse_competitive_analytics_lineage.py --local` | wrong denominator/live-concept contamination rejected; pinned control unchanged | independently recomputed query identities, browser source drilldowns; Analytics agent |
| CMVC-C08 | E06–E10, E28–E30, O29 | `tests/integration/test_competitive_export_bridge.py`; `scripts/rehearse_competitive_export_bridge.py --local` | unapproved/foreign records excluded; approved exact rows received | actual export/delivery subprocesses, CSV/XLSX parsers, local receiver readback; Interoperability agent |
| CMVC-C09 | E03, E09–E11, E21 | `tests/integration/test_competitive_admin_scope.py`; `scripts/rehearse_competitive_admin_scope.py --local` | expired scope and hidden failed costs rejected; active user/control cost preserved | two tenants, browser mutation/readback, quota and restore subprocesses; Operations agent |

Each route must include a missing-evidence rejection test and an unaffected control. Changing a cited implementation, dependency, fixture, schema, model, source license, route or policy invalidates its old verdict. No route may exit successfully when a child is skipped, unavailable or lacks artifacts.

## AI scenario panel and synthetic acceptance package

Plan independent roles: (1) teacher actor performs source→lesson→assignment→review→report tasks; (2) learner actor exercises ordinary/incorrect/adversarial/offline answers; (3) school-admin actor tests scope, quotas and deletion; (4) adversarial reviewer designs escape cases without approving its own outputs; (5) verifier recomputes artifacts and audits coverage. Separate accounts and hidden answer controls are mandatory; two copies of one model giving the same answer are not independent subject review. Roles can run serially if concurrency is limited.

Record model/version/prompt/task/fixture IDs and exact expected-versus-observed states. The rubric reviewer may issue **AI-reviewed pedagogical plausibility**, never authentic content-review acceptance. Timing is **agent task runtime** with attempts, failures and rework retained; it is not measured teacher time saved. An AI-generated learner answer is synthetic and stays synthetic through every export and evaluation split. AI-origin evidence cannot acquire authentic status by receiving a new filename, a different agent signature, or a manually selected PASS value.

A synthetic package can demonstrate an executable concept across all nine consumer groups without waiting for teachers. It cannot satisfy authentic A1–A6 requirements as currently written. The report must therefore show separate fields for local consumer completion, synthetic AI review, authentic qualification, operating authorization and competitive outcome evidence. Plan every external handoff as a ready-to-execute protocol with inputs, recipient, collection method and acceptance conditions; keep its missing authentic evidence visible.

## Normative obligation consumer aliases

CM-C anchors below bind the master ledger to the detailed consumer groups above. The master dispatcher invokes these complementary proposed routes; it cannot replace browser/worker/artifact proof with its integration selector alone. Paper ingestion and AI qualification are new surfaces, explicitly planned in contracts/interfaces.md.

| Anchor | Obligation | Consumer route / main path |
|---|---|---|
| CM-C01 | CM01 Evidence scope and AI labels | C005-09 / CMVC-C09; `src/khtn/governance/ai_evidence.py` |
| CM-C02 | CM02 Scoring evaluator repair | C005-05 / CMVC-C05; `scripts/compare_scoring_candidates.py` |
| CM-C03 | CM03 Authentic runtime workloads | C005-09 / CMVC-C09; `scripts/benchmark_scoring_runtime.py` |
| CM-C04 | CM04 Data admission and model qualification tooling | C005-01 / CMVC-C01; `scripts/build_scoring_evaluation.py` |
| CM-C05 | CM05 Source ingestion and assessment bridge | C005-01 / CMVC-C01; `src/khtn/application/library_assessments.py` |
| CM-C06 | CM06 Effective search and metadata | C005-01 / CMVC-C01; `src/khtn/api/library.py` |
| CM-C07 | CM07 Source-grounded lesson planning | C005-02 / CMVC-C02; `src/khtn/domain/lesson_planner.py` |
| CM-C08 | CM08 Question bank and blueprint | C005-03 / CMVC-C03; `src/khtn/api/questions.py` |
| CM-C09 | CM09 Structured rubric and answer key | C005-03 / CMVC-C03; `src/khtn/domain/assessment_authoring.py` |
| CM-C10 | CM10 Class feedback and batch review | C005-05 / CMVC-C05; `src/khtn/domain/evaluation_review.py` |
| CM-C11 | CM11 Digital assignment and response lifecycle | C005-04 / CMVC-C04; `src/khtn/domain/student_submissions.py` |
| CM-C12 | CM12 Paper OMR and OCR review | C005-04 / CMVC-C04; `src/khtn/application/paper_assessments.py` |
| CM-C13 | CM13 Teacher authority and criterion editor | C005-05 / CMVC-C05; `web/teacher_review.js` |
| CM-C14 | CM14 Correction retraction and execution lineage | C005-05 / CMVC-C05; `src/khtn/domain/evidence_events.py` |
| CM-C15 | CM15 Differentiated instructional variants | C005-06 / CMVC-C06; `src/khtn/domain/pedagogical_recommendations.py` |
| CM-C16 | CM16 Class longitudinal and competency analytics | C005-07 / CMVC-C07; `src/khtn/domain/aggregate_snapshot.py` |
| CM-C17 | CM17 Reports and feedback artifacts | C005-08 / CMVC-C08; `src/khtn/application/exports.py` |
| CM-C18 | CM18 Resource collaboration and shared libraries | C005-01 / CMVC-C01; `src/khtn/api/library.py` |
| CM-C19 | CM19 Supported LMS and gradebook synchronization | C005-08 / CMVC-C08; `src/khtn/application/vendor.py` |
| CM-C20 | CM20 Identity and tenant administration | C005-09 / CMVC-C09; `src/khtn/governance/authorization.py` |
| CM-C21 | CM21 Privacy retention and rights inventory | C005-09 / CMVC-C09; `src/khtn/library/retention.py` |
| CM-C22 | CM22 Durable worker recovery | C005-04 / CMVC-C04; `src/khtn/persistence/jobs.py` |
| CM-C23 | CM23 Accessibility and honest teacher UX | C005-04 / CMVC-C04; `web/workspace.js` |
| CM-C24 | CM24 Usage budgets and usable-output costs | C005-09 / CMVC-C09; `src/khtn/library/provider.py` |
| CM-C25 | CM25 Competitive paired experiment | C005-09 / CMVC-C09; `scripts/compare_competitive_workflows.py` |
| CM-C26 | CM26 Independent AI critic panel | C005-09 / CMVC-C09; `scripts/run_ai_review_panel.py` |
| CM-C27 | CM27 Monitoring rollback and local readiness | C005-09 / CMVC-C09; `scripts/qualify_competitive_mvc.py` |
| CM-C28 | CM28 A1 authentic AI acceptance | C005-09 / CMVC-C09; `scripts/verify_acceptance.py` |
| CM-C29 | CM29 A2 instructional effectiveness | C005-09 / CMVC-C09; `src/khtn/evaluation/studies.py` |
| CM-C30 | CM30 A3 external integration acceptance | C005-08 / CMVC-C08; `integrations/vendor-intake.json` |
| CM-C31 | CM31 A4 production security acceptance | C005-09 / CMVC-C09; `docs/implementation/deployment-security-intake.json` |
| CM-C32 | CM32 A5 exact-use authorization | C005-09 / CMVC-C09; `docs/implementation/legal-operational-intake.json` |
| CM-C33 | CM33 A6 teacher net time and quality | C005-09 / CMVC-C09; `src/khtn/evaluation/studies.py` |
| CM-C34 | CM34 Final complete reconciliation | C005-09 / CMVC-C09; `scripts/qualify_competitive_mvc.py` |
