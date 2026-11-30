# Chosen ML strategy: pretrained retrieval, independent abstention, evidence-linked action

Choose pretrained retrieval as the main architecture, with an independent
scope gate and an explicit abstention policy. Keep MiniLM as the reference and
multilingual E5-small as the challenger. Cache curriculum concept embeddings,
score only the observation at request time, and keep policy selection separate
from the scorer. The new supervised E5 contrastive adaptation is the strongest
experimental candidate measured so far, but it remains diagnostic until clean
rights-backed data and a sealed held-out evaluation exist.
For the next clean experiment, start from the frozen MiniLM reference and
compare frozen E5, supervised E5 contrastive adaptation, and the simple lexical
controls under one predeclared policy protocol; this is an experimental default,
not a release decision.
The decisive constraint is generalization to teacher observations, not GPU speed.

This is the continuation of the pre-training review, informed by the supplied
`gpu-evaluation-summary.json`. Run ID: `codex-retrieval-strategy-20260905`.

## What the GPU report changes

The supplied report records a GTX 1660 SUPER, three balanced-BCE seeds, and a
15.6x speedup on its measured training-step workload. That is historical workload
evidence, not a general speed guarantee. Fresh inspection still found the GPU.
The later E5 RankNet retry and supervised E5 contrastive runs used it for three
experimental seeds each; those results are recorded below and were not promoted.

The adapted models' raw top-1 is 71.3–74.3%, below the frozen encoder's 80.3% on
those synthetic test rows. All three trained models fail coverage/OOS constraints.
The parent corpus is already retired for generator/template leakage. Its results
cannot become an independent model-value claim, regardless of sample count.

A newly confirmed calibration defect further limits the old selective results:
`scripts/calibrate_thresholds.py` called `RelevanceModel.score` on the unadapted
base, which applies a randomly initialized head. `ml.evaluate` instead calls
`RelevanceModel.baseline`, which returns normalized embedding cosine. The
thresholds were selected and evaluated on different score distributions. This
also explains why the supposedly identical unadapted baseline received different
thresholds between seed experiments. Raw rankings were not produced by that
calibration call; the threshold-derived results require fresh scoring.

## Implemented now

- Corrected calibration to use the same cosine scorer as evaluation.
- Calibration accepts development-only input, writes without overwriting prior
  evidence, and returns a failure status/nonzero exit when a policy is infeasible.
  Failed policies contain `null` thresholds; no lower-quality fallback is substituted.
- Added `ml/embedding_retriever.py`, a frozen local-only encoder with catalog
  embeddings cached once. Exact catalog fingerprint, explicit recipe, masked
  mean pooling and normalized vectors are used. No model code executes remotely.
- Added E5 query/passage prefixes and its 512-token recipe; retained the original
  MiniLM 128-token recipe. Downloaded a pinned E5-small checkpoint and model card.
- Added `scripts/evaluate_retrieval_dev.py` for six development controls with
  protocol/model/data/code hashes, separate policy and ranking results, measured
  GPU latency/memory, reload checks, and optional fixed-policy transfer evaluation.
- Added fail-first tests and routed them through E14.

The E5 method follows the [multilingual E5 report](https://arxiv.org/html/2402.05672v1)
and [official model card](https://huggingface.co/intfloat/multilingual-e5-small/raw/main/README.md).
The downloaded revision is `614241f622f53c4eeff9890bdc4f31cfecc418b3`, with MIT
metadata. Contrastive retrieval pretraining motivates the challenger; the paper's
public benchmark results do not demonstrate Vietnamese Grade 8 instructional
correctness. The supervised adaptation applies the multi-positive softmax idea
from [InfoNCE](https://arxiv.org/abs/1807.03748) to the full concept catalog,
with a separate no-match cosine penalty. It is a local experiment, not a
reproduction of the E5 pretraining recipe, and it does not implement teacher
distillation.

## Fresh measurements and decision

First evaluation: 160 existing **development** rows only (120 in scope, 40 OOS),
with the parent corpus explicitly marked retired. No train/test rows were
relabeled, and no new test evaluation was performed. The threshold preference
and constraints were fixed before scoring: maximize coverage while keeping
emitted top-1 at least 85%, coverage at least 70%, and OOS suggestions at most 5%.

| Candidate | Raw top-1 | Raw top-3 | Policy coverage | Emitted top-1 | OOS suggestions |
|---|---:|---:|---:|---:|---:|
| Lexical overlap | 56.7% | 76.7% | No feasible policy | — | — |
| BM25 | 68.3% | 82.5% | No feasible policy | — | — |
| Frozen MiniLM | 70.8% | 85.0% | 73.3% | 85.2% | 1/40 |
| Frozen E5-small | 84.2% | 92.5% | 93.3% | 88.4% | 0/40 |
| BM25 + MiniLM RRF | 76.7% | 87.5% | No feasible policy | — | — |
| BM25 + E5 RRF | 77.5% | 90.0% | 79.2% | 89.5% | 2/40 |

A separate rerun of the corrected original calibration script selected the
MiniLM cosine threshold near 0.5175802 and rejected trained/lexical policies.
It exited 1 and preserved both missing thresholds as null. This is expected
rejection evidence, not a failed engineering test.

Second evaluation: 42 newly written, unreviewed synthetic short observations,
30 in scope and 12 no-match, including teacher shorthand, missing evidence,
administrative requests and an instruction attempting to force a concept label.
This is a small **development stress set**, not an independent accepted benchmark.
Its labels are assistant-authored; related concepts can require adjudication.
All policies were reused from the first evaluation without threshold retuning.

| Candidate with a development policy | Raw top-1 / 30 | Raw top-3 / 30 | Coverage | Emitted top-1 | OOS suggestions |
|---|---:|---:|---:|---:|---:|
| MiniLM | 22/30 | 25/30 | 15/30 | 13/15 | 1/12 |
| E5-small | 20/30 | 24/30 | 17/30 | 15/17 | 1/12 |
| BM25 + E5 RRF | 20/30 | 26/30 | 21/30 | 16/21 | 3/12 |

Both neural policies fail coverage and OOS gates under this transfer. E5's raw
ranking advantage on the templated corpus reverses. Do not choose a production
winner from the first table alone or tune the stress thresholds to hide this.
Detailed Wilson intervals, exact denominators, IDs and errors are retained in
the result JSON files. Counts are too small and authorship too narrow for a
competitive superiority claim. The selected strategy is the retrieval
architecture, not an assertion that one encoder is universally best.

Fresh cached-query p95 on 160 observations: MiniLM 9.91 ms, E5-small 6.84 ms,
with about 487–488 MB peak allocated GPU tensor memory each. Measurements use
synchronized sequential queries after warmup; they exclude load and catalog
construction, and are not concurrent application latency or total GPU usage.
Reload score deltas were zero on the first ten observations. Cached MiniLM
agreed with the original cosine scorer within 2.1e-7 on those observations.
At that stage the app's serving process and deployed/manual behavior were not changed;
the later scope-gate continuation below adds an abstention check without enabling
production deployment.

Third evaluation: supervised E5 contrastive adaptation on the 582-row
train/development diagnostic projection (540 train, 42 stress-dev; all rows
generated). The encoder adapts its final two layers with temperature 0.05 and a
multi-positive catalog loss; no-match rows receive a cosine ceiling. The three
standard seeds produced the same stress top-one, 23/30 (76.7%), and top-three,
25/30 (83.3%). The frozen E5 control was 20/30 (66.7%) and 24/30 (80.0%). The
stress policy was infeasible for every seed because one of twelve OOS rows still
survived at the required coverage. Scope-gated OOS false suggestions were zero
for all seeds, but that gate is an independent quarantine rule, not correctness
evidence.

On the 160-row retired development benchmark, the standard contrastive seeds
scored 98.3%, 95.8% and 99.2% raw top-one (all generated and explicitly
retired). Seed 43 had the lowest development contrastive loss and is the next
experimental checkpoint by that predeclared selection rule; the benchmark
labels were not used to choose it. It reached 99.2% raw top-one, 100% top-three,
98.3% policy coverage and 99.2% emitted top-one with zero OOS suggestions on
that retired diagnostic. These numbers are not acceptance evidence: the corpus
is not independently reviewed, the stress transfer policy remains infeasible,
and no rights-backed sealed test set has been evaluated.

A stronger no-match ablation (margin 0.10, weight 4.0) did not improve stress
ranking or policy feasibility, so it is rejected as the preferred candidate.
The selected uncertainty policy now uses both the highest cosine and the gap to
the second concept. Seed 43 selects score ≥0.2384 and margin ≥0.0851 on the
stress development set: it emits 21/30 in-scope rows at 18/21 top-one (85.7%)
and 0/12 OOS. That frozen policy transfers to the retired benchmark at 110/120
coverage (91.7%), 100% emitted top-one and 0/40 OOS. Seed 29 also selects a
feasible stress margin policy; seed 17 does not. This is a small development
diagnostic, not calibrated confidence or acceptance evidence, and the policy is
not yet wired as a production release threshold.
The paired raw-ranking bootstrap for seed 43 estimates a +28.3 percentage-point
advantage over MiniLM on the retired benchmark (95% interval +20.8 to +36.7)
and only +3.3 points on stress (95% interval −6.7 to +13.3). Against BM25+E5
RRF the benchmark difference is +11.7 points (95% interval +5.8 to +17.5),
while the stress difference is +6.7 points (95% interval −6.7 to +20.0).
These are paired diagnostic comparisons, not a held-out superiority claim.
The full comparison and hashes are in
`evidence/codex-retrieval-strategy-20260905/contrastive-evaluation-summary-v1.json`.

## Scope and serving continuation

The stress set exposed a separate failure mode: semantic similarity can return
a curriculum label for an administrative note, an unrelated subject, a note
without supporting evidence, or an instruction that tries to force a label. A
concept score cannot answer those questions. Added `src/khtn/ai/scope_gate.py`
(re-exported as `ml/scope_gate.py`), a fixed
high-precision text-only gate with six outcomes: `CANDIDATE`,
`ADMINISTRATIVE`, `UNRELATED_SUBJECT`, `UNSUPPORTED_TOPIC`,
`INSUFFICIENT_EVIDENCE` and `PROMPT_INJECTION`. The gate is deliberately
conservative and reports its rule; it does not use the gold labels or tune a
threshold. The adapter and loopback service both apply it before allowing a
suggestion. Direct service calls preserve the bounded schema by returning a
zero score vector with threshold 1.0, so the existing manual fallback remains
the only user-visible action.

The final fresh reports are `benchmark-scope-v3/result.json` and
`stress-scope-v3/result.json`. On the 42-case stress fixture, the gate blocked
all 12 no-match cases (3 administrative, 4 unrelated, 1 catalog gap, 3
insufficient-evidence and 1 prompt-injection). With the frozen development
policies, MiniLM emitted 15/30 in-scope cases at 13/15 top-one, E5 emitted
17/30 at 15/17 top-one, and BM25+E5 RRF emitted 21/30 at 16/21 top-one; the
scope-gated false-suggestion denominator is 12 and its numerator is zero for
each. These labels are still assistant-authored development diagnostics, so
the gate is a safety control and not acceptance evidence. On the 160-row
retired development corpus it blocks six explicit unrelated notes and leaves
the ranking metrics unchanged for the 120 eligible rows.

The serving boundary now has two independent checks (the adapter and service).
The continuation sequence recorded 26 passing ML/boundary tests, including a
fail-first assertion that an administrative note never reaches the model
transport; the latest routed E14 subset is also green in routed run 16. No checkpoint,
scope rule or development policy is promoted; the gate must be reviewed and
expanded only with a rights-backed, independently adjudicated corpus.
The loopback service now also understands the experimental
`supervised_e5_contrastive` checkpoint contract and scores its cached E5
embeddings under the same bounded schema. The candidate/admin smoke check for
seed 43 passed. Its selected development score-plus-margin policy is bound to
the exact checkpoint in `contrastive-serving-policy-seed-43-v1.json`: a
high-margin candidate uses the 0.2384 score threshold, while an ambiguous
candidate receives threshold 1.0 and abstains in the existing adapter
contract. Production mode still rejects every training artifact until a
release record exists.

## Prototype enrichment and training decision — 6 September 2026

The source search produced two bounded retrieval experiments. A VOER candidate
bundle was acquired with page-level CC BY 3.0 notices, but its five mapped pages
added nine snippets and changed neither raw top-one nor top-three on the retired
development slice or the generated stress slice. It is retained only as a
rejected diagnostic with page-exception and legal review pending.

The archived Vietnamese Wikipedia bundle has revision hashes and a CC BY-SA 4.0
basis in the source register. A one-page-per-concept catalog adds 39 topic
prototypes while preserving the original draft fields. The mapping is explicit,
reviewable and still marked `reviewed=false`; it is a retrieval vocabulary
experiment, not an accepted assessment corpus. With the unchanged seed-43
supervised E5 checkpoint and max-over-prototypes scoring, the catalog moved the
42-case generated stress ranking from 22/30 (73.3%) to 24/30 (80.0%) top-one and
from 28/30 (93.3%) to 29/30 (96.7%) top-three. The 160-row retired diagnostic
remained 160/160 raw top-one for both catalogs. A frozen score-plus-margin policy
transferred without retuning at 20/23 emitted top-one and 23/30 coverage with the
enriched catalog, versus 19/22 and 22/30 for the draft catalog; its OOS count was
0/12 on this generated transfer.

The catalog was then carried into a two-epoch, seed-43 contrastive retraining
experiment using two deterministic prototypes per concept during backpropagation.
The resulting checkpoint reached 23/30 raw top-one with the enriched serving
catalog, below the 24/30 retrieval-only result, so further seeds and promotion
were stopped. The chosen experimental strategy is therefore frozen supervised
E5 retrieval plus the revision-hashed Wikimedia prototype catalog, BM25/RRF as a
diagnostic control, the independent scope gate, and a checkpoint/content/catalog-
bound score-plus-margin abstention policy. The prototype catalog is not enabled
in production mode and cannot close Local Acceptance A1.

The reproducible comparison is
`evidence/codex-retrieval-strategy-20260905/wikimedia-strategy-comparison-v1.json`.
The catalog-serving smoke check is
`contrastive-scope-serving-wikimedia-v2.json`, and the frozen transfer reports
are `wikimedia-policy-transfer-stress-v1.json` and
`wikimedia-policy-transfer-ranknet-v1.json`. The serving policy now rejects a
catalog-hash mismatch before loading the retriever.

## Next decisive work, in priority order

1. **Repair evidence and observation data.** Acquire permission-backed source
   passages and link each scientific claim to an exact passage/revision/hash.
   Create genuinely distinct scenarios before paraphrases; all connected
   author/source/scenario families stay in one split. Preserve correct,
   incorrect, multi-concept, contradictory and insufficient-evidence cases.
   Source familiarity and shared templates must not masquerade as independence.
   Stop admission on leakage. The existing 42 cases remain development material.
2. **Replace the diagnostic scope gate with reviewed scope/action data.** A note can name
   acids without supporting any learner conclusion. Define expected outputs for
   concept identification, evidence sufficiency, clarification, diagnostic check
   and practice. A cosine score is not a probability of correctness or a causal
   diagnosis. The current fixed gate is only a high-precision quarantine for
   explicit cases; it is not a substitute for a learned scope classifier or
   qualified review. Build hard no-match/insufficient cases near the curriculum
   vocabulary and measure false blocks as well as false suggestions.
3. **Freeze a replacement Local Acceptance v1 benchmark.** Retain 300 in-scope and
   200 OOS minimums and all existing thresholds. Obtain two local qualified
   reviewers for scientific rubrics, record disagreement and adjudication, and
   distinguish automatic proxy checks from reviewed results. A school/vendor
   partner is not needed for this local review. Benchmark admission remains pending.
4. **Repeat the ablation on admitted data.** The grouped RankNet retry remains
   rejected (63.3–70.0% stress top-one and no feasible policy). The supervised
   E5 contrastive run and the Wikimedia retrieval catalog are the next
   experimental candidates (retrieval-only catalog: 80.0% raw stress top-one),
   but no clean corpus exists yet. Re-run frozen MiniLM/E5, grouped RankNet and
   contrastive E5 with seeds 17/29/43 after the rights-backed train/dev files
   are admitted; select on development only and require matched-coverage,
   equivalent-OOS improvement on a fresh sealed set.
   Choose the execution host explicitly; the supplied GTX 1660 SUPER evidence
   supports local throughput but does not establish production latency.
5. **Connect the selected policy to the application only after admission.** Bind
   checkpoint, content and policy hashes; reject missing/infeasible/stale policy,
   enforce the measured latency target and preserve manual fallback. Then run
   the complete browser/evidence/check/practice/approval/export/correction path.
   No model or UI promotion was made here.

The next investment is independent, evidence-linked observations and separate
scope/clarification evaluation. Bigger training runs, PhoBERT deployment and
free-form instruction-model generation are deferred until the cheaper retrieval
and correctness questions are resolved.

## Acceptance and artifacts

Data gate: failed/retired. Matching gate: failed on the development stress set.
Model advantage: not demonstrated. Scientific downstream adjudication and full
fresh browser acceptance: pending. Operation: frozen encoder loading, caching,
CUDA timing and sample reload parity measured; deployment acceptance pending.
No accepted corpus, promoted checkpoint, school validation, teacher-time saving
or learning-gain claim is made. E5 pretrained weights were downloaded; the
experimental E5 RankNet and supervised E5 contrastive runs each produced three
unpromoted checkpoints. The contrastive encoder has a serving-compatible
experimental path, and its scope boundary passed a local candidate/admin smoke
check, but no production promotion was attempted. Forty-two original synthetic
diagnostic records were written and evaluated.

Evidence directory: `evidence/codex-retrieval-strategy-20260905/`.
Key artifacts: `benchmark/result.json`, `stress/result.json`,
`benchmark-scope-v3/result.json`, `stress-scope-v3/result.json`,
`ranknet-eval-seed-{17,29,43}/result.json`,
`listnet-evaluation-summary-v1.json`,
`contrastive-evaluation-summary-v1.json`,
`contrastive-margin-policy-stress-seed-43.json`,
`contrastive-margin-transfer-benchmark-seed-43.json`,
`contrastive-scope-serving-seed-43-v3.json`,
`contrastive-serving-policy-seed-43-v1.json`,
`voer-oer-candidate-v1.json`, `voer-prototype-eval-v1.json`,
`wikimedia-prototype-eval-v2.json`, `wikimedia-trained-eval-v1.json`,
`wikimedia-policy-transfer-stress-v1.json`,
`wikimedia-policy-transfer-ranknet-v1.json`,
`contrastive-scope-serving-wikimedia-v2.json`,
`contrastive-serving-policy-wikimedia-seed-43-v1.json`,
`wikimedia-strategy-comparison-v1.json`,
`hardneg-eval-v1.json`, `hardneg-policy-transfer-stress-v1.json`,
`hardneg-policy-transfer-ranknet-v1.json`, `hardneg-strategy-comparison-v1.json`,
`wikimedia-full-trained-eval-v1.json`, `wikimedia-full-policy-transfer-stress-v1.json`,
`wikimedia-full-policy-transfer-ranknet-v1.json`,
`wikimedia-full-trained-strategy-comparison-v1.json`,
`local-acceptance-v2.json`,
`corrected-calibration.json`, `model-source.json`, `stress-manifest.json`,
`full-suite-final-v6.log`, `fail-first.log`, and `run.json`.

## Hard-negative objective ablation — 6 September 2026

One bounded ablation added a RankNet-style positive-versus-hardest-negative
hinge to the supervised E5 contrastive objective. The candidate used seed 43,
the same generated train/dev records, the same Wikimedia catalog, a two-
prototype training view, margin 0.08, weight 0.5 and two epochs. It completed
on CUDA and is recorded at
`evidence/codex-retrieval-strategy-20260905/hardneg-strategy-comparison-v1.json`.

The unchanged seed-43 encoder plus retrieval-only catalog remains stronger:
24/30 versus 23/30 raw top-one and 29/30 versus 28/30 raw top-three on the
paired stress diagnostic. Transferring the existing score-plus-margin policy
without retuning reduced candidate coverage to 6/30 (20.0%), despite perfect
accuracy on those six emissions. The hinge candidate is therefore rejected;
the selected strategy stays frozen E5 retrieval with revision-hashed prototype
enrichment, scope gating and catalog-bound abstention. The result is still
diagnostic because every row is generated or retired and the catalog remains
unreviewed and legally pending.

## Full-catalog retraining challenger — 6 September 2026

A second bounded run used the full multi-prototype Wikimedia catalog during
backpropagation (seed 43, two epochs, standard supervised E5 contrastive loss).
It reached 25/30 raw top-one and 28/30 raw top-three on the enriched stress
diagnostic, compared with 24/30 and 29/30 for the retained retrieval-only
encoder. Its scores shifted enough that the retained frozen policy emitted only
10/30 in-scope rows. A candidate-specific policy selected on development gave
21/30 emissions at 21/21 top-one, but the stress and ranknet development files
are the same 42 texts and labels with renamed IDs, so that transfer is not
independent evidence. The checkpoint is held as a challenger for a future
rights-backed split; retrieval-only enrichment remains the selected operating
strategy. See
`evidence/codex-retrieval-strategy-20260905/wikimedia-full-trained-strategy-comparison-v1.json`.

## Official Grade 8 scope audit — 6 September 2026

Before another training run, the official Grade 8 section of the KHTN program
was archived from the school-hosted copy of the Bộ Giáo dục và Đào tạo
program. The 90-page PDF is retained at
`.local/source-cache/20260906/moet-khtn8-program-v1.pdf` with SHA-256
`4d8098825841e7de430c298cd76b9e93310682949d92b21d1440c54b75ffa14a`. Its
reuse terms are not established by the mirror, so it is reference-only and is
not used as training text.

The current 30-label catalog has a topic mapping for all 30 labels, but every
mapping is only a partial objective match. Thirteen official units have no
label at all: laboratory/electrical safety, physical-versus-chemical change,
reaction energy, stoichiometry, reaction rate and catalyst, Archimedes force,
static electricity and current effects, thermal expansion, homeostasis, skin
and thermoregulation, reproduction and reproductive health, ecological factors,
and natural balance/environmental protection. The reproducible audit is
`.local/ml-data/khtn8-curriculum-alignment-v1-20260906.json`, generated by
`scripts/build_curriculum_alignment.py`.

This changes the next experiment gate: adding more synthetic rows to the
existing 30 labels would measure a narrower task and could reinforce an
incorrect curriculum boundary. The selected retrieval architecture is kept,
but the next admitted corpus must first expand the ontology to the missing
units, attach page-level curriculum evidence, and obtain independent subject
review and training rights. Until then, no new checkpoint is eligible for
promotion.

A candidate Wikimedia gap bundle now covers 11 pages relevant to 10 of the
missing units, including reaction rate/catalyst, Archimedes force, static
electricity, thermal expansion, homeostasis, reproduction and ecological
factors. The bundle and its explicit topic-fit map are
`.local/source-cache/20260906/wikimedia-vi-khtn8-gap-pages-v1-20260906.json`
and `.local/ml-data/khtn8-gap-source-map-v1-20260906.json`. These pages only
make source discovery cheaper; they remain unreviewed and legally pending,
and the candidate text has not entered a checkpoint or benchmark.

The deterministic scope gate now recognizes the explicit missing-unit phrases
and returns `UNSUPPORTED_TOPIC` before retrieval. Ten high-precision examples
were checked with one in-catalog negative control; the result is retained in
`evidence/codex-retrieval-strategy-20260906-curriculum/scope-gate-catalog-gaps-v1.json`.
This protects the current 30-label model while the ontology is expanded; it
does not claim that the gate understands arbitrary paraphrases.

The next run is now specified rather than left as an informal plan. A draft
43-label ontology preserves all 30 legacy IDs, adds 13 curriculum candidates,
and records the two places where legacy labels currently share one official
unit: `.local/ml-data/khtn8-curriculum-ontology-v2-draft-20260906.json`.
The accompanying protocol requires rights-authorized reviewed train/dev data,
a custodian-held sealed test with at least 300 in-scope and 200 out-of-scope
observations, and a prospective challenge set:
`.local/ml-data/khtn8-next-training-protocol-v1-20260906.json`. It compares
BM25, frozen E5, prototype-enriched E5, supervised contrastive E5 and RRF under
one predeclared policy; no candidate can be promoted from the current synthetic
diagnostics. The protocol now also fixes a split-conformal prediction-set
calibration: target marginal coverage 0.90, at most three concepts in a
teacher-facing set, and an empirical OOS false-suggestion limit of 0.05. Full
set coverage is reported separately from bounded coverage, so an over-large set
cannot be counted as a successful singleton suggestion.

## Conformal uncertainty continuation — 6 September 2026

The post-hoc uncertainty layer follows the risk-coverage framing of
[SelectiveNet](https://proceedings.mlr.press/v97/geifman19a.html) and the
distribution-free prediction-set construction in
[Bates et al., Distribution-Free, Risk-Controlling Prediction Sets](https://arxiv.org/abs/2101.02703).
`ml/selection.py` now fits a development-only n-plus-one order statistic on
the negative maximum-positive score and keeps a separate OOS upper quantile.
`scripts/evaluate_conformal_policy_dev.py` reports full-set coverage, bounded
coverage, singleton accuracy and OOS false suggestions without calling cosine
or RRF scores probabilities. The implementation is not wired as a promoted
release policy; a future sealed calibration slice must be disjoint from model
selection.

On the retired 160-row diagnostic, the seed-43 supervised E5 checkpoint with
the revision-hashed Wikimedia catalog reached 109/120 (90.8%) full and bounded
set coverage with 0/40 OOS suggestions. On the 42-row stress diagnostic, the
same policy was correctly rejected: it reached 21/30 set coverage but produced
1/12 OOS suggestions, so no conformal policy was feasible. The comparison,
hashes and the frozen/pretrained controls are in
`evidence/codex-retrieval-strategy-20260906-model-comparison/strategy-comparison-v1.json`.
These rows are generated or assistant-authored diagnostics and do not support
teacher-use acceptance.

## Reviewed-corpus admission continuation — 6 September 2026

The next-training protocol is now executable at its data handoff boundary through
`scripts/admit_reviewed_corpus.py`. The contract accepts only the protocol's
`train`, `dev`, `sealed_test` and `challenge` split names, validates rights,
reviewer signatures, prospective challenge timestamps and family isolation, and
rejects legacy `test` rows. Full admission requires a destination for a sealed
manifest and a train/dev handoff; the generated train/dev handoff contains no sealed rows, while the
manifest contains only row IDs, review hashes and label commitments. It never
copies observation text or labels into the sealed artifact and refuses to
overwrite any artifact.

The routed E14 check and the focused ML suite both pass 36 tests after this
change. The route remains blocked because the real corpus, independent subject
held-out evaluation and teacher workflow evidence do not exist yet. Fresh proof
is under `evidence/codex-retrieval-strategy-20260906-curriculum/`, including
`harness-checks-20260906-28.json`, `E14-0-20260906-28.log` and
`focused-ml-v12.log`.

The custodian-side confirmatory step is now executable through
`scripts/evaluate_sealed_corpus.py`. It verifies the admission report, the
label-free manifest's per-row review and label commitments, a
selection-locked protocol, an immutable prediction artifact and a policy
frozen on development data. It evaluates raw, score-selected and conformal
set metrics without fitting anything and writes no raw text or labels. A
fixture tampering the label commitment fails before prediction loading. The
latest routed proof is the `-36` E14 run; the complete repository suite passes
196 tests.

Curriculum-review continuation (2026-09-06): added
`scripts/admit_curriculum_ontology.py`. The command binds each reviewer to the
exact draft concept hash, requires a page-scoped curriculum source hash and
span hash, and rejects missing or unreviewed evidence. Train/dev vocabulary
review requires one active curriculum reviewer; sealed vocabulary use requires
two independent reviewers and an adjudicator when decisions or rubric scores
differ. A successful ontology review still sets `training_authorized=false`
and `promotion_allowed=false`; observation rights and learner-label review
remain separate gates. Running the existing 13-row gap batch produced a
deterministic rejection: all rows lack exact evidence and reviewer approvals,
and their source-rights status is still unverified. The next external review
step is now a fail-closed handoff rather than another synthetic training run.

Prototype-catalog continuation (2026-09-06): added
`scripts/admit_prototype_catalog.py`. Every external retrieval excerpt is now
bound to the catalog text hash, source-register revision and a rights record
covering retrieval-catalog and model-serving use. Admission also requires two
independent active curriculum reviewers with passing factual, alignment and
retrieval-suitability scores; the command emits a report only and never grants
training or promotion rights. The current 39-excerpt Wikimedia catalog is
rejected with zero reviewed excerpts because the reviewer batch and rights
registry are empty. This keeps the selected retrieval-only enrichment
experimental until legal and subject review are supplied.

## Source acquisition and split-safe diagnostic corpus — 6 September 2026

To close the curriculum-discovery gap before a new run, the source intake now
records two candidate bundles. The Wikimedia acquisition requested 38 targeted
Vietnamese pages, retrieved 32 revision-hashed pages and recorded six missing
titles; each record retains the MediaWiki revision, content hash and CC BY-SA
4.0 terms URL. A VOER acquisition retrieved three pages with no fetch errors;
each page exposed the site's default CC BY 3.0 notice, while page-specific
exceptions and redistribution authorization remain pending review. The merged
candidate register contains 71 sources, but candidate status is deliberately
not `training_eligible`.

`scripts/build_curriculum_source_derived_dataset.py` turns those candidates
and the 43-label draft ontology into a diagnostic-only 1,200-row artifact. Its
train/dev/test counts are 616/206/378, with 901 source-derived rows and 299
explicit OOS rows. The data contract now passes the artifact with zero invalid
records, duplicate IDs, cross-split near duplicates or source-page overlap.
The builder records split-specific scenario families and an earlier authorship
timestamp; the focused test also proves that moving a copied row across splits
is rejected. These controls make the next reviewed handoff safer, but the
artifact remains generated, unreviewed and legally pending, so no training or
promotion follows from it.

The same development projection was scored with the existing controls to check
whether the new 43-label scope changes the ordering of simple strategies.
Across 206 generated dev rows, raw top-one was 58.97% lexical, 66.67% BM25,
73.72% frozen MiniLM, 71.79% frozen E5, and 75.00% BM25+MiniLM RRF. The RRF
control had a feasible diagnostic policy at 83.33% coverage, 86.15% emitted
accuracy and 0% OOS suggestions; BM25 and the dense controls also had feasible
development policies, while lexical and BM25+E5 RRF did not. These numbers are
recorded in `khtn8-v4-dev-retrieval-comparison.json` and are not a promotion
result: the rows are generated, the data rights are pending, and no sealed
subject-held-out test was used. Keep the selected seed-43 E5 plus reviewed
prototype strategy as the primary experimental path, while carrying
BM25+MiniLM RRF as the clean-corpus challenger for the next admitted run.

## Bounded CUDA adaptation diagnostic — 6 September 2026

The CUDA environment was available on the local GTX 1660 SUPER, so the next
protocol was exercised without touching test or challenge records. A seed-43
supervised E5 adaptation trained for two epochs on the 616-row generated
train projection, selected the lowest objective on the 206-row generated dev
projection, and kept one prototype per concept. The run took 14.5 seconds and
produced an `EXPERIMENTAL_NOT_PROMOTED` checkpoint with deterministic CUDA
configuration. On that same dev projection, adapted E5 reached 99.36% raw
top-one and 100% raw top-three versus 71.79% and 92.31% for frozen E5; the
gain is a useful training-path signal, not evidence of generalisation because
the dev split selected the checkpoint and then supplied the reported score.

The restricted comparison and hashes are in
`evidence/codex-retrieval-strategy-20260906-curriculum/khtn8-v4-dev-adapted-retrieval-comparison.json`.

## Model-format and rank-fusion continuation — 6 September 2026

The diagnostic evaluator now records both weight format and tokenizer mode,
and can load sentence-transformers exports that provide `pytorch_model.bin`
instead of `model.safetensors`. The pinned
`sentence-transformers/paraphrase-multilingual-mpnet-base-v2` control was
therefore evaluated with its local fast XLM-R tokenizer, mean pooling and
PyTorch weights. It reached 76.92% raw top-one and 92.31% raw top-three on the
same generated dev projection, tying AITeamVN on top-one but losing on
top-three and on grouped transfer. Its weighted BM25 fusion reached only
74.36% raw top-one and 60.0% transfer coverage, so it is rejected as a
challenger.

The algorithm comparison now includes an explicit weighted rank-fusion
implementation. BM25 weight 0.3 plus AITeamVN weight 0.7 reached 87.18% raw
top-one and 97.44% raw top-three, with 96.43% selective top-one at 71.79%
same-dev coverage and zero OOS suggestions. On the grouped 116-row calibration
and 90-row evaluation transfer, it reached 100% emitted top-one but only 55.38%
coverage. This is useful as a high-precision review queue, not the default
teacher suggestion policy because it misses the coverage gate. The equal-weight
RRF remains the required control. The implementation is
`ml/retrieval.py`, with the persisted diagnostic generated by
`scripts/evaluate_weighted_rrf_diagnostic.py` and transferred by
`scripts/evaluate_split_policy_transfer.py`.
The checkpoint remains outside the serving path. The primary strategy stays
the frozen seed-43 E5 plus reviewed prototype enrichment until a rights-
authorized, teacher-adjudicated train/dev corpus and an independent sealed
subject-held-out benchmark exist; BM25+MiniLM RRF remains the clean-corpus
challenger.

Two additional seeds (17 and 29) were then run with the same configuration.
Their dev raw top-one scores were 97.44% and 99.36%; across seeds 17/29/43
the mean was 98.72% with a 0.91 percentage-point population standard
deviation. This reduces concern about a single-seed artifact in the diagnostic
but does not remove the same-dev selection bias or the missing reviewed,
sealed benchmark. The seed-stability record is
`evidence/codex-retrieval-strategy-20260906-curriculum/khtn8-v4-dev-adaptation-seed-stability.json`.

## Vietnamese embedding challenger — 6 September 2026

The comparison now includes two Vietnamese sentence encoders. The
`dangvantuan/vietnamese-embedding` PhoBERT encoder was scored with its required
`pyvi` word segmentation and reached 66.03% raw top-one, 80.77% raw top-three,
and no feasible score or margin policy. It is rejected as a standalone
challenger. The Apache-2.0 `AITeamVN/Vietnamese_Embedding` retrieval encoder
was scored without segmentation, as specified by its model contract; it
reached 76.92% raw top-one and 92.95% raw top-three. Fusing its ranks with
BM25 reached 82.05% raw top-one and 94.87% raw top-three, with a diagnostic
policy at 90.32% emitted top-one, 79.49% coverage and 0% OOS suggestions.

These are generated/source-derived dev diagnostics with thresholds fitted on
the same projection, so they do not establish a paired advantage or teacher
correctness. The next reviewed-data protocol now carries BM25+AITeamVN RRF as
the required Vietnamese challenger. The restricted metrics, model revisions
and hashes are in
`evidence/codex-retrieval-strategy-20260906-curriculum/khtn8-v4-vietnamese-model-comparison.json`.

## Verification refresh — 6 September 2026

The Vietnamese evaluator now requires the candidate identifier, model-card URL,
revision and tokenizer contract on every invocation. Both frozen diagnostics
were re-run after that correction; the AITeamVN result now identifies
`AITeamVN/Vietnamese_Embedding` rather than inheriting the PhoBERT metadata.
The fresh routed E14 command ran 54 focused tests and remained `BLOCKED` only
because the held-out and teacher workflow surfaces are still absent. The full
repository suite passed 203 tests and the scope/integration slice passed 37.
All current artifacts and path hashes are recorded in the curriculum run note.

## Disjoint policy-transfer diagnostic — 6 September 2026

To measure selective correctness without tuning and scoring on the same rows,
`scripts/evaluate_split_policy_transfer.py` now reuses each immutable prediction
artifact with a deterministic source-family partition. The 206-row dev
projection yields a 116-row calibration partition (91 in-scope, 25 OOS) and a
90-row evaluation partition (65 in-scope, 25 OOS); no in-scope source family
crosses the boundary. On this transfer check, BM25+AITeamVN RRF reached 95.0%
emitted top-one at 61.5% evaluation coverage with 0% OOS suggestions. The
AITeamVN dense model's margin policy reached 83.3% at 64.6% coverage, while
its conformal sets covered 92.3% of in-scope rows at 81.5% bounded coverage and
0% OOS suggestions. These remain generated-data diagnostics and are not a
sealed or teacher-adjudicated result.

## Hard-negative adaptation and conformal serving continuation — 6 September 2026

The next predeclared training hypothesis was a per-observation hinge against
the maximum negative concept, added to the existing multi-positive E5
InfoNCE objective and no-match cosine ceiling. With margin 0.10 and weight
0.50, the deterministic seed-43 CUDA run reduced development objective loss
to 0.2095 and reached 100% raw top-one on the 206-row generated projection.
That same-dev score is optimistic because the projection selected the
checkpoint.

The cross-version diagnostic is more useful for choosing the next experiment:
on the retired 30-label, 160-row source-grounded set, hard-negative E5 reached
90.83% raw top-one and 95.83% raw top-three. Its development-selected policy
emitted 94.78% top-one at 95.83% coverage with 2.5% OOS false suggestions,
versus 89.57% at the same coverage for the prior base adaptation. The paired
bootstrap advantage is 5.22 percentage points (95% CI 1.72–9.44 points).
The grouped transfer on the new generated projection reached 100% emitted
top-one at 86.15% coverage and 0% OOS suggestions; the transferred conformal
sets covered 93.85% of in-scope rows with 0% OOS suggestions. These are still
diagnostics, not a clean promotion result.

Seeds 17 and 29 were also run with the same objective. Across seeds 17/29/43,
the retired cross-version raw top-one mean was 89.72% with a 0.79-point
population standard deviation; selected top-one averaged 93.31% with 1.11
points of spread, 95.56% coverage and 2.5% OOS false suggestions. This
stability check supports the training hypothesis but cannot replace the
missing reviewed sealed benchmark.

The checkpoint remains an experimental challenger rather than the serving
primary. Its split-conformal policy is now bound to the checkpoint hash,
content hash and calibration artifact. The serving boundary applies the set
threshold and turns empty or oversized sets into a zero-vector abstention;
candidate, ambiguous and administrative requests passed the exact local
check in `hardneg-conformal-scope-serving-check-v3.json`. The checkpoint,
policy, transfer and comparison hashes are consolidated in
`hard-negative-e5-comparison.json`. Promotion still requires authorized,
teacher-reviewed data, a sealed subject-held-out benchmark and teacher
workflow evidence.

The follow-up margin grid now repeats the hard-negative objective across three
seeds. Margin 0.20 with hinge weight 0.50 is the recipe selected for the next
rights-backed reviewed-data run: its retired diagnostic means are 90.00% raw
top-one, 93.57% selected top-one, 95.00% coverage and 3.33% OOS false
suggestions, versus 89.72%, 93.31%, 95.56% and 2.50% for the 0.10/0.50
reference. The differences are small and the retired corpus is explicitly
diagnostic, so the serving primary remains frozen E5 with reviewed prototype
enrichment and fail-closed scope/conformal abstention. The grid record is
`evidence/codex-retrieval-strategy-20260906-curriculum/hard-negative-e5-grid-ablation-20260906.json`.

The selected margin-0.20/weight-0.50 seed-43 reload check measured 795.44 ms
CPU load/index time, 28.86 ms sequential-query p95 over 206 rows and zero
reload score drift. This is a local diagnostic rather than target-hardware or
concurrent-service capacity evidence; the result is bound to
`.local/ml-data/khtn8-curriculum-v4-dev-hardneg-grid-m02-w05-seed43-operational-eval/result.json`. A deterministic, label-blind packet of 26 source-derived
candidate observations (17 proposed train, 9 proposed dev) is now prepared at
`.local/ml-review/codex-retrieval-strategy-20260906-curriculum/teacher-review-batch-v3.jsonl`;
each row includes the 43 equal catalog options; its manifest keeps label
commitments while recording that rights and review are still pending.

The handoff now has a custodian validator in
`scripts/admit_teacher_review_batch.py`. It binds a returned packet to the
candidate data and manifest, checks reviewer identity, exact source revision
and span hashes, maps selected concepts into the ordinary `Observation`
contract, and refuses training admission until the content is published,
rights authorize model training, and rows are non-generated. Running it on the
current blank packet records the expected rejection (`REVIEW_1_REQUIRED` for
all 26 rows) in
`evidence/codex-retrieval-strategy-20260906-curriculum/teacher-review-admission-pending-v2.json`.

The current teacher-use decision is consolidated in
`evidence/codex-retrieval-strategy-20260906-curriculum/teacher-use-readiness-v1.json`:
the model boundary is technically exercised, but the release decision is
NO-GO until rights, reviewer, sealed-held-out and teacher-workflow gates pass.

The paper-backed temperature-scaling check is development-only. It selected
the lower bound `0.02` and made OOS rows highly confident (mean maximum
probability `0.8412`, versus `0.0277` before scaling), so it is rejected as a
serving confidence or rejection rule. The independent scope gate and
split-conformal abstention remain authoritative. See
`.local/ml-data/khtn8-curriculum-v4-dev-hardneg-temperature-calibration-v2/result.json`.

The serving score space is now explicit as a separate contract. Retrieval
diagnostics keep raw normalized E5 cosine values; the loopback ranker applies
the named `ml.embedding_retriever.to_serving_score` transform, clipping finite
values to `[0, 1]` for the adapter schema. A parity check over all 206 current
development predictions found 5,759 negative values requiring clipping, but no
top-one, top-three, top-two-margin or conformal-set changes under the active
positive threshold. This does not establish held-out behavior; rerun
`scripts/check_score_space_parity.py` before changing the transform or policy
family. The result is
`.local/ml-data/khtn8-curriculum-v4-dev-hardneg-score-space-parity-v1/result.json`.
