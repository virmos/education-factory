# GPU training evaluation addendum — 5 September 2026

Decision: use the local NVIDIA GPU for this workload.  A fresh, synchronized
benchmark on the same 32-pair MiniLM forward/backward batch measured
0.0648318 seconds per step on the GeForce GTX 1660 SUPER versus 1.0126822
seconds on the CPU-only environment: 15.62x faster.  The GPU therefore removes
the training-time bottleneck, but it does not make the current adapted ranker
acceptable.  The three CUDA checkpoints are experimental diagnostics only.

This addendum records the work requested after the original ML approach review.
That review remains the governing data-admission decision: the 1,200-row v3
corpus is retired for confirmatory training because the common generator and
template families cross splits.  A failed RankNet launch was stopped by the
sealed-input guard before model loading; no second RankNet checkpoint was
created and no train/dev derivative was made to bypass the retirement.

## What this run establishes

The current experiment has two separate conclusions:

1. Local CUDA is the correct execution device for future permitted experiments.
2. The current adapted model is not a promotion candidate, even though its raw
   in-scope retrieval is good on this diagnostic file.

The second conclusion is intentionally conservative.  The v3 file contains
1,200 records split 540/160/500, with 900 source-derived and 300 synthetic
records, but all records came from one generator.  The validator reports
`GENERATOR_SPLIT_LEAKAGE`; the file is not an independent benchmark.  Its
500-row test result is useful for debugging the pipeline and rejection behavior,
not for a school, vendor, learning-outcome, or production claim.

## Execution topology

```text
permitted source register + draft catalog
                 |
                 v
       provenance / leakage validator --------> reject or retire
                 |
                 v
          train + development only
                 |
        +--------+---------+
        |                  |
        v                  v
  CUDA training       dev-only threshold policy
        |                  |
        +--------+---------+
                 v
       frozen checkpoint/data protocol
                 |
                 v
       diagnostic test scoring + latency
                 |
      raw ranking / selective safety / paired gates
                 |
                 v
       promotion remains blocked until A–F pass
```

The local GPU environment is isolated in
`.venv-cuda-bfae632b-8db3-43aa-bd37-7e34eaa6e8c1`; the existing CPU `.venv`
was not replaced.  CUDA deterministic training required
`CUBLAS_WORKSPACE_CONFIG=:4096:8`.  The desktop process already using GPU
memory was left untouched.

## Hardware and speed evidence

| Execution device | Runtime | Measured work | Time/step | Relative |
|---|---|---|---:|---:|
| Local CPU | `torch 2.8.0+cpu` | 32-pair forward/backward, 5 steps | 1.0126822 s | 1.00x |
| Local GPU | `torch 2.8.0+cu128`, CUDA 12.8 | Same workload, synchronized | 0.0648318 s | 15.62x |
| Node Mac | Apple M1, 8-core, 16 GB, Metal 4/MPS | MPS available; no selected v3 run | not treated as a matched benchmark | — |

The GTX 1660 SUPER run allocated at most 657,460,736 bytes for the benchmark
batch.  It is a 6 GiB card in the observed machine, so batch size 32 is the
measured safe starting point.  Batch sizes 128 and 256 were probed separately;
they used more memory and were not chosen for the reported training run.

The Mac inspection was non-disruptive: `Macmini9,1`, Apple M1 with eight GPU
cores, 31 GiB free storage at inspection, Python 3.12.9, Torch 2.8.0, and
`mps_built=True`/`mps_available=True`.  The remote run directory was private;
unrelated processes were not stopped.

Evidence: [CPU benchmark](../../evidence/codex_harness_run_bfae632b-8db3-43aa-bd37-7e34eaa6e8c1/device-benchmark-cpu.json),
[CUDA benchmark](../../evidence/codex_harness_run_bfae632b-8db3-43aa-bd37-7e34eaa6e8c1/device-benchmark-cuda.json),
and [Mac hardware record](../../evidence/codex_harness_run_bfae632b-8db3-43aa-bd37-7e34eaa6e8c1/mac-hardware.json).

## CUDA training run

The completed run used the balanced BCE control, the same draft 30-concept
catalog, three predeclared seeds, and three epochs:

```bash
CUBLAS_WORKSPACE_CONFIG=:4096:8 PYTHONPATH=src:. CUDA_VISIBLE_DEVICES=0 \
.venv-cuda-bfae632b-8db3-43aa-bd37-7e34eaa6e8c1/bin/python -m ml.train \
  --data .local/ml-data/khtn8-source-grounded-synthetic-v3.jsonl \
  --content ml/khtn8-content-source-v1.json \
  --base .local/models/multilingual-minilm \
  --output .local/models/khtn8-balanced-bce-...-cuda-deterministic \
  --experimental --seeds 17 29 43 --epochs 3 --batch-size 32 \
  --learning-rate 2e-5 --objective balanced_bce --device cuda
```

| Seed | Checkpoint tree SHA-256 | Elapsed | Last dev loss | Hash verified |
|---:|---|---:|---:|---|
| 17 | `b595a7ed1e2eae8b27f295232ecf187da5a90eb3f6a5fe8ba54a88a91b17c51b` | 156.47 s | 0.64891 | yes |
| 29 | `2de1496314c4a72167513a32108f8f086e04697f0db824e1433dec8732c83b5b` | 159.54 s | 0.69209 | yes |
| 43 | `1b0d7309bd7147608948bd0468e186c5f32de03b22aae37764fef901e3a8bd6a` | 157.41 s | 0.54626 | yes |

Seed 43 has the lowest development objective and is the diagnostic checkpoint
to inspect first.  It is not promoted: development loss is a selection aid,
not evidence of curriculum correctness.

## Sealed test diagnostic

Thresholds were selected from the 160 development rows only, then written into
checkpoint/data-bound protocols before scoring the 500-row diagnostic test
split.  The evaluation code synchronizes CUDA before and after the measured
forward pass.

| Seed | Model | Raw top-3 | Emitted top-1 | In-scope coverage | OOS false suggestion | p95 |
|---:|---|---:|---:|---:|---:|---:|
| 17 | Adapted balanced BCE | 95.7% | 75.0% (15/20) | 6.7% (20/300) | 34.5% (69/200) | 68.84 ms |
| 29 | Adapted balanced BCE | 96.0% | 73.8% (45/61) | 20.3% (61/300) | 40.5% (81/200) | 157.90 ms |
| 43 | Adapted balanced BCE | 93.3% | 73.3% (22/30) | 10.0% (30/300) | 36.0% (72/200) | 178.89 ms |

The strongest simple comparator in the same diagnostic evaluations was the
unadapted multilingual MiniLM encoder:

| Seed | Unadapted raw top-3 | Emitted top-1 | Coverage | OOS false suggestion |
|---:|---:|---:|---:|---:|
| 17 | 93.3% | 90.9% (199/219) | 73.0% | 0.0% (0/200) |
| 29 | 93.3% | 88.6% (209/236) | 78.7% | 0.0% (0/200) |
| 43 | 93.3% | 91.6% (196/214) | 71.3% | 0.0% (0/200) |

Lexical overlap was also safer but less complete: raw top-3 86.0%, emitted
top-1 91.8%, coverage 48.7%, and 0.0% OOS false suggestion.  The adapted
model therefore improves raw top-3 over lexical on this synthetic diagnostic,
but it does not improve the usable selective operating point.  Its coverage
and OOS error prevent an exact matched-coverage paired comparison; the
promotion report correctly records the advantage as not demonstrated.

The complete hash-linked records preserve raw/selective denominators, Wilson
intervals, confusion matrices, per-observation predictions, thresholds, and
the explicit `promotable: false` result:

- [GPU evaluation summary](../../evidence/codex_harness_run_bfae632b-8db3-43aa-bd37-7e34eaa6e8c1/gpu-evaluation-summary.json)
- [Seed 17 evaluation](../../evidence/codex_harness_run_bfae632b-8db3-43aa-bd37-7e34eaa6e8c1/evaluation-cuda-seed17.json)
- [Seed 29 evaluation](../../evidence/codex_harness_run_bfae632b-8db3-43aa-bd37-7e34eaa6e8c1/evaluation-cuda-seed29.json)
- [Seed 43 evaluation](../../evidence/codex_harness_run_bfae632b-8db3-43aa-bd37-7e34eaa6e8c1/evaluation-cuda-seed43.json)

## Acceptance disposition

| Gate | Disposition | Reason |
|---|---|---|
| A — data integrity | Failed / retired | `GENERATOR_SPLIT_LEAKAGE`; source-page references and page-level reuse terms do not turn synthetic templates into independent cases. |
| B — matching and abstention | Failed diagnostically | Adapted raw top-3 clears 90%, but selective accuracy, coverage, and OOS false-suggestion gates fail in every seed. |
| C — demonstrated model value | Not demonstrated | No matched-coverage, equivalent-OOS paired improvement over unadapted MiniLM. |
| D — downstream correctness | Pending | No two-reviewer scientific adjudication; no claim/answer-key critical suite. |
| E — end-to-end workflow | Pending this run | Browser proof covers safe manual fallback only; it does not prove model-backed workflow. |
| F — reproducibility and operation | Partial | CUDA hashes, synchronized local latency, Mac inspection, and fallback are recorded; accepted deployment and admissible test are absent. |

The acceptance status is therefore `UNMET`.  A GPU can make a failed model
finish sooner; it cannot supply provenance, independent labels, scientific
review, calibration, or a safe deployment decision.

## Candidate and source boundaries

The current source register records 46 nonempty Vietnamese Wikipedia revisions
with page/revision hashes and a page-level CC BY-SA reference.  The official
Vietnamese curriculum PDF fetch was not successfully archived in this run, so
the 30-concept catalog remains a draft.  OpenStax and PhET sources were kept
reference-only because their current terms are non-commercial or otherwise
require a separate permission decision for this use.  Model cards and source
URLs are recorded in [source-register-v1](../../evidence/codex_harness_run_bfae632b-8db3-43aa-bd37-7e34eaa6e8c1/source-register-v1.json).

PhoBERT, a larger multilingual encoder, and a grounded instruction model
remain candidates.  They were not downloaded or trained in this addendum.  A
new run must wait for the admissible corpus and licensing decision; the v3
corpus must not be relabelled or split-renamed to recover a pass.

## 30/60/90-day next experiment

**First 30 days — make the benchmark admissible.** Replace template families
with genuinely independent source-linked cases, bind each claim to an evidence
span/revision, register qualified reviewers, and freeze independent challenge
cases before augmentation.  Stop on leakage, unsupported labels, or no safe
development policy.

**By 60 days — compare retrieval and reranking fairly.** On the admissible
corpus, run lexical, BM25/hybrid, unadapted MiniLM, grouped RankNet, fine-tuned
retrieval embeddings, and a legally compatible Vietnamese encoder with seeds
17/29/43.  Use the local GTX 1660 as the default measured device, batch size 32
until memory is rechecked, and the same output contract.  Require at least a
5-point selective top-1 gain at matched coverage and equivalent OOS error with
a paired confidence interval.  Prefer the simplest winner; stop if no seed
shows development benefit or safety degrades.

**By 90 days — test teacher value beyond concept matching.** Compare grounded
instruction outputs with deterministic evidence-linked checks and practice in
a blinded two-reviewer batch.  Require entailed claims, correct answer keys,
aligned difficulty, correct clarification, and zero critical unsupported
diagnoses or fabricated citations.  No model-generated grading can establish
pedagogy without human agreement and an authorized outcome study.

## Verification record

The current run ID is
`bfae632b-8db3-43aa-bd37-7e34eaa6e8c1`.  Mapped checks passed:

```text
15 passed — test_ml_data_contract.py, test_ml_metrics.py, test_ml_review.py
6 passed, 1 deprecation warning — test_ranker_boundary.py, test_inference_path.py
browser fallback: all checks passed; manual fallback and teacher-authority labels visible
```

The negative control also passed: training with the full sealed v3 file was
rejected before model loading.  See [run evidence](../../evidence/codex_harness_run_bfae632b-8db3-43aa-bd37-7e34eaa6e8c1/run.json),
[dataset validation](../../evidence/codex_harness_run_bfae632b-8db3-43aa-bd37-7e34eaa6e8c1/khtn8-dataset-validation-v3.json),
and [fallback browser proof](../../evidence/codex_harness_run_bfae632b-8db3-43aa-bd37-7e34eaa6e8c1/inference-e10-fallback-browser.json).

