**Scoring competitiveness review and action plan — 12 September 2026**

Decision: retain the R6 hybrid as an offline reference. Do not claim competitive Vietnamese grading, an improved neural model, or serving readiness. Prioritize trustworthy execution evidence, criterion isolation, and explicit calibration before additional training. This document is a plan; it does not authorize training, external data collection, paid inference, or deployment.

**What the evidence establishes**

| Surface | Evidence | Assessment |
|---|---|---|
| Hybrid scoring algorithm | R6 exact 0.9141, binary award macro-F1 0.9623, false-award 0.0435 | Strongest of the three tested implementations on this synthetic diagnostic; worth developing further. |
| Deterministic algorithm | Exact 0.7607, false-award 0.2754 | Below the declared quality bar. A fallback preserves availability, not comparable grading quality. |
| `semantic_pure` path | Exact 0.8282, false-award 0.2174 | Below the declared quality bar; insufficient evidence for standalone model competitiveness. |
| R6 model improvement | Same weights fingerprint and identical model-path benchmark results | No measured neural-model improvement in this round. |
| Maintained deterministic change | MAE 18.5276 to 18.3742 ticks | Small diagnostic improvement; no hybrid quality improvement. |
| Release evidence | Current dossier accepted; focused suite has two failures | Narrow arithmetic acceptance, not full scoring readiness. |

Hybrid exact accuracy exceeds deterministic by 15.34 percentage points and `semantic_pure` by 8.59 points on R6. False-award falls from 27.54% to 4.35% against deterministic. These are useful within-corpus comparisons, not market comparisons or causal attribution to neural weights alone.

The reviewer reports only 6/12 exact partial-credit outcomes, despite partial-credit award/no-award F1 of 1.0. Binary F1 cannot distinguish the correct partial mark from an excessive partial mark. The adversarial-overlap slice still awards 3/20 wrong answers. The 163 criteria are nested in 150 cases; overlapping tags are not independent observations. The 486 checks are enforcement checks, not 486 independent educational examples.

`semantic_pure` is not a weights-only experiment: `infer` still routes numeric criteria through the deterministic evaluator and applies shared contradiction/packaging logic. Label it a model-oriented pipeline ablation. A separate controlled experiment is needed to isolate the contribution of the backbone, domain adaptation, and heuristic policy.

The shipped configuration is a 12-layer, 768-hidden DeBERTa classifier. Its receipt identifies a frozen mDeBERTa NLI source, a local soup artifact, and synthetic calibration. That receipt alone does not resolve the complete adaptation lineage. The upstream model is trained for multilingual entailment/neutral/contradiction, not rubric-specific Vietnamese partial-credit grading; its published XNLI performance cannot be compared numerically with R6 exact-tick accuracy. See the [upstream model card](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-mnli-xnli).

Competitive external performance remains unknown: no matched challenger comparison, authentic Vietnamese grading evaluation, teacher disagreement baseline, or measured teacher workload improvement is established here. Research on short-answer grading evaluates relationships among questions, rubrics/reference answers, and student answers; this supports testing the full grading contract, rather than substituting generic NLI scores. See [Li et al., 2021](https://aclanthology.org/2021.emnlp-main.487/).

**Fresh review evidence and blockers**

Evidence is under `evidence/codex-scoring-competitiveness-review-20260912/`, run ID `codex-scoring-competitiveness-review-20260912`. The reviewer ran the current acceptance CLI against existing outputs: 486 checks, zero reported failures, exit 0. This was a fresh dossier validation, not a fresh six-path inference rerun. Focused tests: eight acceptance unit tests succeeded; both named integration tests failed. No sealed item text was inspected, and no product code, sealed corpus, model, or calibration was changed.

1. **P1 — Saved results are not bound to the producing code/configuration.** `check_code_freeze` checks current files; `_verify_run_integrity` checks corpus identity and model-weight fingerprint, but not a run-time code manifest, effective calibration, path/mode, label, imports, or successful execution. A disposable probe changed candidate code, regenerated its freeze, retained old results, and was accepted. Another supplied a wrong path, label, code root and failed benchmark exit in metadata; it was accepted. This is an accidental stale-result hazard even without malicious editing. Re-freezing must never make earlier results evidence for newer code.

2. **P1 — Policy coverage can disappear without rejection.** Corpus checks compare embedded corpus hashes, not the byte hashes of the manifest and threshold documents. A probe removed all thresholds while keeping the corpus hash and was accepted. Setting `paths=[]` also returned success. Schema/version strings alone do not enforce required path/threshold inventories. Both require mandatory trusted policy validation.

3. **P2 — Missing critical-slice metrics can compare equal.** `check_critical_slices` accepts equal nonnumeric values. A probe removed the required slice from both runs, left an unrelated nonempty slice, and was accepted. Current R6 baseline-reference checks provide an additional defense against that specific baseline edit, but the generic checker is permissive. Missing data and legitimate zero-denominator N/A need distinct representations and checks.

4. **P1 — A correct criterion loses all credit.** The current multicriterion integration test reproduces 0.0 instead of 1.0 for the valid formula criterion when another criterion is wrong. Keep this as a release blocker. The bidirectional toggle correlates with the reported tradeoff; it does not by itself prove which clause-selection or probability-combination decision is responsible.

5. **P1 — Effective model behavior is not fully represented by calibration.** The artifact test reproduces a missing `bidirectional` operating-point key. A default affects results materially but is absent from the calibration contract. Pre-existing status does not remove its relevance to reproducibility.

6. **P2 — Holdout independence needs qualified language.** R6 already influenced a toggle reversal through evaluation feedback. Preserve its seal, but use it as a regression guard going forward, not as the sole untouched confirmation set for repeated tuning. The acceptance report also exposes one case identifier, prediction and gold score; it does not expose the answer text, but future implementer reports should minimize case-level feedback. Exact-string nonoverlap does not rule out template, concept-family, paraphrase, or training-source overlap.

**Execution order and ownership**

Owners below are roles to assign, not claims that people have been appointed. Engineering estimates are sequencing aids, excluding annotation recruitment and review delays. Each phase produces a versioned evidence bundle; failures retain their original artifacts.

| Phase | Accountable role | Indicative effort | Depends on | Deliverable |
|---|---|---|---|---|
| 1. Acceptance v2 | Harness engineer | 1–2 days | None | Fail-closed policy and execution receipt |
| 2. Artifact contract | ML engineer | 0.5–1 day | Phase 1 design | Complete effective configuration and lineage |
| 3. Criterion isolation | Scoring engineer | 2–4 days | Phases 1–2 | Development-tested clause/contradiction fix |
| 4. Partial-credit scoring | Scoring + assessment specialists | 2–4 days | Phase 3 | Rubric-component and ordinal evaluation |
| 5. Independent evaluation design | Evaluation lead + subject reviewers | Design can start now | Final scoring contract | Locked split/labels/protocol and comparison matrix |
| 6. Challenger experiment | ML + evaluation engineers | 2–5 days after data ready | Phases 1–5 | Paired quality/cost/latency decision |
| 7. Application qualification | Application + release engineers | 2–3 days | Candidate qualifies offline | Local runtime proof and deployment proposal |

**Phase 1 — Make the gate prove what ran**

Preserve `scoring-no-regression-v1` and its outputs. Introduce v2 outside the sealed review directory with these requirements:

- Validate an explicit schema and mandatory inventories: three unique known paths, hybrid thresholds, model-path identity, required metrics, critical tags and counts. Reject empty/unknown/duplicate paths, missing rules, nonfinite values, invalid metric ranges, and invalid directions. An approved policy revision is required to change coverage.
- Pin the bytes of the acceptance specification, threshold document, corpus manifest, baseline references, evaluator implementation and candidate freeze. Store their approved digests in a reviewer-controlled release manifest, not solely in mutually editable files in the same dossier. This prevents accidental drift; stronger adversarial assurance requires an independent trust root.
- Freeze code/model/configuration before execution. Use an isolated immutable checkout or archive for the candidate. Record actual imported module locations and hashes, interpreter and installed package versions, device/dtype, effective scoring and ordinal configuration, tokenizer, corpus hash, mode, label and unique run ID inside each worker receipt. A lockfile hash alone does not prove the installed environment.
- Hash output files and bind them to the receipt and pre-run manifest. Verify pre/post input hashes; reject input drift. Use unique output directories and atomic publication; never accept an old result file left behind by a failed worker. Require successful completion for every mandatory path.
- Verify exact case/criterion inventories and per-slice denominators without disclosing text. Recompute metrics from structured prediction/tick records using the pinned evaluator. Treat missing as failure; allow N/A only when its recorded denominator is zero and the policy explicitly allows it. Use unrounded counts for gates and rounded numbers for display.
- Add command-level failing controls for all five review probes, swapped model modes, truncated results, modified calibration, changed tokenizer, worker failure with stale output, and run-time source drift. Each wrong-behavior assertion has a matching clean control.

Acceptance: every corrupted dossier is rejected with the documented nonzero code; the clean full dossier is accepted; a fresh baseline reproduces its pinned reference sections. Verify full mapped scoring checks and preserve failures. Do not weaken R6 thresholds to make a candidate qualify.

**Phase 2 — Make calibration an explicit part of the artifact**

Define one versioned effective configuration containing every behavioral option, including `bidirectional`, ordinal settings, truncation and mode. Distinguish calibrated parameters from fixed engineering policy options. Do not add a field to historical calibration and imply it was optimized in that historical run.

Validate key sets, finite values and supported ranges at load time. For experimental legacy artifacts, require an explicit migration record; the release path must reject absent or malformed required configuration instead of silently reverting to defaults. Produce a new complete receipt and freeze, retain the old receipt, then rerun evaluation. Trace base revision, any training/weight averaging inputs, data manifests, seeds, tokenizer and calibration selection. Resolve ambiguous receipt fields such as local soup source versus frozen-backbone description through actual artifact evidence.

Acceptance: the artifact/calibration integration test succeeds because the contract is complete, not because its assertion was weakened. An omitted behavior key and malformed configuration both reject. Re-loading the same artifact produces identical effective settings and predictions under the pinned environment.

**Phase 3 — Fix criterion isolation without a global contradiction bypass**

Instrument only open development examples first. For each criterion, record candidate clauses, semantic pair direction, forward and reverse scores, selected evidence span, deterministic proposal, contradiction decision and final allowed ticks. This distinguishes abbreviation recognition, wrong clause choice and inappropriate vetoes.

Build at least 40 base development situations, expanded into controlled pairs: correct criterion plus wrong sibling; missing sibling; swapped answer/clause order; unrelated added sentence; formula/symbol versus prose; one clause supporting two criteria; explicit correction versus unresolved self-contradiction; negation scoped to a different entity; and compound criteria requiring multiple clauses. Keep answer variants from one family in the same split.

Evaluate bounded alternatives one at a time: relevance-filtered evidence selection; criterion-local contradiction aggregation; and direction-specific contradiction policy. Preserve evidence of relevant contradictory clauses rather than selecting only the strongest clean clause and ignoring the rest. Do not treat entailment as equivalence. The existing merged score vector can sum above one because it keeps forward entailment and the maximum contradiction; treat those as decision features unless separately calibrated, not a normalized probability distribution.

Acceptance: both branches of the multicriterion test execute and succeed; irrelevant additions and criterion order do not change unaffected scores; relevant contradictions still reject; all existing negation, numeric and authority controls remain intact. R6 v2 gate must also accept the frozen candidate. If the development fix and R6 disagree, preserve the rejection and inspect the mechanism; do not flip `bidirectional` globally or delete the test.

**Phase 4 — Score partial understanding explicitly**

Separate evidence of support from amount of credit. A high NLI entailment score is not a general fraction-of-marks estimator. Represent rubric subcomponents and weights explicitly where the rubric permits, with teacher-approved meanings for each allowed tick. For genuinely holistic criteria, use ordinal targets and calibrated uncertainty rather than inventing components from punctuation.

Create at least 60 development base examples spanning partial fractions, 1.5/2.0/2.5/3.0 maxima, custom allowed ticks, list and non-list criteria, redundant facts, correct facts plus errors, and numerically equivalent responses. Track exact ticks, MAE normalized by criterion maximum, over-award magnitude, under-award magnitude and ordinal confusion. Include raw tick MAE for backward compatibility.

Provisional improvement objective, to lock before independent evaluation: at least 20% lower normalized partial-credit MAE than the frozen hybrid and no worse false-award rate under the agreed comparison rule. The R6 strict regression policy remains in force; this improvement objective is additional, not a change to its seal. Report aggregate and partial-credit results separately.

Replace fixed pipeline confidence (currently 0.7 hybrid / 0.6 pure) with either an explicitly uncalibrated diagnostic label or a held-out calibrated error estimate. Evaluate risk versus coverage for prioritizing teacher review. Abstention must be separate from a zero mark; do not improve apparent error by silently dropping hard answers.

**Phase 5 — Build a fair independent evaluation**

Start with a documented audit of data rights, sources and existing authorization. Prepare schemas and annotation instructions locally now; authentic learner collection and external reviewer work need the relevant authorization. Until those inputs exist, describe results as synthetic or expert-authored diagnostics.

Propose an initial independently reviewed set of about 600 responses across at least 60 question/rubric families, with adequate incorrect and partial responses (planning floor: 150 of each). Include intended subjects, grade levels, short/long responses, accents/typos, formulas, units, ambiguous answers and multiple criteria. These are planning quantities, not a statistical sufficiency claim: use a pilot and paired disagreement rate to calculate the sample needed for the chosen minimum improvement, allowing for question-family clustering.

Separate development, calibration and confirmation by question/rubric family and source/template. Explicitly test unseen questions and, where possible, unseen topic/source groups. Two qualified subject reviewers label independently, blind to model outputs, with adjudication and recorded disagreement. Preserve ambiguous cases with a declared label policy; do not selectively remove difficult examples after seeing predictions.

Before freezing candidates, lock primary metrics, error costs, slice floors, excluded-data rules, uncertainty methods and evaluation budget. Use paired case-level comparisons with confidence intervals clustered by question family. Report exact-tick accuracy, normalized MAE, false-award and false-deduction with denominators, partial-credit accuracy, ordinal agreement, evidence validity, safety and abstention coverage. Compare teacher-to-teacher agreement under the same rubric. Avoid comparing raw scores against unrelated published datasets.

A useful predeclared claim rule: quality superiority requires a practically meaningful primary improvement and a paired confidence interval excluding no improvement, with predeclared guardrail non-inferiority. A cost-efficiency claim requires quality within a predeclared margin and measured cost/latency benefit. Select margins before the confirmation set is run. Limited sample precision should yield an inconclusive claim, not an automatic win.

**Phase 6 — Compare algorithms and models separately**

| Experiment | Hold fixed | What it answers |
|---|---|---|
| Frozen R6 deterministic, hybrid and model-oriented ablation | Same corpus and evaluator | Internal pipeline comparison |
| Upstream backbone versus current shipped weights | Same prompts/pairs, tokenizer policy, heuristic policy and fair calibration budget | Whether domain training/averaging adds value |
| Criterion-isolation candidate versus frozen hybrid | Same weights and calibration where feasible | Whether evidence selection adds value |
| Ordinal/component candidate versus prior candidate | Same evidence selection and weights | Whether credit allocation adds value |
| One suitable multilingual challenger | Same data access, validation budget and output contract | Whether another model improves the quality/cost tradeoff |
| One rubric-conditioned generative reference, if authorized | Same rubric, evidence requirements, retries and full-run accounting | Whether richer reasoning provides useful headroom |

Do not run a broad model sweep on the confirmation set. Choose challengers using development data and verified model documentation, then freeze them. Count invalid outputs, timeouts and retries as outcomes. For stochastic candidates, predeclare repeats and generation settings; never select a favorable seed. If further supervised training is authorized and justified, compare at least three fixed training seeds on development data, select by a locked rule, and make one confirmation submission.

Measure cold/warm latency, p50/p95, model memory, maximum input lengths, throughput and cost per scored response on named hardware. Current inference evaluates clause-by-criterion pairs in both directions, approximately 2 × clauses × nonnumeric criteria; measure long-answer scaling and truncation failures before optimizing it. Reuse of encodings or bounded top-k selection requires evidence that relevant support and contradiction recall are retained.

Decision: retain the simplest candidate that meets the locked quality and operating objectives. If learned weights do not beat the upstream backbone under the same policy, do not claim a training advantage. If the hybrid wins but the model-oriented ablation remains weak, attribute the result to the system. If none qualifies, retain the reference offline and invest in labels/error analysis before further architecture changes.

**Phase 7 — Qualify the actual application and prepare a separate release decision**

Exercise the chosen artifact through the real application dispatch, not only direct `infer`. Use a disposable runtime with explicit model-on and model-off settings. Prove which scorer actually ran, effective artifact hashes, failure/fallback behavior, proposal persistence, API readback and rendered score/evidence. Verify approve, override, reject and correction paths; unconfirmed imports must write no authoritative rows. Include the multicriterion scenario and a nearest unaffected control, console/network captures, and downstream read-model effects. The prior import controls cover useful boundaries but do not alone prove this whole model-to-teacher workflow.

Keep semantic serving default-off until a separate authorized decision. For any authorized pilot, start in shadow/proposal-only mode, retain the prior artifact/config and a tested disable path. Do not describe deterministic fallback as equal-quality grading. If the model cannot safely provide a proposal, route to explicit manual review.

Proposed pilot stop rules, to approve before use: any unauthorized authoritative write or tenant/evidence violation stops the pilot immediately; p95 latency above twice the agreed staging SLO or scoring failures above 1% for two consecutive windows of at least 100 requests pauses model dispatch; adjudicated false-award above 5% in a rolling 200 zero-credit criteria triggers review and suspension pending assessment. Also flag a 10 percentage-point shift in abstention or low-confidence share against a matched staging cohort once at least 200 responses are observed. These are provisional operational thresholds, not established quality guarantees; account for cohort changes and delayed labels.

Assign an incident owner, record artifact and run IDs, preserve content-minimized diagnostics, revert to the approved prior configuration or manual workflow, and require a fresh rejection control and regression evaluation before resuming. Measure teacher correction rate, final grading errors and time per response in the authorized pilot. Teacher time saved is a product claim requiring actual comparative measurement.

**Immediate implementation batch**

Deliver acceptance v2 and a new immutable execution receipt first. Then repair the calibration contract and instrument the existing multicriterion failure. The first milestone is all three together: trustworthy fresh-run evidence, complete effective configuration, and correct independent criterion scoring without the R6 regressions. Additional neural training is a later decision based on the controlled comparison, not the default next step.
