# Model training, retrieval and release algorithms

Status: proposed training design and current-code review, 2026-09-11. No training run, model download, provider call, checkpoint promotion or deployed-model qualification was performed this turn. The local training code learns concept relevance; it does not train the lesson generator, a student grader or PRE's six-strategy utility policy.

## 1. Current executable recipes

| Component | Current algorithm and parameters | Source |
|---|---|---|
| Cross-encoder | Observation/concept pair→128-token transformer→masked mean pooling→linear scalar logit→sigmoid relevance | src/khtn/ai/relevance_model.py:22–51 |
| Cross-encoder update | Last2 transformer layers+head; AdamW lr2e-5,weight_decay.01,gradient clip1; defaults3epochs,batch8,seeds17/29/43 | ml/train.py:59–89,122–125 |
| E5 encoder | Shared query/passsage encoder, query:/passage: prefixes,512-token limit,masked mean pooling,L2 normalization; concept score=max prototype cosine | ml/train_embedding.py:33–72,99–120 |
| E5 update | Last2 layers; AdamW2e-5/.01,clip1; defaults3epochs,batch8,seeds17/29/43 | ml/train_embedding.py:232–286,374–385 |
| Selection | Lowest development surrogate loss; training-only mode uses declared training output rather than a qualified selected model | ml/train.py:81–91; ml/train_embedding.py:269–298 |
| Lexical | BM25 k1=1.2,b=.75; postings cached; IDF=ln(1+(N−df+.5)/(df+.5)) | ml/retrieval.py:11–35 |
| Hybrid | Weighted reciprocal rank fusion Σ_j w_j/(60+rank_j),shared rank for equal scores | ml/retrieval.py:38–67 |
| Serving | Full immutable prototype vectors cached; cosine max/mean by concept; clamp scores[0,1],then scope/margin/threshold/conformal policy | ml/embedding_retriever.py:48–85; ml/serve.py:201–264 |

These are code defaults, not assertions about which artifact is currently deployed. Historical experiments used differing recipes. Actual release comparison must read the selected artifact's manifest, hashes and tokenizer/catalog, not infer configuration from defaults.

Let z_qc be a cross-encoder logit, P_q/N_q the relevant/irrelevant concept sets. Current loss variants in ml/objectives.py:

```
BCE: mean over observation×concept pairs of binary_cross_entropy(z,y)
Balanced BCE: same, positive weight = N_negative / N_positive
A_q = mean(nonempty groups: mean_P softplus(-z), mean_N softplus(z))
RankNet_q = mean_{p∈P,n∈N} softplus(z_n-z_p) + A_q
Listwise_q = -mean_{p∈P} log_softmax(z)_p + A_q
```

RankNet/Listwise average equally by observation; if P or N absent, pairwise term is0; no-positive rows use only the negative anchor. The Listwise uniform-positive target is the repository's multi-label extension, not an exact reproduction of all ListNet formulations. The paper motivates listwise learning; it does not validate this dataset or auxiliary loss. [Original listwise research](https://www.microsoft.com/en-us/research/publication/learning-to-rank-from-pairwise-approach-to-listwise-approach/).

For E5, h_q and v_cp are unit vectors; s_qc=max_p h_q·v_cp. Current positive objective:

```
L_q = logsumexp_c(s_qc/τ) - logsumexp_{c∈P}(s_qc/τ) + log|P|, τ=.05
optional + λ_h*relu(max_N s - max_P s + m_h)
OOS/no-positive: λ_o*softplus(max_c s_qc - m_o)
default λ_o=1,m_o=.25,λ_h=0
```

This maximizes total positive probability mass, so one positive can dominate. It is an any-positive retrieval loss, not a complete multi-label mastery classifier. OOS softplus is smooth and positive, not a guaranteed cosine ceiling. The hard-negative term compares against the strongest positive. E5 pretraining supplies a retrieval representation; adaptation still requires task-valid labels and evaluation. [Multilingual E5 technical report](https://arxiv.org/abs/2402.05672).

## 2. Concrete review findings

| ID | Source observation | Change and verification |
|---|---|---|
| T01 published-content admission asymmetry | train.py:45 requires PUBLISHED for reviewed training; train_embedding.py:207–225 checks rows/dev but not content status | Shared preflight binds published content bytes/vocabulary/prototype catalog/reviews before model/tokenizer/output construction. Draft mutation rejected identically by both trainers. |
| T02 optional prototype-cap mismatch | train_embedding.py:123–143,204,256,278 trains AND selects against capped prototypes, but manifest:313 saves full catalogue for serving | Explicit training_catalog_hash and serving_catalog_hash. Selection/calibration use exact serving view even if training samples prototypes. Omitted prototype adversary must change full-view evaluation. No claim that current deployed artifact enabled cap. |
| T03 sealed versus serving policy mismatch | evaluate_sealed_corpus.py:215–220 summarizes thresholds/conformal separately without scope decisions/margin, unlike serve.py:241–264; supplied prediction hash does not execute checkpoint | Shared versioned decision function plus custodian-bound score-execution receipt; exact API/evaluator emitted-ID parity. Raw ranking metrics remain separate. |
| T04 weak surrogate-only checkpoint choice | Both trainers select minimum dev loss | Choose on predeclared selection-only task metrics with OOS/coverage constraints, then independent calibration; preserve loss curves for diagnostics. |
| T05 objective/task mismatch | Any-positive E5 loss can ignore secondary positives | Define retrieval versus all-label recovery task. Compare existing loss with per-positive objective; do not silently reinterpret a retrieval score as concept mastery. |
| T06 diagnostic split independence | evaluate_split_policy_transfer.py:36–57 splits OOS by alternating IDs; related OOS may cross roles | Calibration tools consume shared family-component manifest, including OOS. Existing diagnostic outputs remain exposed diagnostics. |
| T07 training-fit/performance asymmetry | E5 lacks cross-encoder-style prior/collapse diagnostics; all prototypes re-encoded in one batch each training step | Record top-k/MRR/prior/frozen controls, gradient/update diagnostics and peak memory; use gradient-correct microbatching, never stale trainable embeddings. |

Existing controls to preserve: reviewed training/partition custody, forbidden calibration-in-training rows, atomic sealed-row consumption, separate promotion registry and exact runtime weight/manifest/dossier/policy binding. Source findings identify remaining seams; they do not imply every training guard is absent.

## 3. Proposed reproducible experiment protocol

Task declarations:

- Concept retrieval: find one or top-k useful approved concept(s) from teacher observation; current any-positive objective is a valid candidate.
- Complete concept tagging: recover all supported concepts with per-label precision/recall; compare uniform-positive loss or calibrated multi-label objective. This is a separate experimental task, not a learner-grade output.
- Curriculum generation: no local fine-tuning now; improve admitted-source compiler and constrained provider interface. A fine-tuned text generator would require a separate reviewed lesson/task corpus, provider/compute budget and held-out factual/teaching evaluation.
- Student grading and learned PRE: out of this feature's runtime training scope. Reviewed teacher evidence does not automatically grant training rights.

Preflight BEFORE model construction/network/output mutation:

```
read declared task/config and all immutable artifact hashes
admit content status, source rights, reviewer authority and concept/prototype mapping
validate dataset contract and admissible labels (ambiguous != OOS)
construct dependence graph over author/source/page/scenario/paraphrase/template/
    augmentation_parent/near_duplicate identifiers, for in-scope AND OOS
require each connected component belongs to exactly one allowed partition role
verify trainer sees TRAIN+SELECTION only; calibration/sealed bytes unavailable
freeze run budget, seeds, objective candidates, token caps and selection rule
create isolated run manifest; only now initialize tokenizer/model
```

Partition roles: TRAIN for gradients; SELECTION for checkpoint/hyperparameter choice; CALIBRATION for threshold/margin/temperature/conformal fitting; SEALED for one final estimate; exposed historical sets for regression only. Reserve independent authors/schools and time windows according to the intended deployment study. Split proportions cannot substitute for sufficient independent families per concept/OOS slice. Do not invent a universal sample-size minimum; a preregistered power/precision plan and uncertainty gate determine sufficiency. Hash-verified predictions still require evidence that the intended checkpoint actually produced them.

Start with BM25, frozen E5, existing RRF and current cross-encoder baselines on exactly matched manifests. The first adaptation comparison fixes seeds17/29/43, max3epochs, batch8,lr2e-5,last2layers,AdamW.01,clip1, original token limits. These are bounded experiment defaults, not endorsed best settings. Pre-register any increase and total GPU-hour budget before execution. Compare at most two declared objectives per model family initially; record every seed and failed trial, not only the winner.

Training labels bind teacher observation to approved concept IDs, with multiple positives preserved and independently reviewed hard negatives (near concepts, negations, units, insufficient evidence, OOS). Mine hard negatives from TRAIN only using a frozen baseline; exclude all positives and unresolved labels. Positive/misconception judgments require actual independent review, not an LLM-generated answer key. Augmentation stays within parent family/partition and receives normalized family weight so correlated variants cannot dominate.

Proposed complete-label contrastive alternative:

```
L_all(q) = -(1/|P|) Σ_{p∈P} log_softmax(s/τ)_p
           + optional reviewed OOS/separation objective
```

For score vector[positive=.9,positive=.1,negative=.5], current any-positive loss may prefer raising the first positive while neglecting the second. A finite-difference/autograd oracle verifies that L_all pushes the low positive upward; an ablation measures whether this improves all-positive recall without harming precision/OOS. Labels, task objective and metric must agree before training. Do not declare the new loss superior from a gradient example.

Selection rule: choose the checkpoint maximizing predeclared selection MRR (retrieval task) or macro all-label F1 (tagging task), subject to baseline non-regression in OOS/coverage under a selection-only policy; deterministic tie break by lower cost then earlier epoch. A selection policy is discarded and refit on separate CALIBRATION data for the final selected checkpoint. If no candidate qualifies, retain frozen baseline. Report all seeds; seed variability and family uncertainty are different quantities.

Calibration: preserve raw logits/cosines and exact score transform. If fitting temperature, fit only appropriate probabilistic output to held-out calibration labels; sigmoid/cosine and self-reported LLM confidence are not automatically probabilities. Temperature scaling can improve classifier calibration but cannot fix wrong representations or label leakage. [Calibration research](https://proceedings.mlr.press/v70/guo17a). Calibration loss, reliability bins/Brier/ECE, selective risk/coverage and OOS error must be measured on independent data; ECE alone is not a release gate. Conformal assumptions and label-set bounds must be stated; distribution shift weakens guarantees.

## 4. Training/serving parity and computational design

Canonical ScoreContract:

```
model/tokenizer/checkpoint hashes, task, input normalization/prefix/truncation,
ordered concept IDs, ordered prototype IDs+hashes, aggregation(max|mean),
raw score range, score_transform_version, scope_gate_version,
threshold/margin/calibration/set-size policy hash
```

Every selection/calibration/sealed/serving result binds this contract. Cross-encoder pair token truncation rate is measured separately for answer and concept; a lost negation/unit cannot be ignored. Prototype cap changes score maxima and class bias; enforce constant reviewed prototype budget or evaluate prototype-count bias by slice. Training subset sampling is explicit and reproducible; selection/calibration use full deployed view. Catalogue or score-transform change invalidates calibration and qualification.

E5 serving complexity: one query encoding + Q×P dot products of dimension d + segmented reduction to C concepts. Batch matrix multiply and segment-max can replace Python Q×C loops, with tie ordering and raw scores within declared tolerance (e.g.1e-6 on the same CPU dtype) checked against a scalar oracle. Prototype vectors may be cached for frozen inference by content+model+tokenizer hash. Memory is O(Pd) for cache plus declared Q×P score chunk; microbatch queries/prototypes when the product exceeds the cap.

During training prototype vectors depend on current parameters: do not cache across optimizer steps. Naive forward microbatching plus concatenating all activations does not necessarily lower backward memory; benchmark activation checkpointing/recomputation or a justified gradient-cache design, then compare full gradient/loss on a small oracle. Record peak allocated memory, tokens/second, samples/second, parameter movement and per-layer gradient norms. Never claim lower computational complexity from vectorization alone.

## 5. Evaluation, promotion and stop rules

Required report: raw top1/top3,MRR/nDCG, selective top1 and coverage, OOS false suggestions, complete-label recall/F1 when applicable, per-concept and Vietnamese accent/no-accent/short/negated/ambiguous/unit slices. Paired family-cluster bootstrap95% intervals; display independent families and excluded/unknown labels. Compare policies at predeclared matched coverage or full risk-coverage curve; do not compare a highly abstaining candidate with a baseline forced to answer every query.

Existing targets in ml/metrics.py are raw top3≥.90,selective top1≥.85,coverage≥.70,OOS≤.05 and top1 advantage≥.05 with positive paired interval against lexical and unadapted baselines. Preserve them as targets; final educational/scientific review may demand stronger interval bounds and more samples. Small or missing slices are INCONCLUSIVE, not100% from zero examples. End-to-end acceptance runs the exact API emission function, not only a CSV of raw similarities.

Mechanical tests: shuffled labels, constant class prior, tiny train-only memorization, frozen encoder, full versus capped prototypes, no-positive batch, all-positive batch, same-family OOS leakage, wrong published status, stale calibration hash, scope-blocked high score, high-score/low-margin abstention, negative-cosine ties and oversized conformal sets. Tiny memorization proves optimization plumbing only; the old perfect training-fit result does not establish generalization.

Stop training/promotion if provenance/rights/reviews/split custody fail, labels change after freeze, any forbidden data enters training, source score contract differs, or candidate fails quality/latency/cost constraints. Trainers never promote. Operator release registry must bind weights/tokenizer/content/catalog/config/policy/dossier hashes, with previous admitted version retained for rollback. No manuscript/source-derived labels or passive teacher clicks automatically become preference ground truth.

## 6. Acquisition, independent labeling and sufficiency amendment

[Data program](../data-program.md) is the detailed future acquisition protocol: search primary online sources with recorded rights, or generate explicitly synthetic diagnostic candidates, then spawn one classifier agent and one blind independent validator agent. Preserve both outputs; two independent qualified human reviewers and rights admission remain separate. It also resolves the1,200/60–20–20 versus500-heldout arithmetic, defines component custody and preregistered precision plans, and distinguishes retrieval adaptation, L2 events and a separately authorized grading research program. [Resolution contracts](../contracts/resolution-contracts.md) specify agent receipts, RetrievalScoreContract and registry binding. No collection/training or agent labeling occurred in this amendment.
