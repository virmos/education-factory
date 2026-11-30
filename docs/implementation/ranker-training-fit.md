# Mô hình giáo viên đã học được gì trên tập huấn luyện?

The fixed original seed-17 serving checkpoint was scored against the exact file
named by its training manifest hash. This is a training-fit diagnosis, not a new
validation set or an estimate of performance on new teachers' observations.
No model, serving threshold or data split was selected or changed.

| Diagnostic | Current model | Constant per-concept prior |
| --- | ---: | ---: |
| Unweighted binary cross-entropy over 464 pairs | 0.349001 | 0.350446 |
| Top-one hits among 46 positive training observations | 10 | 7 |
| Top-three hits among 46 positive training observations | 26 | 20 |

There are 58 training observations, including 12 without a positive label. Those
12 count in the loss but not the positive-retrieval denominator. The model's
winning labels over all rows were decimal (30), ratio (27) and steps (1). This
shows limited task learning even on the training rows; the problem cannot be
attributed only to unseen wording. It does not prove zero learning, identify a
unique optimization cause, or justify lowering the serving threshold.

The constant baseline uses the training frequency of each label. It does not
read the observation text. Both model and baseline use the same deterministic
score/ID tie order. BCE is an unweighted diagnostic of sigmoid outputs, not a
claim that these scores are calibrated probabilities. For balanced or ranking
objectives it is not identical to the optimized training loss; ranking metrics
must be read alongside it. The numerical tolerance in `beats_constant_bce` is
not a significance test or an admission threshold.

Future `ml/train.py` manifests and training summaries now record `training_fit`
and its code hash, computed on training rows from the final selected weights.
Development data still selects the checkpoint through the existing objective;
the fit report does not select epochs or change the objective. Existing immutable
checkpoint manifests are untouched. A tiny-model trainer test verifies the
manifest write and proves development observations are not scored by the fit
pass. Constant/perfect/no-match/held-out/nonfinite controls cover metric meaning.

`diagnose_ranker_fit.py` defaults to the pinned original teacher checkpoint;
explicit `--checkpoint` and `--data` arguments can diagnose another saved run.
It refuses changed model/data hashes and non-training rows, and never overwrites
a report. E14 owns its output artifact. A successful diagnostic command means the
measurement completed, not that the model is useful or accepted. The report's
`promotion_allowed` remains false.

The next engineering question is why the pair classifier learns so little from
its training data. Test optimization and representation assumptions in isolated
training experiments before interpreting additional held-out failures as merely
insufficient evaluation data. Keep the exposed 20-case development probe out of
future sealed testing and do not use it to justify model promotion.
