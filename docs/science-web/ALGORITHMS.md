# ALGORITHMS — Web Science

**Status**: Draft; gauntlet complete
**Owner**: Learning engineering
**Policy version**: `pol-2026-11-21.1`
**Companions**: `HLD.md`, `LLD.md`, `DATA-MODEL.md`, `UX-FLOWS.md`

Every algorithm here is deterministic given its declared inputs, a policy version,
and a seed derived from the session or job identifier. Model calls are bounded,
schema-constrained, logged by version, and never the sole basis for a consequential
decision. All thresholds are `[target]` values to be calibrated in the pilot; a
threshold change requires a new policy version and a replay of the golden set.

---

## 1. Notation

| Symbol | Meaning |
|---|---|
| `c` | Concept identifier |
| `i` | Item version identifier |
| `o` | Observed response outcome, `1` correct, `0` incorrect |
| `m_c` | Mastery probability for concept `c`, `0 < m_c < 1` |
| `n_items` | Number of distinct items contributing to `c`; this is the display count |
| `n_obs` | Weighted evidence sum for `c`, `n_obs = Σ w_ic`; this is the information count, not a display count |
| `w_ic` | Q-matrix weight of item `i` on concept `c`, `0 ≤ w ≤ 1` |
| `s_c`, `g_c`, `T_c` | BKT slip, guess, and transition probabilities |
| `b_i` | Item difficulty in logits |
| `θ` | Learner ability in logits |
| `U(a)` | Utility of advice action `a` |
| `π` | Policy version |

Q-matrix rows sum to `1.0 ± 0.001` for scoring; an item that genuinely tests two
concepts evenly has `w = 0.5` on each.

---

## 2. A1 — Mastery update (weighted BKT)

### Purpose

Maintain a calibrated, uncertainty-aware estimate per concept from sparse
formative evidence, without treating one answer as a verdict.

### Inputs

- Prior mastery `m_c`, distinct-item count `n_items`, and weighted evidence `n_obs`.
- Item Q-weights `w_ic`.
- Response `o`.
- Concept parameters `(s_c, g_c, T_c)`, or defaults `s = 0.10`, `g = 0.20`,
  `T = 0.15`.
- Cold-start prior `m_0 = 0.25`.

### Update

For each linked concept `c` with `w = w_ic > 0`:

```
if o = 1:
    num = m_c * (1 - s_c)
    den = num + (1 - m_c) * g_c
else:
    num = m_c * s_c
    den = num + (1 - m_c) * (1 - g_c)

m_post = num / den
m_obs  = m_c + w * (m_post - m_c)
m_next = m_obs + (1 - m_obs) * T_c
m_next = clamp(m_next, 0.02, 0.98)
n_items = n_items + 1
n_obs   = n_obs + w
```

`w` scales how much the observation moves the estimate; it does not change the
direction. The learning transition is applied after the evidence update, so a
correct answer both raises the estimate and acknowledges that learning may have
occurred during the item.

### Uncertainty

Use a Beta approximation with effective sample size `k = 8`:

```
α = m_next * k + 1
β = (1 - m_next) * k + 1
CI90 = BetaQuantile(0.05, α, β) .. BetaQuantile(0.95, α, β)
```

Display rules:

| Condition | Display |
|---|---|
| `n_items < 3` | `INSUFFICIENT_EVIDENCE`; no percentage |
| `n_items ≥ 3` and `m < 0.40` | `Cần củng cố` |
| `0.40 ≤ m < 0.70` | `Đang hình thành` |
| `m ≥ 0.70` | `Vững` |
| CI width `> 0.35` | Add "còn chưa chắc" and prefer a diagnostic action |

The bands are a communication heuristic, not a validated cut score. The pilot must
measure agreement between the band and a teacher's independent judgement before any
external claim; a disagreement rate above 30% reopens the band thresholds. No band
is shown when `n_items < 3`.

### Parameter estimation

Until a concept has 200 independent observations, use subject-matter defaults.
After that, fit `(s, g, T)` by expectation-maximization with a hierarchical prior
centered on the defaults and a weakly informative Beta prior. Reject a fit whose
`T` leaves `[0.01, 0.60]`; keep the previous parameters and raise a calibration
alert. Never fit parameters from the same learner whose mastery is being displayed.

### Worked example

Start `m = 0.30`, `s = 0.10`, `g = 0.20`, `T = 0.15`, `w = 1.0`.

Correct answer:

```
num = 0.30 * 0.90 = 0.270
den = 0.270 + 0.70 * 0.20 = 0.410
m_post = 0.6585
m_next = 0.6585 + 0.3415 * 0.15 = 0.7097
```

Wrong answer from the same start:

```
num = 0.30 * 0.10 = 0.030
den = 0.030 + 0.70 * 0.80 = 0.590
m_post = 0.0508
m_next = 0.0508 + 0.9492 * 0.15 = 0.1932
```

A wrong answer on an item with `w = 0.5`, starting from `m = 0.70`:

```
m_post = (0.70 * 0.10) / (0.07 + 0.30 * 0.80) = 0.2258
m_obs  = 0.70 + 0.5 * (0.2258 - 0.70) = 0.4629
m_next = 0.4629 + 0.5371 * 0.15 = 0.5435
```

### Failure behavior

- Missing parameters: use defaults and record `PARAM_DEFAULTED`.
- `den = 0`: impossible with the clamp; if it occurs, keep `m_c` and emit an
  invariant violation.
- More than 20 observations in one session for one concept: cap the information at
  20 and flag `OVER_OBSERVED` to prevent grinding.

---

## 3. A2 — Item calibration (1PL IRT with expert prior)

### Purpose

Estimate item difficulty for selection and for detecting drift, without claiming
psychometric precision the data cannot support.

### Model

```
P(o = 1 | θ, b_i) = σ(θ - b_i) = 1 / (1 + exp(-(θ - b_i)))
```

`θ` is the learner ability; `b_i` is item difficulty. Guessing is modelled
separately only for items with more than four options. In the pilot, selection
uses the expert prior; the 1PL estimate and observed facility are recorded as a
check but do not drive placement until calibration is owned and reviewed.

### Estimation

Pilot scope: selection uses the **expert prior only**. The 1PL update is a
post-pilot calibration activity; it requires at least 30 responses per item, a
named calibration owner, and a review of the cohort ability assumption. The pilot
must not display a calibrated difficulty or use one to make a placement claim.

- Prior `b_i ~ Normal(b_expert, 0.5)`, where `b_expert` is the reviewer's 1–5
  difficulty converted by `b = (rating - 3) * 0.8`.
- Update with an EAP grid over `θ ∈ [-4, 4]` in steps of `0.05`.
- Require at least 30 responses before showing a calibration estimate, and 200
  before using it for high-stakes selection.
- Flag drift if `|b_observed - b_expert| > 1.0` and `n ≥ 100`; do not silently
  change the item.

### Worked example

Reviewer difficulty 4 → `b_expert = 0.8`. After 120 responses with 45% correct and
a cohort mean ability `θ̄ = 0`, the observed difficulty is
`b = -ln(0.45 / 0.55) = 0.20`. Drift is `0.60`, below the 1.0 threshold; keep the
item but record the discrepancy.

### Failure behavior

If a concept has fewer than 30 responses, do not display difficulty; use the
expert prior and label it `EXPERT_ESTIMATE`.

---

## 4. A3 — Next-item selection

### Purpose

Choose the next item that maximizes expected learning while respecting coverage,
fairness, time, and content constraints.

### Candidate filter (hard)

1. Published version, media ready or text fallback present.
2. Visible on the active path (`public-cleared` for Open Path; assigned set for
   Class Path).
3. Grade band matches, or the learner explicitly opted into a neighbouring band.
4. Not already answered in this session.
5. Prerequisite gate satisfied or the item is explicitly a diagnostic probe.
6. Session item cap not reached.

### Score (soft)

```
gap         = 1 - m_c
uncertainty = 4 * m_c * (1 - m_c)
readiness   = min(1, avg_prereq_mastery / 0.60)
need        = clamp(1 - archetype_count_in_session / archetype_target_share, 0, 1)
novelty     = 1 if never seen; else exp(-days_since_last_seen / 30)
time_fit    = 1 if estimated_seconds <= remaining_seconds else max(0, 1 - overrun/120)
exposure    = min(1, times_served_last_30d / 5)

score = 0.30*gap
      + 0.20*uncertainty
      + 0.15*readiness
      + 0.15*need
      + 0.10*novelty
      + 0.10*time_fit
      - 0.20*exposure
```

If the session has a blueprint, add `+0.25` when the item fills an uncovered
blueprint cell and `-0.25` when the cell already meets demand. Apply a softmax with
temperature `0.15` over the top 20 candidates; seed the sampler with
`SHA256(session_id || item_sequence)`. Record the full candidate list, scores, and
seed in the session trace.

### Worked example

Concept A: `m = 0.82`, `n = 6`; concept B: `m = 0.31`, `n = 4`. Both items are
novel, readiness 1.0, need 0.5, time fit 1.0, exposure 0.2.

```
Item A: 0.30*0.18 + 0.20*(4*0.82*0.18) + 0.15*1 + 0.15*0.5 + 0.10*1 + 0.10*1 - 0.20*0.2
      = 0.054 + 0.118 + 0.150 + 0.075 + 0.100 + 0.100 - 0.040 = 0.557

Item B: 0.30*0.69 + 0.20*(4*0.31*0.69) + 0.15*1 + 0.15*0.5 + 0.10*1 + 0.10*1 - 0.20*0.2
      = 0.207 + 0.171 + 0.150 + 0.075 + 0.100 + 0.100 - 0.040 = 0.763
```

Item B is selected. The trace records both scores.

### Failure behavior

- No candidate: return `NO_ELIGIBLE_ITEM` with the failed hard constraint.
- Only seen items: relax novelty, keep exposure, and disclose "ôn lại".
- Tie within `0.001`: choose the lower `item_id` for determinism.

---

## 5. A4 — Prerequisite readiness

For concept `c` with prerequisite set `P(c)` and weights `v_p` summing to 1:

```
readiness_c = Σ_p v_p * m_p
```

If any prerequisite is marked `mandatory` and `m_p < 0.40`, readiness is `0` and
the item is not served until the prerequisite is addressed or the teacher
overrides. The override is recorded with actor, reason, and expiry.

### Worked example

`P(c) = {mass, density}` with `v = {0.4, 0.6}`, `m = {0.35, 0.72}`:

```
readiness = 0.4*0.35 + 0.6*0.72 = 0.572
```

Below the 0.60 gate but no mandatory prerequisite, so the item may be served as a
supported challenge with a scaffold.

---

## 6. A5 — Misconception signal

### Purpose

Turn distractor choices and structured response patterns into hypotheses, not
labels.

### Mechanism

Each distractor carries a `misconception_id` and a rationale written by the
reviewer. Each response event contributes signal `s_k`:

| Evidence | `s_k` |
|---|---|
| Distractor with misconception selected | 0.60 |
| Partial multi-select including the distractor | 0.30 |
| CER response matches a misconception phrase and misses the evidence criterion | 0.50 |
| Teacher confirms the misconception | 0.80 |

```
confidence = 1 - Π_k (1 - s_k * decay_k)
decay_k = exp(-days_since_k / 90)
```

Show a misconception only when `confidence ≥ 0.70` and at least two independent
events exist, or one event plus teacher confirmation. Otherwise store it as a
candidate signal and do not show it to the learner.

### Worked example

Two distractor hits 20 days apart, `s = 0.60` each:

```
decay = exp(-20/90) = 0.801
confidence = 1 - (1 - 0.60*0.801)^2 = 1 - (0.519)^2 = 0.731
```

The misconception is shown as a hypothesis with the two supporting items. A third
hit would raise confidence to `0.869`.

### Failure behavior

Never phrase a signal as a diagnosis ("the learner believes..."). Phrase it as
"answers suggest confusion between X and Y; check with this prompt".

---

## 7. A6 — Advice generation

### Purpose

Convert a result into at most three actions that are specific, evidence-grounded,
and feasible in the next ten minutes.

### Candidate generation

For each concept with `n ≥ 3`, generate:

- `RE_READ`: the best reading anchor for the weakest concept (A7).
- `EXTEND`: a transfer item or phenomenon one level above current mastery, not
  already completed.
- `ASK`: a question-formulation prompt tied to the weakest phenomenon.

If `n < 3` for the weakest concept, replace `EXTEND` with a `DIAGNOSE` action and
do not show a mastery band.

### Utility

```
Δm_read   = 0.08 * (1 - m_c) * anchor_quality
Δm_extend = 0.12 * (1 - m_c) * transfer_gain
Δm_ask    = 0.05 * (1 - m_c) * curiosity_fit

P_complete = historical completion rate for the action type and grade band,
             default 0.60 when no history exists

U(a) = Δm_a * P_complete(a) * alignment(a) / minutes(a)
```

`alignment = 1.0` when the action targets the same concept as the weakest evidence,
`0.5` when it targets a prerequisite or a neighbouring concept. `minutes` is the
estimated duration shown to the learner.

### Selection

1. Rank by `U` descending, tie-break by action type order `RE_READ`, `EXTEND`,
   `ASK`, then by target id.
2. Take at most one action per type.
3. Take at most three actions.
4. Remove any action whose target was completed in the last 14 days; if that
   removes `EXTEND`, try the next candidate.
5. If no `RE_READ` anchor exists, return a concept card and state the absence.

### Worked example

Weakest concept B: `m = 0.31`, anchor quality 0.90, transfer gain 1.00,
`P_complete` 0.65 and 0.55:

```
RE_READ: Δm = 0.08*0.69*0.90 = 0.0497; U = 0.0497*0.65/5 = 0.00646
EXTEND:  Δm = 0.12*0.69*1.00 = 0.0828; U = 0.0828*0.55/8 = 0.00569
ASK:     Δm = 0.05*0.69*1.00 = 0.0345; U = 0.0345*0.60/6 = 0.00345
```

Order: `RE_READ`, `EXTEND`, `ASK`. Each card states the evidence count and the
concept name.

### Failure behavior

- No concept with `n ≥ 3`: return `INSUFFICIENT_EVIDENCE` and a diagnostic action.
- Advice older than 24 hours: recompute from the latest evidence; never show a
  stale action as current.
- Same action generated twice: deduplicate by `(type, target_id, policy_version)`.

---

## 8. A7 — Reading anchor selection

### Purpose

Give a specific place to read, not a generic instruction to "review the book".

### Score

```
coverage   = concept_weight + 0.5 * prerequisite_weight
quality    = edition_match * rights_ok * recency_ok
score      = coverage * quality / max(1, page_end - page_start + 1)
```

Constraints: the anchor MUST belong to an edition the learner can access, the page
range MUST be verified, and the anchor MUST cover the target concept or one of its
prerequisites. Prefer the shortest verified range. If two anchors tie, prefer the
one in the assigned book, then the lower page number.

### Worked example

Anchor 1 covers the target concept and one prerequisite in 6 pages:
`coverage = 1.0 + 0.5*0.6 = 1.3`, `score = 1.3/6 = 0.217`.
Anchor 2 covers only the target in 2 pages: `score = 1.0/2 = 0.500`.
Anchor 2 wins; the prerequisite is handled by the extension action.

### Failure behavior

If no anchor is verified, return a concept card with `anchor_status = NONE` and the
message "no verified book page for this concept; use the concept card". Never
invent a page number.

---

## 9. A8 — Diagnostic stopping

### Purpose

Bound the open-path diagnostic so it is short, covers the chosen domain, and does
not pretend to precision it cannot reach.

### Rule

Start with 8 items, cap at 12 and 8 minutes. Select at most **three target
concepts**; a domain with more concepts lists the rest as unexplored rather than
pretending to cover them. Stop when any of:

1. Every target concept has `n_items ≥ 3` and the widest 90% CI among target
   concepts is `≤ 0.35`; or
2. 12 items have been served; or
3. 8 minutes of estimated work remain; or
4. The learner explicitly stops.

Coverage constraint: every target concept needs at least three distinct items
before a mastery band is shown. If a concept has no eligible item, the result says
so and does not show a band. The previous draft used a weighted `n ≥ 3`, which
cannot be reached for three concepts inside 12 items when most weights are below
1.0; the count is now distinct items.

### Worked example

Target concepts A, B, C. After 9 items, A has 4 items, B has 3, C has 2. Continue
until C gets a third item, then stop at 10 if the CI width is ≤ 0.35; otherwise
continue to 12 and disclose the remaining uncertainty.

---

## 10. A9 — Question-quality feedback

### Purpose

Coach scientific question-asking without grading it.

### Dimensions (1–4 each, normalized to `[0,1]`)

| Dimension | Weight | Evidence |
|---|---|---|
| Observable | 0.25 | Names something that can be seen, measured, or counted |
| Testable | 0.25 | Can be investigated with available data, tools, or a described experiment |
| Explanatory | 0.20 | Asks how or why, not only yes/no or a label |
| Precise | 0.15 | Names the object, condition, or variable without ambiguity |
| Answerable | 0.15 | Within the grade band and available resources |

```
Q = 0.25*observable + 0.25*testable + 0.20*explanatory + 0.15*precise + 0.15*answerable
```

Deterministic pre-checks: contains a wh-word or an experimental verb; 5–40 words;
no personal data; not a duplicate; not a yes/no-only question. These checks can
cap a dimension but cannot raise it. The model scores the rest with a rubric and
must cite the phrase that justifies each score.

Feedback bands: `Q ≥ 0.75` "strong question"; `0.50–0.74` "one refinement";
`< 0.50` "start from an observation". The learner always sees one concrete rewrite
suggestion and may ignore it.

### Worked example

Question: "Why do leaves on the same plant face different directions?"

```
observable 1.00 (leaf direction)
testable   0.75 (can measure angle and light)
explanatory 1.00 (why)
precise    0.75 (same plant, direction)
answerable 0.75 (grade 7)
Q = 0.25 + 0.1875 + 0.20 + 0.1125 + 0.1125 = 0.8625
```

Band: strong. Suggestion: "add the light condition you would compare".

### Failure behavior

Model unavailable: return the deterministic checks only, label `BASIC_FEEDBACK`,
and never block saving the question.

---

## 11. A10 — Photo-question interpretation

### Purpose

Help a learner turn an observation into a scientific question without identifying
people or asserting a definitive explanation.

### Pipeline

| Stage | Action | Reject condition |
|---|---|---|
| 1. Intake | Size ≤ 10 MB, allowed MIME, decode | Oversize, malformed, animated payload |
| 2. Strip | Remove EXIF, GPS, XMP, thumbnails | Metadata removal failure |
| 3. Scan | ClamAV signature scan | Malware |
| 4. Moderate | NSFW, face, blood, weapon, self-harm classifiers | Unsafe content |
| 5. Face gate | Any detectable face rejects the image; no crop in the first release; never identify | Any face above the detector's minimum confidence |
| 6. Interpret | Vision model returns observations, candidate concepts, uncertainties | No plausible science concept |
| 7. Generate | Three candidate questions from observations + grade band | Any candidate fails safety or A9 minimum |
| 8. Persist | Save question text, link concepts, keep image in quarantine | Any failure |

Face policy: reject, do not crop. A crop feature is deferred until a DPIA, a human
review process, and a documented detector threshold exist. The learner sees a
neutral message and the text-only path remains available. "Incidental face" is not
an exception in the first release.

### Model output contract

```
{
  "observations": [{"text": "...", "confidence": 0.0}],
  "candidate_concepts": [{"concept_id": "...", "confidence": 0.0}],
  "candidate_questions": [{"text": "...", "dimension": "..."}],
  "unsafe_content": false,
  "identity_inference": "none"
}
```

`identity_inference` is advisory only. The validator runs an independent
PII/identity classifier and a denylist over every output string and rejects any
name, age, ethnicity, health condition, or location. The model's self-report is not
a control: a model that returns `none` while emitting a name is still rejected.

### Generation rule

Use observations, not the raw image, for question generation. Each candidate MUST
name an observable and a comparison or mechanism. Do not generate "What is this?"
as a final candidate; it is allowed only as an observation prompt.

### Failure behavior

- Moderation unavailable: fail closed, queue, do not call vision.
- Vision timeout: return observations unavailable and ask the learner to describe
  what they see; never fabricate.
- Low confidence on all concepts: return "I can see X, but I am not sure which
  concept fits" and offer a concept picker.

---

## 12. A11 — Duplicate and near-duplicate detection

### Exact duplicate

Normalize the stem: Unicode NFC, lowercase, collapse whitespace, strip punctuation
that does not change meaning, preserve Vietnamese diacritics. Compute
`SHA-256(normalized_stem + sorted_option_texts)`. Equality is an exact duplicate.

### Near duplicate

- Word 5-gram shingles, MinHash with 128 permutations.
- Near-duplicate if `Jaccard ≥ 0.85`.
- Dense embedding cosine is deferred with the vector index; if it is added, the
  threshold is `cosine ≥ 0.92`. Year one does not require an embedding model for
  duplicate detection.

On detection, block publication by default. A reviewer may override with a reason
and a `distinctness_note`. Record both item IDs and the score.

### Worked example

Two stems differ only by "calculate" vs "work out": MinHash Jaccard 0.91 → flagged.
A stem about the same concept but a different phenomenon: Jaccard 0.42 → not
flagged, linked as a variant instead.

---

## 13. A12 — Blueprint generation and coverage

### Purpose

Make the assessment matrix explicit before generating items, so coverage is a
design property rather than an accident.

### Matrix

Rows are learning outcomes `L`; columns are archetypes `A = {CONCEPT_CHECK,
PHENOMENON_RECOGNITION, RESEARCH_PRACTICE, PHENOMENON_EXPLANATION}`; depth is
difficulty band `D = {easy, medium, hard}`. Demand per cell is `d = 2` items by
default, configurable per blueprint.

```
coverage = Σ_cells min(count_cell, demand_cell) / Σ_cells demand_cell
```

Generate slots in this order: cells with zero count, cells below demand, then
enrichment. For each slot, choose a phenomenon that illustrates the outcome and
has an eligible media asset. Do not generate an item for a cell with no
phenomenon or no reading anchor without an explicit reviewer override.

### Worked example

4 outcomes × 4 archetypes × 3 bands = 48 cells, demand 2 = 96 items. A first pass
produces 62 items covering 31 cells fully and 8 partially:

```
coverage = (31*2 + 8*1) / 96 = 70/96 = 0.729
```

The report lists the 9 uncovered cells and the 17 under-demand cells. The next
generation run targets only those cells.

### Failure behavior

If coverage after the configured attempts is `< 0.80`, publish nothing
automatically; return the gap report to the curriculum owner.

---

## 14. A13 — Import normalization and validation

### Normalization

1. Detect format by signature, not extension.
2. Extract paragraphs, tables, images, and numbering with source spans.
3. Detect question boundaries by numbering pattern, blank-line separation, and
   option markers `A.`/`B.`/`C.`/`D.` or `a)`/`b)`.
4. Detect the answer key section by heading or "Answer" markers; map to items by
   number; if ambiguous, leave the answer empty and flag.
5. Convert math to a normalized representation; reject unsupported nodes with a
   warning rather than silently dropping content.
6. Preserve the original file hash and page/section reference.

### Validation rules

| ID | Rule | Severity |
|---|---|---|
| V1 | Exactly one correct answer for single-choice | Block |
| V2 | At least two options for choice items | Block |
| V3 | Answer key present or rubric present | Block |
| V4 | Concept mapping present | Block |
| V5 | Learning outcome present | Block |
| V6 | Duplicate stem hash absent | Block |
| V7 | Reading level within grade band ±1 | Warn |
| V8 | Distractor rationale present for each distractor | Warn |
| V9 | Media alt text present | Block for public |
| V10 | Rights status recorded | Block for public |

Candidates that pass blocking rules enter review. Warnings do not block but must
be acknowledged by the reviewer.

---

## 15. A14 — Cost and model routing

### Routing

| Task | Model class | Temperature | Max output | Cache |
|---|---|---|---|---|
| Stem/option extraction | small text | 0.0 | 2k tokens | content hash |
| Item generation | large text | 0.3 | 4k tokens | prompt + content hash |
| Rubric scoring | medium text | 0.0 | 1k tokens | response hash |
| Photo interpretation | vision | 0.0 | 1k tokens | image hash after moderation |
| Question feedback | small text | 0.2 | 500 tokens | question hash |
| Moderation | classifier | n/a | n/a | image hash |

### Budget guard

Before a call, estimate `cost = input_tokens * price_in + max_output * price_out`.
Reserve 20% of the daily tenant budget for scoring and safety:

```
available = daily_budget - spent_today - safety_reserve
if available < estimate: fail closed
```

If `available` is below the estimate, fail closed with `AI_BUDGET_EXHAUSTED`, use
the deterministic fallback, and notify the operator. Never borrow from the safety
reserve for generation.

The public tenant also has a per-guest and per-IP cap: one guest cannot consume
more than 1% of the daily budget, and one IP cannot consume more than 10%. If the
cap is hit, photo interpretation and generation stop for that actor but
deterministic practice continues. This prevents a single abusive guest from
exhausting the open path for everyone.

### Worked monthly estimate

Two scenarios use the same unit costs: a 2,000-learner pilot and the HLD year-one
20,000 MAU / 2,000 DAU plan. Assumptions: 8 sessions per learner per month, 10 items
per session, 20% of items require model scoring, 5% of sessions include a photo, and
2,000 candidate items are generated per month.

| Item | Pilot (2,000 learners) | Year one (20,000 MAU) |
|---|---|---|
| Responses | 160,000 | 1,600,000 |
| Scoring calls (20%) | 32,000 | 320,000 |
| Photo calls (5% of sessions) | 800 | 8,000 |
| Generation calls | 2,000 | 2,000 |
| Scoring at `$0.0008` | `$25.60` | `$256.00` |
| Photos at `$0.004` | `$3.20` | `$32.00` |
| Generation at `$0.02` | `$40.00` | `$40.00` |
| **Monthly AI total** | **`$68.80`** | **`$328.00`** |

The year-one figure is about `$0.016` per MAU per month at these illustrative rates,
excluding embeddings, moderation, storage, and retries. The pilot and year-one
figures must use the same assumptions; a table that mixes a 2,000-learner workload
with a 20,000-MAU capacity model is a defect. This is a planning figure, not a
quote.

---

## 16. A15 — Determinism and replay

Every decision records:

- `policy_version`
- `input_snapshot_hash`
- `seed` (derived from session/job id)
- `candidate_set_hash`
- `model_id`, `prompt_version`, `temperature` for any model call

Replay within the **30-day cache window** MUST produce the same item order, the same
advice actions, and the same scores within the declared tolerance. Model outputs are
cached by `(input_hash, model_id, prompt_version, temperature)`; a cache miss inside
the window is a defect. Outside the window, replay marks `REPLAY_WINDOW_EXPIRED` and
does not claim determinism. If the provider has changed the model inside the window,
replay uses the recorded output and marks `REPLAY_MODEL_DRIFT`. The audit store keeps
hashes, not model outputs; it cannot substitute for the cache.

---

## 17. Complexity and failure summary

| Algorithm | Time | Space | Dominant failure | Fallback |
|---|---|---|---|---|
| A1 mastery | `O(k)` per response | `O(concepts)` | bad parameters | defaults, flag |
| A2 calibration | `O(n * grid)` nightly | `O(items)` | sparse data | expert prior |
| A3 selection | `O(candidates)` | `O(candidates)` | empty candidate set | disclose constraint |
| A6 advice | `O(gaps * actions)` | `O(gaps)` | no anchor | concept card |
| A9 question feedback | `O(1)` plus model | `O(1)` | model timeout | deterministic checks |
| A10 photo | `O(1)` plus vision | image | unsafe content | fail closed |
| A11 duplicate | `O(vocab)` MinHash | `O(items)` | hash collision | human review |
| A12 blueprint | `O(cells * items)` | `O(cells)` | low coverage | gap report |
| A13 import | `O(pages * blocks)` | `O(document)` | ambiguous key | flag, no publish |

---

## 18. End-to-end worked example

A Grade 5 learner starts a six-item assignment on ecosystems. The concepts are
`food_chain`, `producer_consumer`, `energy_transfer`, and `decomposer`.

| Step | Input | Result (`m`, `n_items`, `n_obs`) |
|---|---|---|
| Prior | No history | `m = 0.25` for all, `n_items = 0`, `n_obs = 0` |
| Item 1 | `CONCEPT_CHECK` on `producer_consumer`, correct, `w = 1` | `m = 0.6600`, `n_items = 1`, `n_obs = 1.0` |
| Item 2 | `PHENOMENON_RECOGNITION` on `food_chain`, correct, `w = 0.7` | `m = 0.5708`, `n_items = 1`, `n_obs = 0.7` |
| Item 3 | `PHENOMENON_EXPLANATION` on `energy_transfer`, wrong, `w = 0.8` | `m = 0.2197`, `n_items = 1`, `n_obs = 0.8` |
| Item 4 | `RESEARCH_PRACTICE` on `energy_transfer`, wrong, `w = 0.6` | `m = 0.2421`, `n_items = 2`, `n_obs = 1.4` |
| Item 5 | `CONCEPT_CHECK` on `decomposer`, correct, `w = 1` | `m = 0.6600`, `n_items = 1`, `n_obs = 1.0` |
| Item 6 | `PHENOMENON_EXPLANATION` on `food_chain`, correct, `w = 0.7` | `m = 0.8054`, `n_items = 2`, `n_obs = 1.4` |

The values follow A1 exactly: for Item 1, `0.25 * 0.9 / (0.25 * 0.9 + 0.75 * 0.2)
= 0.6`, then `0.6 + 0.4 * 0.15 = 0.66`. Item 2 applies `w = 0.7` before the
transition, and Items 3–4 chain on `energy_transfer`.

After the session, `energy_transfer` is the weakest with `n_items = 2` and
`n_obs = 1.4`. The result
shows `INSUFFICIENT_EVIDENCE` for that concept, offers a diagnostic probe instead
of an extension, and still offers the `RE_READ` anchor for `energy_transfer` and
the `ASK` prompt. No percentage is shown. The teacher sees "two wrong answers
suggest confusion between energy transfer and energy loss; probe with a food-web
diagram", labelled as a hypothesis.
