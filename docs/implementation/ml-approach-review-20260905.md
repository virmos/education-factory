# ML approach review — 5 September 2026

Decision: do not start another training run on the existing 1,200-row benchmark.
The prior ranker is reproducibly weaker than simple retrieval. Implemented changes
make the next experiment better posed; they do not demonstrate a competitive model.
Run: `codex-ml-review-20260905`. Latest user sequencing takes precedence over the
attached brief's earlier request to train immediately on the MacBook.

## What the existing experiment establishes

Fresh checkpoint loading and inference reproduced the historical result on all
58 training observations: 46 in scope, 12 no-match, eight concepts, 464 pairs.
The checkpoint tree SHA-256 is
`36ae36d470f57aad23e77382b713d1bbb4c583e4b1dda4b0b14e050cb76a9b26`.
These are training diagnostics, not independent test results.

| Approach | Raw top-1 / 46 | Raw top-3 / 46 | Status |
|---|---:|---:|---|
| Existing lexical overlap | 25 (54.35%) | 41 (89.13%) | Reproduced |
| Unadapted multilingual MiniLM | 21 (45.65%) | 38 (82.61%) | Reproduced |
| Existing adapted cross-encoder | 10 (21.74%) | 26 (56.52%) | Reproduced; all 58 abstain at 0.5 |
| BM25, k1=1.2, b=0.75 | 25 (54.35%) | 42 (91.30%) | Newly implemented and scored |
| BM25 + unadapted embeddings, RRF k=60 | 28 (60.87%) | 41 (89.13%) | Newly implemented and scored |

The last two are exploratory controls with forced emission for raw ranking.
Their parameters were specified before scoring and were not swept. Their OOS
safety or selective advantage is not established. The 3/46 top-1 difference
between hybrid and lexical retrieval does not establish the required superiority.
Full denominators and Wilson intervals are in `retrieval-comparison.json`.

Confirmed: 412/464 pairs are negative (88.79%); the trained scores range from
0.0663 to 0.1730. Positive mean is 0.0960 and negative mean is 0.0909. The
original random scalar head learns little separation. All tokenized pairs have
26–46 tokens, below the 128-token limit; truncation is not the observed cause.
Attention-masked mean pooling is present, and the saved checkpoint hash matches.
Initial positive and negative group-mean gradient norms are both about 1.95;
negative examples dominate the number of pointwise training terms.

Hypotheses, not causal proof: pointwise objective mismatch, random-head
initialization, sparse single-generator data, and draft concept descriptions
contribute to collapse. Archived balanced-BCE MacBook diagnostics across seeds
17/29/43 give raw top-1 15.22%/30.43%/23.91%; these were inspected, not retrained
or independently remeasured this turn. Weighting alone has not solved the task.

The original eight-concept checkpoint also cannot score the newer 30-concept
catalog under the existing exact-vocabulary serving contract. Do not silently
reuse the old checkpoint as a full KHTN8 model.

## Papers applied and candidate decisions

| Primary source | Application here | Boundary |
|---|---|---|
| [Burges et al., RankNet (2005)](https://www.microsoft.com/en-us/research/publication/learning-to-rank-using-gradient-descent/) | Implemented per-observation positive-vs-negative pairwise logistic ranking loss in `ml/objectives.py`; exposed through `ml.train --objective ranknet` | The additional group-balanced BCE anchor is our extension. A later E5 retry is recorded in the continuation evidence; it was not promoted. |
| [Cao et al., ListNet (2007)](https://www.microsoft.com/en-us/research/publication/learning-to-rank-from-pairwise-approach-to-listwise-approach/) | Added a multi-label top-one listwise objective with the same no-match anchor and evaluated three E5 cross-encoder seeds | The 63.3–73.3% stress top-one range had no feasible policy; it remains an unpromoted ablation. |
| [Robertson & Zaragoza, BM25 (2009)](https://www.nowpublishers.com/article/DownloadEBook/INR-019) | Implemented term-frequency saturation, IDF and document-length normalization over concept descriptions | Vietnamese syllable/token baseline; not a Vietnamese word segmenter. |
| [Cormack et al., RRF (2009)](https://cormack.uwaterloo.ca/cormacksigir09-rrf.pdf) | Implemented rank fusion of lexical and dense results without mixing incompatible score scales | Equal input scores receive equal rank. Fusion scores are not probabilities. |
| [Wang et al., multilingual E5 (2024)](https://arxiv.org/html/2402.05672v1) | Next embedding challenger: multilingual-e5-small; preserve retrieval-trained embeddings before adapting | Candidate only. The paper supports contrastive retrieval and hard negatives, not a local KHTN8 advantage. |
| [van den Oord et al., InfoNCE (2018)](https://arxiv.org/abs/1807.03748) | Adapted E5 with multi-positive catalog softmax and an explicit no-match cosine ceiling in `ml/train_embedding.py` | The loss is a supervised local adaptation; it is not a reproduction of E5 pretraining or evidence of teacher correctness. |
| [Nguyen & Nguyen, PhoBERT (2020)](https://aclanthology.org/2020.findings-emnlp.92/) | Vietnamese-specific challenger after the retrieval baseline | Candidate only. PhoBERT-base-v2 card specifies word segmentation and AGPL-3.0; not a drop-in unsegmented MiniLM replacement. |
| [Guo et al., calibration (2017)](https://proceedings.mlr.press/v70/guo17a.html) | Separate ranking from confidence. Implemented dev-only operating-threshold selection, explicit coverage and rejection if no feasible policy | Temperature scaling is not implemented; threshold selection must not be called probability calibration. |
| [MTEB (2023)](https://arxiv.org/abs/2210.07316) | Preserve task/slice-specific evaluations rather than selecting from an aggregate leaderboard | No public leaderboard measures our entire evidence-to-action workflow. |
| [Qwen3 technical report (2025)](https://arxiv.org/abs/2505.09388) | Resource-bounded grounded instruction baseline candidate: Qwen3-0.6B | Candidate only, no model download or inference here; small size is not evidence of adequate Vietnamese science quality. |

Official cards checked this turn:
[mE5-small, MIT](https://huggingface.co/intfloat/multilingual-e5-small/raw/main/README.md),
[PhoBERT-base-v2, AGPL-3.0](https://huggingface.co/vinai/phobert-base-v2/raw/main/README.md),
[Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B/raw/main/README.md).
For E5 retrieval, use `query: ` for observations, `passage: ` for concepts,
masked mean pooling and normalized embeddings. Pin downloaded revision and
artifact hashes before any experiment. No candidate's license grants rights to
our training corpus. A production PhoBERT deployment needs a concrete license
compatibility decision; this review does not supply one.

## Implemented algorithm changes

For each observation, RankNet averages `softplus(s_negative - s_positive)` over
all relevant/irrelevant concept pairs, then averages equally over observations.
Multi-concept positives never become each other's negatives. At 30 concepts all
negatives can be scored; no approximate hard-negative mining is needed yet.
An auxiliary BCE term averages positive and negative groups separately. No-match
rows retain a negative-only anchor, so pure ranking cannot silently ignore them.
All-positive rows retain a positive anchor. Model architecture and saved serving
contract remain compatible with the existing cross-encoder.

The trainer's RankNet batch size counts observations, not expanded pairs.
Start the eventual 30-concept experiment at batch size 2 on measured hardware,
then increase only within its memory budget. Legacy `bce` and `balanced_bce`
remain available to reproduce controls. Checkpoint manifests now record batch
unit, objective and anchor weight; selection uses the development objective.
For final model selection, compare development retrieval metrics as a separate
step. Lowest objective value is not a promotion decision.

The ListNet ablation keeps one observation as the unit and distributes top-one
target mass uniformly across all relevant concepts. It avoids turning a second
relevant concept into a negative, but the three E5 cross-encoder seeds still
had no feasible stress policy. The stronger retrieval-side experiment instead
fine-tunes the final two layers of multilingual E5 with normalized query and
passage embeddings. For each observation, the full 30-concept catalog is the
softmax denominator; multiple relevant concepts share the numerator and
no-match rows receive a cosine ceiling. This preserves the serving retriever's
cached concept-vector contract and directly optimizes the ranking object that
the frozen E5 system uses.

The three supervised E5 contrastive seeds reached 23/30 stress top-one and
25/30 top-three, versus frozen E5 at 20/30 and 24/30. The older retired
development benchmark measured 98.3%, 95.8% and 99.2% top-one across seeds,
but it is generated diagnostic data. One OOS stress row remains above the
coverage/accuracy operating region for every seed, so no raw policy is
selected. The standard seed 43 has the lowest development loss and is kept as
the next experimental candidate. A stronger no-match weight/margin did not
change that decision. The full hashes, timings and controls are recorded in
`evidence/codex-retrieval-strategy-20260905/contrastive-evaluation-summary-v1.json`.

The tested uncertainty policy can also require a minimum top-score margin over
the second concept. Seed 43 selects score ≥0.2384 and margin ≥0.0851 on stress,
emitting 21/30 rows at 18/21 top-one with 0/12 OOS; the frozen policy transfers
to 110/120 retired-benchmark rows at 100% emitted top-one and 0/40 OOS. Seed 29
also selects a feasible pair, while seed 17 does not. This is development
evidence, not confidence calibration or a release threshold.

`ml/selection.py` chooses only from development observations containing both
in-scope and no-match cases. Its predeclared preference is greatest coverage,
then selective accuracy, then stricter score (and, for the margin variant,
stricter margin), subject to 70% coverage, 85% selective accuracy and at most
5% OOS false suggestions. No feasible policy is an explicit outcome; there is
no threshold fallback that invents success. The returned curve is diagnostic
and the scores remain uncalibrated. `scripts/evaluate_margin_policy_dev.py`
records a frozen score-plus-margin policy and its transfer without retuning.

Promotion now requires equivalent OOS constraints on each baseline, matched
coverage, and a paired bootstrap of each system's own emitted-accuracy ratio.
The old comparison measured correct emissions per all in-scope observations,
which could confound coverage and accuracy. Zero-emission results are defined
as unavailable accuracy and cannot crash or promote. The promotion sample gate
requires at least 300 in-scope and 200 no-match observations. Extra simple
baselines can be included alongside the mandatory lexical and dense controls.
Exact coverage matching currently rejects unmatched policies; it does not
retune thresholds on test data to force a comparison. Cluster bootstrap remains
needed if future admitted observations retain related scenario families.

## Dataset admission and source audit

The existing source register records 46 nonempty Vietnamese Wikipedia revisions,
with revision hashes and CC BY-SA provenance; the official curriculum URL is
recorded as a failed fetch. No new curriculum corpus was downloaded in this
turn. Existing downloads are historical acquisition, not fresh rights validation.
The 1,200 rows are synthetic/source-derived, not authentic observations or
expert-reviewed labels. References mostly identify whole topic revisions rather
than an extracted passage that entails each generated claim.

Confirmed escape: `build_khtn8_dataset.py` assigned author identities ending in
`-train`, `-dev`, and `-test` to one generator, and assigned new family IDs to
repeated templates with changed numbers/context. These superficial changes
could pass the earlier overlap validator. Fresh audit now rejects v3 with
`GENERATOR_SPLIT_LEAKAGE`. Original files/manifests remain unchanged as evidence.
The generator now emits its actual common author and template-family IDs and
marks its held-out admission rejected. A future run must not relabel or weaken
these fields to recover a pass. Its 1,200 rows are not 1,200 verified original
scenarios. The existing v3 test is retired for confirmatory use.

Next corpus version must assign actual connected source/scenario/author families
before augmentation, count original scenarios separately, bind passage excerpts
and hashes to claims, and provide independent challenge cases. Capture expected
correctness direction, evidence sufficiency, contradiction, clarification,
answer checks and prohibited diagnoses. Store model-generated labels as such.
A qualified local reviewer batch is needed for pedagogy; no school/vendor is
required merely to define or execute Local Acceptance v1.

## Pipeline evaluation responsibilities

| Stage | Implementation and intended output | Failure / measurable check | Existing harness |
|---|---|---|---|
| Observation import | `domain/imports.py`, explicit criterion results | Missing result mistaken for difficulty; atomicity, correction/readback | E01 / import transaction and browser matrix |
| Concept interpretation | `ai/concept_ranker.py`, bounded suggestions or manual fallback | Wrong catalog, confident OOS, noise, multi-concept input; top-k/coverage/OOS plus slices | E14 ML tests; inference-path and ranker-boundary tests |
| Hypothesis | `domain/curriculum.py`, evidence-linked candidate bands | Prerequisite graph mistaken for causal diagnosis; contradictory and insufficient controls | Curriculum reasoning / instructional workflows |
| Diagnostic check | `domain/instruction.py`, teacher-reviewed check | Prompt/expected signal fails to discriminate hypotheses; concept/difficulty rubric | Instructional workflows / worksheet checks |
| Practice | Versioned content and reviewed selection | Generic exercise, incorrect key, wrong difficulty; executable answer checks + blinded rubric | Content contract / worksheet rendering |
| Follow-up | `domain/claims.py`, current references and bounded clauses | Unsupported improvement or stale evidence; exact predicate/revision checks | Evidence, reporting, result-correction tests |
| Export | Application exports + durable worker | Stale or mismatched output; independent CSV/XLSX parse | E06/E07/E08/E11 browser/worker routes |

Those application paths were inspected, not changed here. Fresh full-suite API
checks are regression evidence; this turn does not claim a new browser-verified
full-pipeline acceptance. The local gate report remains pending for scientific
adjudication and the complete application workflow.

## Next experiment and 30/60/90-day strategy

**First 30 days — interpretation and trustworthy benchmark.** Teacher problem:
short notes can describe correct understanding, a misconception, or insufficient
evidence. Current data mostly names topics. Replace the invalid split with
source-linked original cases and blinded local adjudication. Compare lexical,
BM25, dense and hybrid retrieval on development only; then freeze the test and
operating policies. Success: data gate A and meaningful challenge coverage.
Stop: leakage, unsupported labels or no feasible abstention policy. Dependency:
permitted sources and qualified local rubric reviewers, not vendor integration.

**By 60 days — decisive model ablations.** Teacher problem: lexical retrieval
misses paraphrases but a weak neural head damages ranking. The local CUDA run
has now compared grouped RankNet, ListNet and supervised E5 contrastive
adaptation across seeds 17/29/43. Contrastive E5 is the strongest diagnostic
candidate, but its stress policy is still infeasible. After hardware and data
admission, repeat frozen MiniLM/E5, RankNet, contrastive E5 and the segmented
PhoBERT challenger on one clean corpus and output contract. Success remains at
least five percentage points selective top-one improvement over the strongest
simple baseline at matched coverage and OOS constraint, with paired uncertainty
supporting improvement. Stop on leakage, no development benefit or unacceptable
latency. Prefer the simplest winner.

**By 90 days — teacher value beyond matching.** Teacher problem: a correct topic
label still does not identify the right check or practice. Compare grounded
Qwen3 outputs with current deterministic evidence-linked templates using a
blinded review batch. Require at least 95% entailed claims/answer correctness,
90% check/practice alignment and clarification correctness, and zero critical
unsupported diagnoses or fabricated citations. Stop a generative approach that
fails the critical suite. Dependencies: reviewed check bank and evidence spans.
Measure authentic teacher input, paired task time, longitudinal learning outcomes
and vendor integration as separate later studies; none is established here.

Advantage demonstrated now: reproducible evidence controls, transparent
retrieval diagnostics and a contrastive E5 candidate that improves the current
synthetic ranking controls. Differentiation hypothesis: curriculum-specific
interpretation connected to inspectable diagnostic actions. Rejected by current
evidence: promoting any checkpoint, claiming the templated corpus is an
independent benchmark, or treating a raw-score threshold as calibrated certainty.
No competitor-quality or educational-effect superiority is claimed.

## 6 September prototype and training decision

The next source-backed retrieval experiment built two catalogs. VOER candidate
pages produced no ranking change. The archived Vietnamese Wikipedia revisions
support a one-page-per-concept catalog with 39 revision-hashed excerpts. Using
the same frozen seed-43 E5 encoder and max-over-prototypes scoring improved the
generated stress diagnostic from 22/30 to 24/30 raw top-one and from 28/30 to
29/30 raw top-three; the retired 160-row diagnostic did not change. A frozen
score-plus-margin policy transferred without retuning at 20/23 emitted top-one
and 23/30 coverage with the enriched catalog, compared with 19/22 and 22/30 for
the draft catalog, with zero OOS emissions in the generated transfer.

The catalog was also used in a bounded two-epoch seed-43 contrastive run with a
two-prototype training view. Its 23/30 stress top-one was below the
retrieval-only catalog, so that retrained variant is rejected and no additional
seeds are justified. The current experimental choice is frozen supervised E5
retrieval plus the revision-hashed catalog, independent scope gating and a
catalog-bound score-plus-margin policy. The catalog remains unreviewed and
legally pending; no acceptance or production promotion follows from these
diagnostics. Evidence is consolidated in
`evidence/codex-retrieval-strategy-20260905/wikimedia-strategy-comparison-v1.json`.


## Verification and review artifacts

The full suite before the final sealed-input guard additions recorded 159 passed,
with one dependency deprecation warning. The latest continuation suite records
173 passed with the same warning in
`evidence/codex-retrieval-strategy-20260905/full-suite-final-v6.log` (SHA-256
`27243b4533eabe93e78ccd784df94b3eb34b52a464f52d5ddc09502eeefaac03`). The
focused ML suite covers the current margin/selection and serving-boundary path,
and the latest routed E14 run is
`evidence/codex-retrieval-strategy-verify-20260906-16/checks.json` with 26 passing
tests; route status
remains BLOCKED for independent evaluation and promotion, not an automatic
acceptance.
The original checkpoint reload and raw ranking results were produced this turn.
An initial 12-case local scientific-review batch is prepared in
`.local/ml-review/codex-ml-review-20260905/review-batch.jsonl`, with its public hash
manifest under the evidence directory. Reviewer fields are empty. This train-only
batch is for rubric review, not the acceptance denominator.

A read-only SSH attempt to Node MacBook returned `Permission denied` using
existing noninteractive authentication. No password was available in this task's
visible context, and no secret was stored or searched for. Hardware and latency
were not freshly measured. The later continuation launched an experimental E5
RankNet retry on a 582-row train/dev projection; its three seeds failed the
transfer gates and remain unpromoted. Once access and clean training/development
files exist, the implemented objective is invoked with:

```bash
PYTHONPATH=src:. .venv/bin/python -m ml.train \
  --data TRAIN_DEV_ONLY.jsonl --content REVIEWED_CONTENT.json \
  --base PINNED_LOCAL_BASE --output NEW_EXPERIMENT_DIRECTORY \
  --objective ranknet --batch-size 2 --seeds 17 29 43 \
  --epochs 3 --device cpu --experimental
```

This is an experimental command template, not an executed training result.
Choose the device only after inspection. Do not supply the retired v3 benchmark.
`--experimental` does not bypass leakage checks; training rejects test/challenge
rows and validates training/development split availability separately from the
full-dataset validator. `scripts/select_ml_policy.py` writes a non-overwriting
policy artifact tied to the development data, prediction and checkpoint hashes.
The fixed local thresholds and scientific scoring denominators are recorded in
`ml/local_acceptance_v1.json`; the new admissible test-manifest hash is pending.

## Hard-negative continuation — 6 September 2026

To test whether the contrastive encoder needed a stronger separation signal,
`observation_contrastive_loss` gained an optional hinge from the highest
negative cosine to the highest positive cosine. A seed-43, two-epoch candidate
was trained against the same compact Wikimedia catalog view (margin 0.08,
weight 0.5). The implementation is covered by the focused objective tests and
the training manifest records both hyperparameters.

The candidate was rejected on the paired diagnostic: enriched stress ranking
fell from 24/30 to 23/30 raw top-one and from 29/30 to 28/30 raw top-three.
With the existing frozen score-plus-margin policy, coverage fell from 23/30 to
6/30; the apparent 100% emitted accuracy is a low-coverage artifact. No new
seed or policy retuning is justified on this corpus. The retrieval-only
Wikimedia catalog remains the selected experimental strategy, and the evidence
is in `hardneg-strategy-comparison-v1.json`.

The full-catalog training view was also tested with the standard contrastive
objective. It improved raw enriched stress top-one from 24/30 to 25/30 but
reduced top-three from 29/30 to 28/30 and dropped coverage under the retained
policy to 10/30. Its 70%-coverage policy was selected on the same duplicated
stress/ranknet fixture, so it is held as a challenger rather than promoted.
The comparison is `wikimedia-full-trained-strategy-comparison-v1.json`.

## Curriculum boundary audit — 6 September 2026

The official Grade 8 KHTN program was fetched and archived as a reference
artifact before any further training. The source PDF is
`.local/source-cache/20260906/moet-khtn8-program-v1.pdf` (90 pages,
SHA-256 `4d8098825841e7de430c298cd76b9e93310682949d92b21d1440c54b75ffa14a`),
and the extracted Grade 8 section covers printed pages 43–58. The hosting page
identifies it as the program issued with Thông tư 32/2018; the mirror does not
grant a model-training or redistribution license, so the PDF remains
reference-only.

The alignment audit shows that the existing 30-label catalog touches each
major strand, but all 30 matches are partial at the level of the official
learning objectives. Thirteen official units are absent from the label space,
including safety, reaction rate/catalyst, stoichiometry, Archimedes force,
thermal expansion, homeostasis, reproductive health and environmental balance.
The machine-readable result is
`.local/ml-data/khtn8-curriculum-alignment-v1-20260906.json` and is generated
by `scripts/build_curriculum_alignment.py`.

This is a data-and-ontology blocker rather than a reason to increase model
capacity. The next competitive experiment is therefore a curriculum-complete,
rights-authorized, independently reviewed observation set, followed by a
sealed subject-held-out comparison of frozen E5 retrieval, the selected
prototype-enriched variant and a predeclared calibration/abstention policy.
Additional synthetic training on the current 30 labels is not justified.

As a preparation step, eleven revision-hashed Vietnamese Wikipedia pages were
collected for ten of the missing units. They are retained in the candidate
bundle `.local/source-cache/20260906/wikimedia-vi-khtn8-gap-pages-v1-20260906.json`
with the mapping report `.local/ml-data/khtn8-gap-source-map-v1-20260906.json`.
The pages are CC BY-SA candidates in the source metadata, but subject review
and legal reuse review are still required. They do not change the selected
checkpoint or enter an evaluation denominator.

The scope gate was extended with high-precision rules for these explicit
catalog gaps. A ten-case check blocked the unsupported-unit examples and left
the in-catalog reaction example as a candidate; this is quarantine behavior,
not a learned classifier or a substitute for the missing labels. The check and
the latest routed E14 run are retained under
`evidence/codex-retrieval-strategy-20260906-curriculum/`.

The curriculum-complete follow-up is now explicit: a draft 43-label ontology
preserves every current label, adds 13 missing-unit candidates and makes the
two legacy shared-unit mappings visible. The predeclared training protocol
fixes train/dev/sealed-test/challenge roles, requires a withheld test custodian,
and compares BM25, frozen E5, prototype-enriched E5, supervised contrastive E5
and RRF before any optional ablation. See
`.local/ml-data/khtn8-curriculum-ontology-v2-draft-20260906.json` and
`.local/ml-data/khtn8-next-training-protocol-v1-20260906.json`.

The next protocol includes a paper-backed split-conformal set policy in
addition to the score-plus-margin singleton policy. Its development utility is
`scripts/evaluate_conformal_policy_dev.py`; it reports finite-sample set
coverage and OOS false suggestions separately, and treats sets larger than
three concepts as clarification rather than a correct singleton prediction.
The method is informed by [risk-controlling prediction sets](https://arxiv.org/abs/2101.02703)
and [SelectiveNet](https://proceedings.mlr.press/v97/geifman19a.html). A fresh
diagnostic comparison is retained in
`evidence/codex-retrieval-strategy-20260906-model-comparison/strategy-comparison-v1.json`.
The adapted seed-43 checkpoint plus the Wikimedia catalog has a feasible
90.8%/0%-OOS point on the retired slice, but no feasible point on the stress
slice; it remains experimental and unpromoted.

## Reviewed-data handoff continuation — 6 September 2026

The protocol's sealed split is now represented in the data contract as
`sealed_test` and is rejected by both training runners before model loading.
`scripts/admit_reviewed_corpus.py` is the single admission boundary: it checks
published content, rights, independent reviewer signatures, family-disjoint
splits, challenge prospectivity and protocol size gates. A full handoff must
write both a train/dev-only JSONL view and a label-free sealed manifest. The
manifest commits to labels with SHA-256 but exposes neither labels nor text;
all writes are non-overwriting. This makes the planned custodian boundary
auditable before another training run instead of relying on manual file
separation.

The admission fixture covers successful full handoff, unpublished-content
rejection, legacy `test` rejection, missing sealed-manifest rejection and
label omission. The focused ML/data-contract suite and routed E14 each report
36 passing tests; E14 is still intentionally blocked because no real reviewed
corpus or teacher/held-out acceptance surface has been supplied.

The custodian-side confirmatory step is now executable through
`scripts/evaluate_sealed_corpus.py`. It binds a label-free manifest to the
admission report, a selection-locked protocol, frozen model predictions and a
development-only score/conformal policy. It verifies review and label
commitments before scoring and emits raw, selective and conformal metrics
without retuning or including observation text/labels. The tamper regression
fails closed. E14 reports 38 focused ML tests passing, while the full suite
reports 187 passing tests; independent reviewed data and teacher evidence are
still required for readiness.

The ontology handoff is now fail-closed as well through
`scripts/admit_curriculum_ontology.py`. It binds each review to the exact
draft concept hash and the archived curriculum PDF hash/page/span, checks
active reviewer roles and independence, and requires adjudication when two
sealed-use reviewers disagree. The current 13-row gap packet is rejected
because its evidence and reviewer fields are empty and its source-rights
status is unverified. The command never grants training rights or promotion;
those remain observation-level gates. The latest continuation has 48 focused
ML tests, 197 full-suite tests and 26 scope/inference integration tests, with
the route still blocked by the missing real corpus and teacher-held-out/workflow
evidence.

The retrieval-only Wikimedia enrichment has the same boundary through
`scripts/admit_prototype_catalog.py`. It binds each of the 39 external
excerpts to the source-register revision and requires explicit rights for
retrieval and serving plus two independent curriculum reviews. The current
catalog is rejected because its review batch and rights registry are empty;
the frozen seed-43 encoder and the 30-label catalog therefore remain the only
serving baseline until this evidence exists.

## Source-backed curriculum-complete diagnostic — 6 September 2026

The next data step is now executable without treating public pages as approved
training material. A MediaWiki acquisition retrieved 32 of 38 targeted
Vietnamese pages and recorded six missing titles with revision IDs, timestamps,
content hashes and CC BY-SA terms metadata. A VOER acquisition retrieved three
pages with zero fetch errors and recorded the site's CC BY 3.0 default notice.
The merged candidate register has 71 sources; all newly acquired records remain
candidate-only pending legal and subject review.

The source-derived builder covers all 43 draft concepts and emits 1,200 rows
(616 train, 206 dev, 378 test): 901 source-derived topic-grounded rows plus
299 explicit OOS rows. Source pages are disjoint across splits and the
experimental validator now passes with zero future-dated records, duplicate
IDs, invalid records, cross-split near duplicates or page leakage. The
builder's regression test rejects a copied row moved to another split.

This resolves a data-integrity defect in the previous generated diagnostic,
not the scientific acceptance gap. The artifact is still generated, lacks
teacher adjudication and uses candidate rights, so it cannot be loaded for a
promoted training run. The selected strategy remains frozen seed-43 E5
retrieval with revision-hashed prototype enrichment, independent high-
precision scope gating, and development-only score/margin plus conformal
abstention policies. The next legitimate checkpoint requires the same split
and validation controls on a rights-authorized, independently reviewed corpus.

## Clean-corpus diagnostic comparison — 6 September 2026

The 206-row development projection of the new 43-label diagnostic corpus was
scored with lexical, BM25, frozen MiniLM, frozen E5 and two RRF controls. Raw
top-one was 58.97%, 66.67%, 73.72%, 71.79% and 75.00% respectively; the
BM25+MiniLM RRF policy was feasible at 83.33% coverage, 86.15% emitted
accuracy and 0% OOS suggestions. This is a useful challenger signal, not a
model-quality claim: the projection is generated, source rights are pending,
and no independent sealed test was touched. The primary experimental strategy
therefore stays frozen seed-43 E5 with revision-hashed prototype enrichment;
BM25+MiniLM RRF is now a required comparison in the next reviewed run.

## Bounded supervised adaptation diagnostic — 6 September 2026

The local CUDA host was usable, so I ran one bounded seed-43 supervised E5
adaptation using only the generated/source-derived train and dev projection
(616/206 rows, two epochs, two trainable tail layers, one catalog prototype
per concept). The checkpoint is explicitly `EXPERIMENTAL_NOT_PROMOTED` and
was saved with hashes, learning curves and hardware provenance. Its dev
objective fell from 0.9462 to 0.2740; raw top-one reached 99.36% versus
71.79% for frozen E5 on the same projection, while BM25+MiniLM RRF remained
75.00%.

This large gain is intentionally treated as an overfit-prone diagnostic: the
same dev rows selected the checkpoint and supplied the score, every row is
generated/source-derived, and no teacher-adjudicated sealed set exists. It
does not change the serving or promotion decision. The restricted metrics and
artifact hashes are recorded in
`evidence/codex-retrieval-strategy-20260906-curriculum/khtn8-v4-dev-adapted-retrieval-comparison.json`.

Two additional seeds (17 and 29) were run with the same bounded setup. Raw
top-one was 97.44%, 99.36% and 99.36% for seeds 17, 29 and 43 respectively
(98.72% mean; 0.91 percentage-point population standard deviation). This is
seed-stability evidence for the diagnostic only; the same dev rows still
selected and scored each checkpoint. The seed record is
`evidence/codex-retrieval-strategy-20260906-curriculum/khtn8-v4-dev-adaptation-seed-stability.json`.

The model comparison was broadened with a Vietnamese-specific retrieval
candidate. `AITeamVN/Vietnamese_Embedding` is a 567M-parameter Apache-2.0
embedding model fine-tuned for Vietnamese retrieval; its frozen clean-corpus
diagnostic scored 76.92% raw top-one and 92.95% raw top-three. BM25 plus its
rank fusion scored 82.05% and 94.87%, and its selected diagnostic policy
reached 90.32% top-one at 79.49% coverage with no OOS suggestions. The smaller
PhoBERT sentence encoder from `dangvantuan/vietnamese-embedding` scored
66.03%/80.77% and had no feasible selective policy, so it is not retained.

The fused AITeamVN candidate is now the next clean-corpus challenger in the
reviewed-data protocol. It does not displace frozen E5: all observations are
generated/source-derived, no independent sealed benchmark exists, and no
matched-coverage paired confidence interval has been demonstrated. Model
cards, revisions, segmentation contracts and hashes are recorded in
`evidence/codex-retrieval-strategy-20260906-curriculum/khtn8-v4-vietnamese-model-comparison.json`.

## Verification refresh — 6 September 2026

The candidate evaluator was corrected to require explicit model identity
metadata, then both checkpoints and the BM25 fusion artifact were regenerated.
The fresh routed E14 path executed 54 tests; all passed, while the route stays
blocked by the missing reviewed held-out and teacher workflow surfaces. A
fresh full run passed 203 tests and the scope/integration slice passed 37.
The updated hashes and promotion decision are in the curriculum run record.

The policy-selection leak is now measured explicitly. A deterministic
source-family split selects thresholds on 116 calibration rows and evaluates
them on 90 disjoint dev rows, with 25 OOS rows in each partition. The fused
BM25+AITeamVN policy transfers at 95.0% emitted top-one and 61.5% coverage with
0% OOS suggestions; the dense AITeamVN margin policy transfers at 83.3% and
64.6%, and its conformal sets retain 92.3% set coverage, 81.5% bounded
coverage and 0% OOS suggestions. This is a diagnostic control for selection
bias, not independent teacher evidence.

## Format-safe encoder and weighted fusion continuation — 6 September 2026

The evaluator now records the local checkpoint format and tokenizer class.
That allowed a pinned `paraphrase-multilingual-mpnet-base-v2` diagnostic to be
run from its PyTorch-only export with the fast tokenizer. It tied AITeamVN at
76.92% raw top-one, but reached 92.31% rather than 92.95% raw top-three and
transferred at only 60.0% coverage; it is not retained as a challenger.

Weighted reciprocal-rank fusion is now an explicit, tested algorithm rather
than a one-off notebook variant. With BM25 weight 0.3 and AITeamVN weight 0.7,
the generated dev diagnostic reached 87.18% raw top-one and 97.44% raw
top-three. Its disjoint policy transfer emitted 100% top-one at 55.38%
coverage, so it is retained as a high-precision review-queue option while the
equal-weight RRF remains the required control and neither is promoted.

## Hard-negative E5 continuation — 6 September 2026

The next training comparison used a predeclared per-observation hard-negative
hinge. It keeps the multi-positive InfoNCE and no-match ceiling, while forcing
the highest-scoring negative concept below the strongest positive by a 0.10
cosine margin with weight 0.50. The deterministic seed-43 CUDA run reached a
0.2095 development objective and 100% raw top-one on the 206-row generated
projection, so it is treated as same-dev evidence rather than a generalization
claim.

On the retired 30-label source-grounded diagnostic, the hard-negative model
reached 90.83% raw top-one and 95.83% raw top-three. Its selected score policy
reached 94.78% top-one at 95.83% coverage with 2.5% OOS false suggestions;
the prior base adaptation reached 89.57% at the same coverage. The paired
bootstrap advantage is 5.22 points with a 95% interval of 1.72–9.44 points.
The grouped source-family transfer on the new generated projection emitted
100% top-one at 86.15% coverage and 0% OOS suggestions; the conformal set
transfer covered 93.85% of in-scope rows with 0% OOS suggestions.

Seeds 17 and 29 were repeated with the same objective. Across seeds 17/29/43,
the retired cross-version raw top-one mean was 89.72% with a 0.79-point
population standard deviation; selected top-one averaged 93.31% with 1.11
points of spread, 95.56% coverage and 2.5% OOS false suggestions. This
reduces single-seed concern while leaving the rights and sealed-evaluation
gates unchanged.

This is the strongest training challenger measured so far, but it remains
`EXPERIMENTAL_NOT_PROMOTED`: both diagnostic sources lack teacher adjudication,
rights authorization and a sealed subject-held-out split. Its selected
split-conformal policy is hash-bound to the checkpoint and content and is
enforced in `ml/serve.py`; the exact candidate/ambiguous/scope-gated check
passes while empty or oversized sets fail closed. The comparison and policy
evidence are in
`evidence/codex-retrieval-strategy-20260906-curriculum/hard-negative-e5-comparison.json`
and `hardneg-conformal-serving-policy-v1.json`.

The margin/weight ablation is now three-seed complete. Margin 0.20 and hinge
weight 0.50 is the next reviewed-data recipe: on the retired diagnostic it
averages 90.00% raw top-one and 93.57% selected top-one at 95.00% coverage,
compared with 89.72%, 93.31% and 95.56% for the 0.10/0.50 reference. The
small change does not establish superiority or permit promotion; it only makes
the next reviewed experiment predeclared. The serving choice remains frozen
E5 plus reviewed prototype enrichment, with the scope gate and conformal
abstention boundary.

The selected margin-0.20/weight-0.50 seed-43 operational check recorded
795.44 ms CPU load/index time, 28.86 ms p95 sequential query time over 206
rows and 0.0 maximum absolute score drift after reload. It remains a local
diagnostic; target teacher hardware and concurrent capacity are unmeasured. A new label-blind teacher handoff contains 26
source-derived candidate rows (17 proposed train and 9 proposed dev), with
source revision metadata and blank review fields; it does not authorize
training or imply that a reviewer has approved any row. See
`evidence/codex-retrieval-strategy-20260906-curriculum/hard-negative-e5-grid-ablation-20260906.json`
and `.local/ml-review/codex-retrieval-strategy-20260906-curriculum/teacher-review-batch-v3-manifest.json`.

To make the remaining human gate executable, `scripts/admit_teacher_review_batch.py`
now validates a completed packet against its manifest and source-derived
candidate rows, requires reviewer-bound exact passage evidence, and converts
approved concepts into the existing observation contract. Review-only mode
does not authorize training; admission remains fail-closed on draft content,
candidate rights, generated rows or missing reviewers. The current blank packet
was exercised and rejected with 26 missing first-review decisions, as recorded
in `teacher-review-admission-pending-v2.json`.

The gate-by-gate release decision is recorded in
`teacher-use-readiness-v1.json`; it keeps the experimental boundary and the
future training recipe separate from actual teacher-use authorization.

## Development-only confidence calibration follow-up — 6 September 2026

The remaining calibration gap was tested with the scalar temperature-scaling
method from [Guo et al.](https://proceedings.mlr.press/v70/guo17a.html). A
grouped development calibration partition selected temperature `0.02`, the
lower search boundary. On the disjoint generated development partition this
reduced conditional in-scope NLL from `3.3118` to `0.0152`, but it raised the
mean maximum softmax value on OOS rows from `0.0277` to `0.8412`. This is the
failure mode expected when a catalog has no learned OOS class: conditional
softmax confidence cannot serve as an abstention signal. The calibration
artifact is explicitly rejected for teacher serving; scope gating and the
split-conformal prediction set remain the only accepted safety boundary. The
artifact is `.local/ml-data/khtn8-curriculum-v4-dev-hardneg-temperature-calibration-v2/result.json`.
