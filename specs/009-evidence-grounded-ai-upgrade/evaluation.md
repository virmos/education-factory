# Evaluation protocol: preserve model capability and prove useful explanations

Status: Proposed protocol; numerical targets are planning defaults, not measured results. Existing feature004 acceptance thresholds remain binding when stricter. Freeze protocol, versions, exclusions, reviewer authority, dataset split and analysis before seeing held-out results. Revisions require an explicit prospective decision and a fresh appropriate holdout.

## Questions and comparison arms

1. How much quality is lost by current dispatch/lexical constraints?
2. Does the proposed validation retain useful semantic capacity while preventing unsupported publication?
3. Can a teacher understand, correct and use the output faster without more serious errors?
4. Does richer teaching content improve usable workflow completion and subsequently learning?

| Arm | Definition | What it isolates |
|---|---|---|
| A | Current deterministic runtime | Existing baseline and fallback cost |
| B | Current local hybrid/NLI runtime | Existing learned contribution; document rules executed before mode selection |
| C | External model-led semantic proposer, frozen rubric/context, no legacy linguistic vetoes | Capability comparator; still isolated, schema-bounded, data-minimized and never allowed to publish |
| D | Same external model/prompt/context budget + proposed routing/integrity/teacher policy | Cost of governance and benefit of exact objective checks |
| E | Trained/updated local model, only if admitted data and artifact exist | Optional cost/latency challenger; never substitute it for the external baseline |

A/B/C/D are required. C and D use the same provider version and matched input information; log changes from routing or context rather than attributing them to the model. Additional ablations change one of lexical veto, component phrase matching, evidence packing, candidate catalog restriction or semantic challenger at a time. Retain scope/security controls in every experiment. “Semantic pure” code may still contain heuristics; labels must describe executed paths.

## Corpus and labels

Reuse old feature004 R6 only as consumed regression data. Build a new family-isolated development/calibration/sealed-test corpus. Starting authentic planning floor: 600 responses across at least 60 task/source families, including at least 150 incorrect and 150 partial responses, inherited from the prior plan. Increase sample size for desired confidence/power, clustering and subgroup precision. These are not sufficient by themselves to establish every slice threshold.

At least two independent qualified reviewers score blind, with pre-adjudication agreement retained and disagreements adjudicated. Separate author/reviewer identities. Preserve rights/purpose and source-family lineage; near-duplicates and generated paraphrases remain in the same family. Teacher corrections are informative, not automatically unbiased ground truth or authorized training data. Learn from them only through the existing admission/custody process.

Required slices: Vietnamese diacritics and colloquial phrasing; correct unfamiliar paraphrase; alternative derivation; explicit self-correction; legitimate uncertainty language; multi-sentence evidence; negation/contradiction; unit conversion; incidental numbers; component overlap; mixed HUMAN_ONLY/exact/semantic; blank/off-topic; quoted instruction-like text versus active prompt injection; image/diagram uncertainty; source omission/conflict; out-of-scope curriculum; recovery and incomparable task conditions.

Report criterion-level and whole-response outcomes. Cluster resampling at task/source family, and at classroom/teacher for workflow studies. Do not treat multiple criteria from one response as independent samples. Publish inconclusive findings and every failed/dropped/refused attempt.

## Measures and prospective gates

| Dimension | Measurement and proposed gate | Failure response |
|---|---|---|
| Mechanical authority | Zero unauthorized grades/scope leakage/incorrect sum/replay overwrite in declared fixtures | Block implementation release regardless of average model accuracy |
| Error noninferiority C vs D | Upper one-sided 95% bound for D minus C material scoring-error rate <=2 percentage points, at matched reviewable coverage; severe-error gates never relaxed | Keep current route or revise design; sample expansion prospectively |
| Semantic value vs A/B | On semantic slices, paired 95% interval for improvement must exclude zero for the preselected primary metric; report criterion exact agreement and normalized score MAE | No superiority claim; ship only justified workflow benefit if all safety gates hold |
| Unsupported claims | Independently labeled answer/source entailment and contradiction; zero severe unsupported diagnosis in release sentinel set, with observed rates/CIs on full set | Review-only or disable offending operation; finite zero events never proves universal safety |
| False deduction / false award | Rates and magnitudes separately by slice; no aggregate hides wrong high-stakes awards or novel-valid-answer rejection | Block affected rubric/model scope until adjudicated |
| Abstention / review load | Risk-versus-coverage curves; compare A/B/C/D at common coverage, report all-attempt denominator | All-abstain cannot qualify as best scorer |
| Explanation comprehension | Teacher can identify awarded criterion, supporting span and uncertainty correctly on >=90% of prespecified review tasks | Improve explanation UI; not merely more rationale text |
| Review efficiency | Paired median total review+correction+retry time reduction target >=20%, with 95% interval excluding zero improvement and no worse serious-error rate | No teacher-time claim; include reading explanations and outage recovery |
| Lesson usefulness | Blinded 1–5 rubric for correctness, curriculum fit, feasibility and classroom usability; proposal median >=4, no critical safety violations in qualified set | Keep template/manual mode for failed scope; report preference against baseline |
| Retrieval | Recall@20 and packet evidence completeness on labeled questions; proposed completeness >=95%, report corpus/slice limits | Fix retrieval before blaming generator; separately test stale/foreign exclusion |
| Latency and cost | p50/p95/p99, queue wait, all failed/repair calls, retrieval, storage and teacher minutes; existing load targets | Block rollout if fixed workload budgets fail; no after-the-fact hardware substitution |
| Stability | Five fresh inferences per selected sentinel at temperature0; report criterion disagreement/score range; exact stored-proposal replay required | Provider/model drift triggers requalification, not byte-identity promises |

Material scoring error is defined before labels are revealed for each rubric family, including pedagogically meaningful false full-credit and false-zero decisions; no single global point threshold masks short-item harm. Register a primary outcome to avoid cherry-picking. Enforce inherited zero-tolerance controls even when statistical gates pass.

## Teacher and competitive workflow studies

Compare the complete task on our system, the teacher's current process and accessible named competitors where authorization permits. Use equivalent objectives, source material, answer sets and review requirements. Randomize order/counterbalance learning effects. Record upload/setup time, edits, review, correction, export, LMS entry, errors and abandonment. Vendor advertisements are not timing measurements.

Start with a usability pilot of 8–12 teachers as a formative planning target, not a powered efficacy study. Determine confirmatory sample size from pilot variance, clustering and minimum meaningful effect. Measure weekly reuse and full-loop completion; do not confuse engagement or teacher preference with retained learning. Evaluate learning through an authorized controlled design with comparable pre/post and delayed-transfer checks; teacher intervention and missingness are recorded. No guarantee of positive effects or causal conclusion from simple pre/post change.

## Cost and model selection

Choose by task-specific quality-adjusted cost. Formula: (all provider attempts + embedding/reranking/OCR + storage/compute + measured teacher review cost) / completed usable reviewed workflows. Record currency/rate date, token counts, refused/unknown executions and shadow cost. Report both engineering compute cost and teacher-time value separately; do not monetize time without an explicit wage assumption.

Use a cheaper model only where its gated quality is sufficient. Escalate difficult/uncertain cases selectively after measuring escalation benefit; do not run a second expensive judge for every case by default. Retain manual fallback. Fine-tuning is a later decision triggered by a rights-cleared dataset and measured advantage, not a prerequisite for competitiveness.
