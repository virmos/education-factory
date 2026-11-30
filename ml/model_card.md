# Concept relevance model card

Status: **experimental training completed / promotion rejected / A1 unmet**.
Three original balanced-BCE runs and a later three-seed RankNet retry were
executed, along with a local inference demonstration.
No independent held-out benchmark or teacher-time result exists. Production
configuration remains `model_version=unavailable`.
A manual concept choice must remain visible until a promoted checkpoint exists.

## Production candidate follow-up — 6 September 2026

An accent-robust training handoff added 222 derived no-diacritic variants to
the 229 canonical AI-authored candidate rows. Three fixed two-epoch E5 seeds
were trained. On a frozen 50-row Vietnamese diagnostic, top-one was 65.0–67.5%
and top-three 75.0–82.5%; no-diacritic top-one was 40.0%. The same candidates
scored 91.6–93.0% on their correlated training population. These results show
useful robustness improvement and continuing overfit/distribution-shift risk;
they do not meet the proposed 90% top-three acceptance target and are not
promoted. Full predictions, hashes and limitations are in
`evidence/codex-production-ml-20260906/evaluation.json` and
`docs/implementation/production-ml-readiness-20260906.md`.

The service's production path requires an operator-controlled promoted release
registry bound to checkpoint and policy hashes plus an externally verified
acceptance record. The acceptance dossier must be present and hash-matching,
and the checkpoint manifest must explicitly allow promotion. Current artifacts
remain `EXPERIMENTAL_NOT_PROMOTED`; the production loader rejects them.
AI-generated cases and AI checks are labeled as such and cannot stand in for
teacher review.

A larger 822-row legacy train/dev diagnostic reached 99.4% exposed-dev top-one
but only 62.5% top-three on the new stress set and 25.0% top-one on no-diacritic
cases. It is retained as overfit evidence in
`evidence/codex-production-ml-20260906/expanded-evaluation.json`, not as a
promotion candidate.

The task ranks observation/concept-description pairs; it never grades learners
or approves evidence. The implemented candidates are a scalar-head cross-encoder
and a dual-encoder retrieval model with cached concept embeddings. Compare
lexical retrieval and the unadapted multilingual encoder before selecting a
backbone. The candidate
`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` is a baseline to
benchmark, not an approved selection. Resolve exact revision, license, Vietnamese
coverage, artifact hash, CPU/GPU memory and local latency before adopting it.
No remote inference or paid training service is configured.

Use fixed seeds, frozen train/development selection and abstention policy, then
one confirmatory test. Record optimizer/loss/epochs, pair expansion rules,
dependencies, source/content/dataset/split hashes, per-seed learning curves and
selection reason. The trained model must outperform the strongest baseline;
shipping a weaker trained artifact does not satisfy the requirement.

Default proposed MVC 08 promotion thresholds remain top-three ≥90% on eligible
sealed observations, no-match false suggestions ≤5%, and top-one improvement ≥5
percentage points over the strongest baseline with paired uncertainty supporting
improvement. Report actual denominators, ambiguity/noise/short-text slices,
abstention coverage, ranking metrics and confidence intervals by observation.
A dataset without in-scope or no-match observations cannot pass. Thresholds may
change only before final evaluation with a dated rationale.

A release record must bind the complete checkpoint tree hash, approved base
license, versions, frozen policy, held-out evaluation, reviewers, exact deployed
model and rollback target. Runtime may suggest only published IDs, with timeout,
input limits and bounded scores. Display actual model provenance and latency;
unavailable/timeout/manual behavior is distinct from trained inference. A1 also
requires observed inference for an unseen input, and A6 still requires actual
teacher-time/quality measurements.

Primary references inspected 5–6 September 2026:
[Sentence Transformers supervised cross-encoder training](https://www.sbert.net/docs/cross_encoder/training_overview.html),
[multilingual MiniLM baseline model card](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2),
[multilingual E5](https://arxiv.org/html/2402.05672v1), and
[InfoNCE](https://arxiv.org/abs/1807.03748).
These support preparation, not local training or model-quality claims.

## Experimental result, 5 September 2026

58 generated train-only observations, 464 relevance pairs, three seeds, three
CPU epochs; final two encoder layers and relevance head adapted. Seed 17
reproduction has identical complete checkpoint hashes. The exact pretrained
revision is `e8f8c211226b894fcb81acc59f3b34ba3efd5f42` with Apache-2.0 model card
metadata. This records the backbone source, not rights for textbook content.

Diagnostic inference on those same training observations abstained on all 58 at
the prespecified 0.5 trained-score threshold. Eligible top-one was 0/46; the
lexical and unadapted encoder controls were stronger. P95 measured sequential
CPU inference was 266.23 ms, excluding model load; a browser request for a newly
entered fictional observation took 636.25 ms and abstained. Neither timing is an
intended-production workload assessment. Promotion is rejected. Failed outputs
are retained in `evidence/codex-mvc-20260905-implementation-01/experimental-model-diagnostic.json`.

Do not lower the threshold and present a rerun as confirmatory success. Future
development may change imbalance handling, adaptation objective or model under
a new recorded experiment, then evaluate once on an independently reviewed
sealed set. Ordinary local app use returns to explicit manual selection.


## Pre-training review update (current)

See [the current review](../docs/implementation/ml-approach-review-20260905.md).
Fresh original-checkpoint inference reproduces raw top-1 10/46 and top-3 26/46,
with all 58 cases abstaining. The newer 1,200-row synthetic dataset is rejected
for split-renamed generator leakage; it is not an independent benchmark.
Implemented experimental alternatives are BM25, BM25/dense rank fusion, and
observation-grouped RankNet with a balanced pointwise anchor. RankNet is wired to
the trainer; the later E5 RankNet retry is recorded below and was not promoted.
Development
threshold selection is not probability calibration. Promotion comparisons now
require matched coverage and OOS constraints and 300/200 in-scope/OOS samples.
PhoBERT and grounded Qwen3 remain researched candidates, not implemented trained
approaches. E5-small has a measured supervised contrastive adaptation, but it is
experimental and unpromoted. Existing production/manual behavior is unchanged.

## Scope gate continuation, 5 September 2026

Retrieval now has a separate high-precision scope gate (`src/khtn/ai/scope_gate.py`,
re-exported for ML scripts as `ml/scope_gate.py`) for
administrative notes, unrelated subjects, explicit catalog gaps, insufficient
supporting evidence and prompt-injection text. It is a deterministic quarantine
policy, not a correctness classifier and not a replacement for qualified
review. The adapter and loopback service enforce it before emitting a concept;
blocked direct requests return bounded zero scores at threshold 1.0 and the
application stays in manual fallback behavior. The 42-case synthetic stress
fixture has 12 no-match rows; the gate blocks all 12, but the fixture is
unreviewed and does not support promotion. Reports are retained under
`evidence/codex-retrieval-strategy-20260905/benchmark-scope-v3/` and
`stress-scope-v3/`.

The E5 RankNet adaptation was trained on an experimental train/dev file after
the strategy review. Three CUDA seeds completed, but raw stress top-one was
63.3–70.0%, top-three 86.7%, and every policy was infeasible. It remains
`EXPERIMENTAL_NOT_PROMOTED`; no test/challenge data was used and no further
training run was justified from that result without a clean, rights-backed corpus.

## Supervised E5 contrastive continuation, 6 September 2026

The next adaptation treats the catalog as the retrieval target instead of
expanding each observation into independent binary pairs. `ml/train_embedding.py`
adapts the final two E5 layers with a multi-positive softmax contrastive loss at
temperature 0.05; no-match rows receive an explicit cosine ceiling. The saved
directory remains compatible with `EmbeddingRetriever`, and the loopback service
accepts it only in its experimental mode.

Three CUDA seeds completed on the generated 540-train/42-dev diagnostic file.
On the 42-case stress set, each reached 23/30 raw top-one (76.7%) and 25/30
raw top-three (83.3%), compared with frozen E5 at 20/30 and 24/30. Every raw
selective policy remained infeasible because one of twelve OOS rows survived at
the required coverage. On the 160-row retired development benchmark, the three
seeds reached 98.3%, 95.8% and 99.2% raw top-one; seed 43 had the lowest
development loss and is retained as the next experimental checkpoint. Those
benchmark results are diagnostic only: the corpus is generated, retired and not
independently adjudicated. The stronger no-match weight ablation did not change
the stress decision. The paired raw-ranking bootstrap for seed 43 is +28.3
percentage points over MiniLM on that retired benchmark (95% interval +20.8 to
+36.7), but only +3.3 points on stress (95% interval −6.7 to +13.3).

Adding a development-only top-score/top-two-margin policy makes the uncertainty
tradeoff explicit. Seed 43 selects score ≥0.2384 and margin ≥0.0851, yielding
70% stress coverage, 85.7% emitted top-one and zero OOS suggestions; the frozen
policy transfers to 91.7% coverage, 100% emitted top-one and zero OOS on the
retired diagnostic. Seed 29 also selects a feasible policy; seed 17 does not.
This is a policy diagnostic, not confidence calibration or promotion evidence;
the frozen transfer is recorded by `scripts/evaluate_margin_policy_dev.py`.

Seed 43 passed the local serving boundary check: a high-margin candidate uses
the development score threshold, a low-margin candidate is forced to threshold
1.0, and an administrative note returns a zero vector at threshold 1.0. The
policy is checkpoint-bound in the experimental sidecar
`contrastive-serving-policy-seed-43-v1.json`; it is not a calibrated
probability or production approval. This is a compatibility smoke test, not
teacher acceptance. The complete comparison, checkpoint hashes, policies,
timings and data limitations are in
`evidence/codex-retrieval-strategy-20260905/contrastive-evaluation-summary-v1.json`.


## Retrieval strategy continuation

Current decision and fresh GPU results:
[retrieval strategy](../docs/implementation/retrieval-strategy-20260905.md).
The baseline calibration script previously used a random head rather than cosine;
its old threshold-derived comparisons are not selection evidence. This is corrected.
E5-small has now been downloaded, measured frozen, and adapted experimentally
with the supervised contrastive runner. The adapted encoder leads the frozen
controls on the 42-case stress ranking, but its raw policy remains infeasible
because one OOS case survives at the required coverage. Keep MiniLM as the
reference and E5 contrastive seed 43 as the next experimental challenger; no
promotion.

## Revision-hashed prototype enrichment — 6 September 2026

The archived Vietnamese Wikipedia bundle now supplies a development-only
one-page-per-concept prototype catalog. Each added excerpt retains its source
page, revision metadata, content hash and CC BY-SA provenance. The catalog is
explicitly unreviewed and redistribution/legal review remains pending; it is
not an accepted curriculum or learner corpus.

With the unchanged seed-43 E5 checkpoint, max-over-prototypes scoring improved
the generated stress diagnostic from 22/30 to 24/30 raw top-one and from 28/30
to 29/30 raw top-three. The retired 160-row diagnostic stayed at 160/160. A
VOER candidate catalog produced no metric change. Retraining against a compact
two-prototype training view was weaker at 23/30, so it was rejected and no
additional training seeds were launched.

The loopback service can load this catalog only in experimental mode and binds
the score-plus-margin policy to the checkpoint, content version and catalog
hash. A catalog mismatch fails before the retriever is constructed. The
serving smoke report is `contrastive-scope-serving-wikimedia-v1.json`; the
comparison and frozen-policy transfer reports are in
`evidence/codex-retrieval-strategy-20260905/wikimedia-strategy-comparison-v1.json`.
These diagnostics do not establish teacher correctness, calibration, or A1
acceptance. Production mode continues to reject all experimental artifacts.

## Rejected hard-negative objective — 6 September 2026

An optional positive-versus-hardest-negative hinge was added to the supervised
E5 contrastive loss as a bounded RankNet-style ablation. The seed-43 candidate
used margin 0.08 and weight 0.5 against the same two-prototype Wikimedia
training view. It reached 23/30 raw top-one and 28/30 raw top-three on the
generated enriched stress diagnostic, below the retained retrieval-only
encoder's 24/30 and 29/30. The unchanged policy emitted only 6/30 in-scope
rows, so the candidate is not selected. This checkpoint is experimental and
not a release candidate; see
`evidence/codex-retrieval-strategy-20260905/hardneg-strategy-comparison-v1.json`.

## Full-catalog retraining challenger — 6 September 2026

Standard supervised E5 contrastive adaptation against all Wikimedia
multi-prototypes reached 25/30 raw top-one and 28/30 raw top-three on the
generated enriched stress diagnostic. The frozen production-shaped policy
covered only 10/30 rows after the score scale shifted. A 70%-coverage policy
was selected on a duplicate diagnostic file, so the checkpoint is retained
only for independent validation on a rights-cleared split and is not promoted.
See `evidence/codex-retrieval-strategy-20260905/wikimedia-full-trained-strategy-comparison-v1.json`.

## Prototype admission boundary — 6 September 2026

The retrieval-only Wikimedia catalog is now checked by
`scripts/admit_prototype_catalog.py` before it can enter a serving build. Each
excerpt must match the catalog text and source revision, carry explicit rights
for retrieval-catalog and model-serving use, and have two independent active
curriculum reviews covering factual accuracy, curriculum alignment and
retrieval suitability. The current 39-excerpt catalog has no submitted review
or rights records and is rejected; it remains experimental vocabulary and
cannot authorize training or promotion.

## Curriculum-complete data gate — 6 September 2026

Before another checkpoint is considered, the draft 43-label ontology is paired
with a source-derived diagnostic corpus built from revision-hashed Wikimedia
and VOER candidates. The builder produces 1,200 rows (616 train, 206 dev, 378
test), keeps source pages disjoint by split and includes 299 explicit OOS rows.
The repaired artifact passes the experimental data contract with zero future
timestamps, duplicate IDs, cross-split near duplicates or source-page leakage.
It is still rejected for model training because all rows are generated, the
candidate sources have not passed rights and subject review, and no sealed
teacher-adjudicated labels exist. This is a data-quality and curriculum
coverage gate, not a new model result. The validation and regression test are
`khtn8-curriculum-source-derived-v4-validation.json` and
`tests/unit/test_curriculum_source_derived_dataset.py`.

## Bounded CUDA adaptation diagnostic — 6 September 2026

The local GTX 1660 SUPER was used for one seed-43 supervised E5 adaptation
against the generated/source-derived train projection (616 rows), with the
206-row dev projection used for checkpoint selection. Two epochs reduced the
development objective from 0.9462 to 0.2740. The adapted checkpoint reached
99.36% raw top-one on that same dev projection versus 71.79% for frozen E5,
but it is marked `EXPERIMENTAL_NOT_PROMOTED` and stays outside serving.

The score is optimistic because the dev split selected and evaluated the
checkpoint; the rows are generated and candidate-source rights remain
pending. The checkpoint, CUDA provenance, and restricted comparison are
hash-recorded in
`evidence/codex-retrieval-strategy-20260906-curriculum/khtn8-v4-dev-adapted-retrieval-comparison.json`.

Seeds 17 and 29 were also exercised with the same configuration. Their dev
raw top-one scores were 97.44% and 99.36%, compared with 99.36% for seed 43;
the three-seed mean was 98.72% with a 0.91 percentage-point population
standard deviation. This is diagnostic seed-stability evidence only and does
not change the promotion gate. See
`evidence/codex-retrieval-strategy-20260906-curriculum/khtn8-v4-dev-adaptation-seed-stability.json`.

## Vietnamese retrieval challenger — 6 September 2026

Two external Vietnamese encoders were evaluated as frozen diagnostic controls.
`dangvantuan/vietnamese-embedding` requires `pyvi` word segmentation and
reached 66.03% raw top-one with no feasible score or margin policy.
`AITeamVN/Vietnamese_Embedding` is an Apache-2.0 retrieval embedding model;
with its raw-text tokenizer contract it reached 76.92% raw top-one and 92.95%
raw top-three. BM25 plus its rank fusion reached 82.05% and 94.87%, with a
90.32%/79.49%/0% diagnostic selective accuracy/coverage/OOS point.

Both remain outside serving. The AITeamVN fusion is the next reviewed-data
challenger, while frozen E5 remains primary until rights, teacher review,
sealed evaluation and operational gates pass. See
`evidence/codex-retrieval-strategy-20260906-curriculum/khtn8-v4-vietnamese-model-comparison.json`.

## Verification refresh — 6 September 2026

The Vietnamese diagnostic runner now requires explicit candidate, revision,
model-card and tokenizer metadata, preventing one model's identity from being
copied into another result. The fresh E14 route passed 54 focused tests; the
full suite passed 203 and the scope/integration slice passed 37. These checks
do not change the release gate: the frozen E5 strategy remains primary, the
BM25+AITeamVN fusion is a reviewed-data challenger, and no external checkpoint
is promoted from generated dev data.

Policy-transfer check: `scripts/evaluate_split_policy_transfer.py` selects
thresholds on a grouped 116-row calibration partition and measures them on a
disjoint 90-row dev partition. The BM25+AITeamVN fusion transfers at 95.0%
emitted top-one with 61.5% coverage and 0% OOS suggestions; the dense model's
conformal sets transfer at 92.3% set coverage and 81.5% bounded coverage with
0% OOS suggestions. Because both partitions are generated, this does not
authorize promotion.

## Format-safe encoder and weighted fusion continuation — 6 September 2026

The evaluator records checkpoint weight format and tokenizer mode. A pinned
`paraphrase-multilingual-mpnet-base-v2` export with PyTorch weights and the
fast tokenizer reached 76.92% raw top-one and 92.31% raw top-three on the
generated dev projection; its grouped transfer coverage was 60.0%, so it is
not retained as a challenger.

The tested weighted rank-fusion implementation combines BM25 and AITeamVN at
weights 0.3 and 0.7. It reached 87.18% raw top-one and 97.44% raw top-three,
then transferred at 100% emitted top-one but only 55.38% coverage. It is
retained as a high-precision review-queue diagnostic, while equal-weight RRF
remains the required control. Neither external checkpoint is promoted.

## Hard-negative E5 continuation — 6 September 2026

The strongest training challenger adds a per-observation hinge against the
maximum negative concept to the existing multi-positive E5 InfoNCE objective.
The seed-43 CUDA run used margin 0.10, weight 0.50, two adapted tail layers
and two epochs. Its development objective ended at 0.2095 and raw top-one was
100% on the 206-row generated projection; that score is same-dev diagnostic
evidence because the projection selected the checkpoint.

On the retired 30-label cross-version diagnostic it reached 90.83% raw top-one
and 95.83% raw top-three. The selected policy reached 94.78% top-one at
95.83% coverage with 2.5% OOS false suggestions, compared with 89.57% at the
same coverage for the prior base adaptation. The paired bootstrap advantage is
5.22 points (95% CI 1.72–9.44). Grouped transfer on the new generated
projection reached 100% emitted top-one at 86.15% coverage and 0% OOS
suggestions; conformal sets covered 93.85% in-scope rows with 0% OOS
suggestions.

Seeds 17 and 29 were repeated with the same objective. Across seeds 17/29/43,
the retired cross-version raw top-one mean was 89.72% with a 0.79-point
population standard deviation; selected top-one averaged 93.31% with 1.11
points of spread, 95.56% coverage and 2.5% OOS false suggestions. This is
stability evidence for the diagnostic, not a sealed teacher result.

The checkpoint is `EXPERIMENTAL_NOT_PROMOTED` and is the best experimental
training challenger, not the serving primary. Its split-conformal policy is
bound to the checkpoint/content hashes and enforced by `ml/serve.py`; exact
candidate, ambiguous and administrative boundary checks pass, and empty or
oversized sets fail closed. Rights authorization, teacher adjudication, a
sealed subject-held-out benchmark, latency and workflow acceptance remain
required before any promotion. Evidence is in
`evidence/codex-retrieval-strategy-20260906-curriculum/hard-negative-e5-comparison.json`.

## Current next-training choice — 6 September 2026

The three-seed margin grid selects the hard-negative E5 recipe with margin
0.20 and hinge weight 0.50 for the next rights-backed, teacher-reviewed
training run. Its retired diagnostic means are 90.00% raw top-one, 93.57%
selected top-one, 95.00% coverage and 3.33% OOS false suggestions. Those
figures are generated/retired diagnostics and do not make the checkpoint a
release candidate. Frozen E5 with reviewed prototype enrichment remains the
serving primary until rights, independent review, sealed evaluation, latency
and teacher workflow gates pass. The grid and operational evidence are in
`evidence/codex-retrieval-strategy-20260906-curriculum/hard-negative-e5-grid-ablation-20260906.json`
and `.local/ml-data/khtn8-curriculum-v4-dev-hardneg-grid-m02-w05-seed43-operational-eval/result.json`.

The pending teacher handoff is label-blind: it contains 26 source-derived
observation texts with source revision metadata, but no proposed labels,
model scores or approval decisions. It is a review input, not training data;
see `.local/ml-review/codex-retrieval-strategy-20260906-curriculum/teacher-review-batch-v3-manifest.json`.

The E5 score contract is now explicit. Diagnostics retain raw normalized
cosine values, while the loopback ranker applies the named
`ml.embedding_retriever.to_serving_score` transform to clip each finite value
to `[0, 1]`, as required by the adapter schema. On the 206-row development
prediction artifact, 5,759 of 8,858 values were negative and therefore
clipped, but the current positive conformal threshold produced no top-one,
top-three, margin or conformal-set differences. This parity result is
development evidence only and must be rerun if the score transform or policy
family changes: `.local/ml-data/khtn8-curriculum-v4-dev-hardneg-score-space-parity-v1/result.json`.

The packet handoff is executable through
`scripts/admit_teacher_review_batch.py`: a custodian can validate reviewer
identity and exact source spans, bind the selected concepts to the original
observations, and then run the normal rights/provenance checks. The current
packet has no completed reviews, so its admission report is intentionally
`REJECTED` with 26 `REVIEW_1_REQUIRED` errors in
`teacher-review-admission-pending-v2.json`.

The consolidated readiness report is
`evidence/codex-retrieval-strategy-20260906-curriculum/teacher-use-readiness-v1.json`;
its release decision is `NO_GO_PENDING_HUMAN_AND_LEGAL_GATES`.

Development-only temperature scaling was evaluated on grouped calibration and
evaluation partitions. The fitted temperature hit the lower bound (`0.02`)
and raised mean OOS maximum probability from `0.0277` to `0.8412`, so it is
rejected for teacher serving. Conditional softmax values must not replace the
scope gate or conformal abstention policy. The result is recorded in
`.local/ml-data/khtn8-curriculum-v4-dev-hardneg-temperature-calibration-v2/result.json`.

## Current teacher-demo diagnostic, loop 13

Fresh 20-case AI-authored development probe confirms the old eight-label seed17
is a weak ranker: 2/16 in-scope raw top-one hits versus 12/16 for BM25 and 8/16
for frozen E5. Fixed balanced-BCE seed17 also has 2/16. An exploratory,
training-exemplar catalog improves BM25 to 15/16, E5 to 9/16 and equal RRF to
11/16. These are exposed, unreviewed development labels, not acceptance or
competitor evidence. No threshold or deployment changed. See
`docs/implementation/teacher-model-diagnostic-20260906.md` for protocol, full
results and limitations. Successful real serving must not be represented as
successful model quality.

### Original teacher checkpoint: training-fit diagnosis (2026-09-06)

The served eight-concept seed17 model reaches 10/46 top-one and 26/46 top-three
hits on its own positive training observations. Unweighted BCE is 0.349001 versus
0.350446 for constant per-concept priors. This is limited training fit, not an
unseen-task accuracy estimate. Full definitions and lineage are in
`docs/implementation/ranker-training-fit.md`. Future cross-encoder training
manifests include this diagnostic; it does not select or admit a checkpoint.
