# Consumer and control inventory

All paths are relative to repository root. Existing behavior is source-reviewed; proposed controls are marked new. Old 002 C01–C14 remains an inherited inventory and must be reconciled in W0.

| Surface / category | Existing files and query boundary | Bound fields / proposed controls | Exact handoff and nearest control |
|---|---|---|---|
| C01 discovery/query | web/lesson-plans.js refreshList; domain/lesson_planner.py list_plans | title, status, concept, duration, schema_version; search/filter/sort/page controls | edited title appears in rows/counts/pickers; 26 rows→25+1; other tenant absent |
| C02 selection/pickers | web/lesson-plans.html/js refreshCatalog; api/pedagogical_recommendations.py | class/concept/profile revision; NEW Equipment/Room/Pace chips, clear override, PRE card and reason drawer | clear chip restores verified profile; no equipment escalation; unavailable fallback has reason and disabled action |
| C03 mutation/readback | lesson page, api/lesson_plans.py, application/pedagogical_recommendations.py | selection/hash, expected_revision, action idempotency; NEW Generate/Plan B/recompute | request→job→publish→reopen exact strategy/logistics; stale 409 creates zero jobs; unaffected class retained |
| C04 profile management | api/pedagogical_recommendations.py, application list_profiles/_view | validity, inventory timestamps, context; NEW authorized publish/revoke/page UI | profile revision becomes current; current manager capability required; teacher has read-only control |
| C05 editing | web/lesson-plans.js rebalancedContent; domain/lesson_editor.py | activity order/duration/locks/objective links/TEACHER_MODIFIED reason | per-period allocator preview then save; impossible budget 422; no-op keeps hash/revision |
| C06 calculation/processing | application/lesson_provider.py and lesson_worker.py; durable_jobs/job inputs | SelectedExecutionSpec, frozen source hashes, lease, publish fence | selected spec before generation; actual phases/groups/resources checked after; crash/revoke races cannot publish stale output |
| C07 review/audit | web/lesson-plans.js renderActions/review; domain/lesson_planner.py review | checks, decision, reason, actor/revision/hash | five explicitly selected checks and independent reviewer; prior approvals cannot apply to new content |
| C08 preview/teaching | web/lesson-plans.js startTeaching; NEW shared projection consumer | execution steps, materials, roles, selection reasons, period times | same revision/projection hash as export; pause/resume/navigation preserve timer and context |
| C09 downloads/reports | application/lesson_exports.py, lesson_worker.run_export_once, rendering/lesson_plan.py | versioned projection, review snapshot, activity/criterion/evidence IDs; DOCX and NEW PDF | worker→download→independent XML/PDF parser; full fields match projection; old export bytes unchanged |
| C10 assessment link picker | application/lesson_assessments.py; web/lesson-plans.js linkAssessment | question/rubric version/hash, activity/objective/criterion IDs | switch incompatible objective blocks or explicitly requires relink; no auto-select-first or silent dropped links |
| C11 feedback and supervision | web/teacher_review.js, student_exam.js; api/evaluations.py, domain/evaluation_review.py | criterion points, anchor offsets, answer hash, confirmation/retraction, review queue filters | teacher and authorized student see identical approved evidence; pending cannot update authoritative mastery |
| C12 mastery/diagnosis/item picker | domain/knowledge_diagnostics.py, adaptive_recommender.py; api/analytics.py, web/instructional_planner.js | evidence band/coverage/freshness, graph paths, item IDs; refresh/target/assign controls | no-deficit/UNKNOWN/truncated distinct; completed item backfills; foreign class/learner denied |
| C13 aggregate→PRE | NEW domain/mastery_context.py adapter; PRE explanation UI | aggregate_revision/hash, covered/eligible counts, bins, UNKNOWN reason | no student IDs/text in response/log/export; new source revision invalidates only affected context |
| C14 external audit/assignment | existing vendor integrations + NEW LTI adapter/operator status | deployment/context/resource/line item, confirmed grade revision and receipt | launch→deep link→delivery→result readback; collision/replay/wrong context denied; local-only control works offline |

Mutated/new entities: immutable selected execution record, plan v2 revision/projection, policy version, criterion evidence revision, trusted mastery projection, classroom aggregate, evaluation manifest and LMS receipt. Field validation/lifecycles are in data-model.md. No inline SVG chart or separate visualization is needed to specify these changes.

Cross-cutting transitions: every async consumer keys requests by session epoch/class/concept/profile/plan identity. Class change, concept clear, override reset, account change and logout invalidate dependent UI state before accepting another response. Aborting fetch does not cancel committed server work; revisit through authorized history. Status polling must enforce ownership each time. Profile list pagination must filter BEFORE count/paging. Render explanation/teacher text as text, never arbitrary HTML.

Six-category check: discovery C01; selection C02/C10; mutation C03/C04/C05/C11; calculation C06/C12/C13; reports C08/C09; audit C07/C11/C14. Exclusion: no automatic child classification or cross-school learning; no real outreach/provider submissions during this planning turn.

## Algorithm consumer additions

| Surface | Fields/controls and source path | Required handoff |
|---|---|---|
| C15 training/evaluation/operator release | ml/train.py,train_embedding.py,selection.py; scripts/evaluate_sealed_corpus.py; ml/serve.py; CLI task/objective/catalog/partition/config/registry selectors | content status and family custody before model creation; exact ScoreContract through selection/calibration/sealed/API; no stale policy or prototype view |
| C16 curriculum intake/admission | scripts/build_curriculum_ontology_draft.py,admit_curriculum_ontology.py; domain/lesson_curriculum.py; source/claim/outcome/review selectors and publication | draft remains unreviewed; claim bytes/hash/locator/graph/reviewer identity checked; every generated lesson binds admitted IR |

C11 scoring now binds canonical answer offsets/tick scale/evaluator kind/provenance; review queue filter/count and student highlight must agree. C12 class-plan filters/page controls must not change the population denominator or global top-deficit ranking. C06 generation binds selected execution, source coverage, scheduler version and rejected-claim report. A caller cannot turn a curriculum display permission into training eligibility. Export consumer C09 retains scientific bindings while protecting student-specific feedback scope.

## Remaining-gap consumers

Existing teacher/student/preview/teaching/export/ML/LMS consumers are refined in [resolution plan](resolution-plan.md) and [contracts](contracts/resolution-contracts.md). New lineage readback is scoped to the same teacher/student feedback authority; counts and paging share a snapshot. Offline intake adds distinct classifier, blind validator, human reviewer and custodian consumers with separate write authority and immutable receipts. Training and serving cannot mutate rights, labels, partitions or promotion authority. Their source→action→readback and negative controls are in [data-program.md](data-program.md) and the supplemental RG ledger.
