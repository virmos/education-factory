# Round 10 — Product, legal, and go-to-market

**Verdict**: PASS after fixes, with external blockers
**Lens**: Can this be launched, sold, and defended without overclaiming or launching
on content it cannot legally use?
**Scope**: `02` Q1/Q3/Q6/Q12; `README` status/claims; `plan.md` go/no-go;
`CONTENT-PIPELINE` rights; `spec.md` FR-100–114.

---

## Findings

### R10-01 — The pilot program and grade were unresolved

**Severity**: P0
**Location**: `02` Q3; `plan.md` open questions; `HLD` actors; `spec.md` US1
**Claim**: The package simultaneously said "Grades 6–9", "Grade 8", "Grade 4 or
Grade 5", "pilot defaults to MOET KHTN 8", and "the program is an open question".
No build team could choose content, copy, or a phenomenon set.

**Evidence**: `02` Q3 summary vs detail; `materials/training/items/quiz-bank-summary.json`
(Grades 1–5); `plan.md` open question 1.

**Disposition**: **Fixed in Round 1.** The pilot is Science Dimensions Grade 4, Unit
5: Animal Structure and Function. Grades 1–5 are the corpus; Grades 6–9 are a later
MOET program. Updated 00/02/HLD/UX/spec/plan/CONTENT-PIPELINE/TRACEABILITY.

### R10-02 — The open path had no content it could legally use

**Severity**: P0
**Location**: `02` Q6/Q12; `plan.md` P3; `CONTENT-PIPELINE` §3
**Claim**: S3's exit was an anonymous diagnostic, but the only content was the HMH
corpus with no rights record. "Original or open-licensed content" was a phrase with
no task, count, owner, or gate.

**Evidence**: `materials/source/RIGHTS.md`; `STATUS.md`; `plan.md` P3.

**Disposition**: **Fixed in Round 3.** Added T011: 40–60 original/open-licensed
items, four archetypes, reviewer sign-off. P3's exit names the T011 set and excludes
internal/HMH content. This is a separate go/no-go gate; the open path may stay
closed while the class pilot runs.

### R10-03 — Real learner data had no legal gate

**Severity**: P0
**Location**: `plan.md`; `ARCHITECTURE` §10; `spec.md`
**Claim**: The design named DPIA, guardian consent, and breach notification in
research, but no requirement or rollout gate blocked real learner data.

**Disposition**: **Fixed in Round 6.** FR-114 blocks real learner routes and photo
upload until DPIA, school DPA, guardian consent, breach procedure, and cross-border
filing are recorded. The gate is `ws_real_learner_data` default off; production
fails startup without the gate IDs. The plan's go/no-go table names the legal gate
for each path.

### R10-04 — The `.edu.vn` correction was stated as legal fact

**Severity**: P1
**Location**: `02` Q1
**Claim**: The decision said `.edu.vn` "does not require a lawyer, is not restricted
to licensed schools in the text". That may be a correct reading of Circular
48/2025, but it is still a legal interpretation, and the package presented it as a
fact.

**Evidence**: `02` Q1 decision point 3; `recon/domain-market.md`.

**Why it matters**: A founder could file an application or sign a school document
based on a design note. The registrar's practice is the operative constraint.

**Disposition**: **Fixed.** Q1 now says "according to Circular 48/2025 as read by
the researcher... this is a reading, not a legal opinion"; registrar practice and
counsel confirm before any application. `.edu.vn` remains a conditional alias.

### R10-05 — The pilot had no product measures

**Severity**: P1
**Location**: `plan.md` success criteria; `README` status
**Claim**: All success criteria were technical (E3, zero lost answers, WCAG). There
was no measure for completion, advice use, anchor coverage, teacher review time, or
safety. A pilot could pass every technical gate and still be useless.

**Disposition**: **Fixed.** `plan.md` now has a pilot measures table: session
completion ≥ 70%, advice click ≥ 40%, anchor coverage ≥ 60%, teacher review ≤ 20
minutes per 30 responses, 100% key review, 0 SEV1, 0 critical axe violations, and no
learning-gain claim. Each miss reopens the relevant product decision.

### R10-06 — There was no claims discipline

**Severity**: P1
**Location**: `README` status
**Claim**: The package warned against efficacy claims in prose, but there was no
short list of phrases that sales, a school deck, or a landing page may and may not
use. "Personalised learning" and "AI teacher" were not defined.

**Disposition**: **Fixed.** README §5 has a may-say / must-not-say table:
"designed for", "practice signals", "teacher-reviewed when a record exists", "E3
synthetic run"; never "HMH-approved", "proven to improve scores", "AI teacher",
"pilot-proven", "safe for children", or a percentage mastery. The domain is a
recommendation, not a registration.

### R10-07 — There was no path-level go/no-go

**Severity**: P1
**Location**: `plan.md` rollout
**Claim**: Rollout was a linear table; it did not say that the class pilot could go
while the open path and photos stay closed, or which gates apply to each path.

**Disposition**: **Fixed.** Added a go/no-go table with content, legal, safety,
evidence, and operations columns for class, open, and photo. A "go" on one path does
not imply another. The class pilot can start while the open path is closed; photos
can remain disabled.

### R10-08 — Pricing and the commercial model were deferred without a trigger

**Severity**: P2
**Location**: `02` "Decisions we are deliberately not making"
**Claim**: Pricing was deferred, but with no owner date or pilot evidence that
would reopen it.

**Disposition**: **Recorded** as a deliberate deferral with an owner (product lead)
and a trigger: after S1 pilot willingness-to-pay data. No price is invented in the
design. This is acceptable for a design package, but not for a launch plan.

### R10-09 — Domain status was not visible in the status table

**Severity**: P2
**Location**: `README` status
**Claim**: The package used `chamhoctomo.vn` as a working domain but did not state
whether it was registered. A reader could treat it as owned.

**Disposition**: **Fixed.** README status now says "Recommendation only; not
confirmed registered", and §5 says not to print it on a school document until the
registration receipt exists.

### R10-10 — Teacher recruitment and the school agreement are external

**Severity**: P2
**Location**: `plan.md`; `OPERATIONS` open questions
**Claim**: The pilot requires a school, a teacher, a named safety owner, and a
signed agreement. The package cannot supply them.

**Disposition**: **Recorded as external blockers** in the final verdict. The design
does not pretend they exist; the legal gate blocks real learner data until they do.

---

## Residual risks

1. The open path's content set (T011) has no author yet. If it cannot be produced,
   S3 should stay closed rather than launch on HMH content.
2. The pilot school, teacher, safety owner, and counsel are external. No amount of
   design closes them.
3. A "free pilot" is assumed but not priced; the commercial model is deferred with a
   named trigger.
4. The claims table is only useful if sales and the school deck use it. The service
   owner must enforce it in review.

## Round decision

No open P0 that the design can fix. The product has a named pilot, a legal gate, a
rights-cleared path to the open web (or no open web), product measures, and claim
discipline. The remaining P0s are external and named.
