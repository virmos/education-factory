# Round 01 — Pedagogy and learning science

**Verdict**: PASS after fixes
**Lens**: Does the design turn the brief's pedagogical principles into observable
learner behaviour, without inventing a curriculum or a grade band?
**Scope**: `00`, `02` Q3/Q8/Q9, `HLD` §9, `UX-FLOWS` §1–5, `spec.md` US1/US2,
`CONTENT-PIPELINE` §5.

---

## Findings

### R1-01 — The package teaches a different grade band from the one it has

**Severity**: P0
**Location**: `00` A3; `HLD` §2; `UX-FLOWS` §3.1; `spec.md` US1/US2; `01` §1
**Claim**: The design says learners are Grades 6–9, the class story is Grade 8, and
the open picker offers 6–9. The verified corpus is Grades 1–5 (186/271/376/429/378
stems), the only complete quiz set is Grade 1–5, and `02` Q3 simultaneously said
"Grade 4 or Grade 5" and "pilot defaults to MOET KHTN 8". The plan still listed the
program as an open question.

**Evidence**: `materials/training/items/quiz-bank-summary.json` (`by_grade`),
`materials/training/curriculum/learning-outcomes.jsonl` (grades 1–5 only),
`materials/source/CORPUS.json` (341 entries). The MOET KHTN 8 PDF is in the local
cache but is not the corpus and is not the teacher's book.

**Why it matters**: A build team cannot pick a grade, author copy, or choose a
phenomenon set. A Grade 8 story over a Grade 4 corpus would fail the first pilot
and invalidate the reading anchors.

**Disposition**: **Fixed.** The pilot is now **Science Dimensions Grade 4, Unit 5:
Animal Structure and Function**. Grades 1–5 are supported; Grades 6–9 are a later
MOET KHTN program, not this release. Updated `00` A3, `02` Q3 (summary and detail),
`HLD` §2, `UX-FLOWS` §1/§3.1, `spec.md` US1/US2, `plan.md`, `CONTENT-PIPELINE` §5.3,
`TRACEABILITY` Q3, and `ALGORITHMS` §18.

### R1-02 — The unscored question-formulation activity cannot be published

**Severity**: P1
**Location**: `spec.md` FR-003 vs FR-006/FR-007; `HLD` §9; `DATA-MODEL` §5
**Claim**: FR-007 requires question-formulation as an item type, but FR-003 requires
every published item to have an answer key or rubric. Question-asking is explicitly
unscored, so it either cannot publish or would carry a fake key. The six-level
progression also called L6 a "level" without saying how it is stored.

**Evidence**: `spec.md` FR-003, FR-006, FR-007; `HLD` §9 table; `02` Q8.

**Why it matters**: The brief's most distinctive skill strand would be dropped at
publication or turned into a scored item, contradicting the "never graded" rule.

**Disposition**: **Fixed.** Added `scoring_mode` (`SCORED` /
`UNSCORED_FORMATIVE`) to `authoring.item_versions`. A scored item needs a key or
rubric; an unscored formative item needs a feedback rubric and is excluded from
evidence. FR-003 and FR-007 now state both cases. HLD §9 now declares L0 and L6 as
skill strands, not a fifth archetype.

### R1-03 — Success evidence was assumed to be extractable from the syllabi

**Severity**: P1
**Location**: `02` Q3; `CONTENT-PIPELINE` §5; `spec.md` FR-074
**Claim**: The pipeline says "extract LO/SE" from the syllabus. The extraction has
546 outcome rows and **one** success criterion; the syllabi supply
`Yêu cầu cần đạt`-style outcome statements, not observable success evidence.

**Evidence**: `materials/training/curriculum/learning-outcomes.jsonl`:
`success_criteria_text` non-null in 1 of 546 rows; `evidence_text` non-null in 1 of
546. `materials/training/curriculum/extraction-report.json` records the missing
fields.

**Why it matters**: A blueprint built on unapproved or invented success evidence is
the exact "generic item" failure the design warns about. The pilot gate cannot pass
on the current extraction.

**Disposition**: **Fixed.** Q3 and CONTENT-PIPELINE §5 now separate outcome
extraction from success-evidence authoring. The workflow has five steps, including
authoring SE and curriculum-owner approval. The phase gate is blocked until the
pilot's SE set exists.

### R1-04 — The open path is item-first, not phenomenon-first

**Severity**: P1
**Location**: `HLD` §8.2; `UX-FLOWS` §3.1; `spec.md` US2
**Claim**: The brief's core pedagogy is phenomenon → observation → explanation. The
open path goes straight to a diagnostic and then an adaptive item sequence; the
phenomenon player appears only in S4 and only for assigned content. A learner who
chooses "Life Science" could complete the whole flow without ever observing a
phenomenon.

**Evidence**: `HLD` §8.2 steps 3–5; `UX-FLOWS` §3.1 steps 3–5; `spec.md` US2
acceptance scenarios 1–4.

**Why it matters**: The two-audience claim is not just shared items; it is shared
pedagogy. If the open path is a quiz bank, the product reproduces the problem the
brief is trying to solve.

**Disposition**: **Fixed.** The open path is now phenomenon-first where content
exists: after the concept map, a concept with a published phenomenon opens on the
Observe step before scored items. The diagnostic may use phenomenon-context items,
but it is not a forced tutorial. Added US2 acceptance scenario 5.

### R1-05 — The skill strands had no store

**Severity**: P2
**Location**: `HLD` §9; `spec.md` key entities; `DATA-MODEL` §7
**Claim**: The design says observation and question-asking produce a "skill log" and
"curiosity log", but no table, event, or read model stores them. Only mastery and
misconceptions had storage.

**Evidence**: `DATA-MODEL` §7 tables; `LLD` §2 domain types; `spec.md` entity list.

**Why it matters**: A skill strand that is not stored cannot be shown to a learner,
reviewed by a teacher, or evaluated in the pilot. It also risks being smuggled into
mastery to make the dashboard look complete.

**Disposition**: **Fixed.** Added `learning.skill_observations` with
`OBSERVATION`, `QUESTION_FORMULATION`, and `SCIENTIFIC_STATEMENT` skills, a quality
band, feedback JSON, and an explicit rule that it never updates mastery. Added
FR-046, the LLD type, and the T304 verification.

---

## Residual risks

1. The six-level progression has no grade-specific success-evidence exemplars yet.
   The pilot content task (T010, added in Round 3) must author them; a design
   document cannot.
2. The phenomenon-first open path depends on published phenomena. The phenomena
   directory is empty today, so the open path would fall back to items until S4
   content exists. That is a content blocker, not a design defect.
3. The claim that question-quality feedback improves question-asking is untested.
   The design treats it as coaching and makes no efficacy claim; a pilot measure is
   listed in Round 10.

## Round decision

No open P0. The grade-band and success-evidence defects are corrected at the source,
not papered over. The pedagogy is now testable at the item, session, and result
levels.
