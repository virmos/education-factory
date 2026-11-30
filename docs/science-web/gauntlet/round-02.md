# Round 02 — Assessment validity and psychometrics

**Verdict**: PASS after fixes
**Lens**: Are the mastery, diagnostic, calibration, and confidence claims internally
consistent and defensible for a formative product?
**Scope**: `ALGORITHMS` A1–A3, A8; `DATA-MODEL` §7; `spec.md` FR-025/FR-032,
constants; `API` result; `LLD` scoring.

---

## Findings

### R2-01 — The end-to-end worked example did not reproduce from A1

**Severity**: P0
**Location**: `ALGORITHMS` §18 table
**Claim**: Starting from `m = 0.25`, a correct item with `w = 1` was shown as
`m = 0.6175`; A1 gives `0.6600`. Every row was inconsistent with the stated formula.

**Evidence**: Recompute Item 1: `0.25 * 0.9 / (0.25 * 0.9 + 0.75 * 0.2) = 0.6`;
`0.6 + 0.4 * 0.15 = 0.66`. The table's 0.6175 corresponds to no prior in the stated
range. Item 4 compounded the error from Item 3.

**Why it matters**: The worked example is the acceptance oracle for T112. A wrong
oracle would let a wrong implementation pass.

**Disposition**: **Fixed.** The table now shows `0.6600`, `0.5708`, `0.2197`,
`0.2421`, `0.6600`, `0.8054`, with the arithmetic for Item 1 shown in the text. The
narrative still identifies `energy_transfer` as weakest.

### R2-02 — The diagnostic stopping rule was infeasible

**Severity**: P0
**Location**: `ALGORITHMS` A8; `spec.md` constants; `UX-FLOWS` §3.1; `API` session
**Claim**: A8 required `n ≥ 3` for every target concept in an 8–12 item diagnostic.
Because `n` was the weighted `n_obs`, and most Q-weights are below 1.0, three
concepts need 9–12 full-weight equivalents; a 12-item cap across a domain with four
or more concepts can never satisfy the rule. The diagnostic would run to the cap and
then show insufficient evidence for most concepts, or stop without coverage.

**Evidence**: A1 increments `n` by `w`; A8 target coverage; HLD §8.2 says 8–12 items
across target concepts; the domain list has four domains and multiple concepts.

**Why it matters**: The open path's first experience would be a diagnostic that
cannot deliver the concept map it promises.

**Disposition**: **Fixed.** The diagnostic now selects at most **three target
concepts**, requires **three distinct items per target concept**, and caps at 12
items / 8 minutes. `n_items` is separate from `n_obs`; the display gate uses
`n_items`. Concepts outside the three are listed as unexplored, not silently
covered. Updated A1, A8, the constants, `FR-025`, the result schema, and the UX.

### R2-03 — The display gate used a weighted, fractional count

**Severity**: P1
**Location**: `ALGORITHMS` A1; `DATA-MODEL` `formative_mastery`; `LLD` type
**Claim**: `n_c` was "number of independent observations" but incremented by
`w = 0.7`; a learner could answer three items and see `n = 2.1`, which is below the
"3 observations" gate even though three items were answered. The result API called
the value `observations`.

**Evidence**: A1 update block; `formative_mastery.n_obs`; API result example.

**Why it matters**: The learner and teacher see a misleading count, and the
"insufficient evidence" rule fires on the wrong condition.

**Disposition**: **Fixed.** Added `n_items` (distinct items, display count) and
`n_obs` (weighted information). The data model, LLD type, API result, and UX copy
now use `items`; `n_obs` is not user-facing.

### R2-04 — The 0.75 confidence threshold conflicted with the assessment gate

**Severity**: P1
**Location**: `spec.md` FR-032 and constants; `LLD` §4.5
**Claim**: The spec used a 0.75 confidence threshold and a `review_required` flag,
while the constitution requires 0.92 and two flags for auto-approval. A reader could
conclude that a 0.75 model score is admissible, which the current system explicitly
forbids.

**Evidence**: `.specify/memory/constitution.md` principle 1; `01` §1.2 Fact 1;
`spec.md` FR-032; `LLD` §4.5.

**Why it matters**: Evidence admission is the highest-risk boundary in the current
system. A lower threshold in a new practice product would be a constitutional
regression.

**Disposition**: **Fixed.** 0.92 is the only admission threshold, with the existing
two flags and auto-approval off by default. 0.75 is now a review-priority flag for
formative scoring; it never admits evidence. FR-032, the constants table, and the
LLD scoring step state this.

### R2-05 — Calibration was specified as if it were available in the pilot

**Severity**: P1
**Location**: `ALGORITHMS` A2; `TRACEABILITY` gaps
**Claim**: A2 specifies a 1PL EAP update and says selection uses it, but no pilot
study, calibration owner, or minimum response volume is funded. The traceability
table admits "no calibration study" as a gap while A3 implicitly relies on
difficulty.

**Evidence**: A2 estimation; A3 `b_i`; `TRACEABILITY` §6; `plan.md` has no
calibration task.

**Why it matters**: A difficulty estimate from sparse pilot data is worse than an
expert prior; using it would make item selection arbitrary.

**Disposition**: **Fixed.** A2 now states pilot scope: expert prior only. The 1PL
update is post-pilot, requires 30 responses per item, a named calibration owner, and
a cohort-ability review. The pilot records observed facility but does not drive
placement with it.

### R2-06 — Mastery bands were presented without a validity caveat

**Severity**: P2
**Location**: `ALGORITHMS` A1 display rules; `UX-FLOWS` result
**Claim**: The bands `Cần củng cố` / `Đang hình thành` / `Vững` are cut scores at
0.40 and 0.70 with no teacher-agreement study. The package elsewhere says mastery is
a bounded heuristic, but the learner copy reads as a diagnosis.

**Evidence**: A1 display table; `01` §6 claim 8; `UX-FLOWS` §6.1.

**Why it matters**: Teachers and parents may treat a band as an assessment result.

**Disposition**: **Fixed.** A1 now declares the bands a communication heuristic, not
a validated cut score, and requires a pilot agreement measure (reopen at >30%
disagreement). The result copy already says no grade; Round 7 adds the strength
gate.

### R2-07 — The selection formula had two undefined edges

**Severity**: P2
**Location**: `ALGORITHMS` A3
**Claim**: `need = 1 - count/target_share` can go negative when an archetype is
over-represented, and `novelty` was undefined for a never-seen item.

**Evidence**: A3 formula block.

**Why it matters**: A negative need can cancel a legitimate gap; an undefined
novelty makes the score non-deterministic at the first session.

**Disposition**: **Fixed.** `need` is clamped to `[0,1]`; `novelty = 1` for a
never-seen item.

---

## Residual risks

1. The 0.92 admission threshold is inherited from the current system, not
   re-validated for the new rubric. It stays fail-closed until a calibration study.
2. The mastery update is still a BKT heuristic with default parameters. The pilot
   records teacher agreement; no efficacy claim is made.
3. The diagnostic can cover at most three concepts by design. This is a deliberate
   scope limit, not a hidden claim of full-domain diagnosis.

## Round decision

No open P0. The scoring oracle is reproducible, the diagnostic can finish, and the
admission boundary matches the constitution.
