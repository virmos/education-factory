# Round 08 — AI reliability, cost, and evaluation

**Verdict**: PASS after fixes, with the evaluation set still an external build
**Lens**: Can the AI path be trusted, replayed, budgeted, and evaluated without
turning a model into an authority?
**Scope**: `ARCHITECTURE` §8; `ALGORITHMS` A9/A10/A14/A15; `CONTENT-PIPELINE` §7;
`spec.md` FR-058/060; `tasks.md` T807/T808.

---

## Findings

### R8-01 — The release gate depended on a golden set that did not exist

**Severity**: P0
**Location**: `ARCHITECTURE` §8.3; `tasks.md`; `TRACEABILITY` gaps
**Claim**: The release gate required a 200-item / 100-response / 50-photo /
50-question golden set with 0.80 kappa agreement. No task, owner, path, or build
step existed; the package only mentioned the set as a future gate.

**Evidence**: ARCHITECTURE §8.3; tasks.md cross-cutting list T801–T806; materials
STATUS (no pilot pack, no keys).

**Why it matters**: A gate with no artifact is a gate that will be waived. The model
path would ship on "we ran some prompts" evidence.

**Disposition**: **Fixed.** Added T808: build the golden set under
`materials/training/golden/`, 200 items from the reviewed pilot pack, 100
double-labelled constructed responses, 50 photos, 50 questions, two reviewers,
kappa ≥ 0.80. ARCHITECTURE §8.3 now names T808 and says the set does not exist yet.
P6 success criteria require T808 before promotion.

### R8-02 — Prompt injection had a screen but no test

**Severity**: P1
**Location**: `ARCHITECTURE` §8.1; `tasks.md`; `LLD` tests
**Claim**: The gateway was required to run a prompt-injection screen on
learner-supplied text, but no fixture or test proved it. The adversarial photo suite
covered images, not text.

**Evidence**: ARCHITECTURE §8.1 trust boundary; T608 only lists photo cases.

**Why it matters**: The screen is the control between a learner answer and a model
instruction. An untested screen is a claim, not a control.

**Disposition**: **Fixed.** Added T807: fixtures for learner answers, OCR text,
photo-derived text, and generated content; a prompt that follows instructions, emits
a URL, or returns an out-of-schema field fails. ARCHITECTURE §8.3 states the suite
is tested, not assumed.

### R8-03 — Replay determinism had no time boundary

**Severity**: P1
**Location**: `ALGORITHMS` A15; `ARCHITECTURE` §4.4
**Claim**: A15 said a cache miss during replay is a defect, but the AI cache TTL is
30 days and the audit store keeps only hashes. A replay after 30 days would always
miss and be labelled a defect, which is false.

**Evidence**: A15; ARCHITECTURE §4.4 cache table.

**Why it matters**: The team would either keep model outputs longer than the privacy
design allows or stop replaying. Both weaken the audit story.

**Disposition**: **Fixed.** A15 defines a **30-day replay window** matching the cache
TTL. A miss inside the window is a defect; outside it, replay marks
`REPLAY_WINDOW_EXPIRED` and does not claim determinism. Model outputs are not kept in
the audit store.

### R8-04 — The budget guard did not subtract the safety reserve

**Severity**: P1
**Location**: `ALGORITHMS` A14
**Claim**: The prose said "reserve 20%" but the check was "if the remaining budget is
below the estimate". It did not say `remaining = budget - spent - reserve`; a
generation call could consume the reserve.

**Evidence**: A14 budget guard.

**Why it matters**: The reserve is for scoring and safety; borrowing it for
generation can disable the scoring path under load.

**Disposition**: **Fixed.** The guard is now
`available = daily_budget - spent_today - safety_reserve`; fail if `available <
estimate`. The reserve is never borrowed for generation.

### R8-05 — The model self-certified its own no-identity behavior

**Severity**: P1
**Location**: `ALGORITHMS` A10
**Claim**: The output contract included `identity_inference: none` and the validator
trusted it. (Cross-reference R6-05.)

**Disposition**: **Fixed in Round 6.** An independent PII/identity classifier and
denylist reject names even when the model returns `none`.

### R8-06 — There was no provider failover policy

**Severity**: P1
**Location**: `ARCHITECTURE` §8.1
**Claim**: The gateway routed by task class but did not say what happens when the
provider times out, returns 5xx, or rate-limits; it also did not constrain failover
to providers with a DPA and region approval.

**Evidence**: ARCHITECTURE §8.1 responsibilities; research A9 (provider open).

**Why it matters**: A failover to an unapproved provider can violate the data
processing terms that made the primary provider acceptable.

**Disposition**: **Fixed.** The gateway has a primary and a secondary provider per
task class; it fails over on timeout/5xx/rate limit, and never to a provider without
a signed DPA and region approval. A missing secondary is a startup error for the
task class, not a silent single-provider dependency.

### R8-07 — Objective-item correctness relied on a reviewer reading a key

**Severity**: P1
**Location**: `CONTENT-PIPELINE` §7.3; `tasks.md` T703
**Claim**: The generator/validator checked that an answer key was "solvable from the
stem" and required reviewer verification, but had no independent solver. A model can
produce a plausible but wrong numeric key.

**Evidence**: CONTENT-PIPELINE §7.3 table; T703 verification.

**Why it matters**: A wrong key makes a correct learner wrong and corrupts mastery.

**Disposition**: **Fixed.** For objective items where the type permits, a
deterministic solver recomputes the key from the stem (numeric, symbolic, unit, set,
order); disagreement blocks the item. Prose gets a second-model flag, not approval;
the reviewer remains the authority. T703 now includes the solver.

### R8-08 — Cost and capacity were inconsistent

**Severity**: P1
**Location**: `ALGORITHMS` A14; `HLD` §11
**Claim**: The cost table used a 2,000-learner workload while the capacity model used
20,000 MAU. (Cross-reference R5-01.)

**Disposition**: **Fixed in Round 5.** A14 has pilot and year-one columns with the
same unit costs; year one is `$328/month` at the illustrative rates.

### R8-09 — The CER rubric had no inter-rater evidence

**Severity**: P2
**Location**: `TRACEABILITY` gaps; `CONTENT-PIPELINE` §10.1
**Claim**: The CER rubric is central to phenomenon explanation, but no two-teacher
agreement study exists.

**Disposition**: **Scheduled** in T808: the 100 constructed responses are
double-labelled; kappa ≥ 0.80 is a release gate. The study is external and not
claimed as done.

---

## Residual risks

1. The golden set, provider contracts, and inter-rater study are external. The design
   makes them gates, not assumptions.
2. Model providers can change behavior inside the 30-day window; the replay marks
   `REPLAY_MODEL_DRIFT` but does not restore the old model.
3. Vision moderation remains probabilistic; the face policy is fail-closed, but a
   classifier miss is possible.
4. The illustrative AI prices are not quotes; the first month of metered usage must
   replace them.

## Round decision

No open P0. Every model path has a bounded role, a fail-closed budget, a replay
window, a tested injection boundary, and an evaluation gate with a named task.
