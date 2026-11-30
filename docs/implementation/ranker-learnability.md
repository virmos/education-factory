# Kiểm tra khả năng học bộ dữ liệu giáo viên

A single experiment was configured before training: original multilingual MiniLM
base, seed 17, 20 epochs, ListNet with the existing no-match anchor, learning rate
0.0001, batches of four observations, and the last two encoder layers trainable.
It used only the original 58 generated training observations. The last epoch was
kept regardless of its metrics. No development, sealed or exposed 20-case teacher
probe was used to select or evaluate this checkpoint.

| Training-only measurement | Original serving checkpoint | Fixed learnability experiment |
| --- | ---: | ---: |
| Top-one hits, positive observations | 10/46 | 46/46 |
| Top-three hits, positive observations | 26/46 | 46/46 |
| Unweighted BCE, all 464 pairs | 0.349001 | 0.141202 |

After loading the saved checkpoint in a separate process, all reported training
metrics reproduced exactly. At the existing 0.5 score threshold, the new model
abstained on all 12 no-match training observations and emitted for all 46 positive
ones. This additional measurement is also training-only, not threshold selection
or a false-positive estimate on new inputs.

This establishes that the same architecture can fit this small label set under
a different training recipe. It does not isolate one cause: objective, learning
rate, batch unit and optimization duration all differ from the original run.
It does not establish generalization, calibrated confidence, independent label
quality or usefulness in a school. There was no seed sweep and no automatic
promotion. The original serving process and threshold remain unchanged.

The checkpoint is `.local/models/codex-learnability-20260906-24/seed-17`, with SHA256
`fc4334fcd4994b3f2882bd756d3acb456fc46350e77f502c7eeace85e6199549`.
The run plan, original source hashes, training log and independently reloaded
scores are under `evidence/codex-demo-gauntlet-20260906-24-learnability/`.
The newly added training-fit manifest reporting was exercised by real training,
not only its tiny-model contract test. Replay the saved model diagnosis with:

```bash
PYTHONPATH=.:src .venv/bin/python scripts/diagnose_ranker_fit.py \
  --checkpoint .local/models/codex-learnability-20260906-24/seed-17 \
  --data .local/ml-data/experimental-v1.jsonl \
  --output NEW_REPORT.json
```

The next question is transfer to new observations and the quality of the label
set. Do not describe these 46/46 training hits as accuracy on new teacher input,
or reuse the exposed development probe as a sealed evaluation.
