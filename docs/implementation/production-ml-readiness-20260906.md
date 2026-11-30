# Production ML review and training outcome — 6 September 2026

**Release decision: NO-GO.** Production data controls are stronger, six fresh checkpoints exist, and broader diagnostics now expose weaknesses hidden by the earlier generated development set. None qualifies for teacher deployment or a competitive-performance claim. The actual production factory rejects the new checkpoint; this is verified in `evidence/codex-production-ml-20260906/production-rejection.json`.

## What was implemented

Both training paths (`ml/train.py` and `ml/train_embedding.py`) now require a hash-bound partition manifest for reviewed training. The complete permitted handoff contains train and checkpoint-selection rows only; calibration and sealed rows are reserved. Both reject explicitly named calibration inputs before reading content/loading models. `scripts/prepare_ml_partition_handoff.py` creates separate training and calibration artifacts from explicit assignments. Exact author/source/scenario/paraphrase/text/source-page families cannot cross partition roles. Do not rename a generator to invent independent authors. Existing corpus admission still handles near duplicates, reviewer authority and rights; these controls do not replace admission.

The sealed evaluator now claims each row in an SQLite transaction before computing metrics. A second output filename, overlapping subset or simultaneous claim cannot reuse a consumed row in that ledger. Claims survive failed evaluations. A custodian must protect the ledger and manifests with filesystem/service permissions: changing the ledger path, deleting it or modifying commitments is not prevented by this local tool. There is no automatic reset. A production evaluation service with restricted custody remains an operational requirement.

Tests first demonstrated three paired-trainer failures, plus the earlier repeated-evaluation defect; focused regressions now reject them. E14 routes the new controls, and the duplicated test-module invocation was removed. No production promotion registry, school approval or teacher result was fabricated.

## Acquired data and derived training corpus

The official [AllenAI OpenBookQA repository](https://github.com/allenai/OpenBookQA) provides an English elementary-science benchmark. Its repository revision, license, upstream download script and original archive were saved under `.local/ml-data/production-candidate-20260906/openbookqa/`. The archive SHA-256 is `82368cf05df2e3b309c17d162e10b888b4d768fad6e171e0a041954c8553be46`; repository revision is `b51971646e9371a61508d9953fc706645e194a71`. The publisher also identifies [Apache-2.0 dataset licensing](https://huggingface.co/datasets/allenai/openbookqa/commit/73e82e82f9ee7106779d591716ddf1bb7ea6f83d). License and attribution are retained locally. Public school textbook information remains curriculum context; it is not copied wholesale into a training corpus.

Original splits are preserved: 4,957 train, 500 dev, 500 test. The upstream script was inspected but not executed because it combines splits for its original workflow. Only named archive entries were extracted. Worker pseudonyms from additional upstream metadata were not carried into the derived observations.

The new KHTN candidate has **229 canonical training observations** and a
controlled **451-row accent-augmented training handoff**:

- 101 previously authored original Vietnamese cases, covering the 43-label draft and OOS cases.
- 120 original quantitative cases across **six** formula/template families: density, pressure, moment of force, liquid pressure, buoyancy and conservation of mass. Exact expected numeric answers and units are in a separate oracle file; the model learns concept retrieval, not arithmetic solving.
- Eight source-derived observations: four selected upstream train facts, each in English and an AI Vietnamese translation. Four other candidate facts were excluded because their exact fact text also appeared in upstream dev/test. This exact check does not establish semantic independence or eliminate unknown pretraining exposure.
- 222 derived accentless variants are available only in the augmented training handoff. They are explicitly marked as augmentation and are excluded from independent-data counts. Variants that would trigger the privacy quarantine after accent removal (for example, the measurement word “thước” collapsing to the sensitive token “thuoc”) are omitted rather than weakening the quarantine rule.

These are AI-authored/AI-mapped data with **zero human teacher reviews**. Numeric variants are correlated and dominate the added row count; the corpus is still small and imbalanced. Increasing template counts is not equivalent to adding independent observations. Do not use the 229 count as a production corpus sufficiency claim. Existing strict schema validation accepted the training file; added oracle fields were kept outside that contract.

A label-blind 115-row `teacher-review-blank.csv` covers natural cases, source-derived rows and one representative per numeric family. Reviewer fields are blank. Its manifest binds exact bytes and explicitly states that representative review does not automatically approve all variants. This is ready for actual review, not a completed review.

## Frozen training and test strategy

All three seeds (17, 29, 43) used the same fixed two epochs, batch size four, last two E5 layers, learning rate 2e-5, temperature 0.05 and no-match margin 0.20/weight 0.50. The augmented run uses the same budget and is reported separately. There was no development checkpoint selection or threshold search. Each manifest records model/data/dependency hashes, timing and learning curves. The exact training-code snapshot is preserved because a subsequent early-rejection guard changed the current source hash.

Before training, a separate 50-row Vietnamese stress file was frozen: 20 conceptual cases, their 20 no-diacritic variants, and ten OOS/administrative/insufficient-evidence/injection cases. This is **30 scenario families**, not 50 independent observations. Same-author synthetic train/test data fail the independent-author acceptance criterion; the file is intentionally diagnostic, not passed through as an accepted sealed corpus. Its labels were not used for gradient updates or checkpoint selection. It is now exposed and must remain a regression/diagnostic set in future work.

The complete 500-question upstream OpenBookQA test was also evaluated as query-to-answer embedding retrieval. This task differs from 43-label KHTN retrieval; it is an external transfer probe, not a comparison with generative QA systems or a teacher-use benchmark. Unknown pretraining contamination limits independence claims.

## Fresh results

Raw top-one scores below force a prediction on every in-scope item. They are not calibrated selective accuracy.

| Model | Training in-scope (214) | Old generated dev (156) | New Vietnamese stress (40) | No-diacritic slice (20) | English QA test (500) |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25 | 78.0% | 66.7% | 55.0% | 55.0% | not evaluated |
| Frozen E5 | 86.0% | 71.8% | 52.5% | 30.0% | 28.6% |
| Previous original-case E5 | 92.1% | 86.5% | 50.0% | 15.0% | 29.6% |
| New seed 17 | 92.5% | 84.6% | 55.0% | 15.0% | 30.2% |
| New seed 29 | 92.5% | 86.5% | 57.5% | 20.0% | 29.8% |
| New seed 43 | 93.5% | 85.9% | 52.5% | 10.0% | 29.6% |
| Accent-augmented seed 17 | 93.0% | 90.4% | 65.0% | 40.0% | 29.0% |
| Accent-augmented seed 29 | 92.1% | 92.3% | 67.5% | 40.0% | 29.4% |
| Accent-augmented seed 43 | 91.6% | 89.1% | 67.5% | 40.0% | 29.2% |

The unaugmented candidates' stress top-three is 67.5%, versus BM25 70.0%. Accent augmentation raises stress top-three to 75–82.5% and no-diacritic top-one to 40%, but remains below the 90% top-three target. The 91.6–93.0% training accuracy and 65–67.5% stress accuracy still show a substantial generalization gap. Distribution shift and shared templates contribute; these measurements alone cannot separate memorization from linguistic/task shift. The candidates do not consistently beat the lexical baseline on the full stress population. English QA is only modestly above four-choice chance (25%); it does not support a competitive QA claim. No seed was promoted or selected as a winner after seeing these tests.

The evaluator now reports deterministic 2,000-replicate cluster bootstrap intervals over `scenario_family` (with predictions paired within each resample). For accent-augmented seeds, top-three point estimates are 82.5%, 80.0% and 75.0%; the corresponding 95% cluster intervals are 72.2–92.5%, 68.8–90.9% and 61.8–87.5%. These intervals are diagnostic only because the families are AI-authored and correlated; they are not independent teacher-study uncertainty.

As an explicit overfit check, a single fixed-budget seed was trained on the
larger 822-row legacy train/dev projection (616 train, 206 dev) and evaluated
without tuning on the new stress file. It reached 99.4% top-one on the exposed
legacy dev rows but only 55.0% top-one and 62.5% top-three on new stress, with
25.0% top-one on its 20 no-diacritic cases. The run is retained as
`expanded-evaluation.json` and remains diagnostic: the legacy rows are
generated/source-derived, unreviewed and rights-pending. More correlated rows
are therefore not a production data solution.

The catalog-bound scope filter now blocks ranking on all **10/10** new OOS, administrative, privacy and insufficient-evidence notes in the diagnostic. This is a gate-only diagnostic, not an observed deployed false-suggestion rate: production is blocked and no calibrated learned abstention policy was applied. The gate preserves conservative unsupported-topic behavior when no catalog is supplied and releases a topic only when its exact catalog ID is present. Fresh API/browser evidence and an independent OOS cohort are still required; passing ten generated controls does not establish OOS safety.

## Scaling and production path

On this host's GTX 1660 SUPER, the new candidates' warm, batch-one, 43-label retriever p95 was 8.5–8.9 ms across 30 measured requests after five warmups. These timings exclude HTTP, queueing, concurrent load, cold start and the intended teacher device. They cannot be converted into a school capacity promise. Existing exact cached retrieval is adequate at this catalog size; retain it until measured catalog growth justifies ANN. Earlier RRF optimization remains applicable, but encoder, service concurrency and workflow latency must be measured separately.

To resolve the next model gap, acquire varied Vietnamese observations across all approved concepts and near-domain OOS, preserving independent authors/families. Keep complete paraphrase/no-diacritic families together; cap family contributions so numeric templates do not dominate. Add Vietnamese noise augmentation to training only, then use newly authored independent holdout families. Compare lexical, frozen multilingual embedding and a bounded adaptation budget under the same frozen selection/calibration protocol. Do not tune against this exposed stress set and later claim it is fresh acceptance evidence.

For teacher use, keep the previously proposed vendor-independent adult walkthrough and data collection. First public-school reference: THCS & THPT Nguyễn Tất Thành, Hanoi National University of Education; second transfer reference: THCS Nguyễn Văn Luông, HCMC. Their public information is research context, not participation. The [school review](ml-school-review-20260906.md) contains official sources, the curriculum fit, contacts and proposed metrics. No vendor is required for fictional-case browser/CSV review. Actual vendor integration requires the eventual school's supported interface and reconciled readback, not a guessed plugin.

The production service now also accepts a release registry only when it is
explicitly marked `PROMOTED`, bound to the exact checkpoint and manifest
hashes, and carries an externally verified acceptance record whose dossier
bytes are present and hash-matching. The bound policy file is required and is
verified before model construction. Development-only policies cannot be loaded
in production. The checkpoint manifest must also carry both
`promotion_allowed=true` and `acceptance_eligible=true`. The candidate registry
is intentionally absent, so `ml/serve.py` rejects every current checkpoint in
production mode.

Required release evidence remains: approved 43-label curriculum/catalog; rights and independent subject review; clean train/selection/calibration/held-out cohorts; calibrated correctness/coverage/OOS uncertainty; teacher task success, correction rate, preparation time and satisfaction; restricted evaluation custody; production registry/rollback; target-device/concurrency and exact teacher workflow verification. Proposed targets remain top-three ≥90%, selected top-one ≥85%, in-scope coverage ≥70%, OOS false suggestions ≤5%, and measurable teacher workload benefit. They are targets, not observed results. Real teachers must supply usability/review outcomes; AI cannot sign for them.

## Reproduction and evidence

Data build: `evidence/codex-production-ml-20260906/build_dataset.py` (reads the acquired archive). Diagnostic evaluation: `evidence/codex-production-ml-20260906/evaluate.py`. The exact FastAPI boundary was exercised over all 50 stress rows by `scripts/check_candidate_serving_stress.py`; its result is `evidence/codex-production-ml-20260906/stress-serving-api.json` (10/10 OOS zero-vector abstentions). Results, all predictions, data manifest hashes, latency, rejection proof and fresh test logs are in the same directory. Candidate checkpoints are under `.local/models/production-candidate-20260906/seed-{17,29,43}` and `.local/models/production-accent-augmented-20260906/seed-{17,29,43}`. The original user-supplied v1 readiness and protocol files are preserved.

Fresh verification: 228 tests passed (one dependency deprecation warning); the E14 command ran 85 routed tests successfully but its route remains BLOCKED for missing mandatory acceptance surfaces. The current run note reports engineering verification separately from teacher/production acceptance. **The new training run is complete; the production-readiness objective remains unmet.**
