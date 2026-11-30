# Test and label data audit

Read-only research completed this turn. These counts describe artifact inventories, not independent human samples. No training or sealed-data mutation occurred.

| Artifact | Fresh count / origin | Source and interpretation |
|---|---|---|
| Scoring benchmark v1 | 74 cases / 87 criteria; all `synthetic-teacher-v1` | `tests/fixtures/scoring/scoring_benchmark_v1.manifest.json:2–31`; only one earth-science tag; biology 9, chemistry 13, physics 23; tags are not exclusive population counts |
| Scoring synth v6 | 6,136 rows: train 4,354, dev 820, test 962; synthetic machine verification | `.local/scoring-data/scoring-synth-v6/manifest.json:64–119`; 3,207 relation-template rows, 29 numeric, 16 symbolic; explicitly closed-domain |
| Ordinal v1 | 292 dev-only rows | `.local/scoring-data/scoring-ordinal-v1/manifest.json:25–42`; generated covered/total components snapped to ticks, so a mechanics/calibration development fixture |
| Retrieval v4 | 1,200 generated rows: 616/206/378 | `ml/data_card.md`; generated data is not independent teacher annotation |
| Consumed R6 | 150 responses / 163 criteria, historical inventory | `specs/004-scoring-competitiveness/handoff.md:24–26`; exposed synthetic regression, never a fresh confirmatory holdout |

V6 is a deduplicated re-split of all V5 partitions, including V5 test (`manifest.json:71–89`); its lineage also binds the benchmark hash (`:109`). This is not proof of a currently surviving identical-row leak; it means prior exposure must follow the examples and their families. Renaming, repartitioning and deduplication cannot erase exposure history.

`ml/data_card.md:3–22,67–73` states no authorized teacher dataset and no independent subject reviews. `scripts/build_scoring_evaluation.py:273–287` preserves original reviewer votes but reports exact agreement only. `scripts/admit_teacher_review_batch.py:118–146,240–267,342–346` provides packet/registry/admission machinery that the planned reviewer UI should reuse. `application/assessment_scoring.py:49–89` has deterministic, local semantic and provider routes; quality checks must exercise applicable deployed paths separately.

## Labeling protocol to implement

1. A dataset owner records source rights/purpose, minimization/retention and exact question/rubric revision before review. Unknown or denied provenance stays excluded from authentic training/evaluation.
2. A rubric author defines essential/optional concepts, criterion weights, allowed ticks, acceptable paraphrases, wrong answers, ambiguity policy and examples. The author is not an independent rater of their own item.
3. Two assigned independent reviewers label the full response by criterion, cite exact evidence, mark uncertainty/misconceptions and commit blind. Hide AI suggestions and the other review until commitment conditions are met. Autosave/resume never reveals sealed labels.
4. Agreement is computed on initial votes before adjudication: exact agreement, ordinal weighted agreement, normalized absolute difference, confusion patterns, severe disagreement and per-slice denominators. Undefined metrics remain undefined, not zero or perfect.
5. An eligible adjudicator resolves disagreements with rationale and a new immutable label revision. Preserve both originals. Reviewer-person aliases, expiry, author conflicts and unauthorized roles reject at the server/admission boundary.
6. Dataset sealing binds content, rubric, label and family registry hashes. Access is logged. Correction/withdrawal creates a successor; previously executed results retain the old manifest and are explicitly stale for new claims.

## Proposed coverage and quality policy

Build a matrix of grade/concept family × response type × score tick × misconception/ambiguity × language/noise, with counts of both rows and independent question/source families. Do not demand a meaningless complete Cartesian product. Mark applicable critical cells explicitly. Start with numeric/unit conversion, symbolic equivalence, partial credit, reversed/hedged relations, mixed correct/incorrect clauses, negation, irrelevant text, prompt injection, Unicode/LaTeX and OCR noise. Each critical deterministic rule gets a failing example and nearest valid control; sampled semantic claims need independent families and uncertainty, not two examples.

A proposed first authoring tranche is 300–600 original synthetic examples distributed by uncovered risks, not a target that qualifies quality. A separate proposed authentic calibration pilot is 200–400 responses from at least 40 question families, reviewed twice, only after authorization. This is a protocol-development pilot, not automatic acceptance. Use its disagreement/error estimates for a prospective power/precision calculation before sizing untouched confirmation. Human labor and availability are not included in local engineering estimates.

Report exact-match/normalized criterion MAE, severe false award rate, false rejection, total-score error, abstention coverage and error among non-abstained responses, plus calibration reliability where probabilities are actually calibrated. Include all attempts, timeouts and exclusions. Family-cluster confidence intervals and minimum eligible denominators accompany slices. Keep existing governed policy as authoritative; threshold changes need a versioned prospective decision and new confirmation data. No quality claim is earned from synthetic agreement alone.

Metric edge-case control: identical constant ratings have exact agreement 1 and normalized absolute disagreement 0. Chance-adjusted weighted agreement is undefined when its expected-agreement denominator vanishes; do not replace that undefined value with 1. Every interval reports independent-family count and method.
