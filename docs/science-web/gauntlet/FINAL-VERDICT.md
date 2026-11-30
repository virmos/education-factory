# FINAL VERDICT — Web Science Design Package

**Date**: 2026-11-21
**Package**: `docs/science-web/` and `specs/010-science-practice-web/`
**Rounds**: 10 of 10 complete
**Findings**: 89 (21 P0, 50 P1, 15 P2, 3 P3)
**Design-side open P0**: 0
**Overall verdict**: **CONDITIONAL PASS**

The package is decision-complete for a synthetic class-path build and a Grade 4
pilot design. It is **not** authorized for real learner data, a public launch, or
photo questions until the external gates in §4 close. A green document review is E1
evidence; it is not a pilot, a rights clearance, a security audit, or proof of
learning.

---

## 1. Round verdicts

| Round | Lens | Verdict | P0 | P1 |
|---|---|---|---|---|
| 01 | Pedagogy and learning science | PASS after fixes | 1 | 3 |
| 02 | Assessment validity and psychometrics | PASS after fixes | 2 | 3 |
| 03 | Content operations and rights | PASS after fixes; external blockers | 4 | 2 |
| 04 | Data model and domain integrity | PASS after fixes | 3 | 9 |
| 05 | System architecture and scale | PASS after fixes | 1 | 5 |
| 06 | Security, privacy, and child safety | PASS after fixes; external legal blockers | 4 | 7 |
| 07 | UX for two audiences and accessibility | PASS after fixes | 1 | 4 |
| 08 | AI reliability, cost, and evaluation | PASS after fixes; external evaluation build | 1 | 7 |
| 09 | Operations, SRE, and support | PASS after fixes | 1 | 6 |
| 10 | Product, legal, and go-to-market | PASS after fixes; external blockers | 3 | 4 |

The per-round files are the record: `round-01.md` through `round-10.md`.

---

## 2. What the gauntlet changed

The first draft was coherent but had three classes of defect: it taught a grade band
the corpus did not contain, it assumed a scored bank and phenomenon set that did not
exist, and it wrote checks it could not run.

The material corrections:

1. **Pilot fixed**: Science Dimensions **Grade 4, Unit 5** (Animal Structure and
   Function), corpus Grades 1–5. Grades 6–9 are a later MOET program, not this
   release.
2. **Content truth**: 1,640 stems, **0 answer keys**, 546 outcome rows, **1 success
   criterion**, no phenomena, no pilot pack, no QA, no cleared rights. Every status
   table now says so; Gate M is closed.
3. **Guest evidence**: the schema can store guest mastery and merge it once into an
   account, without a third admitted evidence spine.
4. **Misconceptions and phenomena**: added the missing entities, prompts, media
   links, and grade ranges.
5. **Teacher view**: the teacher may see a **labelled formative class aggregate**;
   never a grade, rank, or admitted assessment score. Summative reporting stays on
   the existing teacher-approved spine.
6. **Psychometrics**: the A1 worked example now reproduces; the diagnostic is
   feasible (≤3 target concepts, 3 items each, 8–12 items); the display gate uses
   distinct items, not weighted evidence; 0.92 remains the only admission threshold.
7. **Assessment integrity**: the phenomenon mechanism is withheld server-side until
   a learner claim; unscored question-formation is a first-class, non-mastery
   activity; the strength band requires three items.
8. **Safety**: any detectable face rejects the photo; no crop; photo consent and a
   tenant DPA are required; the CSAM/self-harm runbook is defined; a class code alone
   cannot enumerate a roster.
9. **Operations**: named on-call, severity, runbooks, restore evidence, deletion
   receipts, scheduler failover, support boundaries.
10. **Evaluation and claims**: golden set and injection suite are tasks, not
    assumptions; replay has a 30-day window; the README has a may-say/must-not-say
    table; the domain is a recommendation, not a registration.

---

## 3. Design-side P0 closure

| Finding | Correction | Evidence now in |
|---|---|---|
| R1-01 grade band | Pilot Grade 4, corpus 1–5 | `00` A3, `02` Q3, `HLD` §2, `UX` §3.1, `spec` US1/US2 |
| R2-01 non-reproducible A1 example | Recomputed table and arithmetic | `ALGORITHMS` §18 |
| R2-02 infeasible diagnostic | ≤3 concepts, 3 items each, 8–12 items | `ALGORITHMS` A8, constants |
| R3-01 rights label absent | 341 entries now `unverified` with no basis | `CORPUS.json`, `RIGHTS.md` |
| R3-02 zero answer keys | Status blocker B1, T002a, parser rule | `README`, `STATUS`, Q2, T002a |
| R3-03 no phenomena/pilot/QA | Status blockers B3/B4, no false claims | `STATUS`, `README`, `tasks` Phase 0 |
| R3-06 open path on HMH | T011 original/open set; P3 gate | `plan` P3, `tasks` T011 |
| R4-01 guest evidence impossible | `learner_id`/`guest_id` actor model, merge | `DATA-MODEL` §7, `LLD` §4.9 |
| R4-02 missing misconception entity | Added table and FKs | `DATA-MODEL` §4/§5/§7 |
| R4-03 teacher view contradiction | Labelled formative aggregate | `HLD` §10.1, FR-036, `UX` §2.2 |
| R5-01 10× cost/capacity mismatch | Pilot vs year-one columns | `ALGORITHMS` A14, `HLD` §11 |
| R6-01 no photo consent | FR-061, consent check, T-23 | `spec`, `LLD` §4.8, `DATA-MODEL` §2 |
| R6-02 crop-or-reject face | Any face rejects; no crop | A10, `LLD` §3.4, FR-057, US4 |
| R6-03 no legal gate | FR-114, `ws_real_learner_data` | `spec`, `plan`, `ARCHITECTURE` §10.5 |
| R6-06 roster exposed by code | Per-learner PIN/SSO, neutral 404 | FR-105, `API` join, `UX` §2.1 |
| R7-02 roster (cross-ref) | Same as R6-06 | `API`, `UX`, T-25 |
| R8-01 no golden set | T808, ARCHITECTURE §8.3 | `tasks`, `plan` P6 |
| R9-01 no on-call/severity | OPERATIONS §1–2 | `OPERATIONS.md` |
| R10-01 pilot unresolved | Grade 4 Unit 5 | `02` Q3, `plan` |
| R10-02 open path content | T011 and go/no-go | `plan` P3, `tasks` T011 |
| R10-03 legal gate | FR-114 | `spec`, `plan`, `ARCHITECTURE` |

---

## 4. External blockers (not design defects)

| ID | Blocker | Owner | Gate | Consequence |
|---|---|---|---|---|
| B1 | 0 of 1,640 items have an answer key | Content lead + reviewer | T002a | No scoring, no S0/S1 |
| B2 | 1 of 546 outcomes has success evidence | Curriculum owner | T010 | No valid blueprint |
| B3 | 0 phenomena; `phenomena/` empty | Content lead | T005/T006 | S4 player has no content |
| B4 | No pilot pack, QA report, or snapshot | Content lead | T007/T009 | Gate M closed |
| B5 | No original/open public item set | Content lead | T011 | S3 cannot launch |
| B6 | No DPIA, school DPA, guardian consent, breach procedure, cross-border filing | Product + counsel | FR-114 | No real learner data |
| B7 | No named safety owner | Service owner | S5 | Photo feature cannot ship |
| B8 | No provider DPA/region confirmation | Platform lead | S0 | AI path cannot be enabled |
| B9 | No school/teacher pilot agreement | Product lead | Pilot | No pilot |
| B10 | Domain registration not confirmed | Product lead | Before print | Brand/print risk |
| B11 | Golden set not built | Research lead | T808 | Model path not promotable |
| B12 | CER inter-rater study not run | Research lead | T808 | No rubric agreement claim |

B1–B5 are content-production gates. B6–B9 are legal and institutional gates. No
amount of document review closes them.

---

## 5. Conditions for a GO

A path is green only when all of its conditions hold in one evidence window.

**Synthetic class build (S0–S2)**:
- B1 and B2 close; T006/T007/T009 pass; T101–T114 pass; T201–T208 pass; T301–T306
  pass; T804/T810 pass; no open P0; E3 evidence recorded.

**Class pilot with real learners (S1)**:
- Synthetic class build green; B6 and B9 close; B7 named; the school DPA and DPIA
  signed; guardian consent recorded where required; `ws_real_learner_data` enabled
  with gate IDs; a rollback and deletion drill passed.

**Open path (S3)**:
- B5 closes with T011; B6 includes the public privacy notice; T401–T407 pass; a
  rights revocation drill returns `410` within 60 s; zero internal or HMH content in
  the public API, search, and sitemap.

**Photo questions (S5)**:
- B7 named; T601–T608 pass; the adversarial suite includes face, GPS, malware,
  self-harm, and absent consent; the safety runbook is drilled; the face-reject
  policy is live; no real photo is used in the test suite.

**AI promotion**:
- T807 and T808 pass in the same window; provider DPA and region approval exist;
  the 30-day replay window is green; the budget guard and per-guest caps are tested.

---

## 6. Evidence boundary

| Claim | Level | What it is |
|---|---|---|
| Source brief normalized | E1 | Document |
| Current system mapped | E1 | Code and recorded-evidence inspection at `af455084` |
| Corpus downloaded and hashed | E1 | 341 unique files, SHA-256 |
| Item stems extracted | E1 | 1,640 candidates, no keys |
| Curriculum outcomes extracted | E1 | 546 rows, 1 success criterion |
| Design reviewed by 10 lenses | E1 | This gauntlet |
| Synthetic implementation | E2/E3 when built | Not yet |
| Class pilot | E4 when run | Not yet |
| Learning efficacy | E5 | Not claimed |

No statement in this package is E4 or E5. A synthetic suite does not establish
teacher-time savings, learning gain, vendor delivery, production security, or school
acceptance.

---

## 7. Residual design risks

1. **Mastery is a heuristic**, not a calibrated psychometric estimate. Bands need
   teacher-agreement data; no percentage below three distinct items.
2. **Single region** means 99.5% availability is the honest target; 99.9% requires a
   second region.
3. **Face detection is probabilistic**; reject-on-any-detection is fail-closed but
   can reject a legitimate photo. A false negative remains a residual risk.
4. **Model drift** inside the 30-day replay window is marked, not prevented.
5. **Capacity and cost are planning figures**; T803 and the first metered month must
   replace them.
6. **The phenomenon player is untested**; S4 must prove completion, captions, and
   low-bandwidth fallback.
7. **The `.edu.vn` reading** is not a legal opinion; registrar practice governs.
8. **Support is business-hours** unless a named 24/7 contract exists; SEV1 outside
   hours depends on the primary answering.

---

## 8. Next actions (in order)

1. Appoint the safety owner and the rights owner. Without both, S5 and any rights
   decision have no accountable person.
2. Export or author keys for the Grade 4 Unit 5 pilot (T002a); second-reviewer
   sign-off.
3. Author and approve Grade 4 Unit 5 success evidence (T010).
4. Extract/authored 8–12 phenomena (T005) and assemble the 40–60 item pilot pack,
   QA report, and snapshot (T006/T007/T009).
5. Get counsel's written position on the internal-use basis and the `.edu.vn`
   question; start the DPIA and school DPA (B6).
6. Build T011's original/open public set; if it cannot be funded, keep S3 closed.
7. Build the golden set and injection suite (T807/T808) before any model promotion.
8. Only then start T101–T114 and the S1/S2 slices.

---

## 9. Final statement

The package now answers the source brief's twelve questions with decisions,
requirements, components, tests, and evidence levels, and it states what it cannot
answer. The design is buildable for a synthetic Grade 4 class path. The real pilot
is blocked on content keys, success evidence, phenomena, rights, counsel, and a named
safety owner — none of which a document can supply.

**Verdict: CONDITIONAL PASS.** Design-side P0: 0. External P0: B1–B12. Do not
represent this package as a pilot, a rights clearance, a security certification, or
evidence of learning.
