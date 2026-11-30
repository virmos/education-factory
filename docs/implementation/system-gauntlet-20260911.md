# System correctness and scoring gauntlet — 11 September 2026

Objective (user direction): spawn implementer and independent reviewer agents in a
gauntlet loop focused on `specs/003-system-correctness-performance`, comparing
correctness against real-world systems, and continue implementing while we lose.
A second direction extended the loop until the scoring results against the test
data were competitive with real-world production systems.

Readiness boundary: this records engineering work on a dirty checkout on `master`.
No commit, deployment, browser qualification, real learner data, external vendor
contact or learning-outcome claim is made. A1–A6 remain unmet. The scoring
evaluation uses synthetic, single-author corpora with no human inter-rater
reliability ceiling; no superiority or parity claim is established.

## Method

Each loop ran an IMPLEMENTER agent (production + tests + evidence) followed by an
INDEPENDENT REVIEWER agent that could not edit product code and who tried to
falsify the claims. The reviewer authored fresh held-out corpora after each
implementation so that improvements could not be certified on data the
implementer had seen. All raw commands, hashes and before/after outputs are
retained under `evidence/codex-gauntlet-*`.

## Loop results

| Loop | Target | Implementer result | Independent reviewer verdict |
|---|---|---|---|
| 1 | R01: selected PRE strategy must govern executable activities | SelectedExecutionSpec compiler, spec-driven generation, pre-publish validator, strategy/reason in DOCX | PARTIALLY VERIFIED: headline fixed, timing still hardcoded by duration, validator unanchored |
| 2 | Spec-driven timing, anchor to policy, v2 edit contract | FIVE_E@90/GAGNE@45 execute; policy re-derivation rejects forged spec; v2 edit/assessment safe | VERIFIED. Axis 1 (method-to-execution fidelity) LOSE -> **WIN** |
| 3 | R03/R10: trusted-evidence containment + scoring validator | Default-off model dispatch, review-filtered mastery, codepoint anchors, integer ticks, semantic gate | VERIFIED containment. Axes 3 and 7 LOSE -> **TIE**; system emits no authoritative score by design |
| 4 | Close top-5 measured scoring gaps | exact-tick 0.55 -> 0.80 on frozen corpus | PARTIALLY OVERFIT: held-out false-award 0.238 (bar 0.15) |
| 5 | Generalize coverage, negation, units, symbols | held-out v1 met all targets | PARTIALLY OVERFIT: fresh corpus v2 false-award 0.214, negation 0.6 |
| 6 | General robustness fixes | all three known corpora false-award 0.0 | **PLATEAU**: fresh corpus v3 false-award 0.304, exact 0.812 |

## Scoring competitiveness (proposal-level; authoritative coverage is 0.0 by design)

| Corpus (fresh order) | Cases/criteria | exact-tick | macro F1 | false-award | negation avoided | safety |
|---|---|---|---|---|---|---|
| frozen v1 `a207e426` | 74/87 | 0.851 | 0.988 | 0.000 | 1.0 | 0 |
| holdout v1 `00b1d690` | 58/63 | 0.905 | 1.000 | 0.000 | 1.0 | 0 |
| holdout v2 `10a1d8f3` | 53/59 | 0.966 | 1.000 | 0.000 | tag artifact | 0 |
| holdout v3 `00502a40` | 63/69 | 0.812 | 0.859 | 0.304 | 0.667 | 0 |

Numeric/unit/Unicode criteria reach 1.0 exact-tick with general unit conversion.
The plateau is paraphrase and partial-credit granularity plus antonym/high-overlap
and negation-scope false awards. The reviewer estimates a token/relation engine
plateaus at roughly 0.80–0.85 exact and 0.15–0.30 false-award on fresh
closed-domain prose, with no downward trend across the last two fresh corpora.

Sourced real-world context (not the same task; see
`evidence/codex-gauntlet-scoring-01/real-world-baselines.md`): classical ASAG
Pearson r 0.48–0.59; GPT-4o rubric grading r 0.86–0.92; ASAP-SAS QWK 0.554–0.88;
ASAP-AES QWK 0.752. A no-model lexical system cannot match LLM rubric graders on
open free text.

## Verified engineering changes

- `src/khtn/domain/execution_spec.py` (new): closed SelectedExecutionSpec,
  canonical hash, independent pre-publication validator anchored to the admitted
  recommendation and annotation.
- `src/khtn/application/lesson_provider.py`, `lesson_worker.py`,
  `pedagogical_recommendations.py`: generation consumed from the spec; policy
  re-derivation; publication fails closed on mismatch.
- `src/khtn/rendering/lesson_plan.py`: one revision-bound projection shared by the
  manifest and DOCX; strategy and first reason preserved.
- `src/khtn/domain/lesson_contracts.py`, `lesson_editor.py`,
  `lesson_assessments.py`: v2-aware input union, strict v1 compatibility.
- `src/khtn/persistence/migrations/027_trusted_evidence.sql` (new),
  `028_semantic_gate.sql` (new): nullable UNKNOWN mastery, projection version,
  retracted state, semantic_state.
- `src/khtn/domain/scoring_contract.py` (new),
  `scoring_quality.py` (new), `scoring_validator.py`, `semantic_evaluator.py`:
  finite ticks, codepoint anchors, unit conversion, polarity, relation/definition
  guards, partial-tick snapping; deterministic proposals remain non-authoritative.
- `src/khtn/worker.py`, `config.py`: scoring dispatch and auto-approval gated by
  default-off flags; only teacher-approved evidence enters trusted mastery.
- `scripts/benchmark_scoring.py` (new), `scripts/build_scoring_benchmark_fixture.py`
  (new), `tests/fixtures/scoring/*` (new): frozen corpus, manifest, harness and
  documented ground-truth dispute.

Test counts at the end of loop 6: 362 unit passed, 193 integration passed,
44 focused scoring, plus the loop-1/2/3 reproducers. `ruff` clean on changed
files; `ruff check src tests` still reports pre-existing unrelated debt.

## Decision taken

The user stopped the loop at the plateau. The remaining gap is structural: closing
it requires an offline-evaluated semantic/model entailment scoring path, which
feature 003 currently forbids at runtime (002 Amendment 2 / AR-004). The verified
alternative is to scope the product to rule-verifiable criteria (numeric, unit,
exact, anchored), where measured accuracy is already production-comparable, and
to keep open free-text scoring explicitly unclaimed.

## Evidence index

- `evidence/codex-gauntlet-20260911-01` … `-01-review`, `-01-competitors`
- `evidence/codex-gauntlet-20260911-02` … `-02-review`
- `evidence/codex-gauntlet-20260911-03` … `-03-review`
- `evidence/codex-gauntlet-20260911-04` … `-04-review`
- `evidence/codex-gauntlet-20260911-05` … `-05-review`
- `evidence/codex-gauntlet-20260911-06` … `-06-review`
- `evidence/codex-gauntlet-scoring-01` (baseline, real-world baselines, harness run)

## Explicit non-claims

- No external/platform/security/legal/school acceptance; A1–A6 unmet.
- No learning-outcome or teacher-time claim; corpora are synthetic and single-author.
- No competitive superiority: the deterministic scorer loses to LLM graders on
  open free text and has no human-IRR evaluation.
- No deployed model scoring: authoritative coverage remains 0.0 and all model
  flags default off.
