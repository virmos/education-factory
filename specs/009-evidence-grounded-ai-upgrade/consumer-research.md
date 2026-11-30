# Consumer and interactive control inventory

Status: Draft009. Existing paths are inspected code; proposed extensions are explicitly labeled. Each row is independently verified at implementation time; sharing a data model does not remove UI/export obligations.

| ID / consumer | Existing entrypoint and control | Existing writer / transformation | Proposed value and exact proof |
|---|---|---|---|
| C01 authoring | `api/questions.py`, `web/question_studio.js`; criterion editor, save, publish | `domain/assessment_authoring.py`, `scoring_contract.py`, `assignments.py` | Add semantic kind selector, component/rubric preview; save→read→publish→read keeps exact kind and rubric revision, including mixed and HUMAN_ONLY controls |
| C02 student submit/status | `api/submissions.py`, `web/student_exam.js`; draft, submit, poll, assignment picker | `domain/student_submissions.py`, shipped worker | Per-criterion incomplete state; no pending zero/final total; late response after account/assignment switch cannot display |
| C03 scoring worker | `worker.py`, `application/assessment_scoring.py` | Provider/local/rule → `semantic_evaluator.py` → validator → evaluation | Router/gateway records one receipt per criterion/attempt; provider or local checkpoint cannot bypass manual policy |
| C04 teacher review | `api/evaluations.py`, `web/teacher_review.js`; state filter, paging, criterion edit, approve/correct | `domain/evaluation_review.py` → authority event | Evidence highlights, warning versus hard rejection, alternative and override rationale; mutation→readback→render; second teacher stale conflict |
| C05 learner feedback | Student status projection in `domain/student_submissions.py`, student page | Effective teacher decision → role-specific view | Same approved ticks/revision, appropriate next step, no internal keys/counterparty data |
| C06 library search/author | `api/library.py`, `web/library.js`; source selection, query, page, generate, review | `library/service.py`, `grounding.py`, `context.py`, `provider.py`, `semantic.py` | Scoped hybrid retrieval; passage/page/hash and source coverage; query/filter/count/page and generation packets checked separately |
| C07 PRE and lesson editor | `api/pedagogical_recommendations.py`, `api/lesson_plans.py`, `web/lesson-plans.js`; context pickers, strategy selection, duration, generate/edit/review | PRE → SelectedExecutionSpec → `lesson_worker.py` → `lesson_editor.py` | Three alternatives cap, hard/soft constraints, section regeneration; selected constraints persist across create/read/edit; stale context disables actions |
| C08 diagnostics/planner | `api/instruction.py`, `web/instructional_planner.js`; learner/concept selection, candidate/check actions | `knowledge_diagnostics.py`, `adaptive_recommender.py`, `instruction.py` | Hypothesis/counterevidence/next-check, unknown/control/recovery; no direct LLM mastery mutation |
| C09 variants/blueprints | `api/assessment_variants.py`, `application/assessment_blueprints.py`, `web/assessment.js` | `application/assessment_variants.py`, `library_assessments.py`, `lesson_assessments.py` | Rubric-rich item and scaffold variants preserve objectives, member access, frozen source; source-to-catalog-to-form-to-readback round trip |
| C10 reports/class analysis | `api/reporting.py`, `api/analytics.py`, `web/reporting.js`, `web/overview.js`; scope/time/source selection, approve | `domain/claims.py`, `reporting.py`, `aggregate_snapshot.py` | Narrative sentence→claim links and exact denominators; list/count/sort/filter/export cannot mix revisions |
| C11 exports | Evaluation feedback export and lesson export APIs; teacher download controls | `application/exports.py`, `lesson_exports.py`, renderers, worker | Independently parse CSV/XLSX/PDF/DOCX as applicable; same effective revision/ticks/text; revoke after queue denies download |
| C12 paper/source review | `api/paper_imports.py`, `web/paper_review.js`; upload, mapping, transcription correction | `application/paper_assessments.py`, source helper modules | Original image/page region ↔ OCR ↔ corrected frozen answer; low-confidence symbols unscored until corrected; actual shipped callsites required |
| C13 review dataset/eval | `api/data_reviews.py`, `web/data_reviews.js`; blind label, commit/reveal, adjudication, withdrawal | `application/data_reviews.py`, `ml/data_custody.py`, comparison scripts | Authentic reviewer authority and sealed family splits; teacher corrections do not automatically become training labels |
| C14 vendor/operations | `api/vendor.py`, `application/vendor.py`, worker and local operations CLI | Outbox → adapter → delivery/readback | One authorized real sandbox assignment/grade round trip; simulator remains synthetic; no assumed live LTI support |

## Boundary and control matrix

- **Transport:** malformed/unknown enum, missing criterion, wrong quote, nonfinite ticks, provider refusal and divergent idempotency; compare exact valid payload.
- **Temporal:** rubric/source edit, publication freeze, correction/retraction and late response; compare unchanged effective revision.
- **Cascade:** corrected criterion → evidence → diagnosis → class narrative → export; obsolete hypotheses disappear from current actionability, historical record remains.
- **Query:** scoped search, filter/order/count/page and export apply effective metadata consistently; 41 matches over a 40-row page, Unicode synonyms, empty versus missing source and foreign tenant control.
- **Async:** submission/outbox/attempt/receipt/publish/worker restart; no fake HTTP-only completion.
- **Authority:** teacher-selected locks, provider proposal, exact checker and reviewer decision are separate; role/class switches and revoked membership must be tested.

No workforce/HRA report consumers apply. Direct public learner chat, autonomous lab execution and general internet tools are excluded from the first release. Scope is deliberately bounded; these exclusions do not waive any existing application boundary.
