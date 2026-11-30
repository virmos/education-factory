# System boundary review — 17 September 2026

The current application has **13 actionable findings** in the same family as the supplied example: a producer records information or enforces a rule, but a downstream consumer loses the information, changes its meaning, or bypasses the rule. The most consequential failures affect learner access, worker dispatch, score consistency and prerequisite recommendations.

**Scope:** current dirty working tree, primarily the FastAPI/PostgreSQL application in `src/khtn`, its browser consumers and routed checks. This is an architecture and correctness review, not a diff review or a production security certification. Product code was not changed. Local synthetic API/worker probes used fresh disposable PostgreSQL databases; the existing demo database was not reset.

**Evidence:** 12 executable probes reproduced the behaviors below; 55 existing focused checks also succeeded. Probe assertions deliberately detect the current defects: their success does **not** mean the product is correct. The initial worker probe incorrectly assumed confirmations were asynchronous; its failure is retained, and the revised probe distinguishes synchronous confirmation from queued retraction. There was no new browser capture, hosted-deployment test, real-provider evaluation or school acceptance run.

## What the supplied example gets right—and what the code actually does

The example correctly distinguishes an observed answer error from an inferred prerequisite gap. It also correctly identifies question-level concept attribution as a limitation. However, the actual disconnect is larger:

* Classroom observations/imported results feed `evidence_events` + `evidence_revisions`; `curriculum.py` consumes those assertions.
* Online/paper assessment scoring feeds `student_evaluations` + `evaluation_evidence_events`; separate calculations populate `student_mastery_states` and `trusted_mastery_projections`.
* Confirming an assessment does not add an observation to the first pipeline. Adding criterion concept IDs alone will therefore not connect it to the candidate reasoner.
* The default deterministic numeric path does **not** produce the error tag and anchored quote asserted in the pasted example for `0.5 * 32 = 160g`. The fresh probe returned zero points, no misconception tag and no anchor.
* The two diagnosis implementations disagree about missing evidence: the candidate reasoner abstains, while adaptive diagnostics can label an unobserved prerequisite a bottleneck.

The proposed automatic `CARELESS_SLIP` deduction of 0.25 and `PREREQUISITE_GAP_CONFIRMED` label are not established scoring policies in this implementation. A repair should preserve rubric-defined scoring and uncertainty; a single answer should support a reviewed observation or diagnostic check, not silently establish a chronic deficiency. The supplied illustrative concept IDs also differ from the current seeded catalog.

```mermaid
flowchart TD
    A[Teacher observation / imported result] --> B[Observation events and assertions]
    B --> C[Candidate reasoning / comments / trends]
    D[Online or paper answer] --> E[Scoring and teacher review]
    E --> F[Evaluation evidence events]
    E --> G[Mastery from evaluation totals]
    F --> H[Mastery from criterion decisions]
    G --> I[Learning path / class plan / variants]
    F -. missing assertion handoff .-> B
    G -. can disagree .-> H
    E --> J[Queued feedback export / retraction projection]
    J -. missing worker dispatch .-> K[Implemented handlers]
```

## Findings

### R01 · P1 · Assessment evidence never reaches the observation-based reasoner

**Trigger and result:** create, score and explicitly confirm a learner's assessment. The probe produced an evaluation evidence event while the learner's observation-event count stayed **0 → 0**. Separately, posting a criterion-level `concept_id` returned **422** because the strict API schema does not allow it. Both mastery paths attribute the entire question to its snapshot concept.

**Impact:** a chemistry calculation error cannot become a reviewed mathematics/prerequisite assertion, and even same-concept assessment evidence is absent from observation-driven candidates and comments. The knowledge is lost at the subsystem boundary, before longitudinal caution can help.

**Locations:** [questions.py:35](/home/ubuntu/Documents/education/src/khtn/api/questions.py:35), [evidence_events.py:49](/home/ubuntu/Documents/education/src/khtn/domain/evidence_events.py:49), [curriculum.py:45](/home/ubuntu/Documents/education/src/khtn/domain/curriculum.py:45), [knowledge_diagnostics.py:90](/home/ubuntu/Documents/education/src/khtn/domain/knowledge_diagnostics.py:90).

**Repair and gate:** introduce a versioned criterion-to-concept mapping and an explicit reviewed assertion projection with source revision, task conditions, uncertainty and retraction lineage. Keep grade and diagnosis separate. Exercise one mixed chemistry/mathematics response through authoring → scoring → review → both reasoning APIs; correction/retraction must update both without double-counting. Owner: assessment/evidence domain maintainer. Evidence: [criterion-concept-rejected](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/criterion-concept-rejected.json), [unknown-bottleneck-and-silo](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/unknown-bottleneck-and-silo.json).

### R02 · P1 · No observation becomes a prerequisite bottleneck

**Trigger and result:** confirm one low stoichiometry score with no observations for unit conversion. The learning-path API returned unit conversion with `mastery_score: null`, `evidence_band: UNKNOWN`, **`is_bottleneck: true`**, and a **`REMEDIAL_PREREQUISITE`** question. `deficient(None)` returns true, whereas an existing row with a null score returns false. Identical absence of usable evidence can therefore change meaning depending on whether a row exists.

**Impact:** uncertainty is promoted into a remedial recommendation. The recommender also receives all traversed nodes, without filtering out supported prerequisites. The browser further computes `Math.round(null * 100)` as zero when displaying these unknown nodes; that rendering implication is from source inspection, not a browser run.

**Locations:** [knowledge_diagnostics.py:97](/home/ubuntu/Documents/education/src/khtn/domain/knowledge_diagnostics.py:97), [knowledge_diagnostics.py:239](/home/ubuntu/Documents/education/src/khtn/domain/knowledge_diagnostics.py:239), [adaptive_recommender.py:88](/home/ubuntu/Documents/education/src/khtn/domain/adaptive_recommender.py:88), [instructional_planner.js:64](/home/ubuntu/Documents/education/web/instructional_planner.js:64).

**Repair and gate:** distinguish unobserved, observed difficulty and corroborated difficulty. Unknown nodes may warrant an explicitly exploratory check; they must not be labeled established bottlenecks. Test absent-row versus null-row equivalence, a positive prerequisite control and a true repeated-difficulty case. Owner: diagnostics/recommendations maintainer. Evidence: [unknown-bottleneck-and-silo](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/unknown-bottleneck-and-silo.json).

### R03 · P1 · A valid teacher override creates two incompatible mastery scores

**Trigger and result:** override only the total score, as the API permits. The total changed to 0 while criterion awards still summed to 5/10. After projection, `student_mastery_states.mastery_score` was **0.000** and `trusted_mastery_projections.mastery_score` was **0.500**, both derived from the same confirmed evaluation.

**Cause:** the sum check runs only when `criteria_overrides` is nonempty. SQL mastery uses the total; canonical replay sums criterion decisions.

**Locations:** [evaluation_review.py:210](/home/ubuntu/Documents/education/src/khtn/domain/evaluation_review.py:210), [knowledge_diagnostics.py:53](/home/ubuntu/Documents/education/src/khtn/domain/knowledge_diagnostics.py:53), [canonical_replay.py:38](/home/ubuntu/Documents/education/src/khtn/domain/canonical_replay.py:38).

**Repair and gate:** require a coherent criterion allocation for a changed total, or define an explicit total-only authority model which every projection understands. Do not invent criterion credit. Assert parity among review readback, both projections, learning path and exported rows after both total-only and criterion-level corrections. Owner: scoring/review maintainer. Evidence: [override-divergence](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/override-divergence.json).

### R04 · P1 · The normal worker does not consume feedback exports or retraction projections

**Trigger and result:** queue a feedback export through the API and execute `python -m khtn.worker --tenant … --once --scoring --lessons` twice. The command exited zero each time, but the export remained **QUEUED with zero attempts**. After an evaluation retraction, another invocation left its projection **PENDING with zero attempts**. Calling the two handlers directly processed the work; the feedback control produced a downloadable CSV independently parsed into one expected learner row.

**Cause:** `worker.main()` dispatches ordinary exports/paper extraction, scoring, lessons and optional vendor work. It never calls `run_feedback_once` or `run_projection_once`. Confirmations publish synchronously; retractions depend on the missing consumer. No alternate callers were found in the current `src`/`scripts` Python tree.

**Impact:** feedback generation stalls in the shipped worker path. A retracted score remains in learning-path calculations until a separate caller explicitly processes projections, and learning-path responses expose no pending watermark. Learner status also retains the retracted numeric score, which the current page renders without checking evaluation state.

**Locations:** [worker.py:263](/home/ubuntu/Documents/education/src/khtn/worker.py:263), [exports.py:820](/home/ubuntu/Documents/education/src/khtn/application/exports.py:820), [evidence_events.py:180](/home/ubuntu/Documents/education/src/khtn/domain/evidence_events.py:180), [knowledge_diagnostics.py:248](/home/ubuntu/Documents/education/src/khtn/domain/knowledge_diagnostics.py:248), [student_exam.js:113](/home/ubuntu/Documents/education/web/student_exam.js:113).

**Repair and gate:** register both queues in a documented worker entry point, including retries and operational visibility; fence stale diagnostic reads and retracted grade displays. The release test must launch the shipped command, not call handlers directly, then poll and independently parse the artifact. Owner: worker/evidence/export maintainers. Evidence: [worker-dispatch-gap](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/worker-dispatch-gap.json), [retraction-worker-dispatch-gap](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/retraction-worker-dispatch-gap.json), [retraction-consumer-gap](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/retraction-consumer-gap.json).

### R05 · P1 · Ordinary assignment endpoints bypass variant learner membership

**Trigger and result:** assign a variant only to student 001. Student 002 in the same class received **403** from the variant-specific endpoint, but **200** from the ordinary assignment endpoint, saw it in their assignment list, and submitted an answer successfully (**201**). The intended student's variant read returned 200 as a control.

**Cause:** variant assignment creates a class-wide `assignments` row. Generic reads and submissions check class enrollment, not `assessment_variant_assignments` membership. The actual student page uses these generic routes.

**Locations:** [assessment_variants.py:327](/home/ubuntu/Documents/education/src/khtn/application/assessment_variants.py:327), [assignments.py:106](/home/ubuntu/Documents/education/src/khtn/domain/assignments.py:106), [assignments.py:130](/home/ubuntu/Documents/education/src/khtn/domain/assignments.py:130), [student_submissions.py:128](/home/ubuntu/Documents/education/src/khtn/domain/student_submissions.py:128), [student_exam.js:170](/home/ubuntu/Documents/education/web/student_exam.js:170).

**Repair and gate:** centralize assignment eligibility across list/read/draft/submit/paper routes; variant membership must constrain all of them. Test an unselected learner in the **same** class, not only a foreign-class learner. Owner: assignment/authorization maintainer. Evidence: [variant-membership-bypass](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/variant-membership-bypass.json).

### R06 · P1 · Multiple-choice authoring does not survive learner delivery

**Trigger and result:** author a valid MCQ with choices A/B and target A. The learner question response omits both `choices` and `item_type`. Submitting the correct choice **`A` returns 400 `EMPTY_SUBMISSION`** because all answers share a minimum two-character text rule.

**Impact:** a question type accepted and cataloged upstream is unusable downstream. The student renderer provides a textarea for every item; it has no corresponding choice renderer.

**Locations:** [questions.py:56](/home/ubuntu/Documents/education/src/khtn/api/questions.py:56), [assignments.py:120](/home/ubuntu/Documents/education/src/khtn/domain/assignments.py:120), [student_submissions.py:105](/home/ubuntu/Documents/education/src/khtn/domain/student_submissions.py:105), [student_exam.js:49](/home/ubuntu/Documents/education/web/student_exam.js:49).

**Repair and gate:** define learner-safe item-type payloads and typed answer validation, preserving choices while withholding the answer key. Test bank → blueprint/ordinary assignment → learner rendering → selected choice → actual scorer. Owner: assessment delivery/frontend maintainer. Evidence: [mcq-boundary-loss](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/mcq-boundary-loss.json).

### R07 · P1 · Published assignments use mutable questions and the latest rubric

**Trigger and result:** publish an assignment, read its question as a learner, then edit the question and rubric as a teacher. Reading the same assignment now returns a different prompt; submitting the original answer stores **rubric version 2**, even though the learner first saw version 1.

**Cause:** assignment publication stores question IDs, learner reads query live questions, and submission snapshots the current rubric. Blueprint publication checks the selected version at publication time but also hands off only question IDs to the same assignment representation.

**Locations:** [assignments.py:65](/home/ubuntu/Documents/education/src/khtn/domain/assignments.py:65), [assignments.py:137](/home/ubuntu/Documents/education/src/khtn/domain/assignments.py:137), [student_submissions.py:138](/home/ubuntu/Documents/education/src/khtn/domain/student_submissions.py:138), [assessment_blueprints.py:327](/home/ubuntu/Documents/education/src/khtn/application/assessment_blueprints.py:327).

**Repair and gate:** pin assignment item content and rubric revisions at publication; use those exact versions for reads, drafts, paper mapping and scoring. Revisions should create an explicit assignment revision. Probe the edit between first learner read and submission; retain a separate new assignment as the updated-version control. Owner: authoring/assignment maintainer. Evidence: [assignment-drift-and-early-submit](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/assignment-drift-and-early-submit.json). The ordinary path was executed; the blueprint propagation follows the inspected shared path.

### R08 · P1 · Numeric scoring accepts the expected number in an unrelated statement

**Trigger and result:** for a 16g product-mass criterion, “The container weighs **16g**. The product mass is **160g**.” receives **1/1**, exactly like the correct answer. The numeric evaluator searches the entire answer and returns as soon as any compatible value matches.

**Impact:** presence of a number is treated as evidence for the requested quantity. A correct sibling criterion or copied problem datum can falsely satisfy another criterion. Teacher review remains required by default, but the proposed score and highlighted evidence are misleading.

**Location:** [scoring_quality.py:809](/home/ubuntu/Documents/education/src/khtn/domain/scoring_quality.py:809).

**Repair and gate:** bind numeric evidence to the requested quantity and answer step; conflicting candidates should require review instead of selecting the first match. Test unrelated matching numbers, wrong final answers, contradictory alternatives and a correct isolated answer. Owner: scoring evaluator maintainer. Evidence: [numeric-context-and-misconceptions](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/numeric-context-and-misconceptions.json).

### R09 · P2 · Fully wrong answers lose their diagnostic tag and error anchor

**Trigger and result:** the configured calculation criterion scores `0.5 * 32 = 160g` as zero, but returns **`detected_misconceptions: []`** and a null anchor. The tag-copy condition is `0 < awarded < max_points`, excluding complete failure. The numeric failure path also returns an empty quote.

**Impact:** “zero score” and “no observed misconception” become indistinguishable to downstream consumers. Conversely, partial credit copies all configured criterion tags without proving which misconception occurred. This directly contradicts the supplied example's assumption that the error has already been reliably classified and anchored.

**Locations:** [semantic_evaluator.py:134](/home/ubuntu/Documents/education/src/khtn/domain/semantic_evaluator.py:134), [scoring_quality.py:821](/home/ubuntu/Documents/education/src/khtn/domain/scoring_quality.py:821).

**Repair and gate:** produce explicit per-criterion diagnostic observations with evidence and uncertainty; distinguish unobserved, unsupported and detected errors. Do not simply tag every zero as a misconception. Test a clear arithmetic error, unrelated response, blank response, partial correct explanation and full correct control. Owner: scoring/evidence maintainer. Evidence: [numeric-context-and-misconceptions](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/numeric-context-and-misconceptions.json).

### R10 · P1 · Manual fallback grading is trusted by one consumer and excluded by another

**Trigger and result:** force a scorer outage, then have a teacher independently award full marks on every criterion. The result is `TEACHER_APPROVED`, yet mastery still reports **zero observed attempts**, while the class aggregate counts **one eligible learner**.

**Cause:** teacher overrides retain the original `FALLBACK` scoring source and fallback marker. Both mastery admission implementations exclude them forever. Aggregate eligibility checks teacher approval and time but not the same source/marker rules.

**Locations:** [evaluation_review.py:217](/home/ubuntu/Documents/education/src/khtn/domain/evaluation_review.py:217), [knowledge_diagnostics.py:19](/home/ubuntu/Documents/education/src/khtn/domain/knowledge_diagnostics.py:19), [canonical_replay.py:46](/home/ubuntu/Documents/education/src/khtn/domain/canonical_replay.py:46), [aggregate_snapshot.py:128](/home/ubuntu/Documents/education/src/khtn/domain/aggregate_snapshot.py:128).

**Repair and gate:** preserve machine provenance while adding explicit human adjudication authority, and centralize admission rules across consumers. Compare independently regraded fallback, merely acknowledged fallback and ordinary confirmed scoring in every downstream view. Owner: evidence authority/analytics maintainer. Evidence: [fallback-admission-disagreement](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/fallback-admission-disagreement.json).

### R11 · P2 · Historical failure counts keep recovered learners flagged

**Trigger and result:** five recent perfect attempts after five earlier failures produce mastery **1.000** but evidence band **CONFLICTED**, so `deficient()` still returns true. A five-success-only control is not deficient. In the observation reasoner, two earlier difficulties followed by five same-context successes still yield a **CORROBORATED** difficulty candidate.

**Cause:** recent weighted mastery is combined with lifetime success/failure ratios; candidate bands count old negatives even after later matching positive evidence. The two paths record temporal information but do not consistently use it to retire current difficulty.

**Locations:** [knowledge_diagnostics.py:38](/home/ubuntu/Documents/education/src/khtn/domain/knowledge_diagnostics.py:38), [knowledge_diagnostics.py:97](/home/ubuntu/Documents/education/src/khtn/domain/knowledge_diagnostics.py:97), [curriculum.py:95](/home/ubuntu/Documents/education/src/khtn/domain/curriculum.py:95).

**Repair and gate:** explicitly define recovery and comparability rules. Separate historical conflict from current remediation eligibility. Test improvement, relapse and genuinely conflicting task conditions; do not erase the historical record. Owner: curriculum/diagnostic policy maintainer. Evidence: [recovery-does-not-clear-gap](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/recovery-does-not-clear-gap.json).

### R12 · P1 · Revoked source evidence does not invalidate actionable candidate runs

**Trigger and result:** approve one difficulty observation, create a candidate run, then revoke the observation. A fresh run correctly reports **INSUFFICIENT**, but the old run still accepts **SELECT** and allows creation and approval of an instructional check from its old candidate.

**Cause:** run fingerprints and source revision IDs preserve history but are not revalidated by selection/check approval. Observation correction marks registered dependencies stale; candidate creation does not register or consume equivalent dependencies.

**Locations:** [curriculum.py:181](/home/ubuntu/Documents/education/src/khtn/domain/curriculum.py:181), [instruction.py:30](/home/ubuntu/Documents/education/src/khtn/domain/instruction.py:30), [instruction.py:85](/home/ubuntu/Documents/education/src/khtn/domain/instruction.py:85), [evidence.py:97](/home/ubuntu/Documents/education/src/khtn/domain/evidence.py:97).

**Repair and gate:** preserve old runs for audit but mark their actionable state stale when a cited source changes. Revalidate source authority at selection, approval and administration. The negative test must revoke the **only** supporting observation after candidate generation and compare with an unaffected candidate. Owner: instructional workflow/evidence maintainer. Evidence: [revoked-candidate-still-actionable](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/revoked-candidate-still-actionable.json).

### R13 · P2 · Assignment start time is stored but not enforced

**Trigger and result:** create an assignment with `start_at` two days in the future. The learner can read its questions immediately and submit successfully (**201**).

**Cause:** publication is immediate; listing and reading filter status/enrollment, while submission checks only the due-date window. No lower-bound start-time check is applied. The advertised time-limit field similarly has no server-side session timing enforcement in the inspected submission path; that latter limitation was not independently timed.

**Locations:** [assignments.py:106](/home/ubuntu/Documents/education/src/khtn/domain/assignments.py:106), [assignments.py:130](/home/ubuntu/Documents/education/src/khtn/domain/assignments.py:130), [student_submissions.py:132](/home/ubuntu/Documents/education/src/khtn/domain/student_submissions.py:132).

**Repair and gate:** enforce the same opening/closing policy across every access and submission route using server time. Test one instant before opening, at opening and after closing, including drafts and variant routes. Owner: assignment lifecycle maintainer. Evidence: [assignment-drift-and-early-submit](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/assignment-drift-and-early-submit.json).

## Why the current checks miss these problems

| Boundary | Current escape | Required rejection/control |
|---|---|---|
| Evidence → diagnostics | Reasoners are tested against their own stores or preseeded mastery. | Confirm one answer via API and assert its qualified effects across both stores and views. |
| Review → replay | Total-only override tests accept the result without requiring total/criterion/projection agreement. | Assert both materializations agree after each allowed mutation. |
| Queue → worker command | Tests call projection/export helpers directly. | Start the actual documented worker; require job attempts, authoritative readback and parsed artifact. |
| Variant → generic assignment | Membership controls focus on the variant route/foreign class. | Unselected same-class learner must fail all generic entry points. |
| Question type → learner | Catalog/type metadata is tested separately from delivery. | Create a typed item, retrieve its safe learner payload, submit its real answer type and score it. |
| Publication → later use | Rubric snapshots are taken on submission; blueprint checks stop at publication. | Edit after publication and before submission; the assigned version must remain fixed. |
| Observation revision → saved decision | Historical fingerprints exist but are not checked on action. | Revoke/correct the cited source before selection and require stale-action rejection. |

The 55 existing focused checks are retained in [existing-checks.xml](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/existing-checks.xml). `test_learning_path_traces_prerequisite_bottleneck` currently asserts that an unobserved prerequisite is a bottleneck, and the curriculum unit test calls a later-positive case “reconciled” while still expecting a preliminary difficulty. Those are policy-oracle issues as well as missing tests.

## Architecture decision proposed for follow-up

**Status: proposed; no implementation or policy acceptance in this review.** Keep the modular application and establish shared contracts at the existing boundaries.

| Force | Consequence for the design |
|---|---|
| A grade is not a diagnosis. | Store observed criterion outcomes separately from inferred prerequisite difficulty and intervention eligibility. |
| Teacher corrections must have one meaning everywhere. | Use a versioned authority event and one admission policy; rebuild projections deterministically. |
| Published work must be reproducible. | Pin content, rubric, learner eligibility and timing policy before learner use. |
| Operational success must match user success. | Test the shipped dispatch path through readback/download, rather than only callable handlers. |

Prefer shared contract/admission/assignment services plus a durable assertion projection. Keeping isolated stores with no bridge preserves the observed failures. Eagerly copying raw model scores into every graph node would create false authority and duplicate evidence. A wholesale service split increases migration and consistency cost without addressing these local invariants.

The proposed approach adds mapping/versioning and replay work but allows gradual migration behind comparison checks. Historical records without criterion mappings must remain explicitly unbound rather than being relabeled. Undoing the new projection is manageable if original evidence remains immutable; reconsider the design if it cannot reproduce existing accepted totals and source revisions deterministically.

Suggested order: **R04/R05 first** (unconsumed work and unintended access), then **R03/R06/R07** (score and delivery contracts), then **R01/R02/R08–R12** (qualified evidence and diagnosis), with **R13** alongside assignment work. Owners above are responsible roles, not claims that a particular person has accepted the work.

## Coverage and limits

| Area | Work performed this turn |
|---|---|
| Authoring, assignments, online scoring and review | Source/schema trace; real API and scoring-handler probes on disposable databases. |
| Evidence, candidates, corrections/retraction and recommendations | Source trace; API/database probes; deterministic temporal/diagnostic probes. |
| Worker dispatch and feedback export | Real worker subprocess; queue readback; direct-handler control; independently parsed CSV. |
| Variants and MCQ delivery | API round trips and learner membership probes; inspected browser consumers. |
| Imports, comments, trends and instructional checks | Traced observation consumers and dependencies; executed revoke → old candidate → approved check. Existing result-correction checks executed. |
| Library promotion, lesson assessment links, paper submission, aggregates, content publication | Boundary source inspection; not full user-journey qualification. |
| Model training/release governance, vendor integrations, hosting, load and recovery | Harness/architecture inventory only; no new full audit, external integration, benchmark or deployment verdict. |
| Legacy SQLite prototype | Identified as preserved legacy; not the target of these current-application findings. |

No claim is made that these 13 findings exhaust every defect or that unflagged subsystems are verified. Full E01–E30/CM/RM/Q and browser/acceptance qualification was not attempted. A1–A6 remain outside this local review's evidence scope.

Run ID: `codex-system-boundary-review-20260917T075255Z-2a5780`. Executable probes: [test_boundary_probes.py](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/test_boundary_probes.py). Structured context, hashes, checks and limits: [run.json](/home/ubuntu/Documents/education/evidence/codex-system-boundary-review-20260917T075255Z-2a5780/run.json).
