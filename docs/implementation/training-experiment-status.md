# Training experiment status — 5 September 2026

The user supplied four math PDFs and authorized local experimental training.
Their hashes and source statements are recorded in `ml/source_intake.json`.
Public availability was the supplied explanation; no license or permission
reference was provided. No source rights or independent teacher review is claimed.

Read-only PDF inspection found 141, 124, 144 and 126 pages respectively. The
first five pages had little or no extractable text. Local Vietnamese/English
Tesseract 4.1.1 OCR was provisioned without privileged installation; extracted
packages and intermediate images/text live under ignored `.local/`. Mathematical
OCR is visibly imperfect, so raw formulas were not admitted as authoritative
answers. Six original development observations were written using the inspected
algebraic-fraction topic as an out-of-scope control for the existing eight-concept
KHTN slice. The other 52 observations are explicitly generated development cases.
The remaining book topics have not been mapped or validated for training.

Training is executable through `ml/train.py` and the pinned `ml` dependency
extra. Three seeds (17, 29, 43) each run three epochs, adapting the final two
layers of the pretrained multilingual encoder plus a scalar relevance head.
All 58 observations stay in the train split because one generated author cannot
supply independent author-held-out evidence. Pair expansion creates 464 pairs;
it does not increase the independent observation count. Seed 17 was rerun and
produced the same complete checkpoint tree hash:
`36ae36d470f57aad23e77382b713d1bbb4c583e4b1dda4b0b14e050cb76a9b26`.

The experimental checkpoint ran through the actual saved-observation review API
and browser, with provenance and content-free audit, and abstained. Stopping its
service produced visible manual fallback. The model was then removed from the
default local app configuration. All checkpoints and the failed diagnostic are
retained. Diagnostic training-set top-one was 0/46 under the fixed 0.5 threshold;
all 58 observations abstained. It was worse than both lexical and unadapted
encoder controls. This is a failed development experiment, not held-out evidence.

Current outcome: **A1 unmet, promotion rejected**. Continue objective/data/model
experimentation under new versions without reusing a future sealed test for
selection. Needed for acceptance: rights-cleared teacher-authored observations,
independent review/adjudication, author/source/scenario family splits, a sealed
and prospective challenge set, useful gains against both baselines, approved
release registry and intended-environment inference evidence. Model usefulness,
classroom effectiveness and teacher time savings remain separate questions.
