# Round 03 — Content operations and rights

**Verdict**: PASS after fixes, with named external blockers
**Lens**: Can the content team actually produce a scored, rights-reviewed,
phenomenon-based pilot from the downloaded corpus?
**Scope**: `materials/source/CORPUS.json`, `materials/training/*`, `02` Q2/Q3,
`CONTENT-PIPELINE` §3–5, `README` §3–4, `spec.md` FR-070–076, `tasks.md` Phase 0.

---

## Findings

### R3-01 — The corpus was described as rights-labelled when it was not

**Severity**: P0
**Location**: `docs/science-web/README.md` §3; `materials/source/CORPUS.json`
**Claim**: The README said "every file has a SHA-256 and a `rights_status:
unverified`". The manifest entries had only `path`, `bytes`, `sha256`, and `ext`;
there was no `rights_status` field at all. The item bank used `internal-only`, which
reads like a decision.

**Evidence**: `CORPUS.json` before the fix: 341 entries, keys
`['path','bytes','sha256','ext']`; `rights_status` absent. `quiz-bank.jsonl`:
`rights_status: internal-only` on every row.

**Why it matters**: A rights register that does not exist cannot gate publication.
`internal-only` is exactly the kind of parser default that becomes an accidental
licence.

**Disposition**: **Fixed.** `CORPUS.json` now carries `rights_status: unverified`,
`rights_basis: null`, and `rights_decision: none` for all 341 entries. The item bank
now carries `rights_status: unverified` and
`rights_status_source: parser_default_no_legal_review`. Added
`materials/source/RIGHTS.md` with the permitted/blocked list, decision process,
takedown, and legal caveat.

### R3-02 — The bank has zero answer keys, and the status said otherwise

**Severity**: P0
**Location**: `README` status table; `02` Q2; `CONTENT-PIPELINE` §4.1; `tasks.md`
**Claim**: The README status said "Answer keys: Proposed only, no official key".
The extraction summary reports 0 of 1,640 items with a key and 0 of 33 documents
with a key. No proposed-key file exists.

**Evidence**: `materials/training/items/quiz-bank-summary.json`:
`items_with_answer_key: 0`, `items_without_answer_key: 1640`,
`documents_with_key: 0`, `documents_without_key: 33`. `quiz-bank.jsonl`:
`answer_key: null` on every row.

**Why it matters**: A practice product that cannot score a single item cannot test
the core loop. The entire S0/S1 exit criterion is blocked, and the design's
"deterministic scoring" has no input.

**Disposition**: **Fixed.** The README status is now "Absent: 0 of 1,640; blocker
B1". Q2 states the keys are in Google Classroom or absent, and adds an import/author
step with a second reviewer. CONTENT-PIPELINE §4.1 states that all 1,640 items fail
V3 and that the parser must never infer a key from distractor order. Added task
T002a and moved Gate M to require it.

### R3-03 — The phenomena, pilot pack, and QA report do not exist

**Severity**: P0
**Location**: `README` §3/§4; `tasks.md` Phase 0
**Claim**: The README said `materials/training/` contains "phenomena, a one-unit
pilot, and a QA report"; the status table said "Phenomena: Draft, unreviewed".

**Evidence**: `materials/training/phenomena/` is empty;
`materials/training/pilot/` is absent; `materials/training/QA-REPORT.md` is absent;
`materials/training/pilot/snapshot.json` is absent.

**Why it matters**: The phenomenon player (S4), the phenomenon-first open path
(Round 1), and the pilot content gate all depend on these artifacts. A design that
claims them is a design that cannot be built.

**Disposition**: **Fixed.** Added `materials/training/STATUS.md` with the verified
counts and blockers B1–B4. The README now lists what is actually present and links
the status file. `tasks.md` has a current-status table; T005–T009 are marked
"Not started" or "Partial", and Gate M stays closed.

### R3-04 — Success evidence was assumed to exist in the syllabi

**Severity**: P1
**Location**: `02` Q3; `CONTENT-PIPELINE` §5; `FR-074`
**Claim**: The design said "extract LO/SE" from the syllabus. The extraction has
546 outcome rows and one success criterion.

**Evidence**: `learning-outcomes.jsonl`: `success_criteria_text` non-null in 1 of
546; `evidence_text` non-null in 1 of 546; all `status` values are
`extracted_unreviewed`.

**Why it matters**: The blueprint cannot be valid if success evidence is invented by
the generator. This is the difference between a curriculum and a topic list.

**Disposition**: **Fixed.** Q3 and CONTENT-PIPELINE §5 now separate outcome
extraction from SE authoring. Added T010 (author and approve Grade 4 Unit 5 SE) and
made it a Gate M condition. The design does not claim the syllabi contain SE.

### R3-05 — The rights table invited a teaching-exception use

**Severity**: P1
**Location**: `CONTENT-PIPELINE` §3.2
**Claim**: The table said HMH text/figures could be used internally "possibly, under
a narrow teaching exception, with counsel review", and NotebookLM output was
"internal draft only". Both read as permission before counsel has decided.

**Evidence**: `CONTENT-PIPELINE` §3.2; `materials/source/RIGHTS.md` has no basis for
any file.

**Why it matters**: A content operator will follow the table, not the caveat. A
single upload of HMH text to a learner-facing path is a rights incident.

**Disposition**: **Fixed.** The table is now "Internal design evaluation" with
"No learner-facing use until counsel confirms a basis" for HMH and NotebookLM
derivatives. Added the rule that `internal-only` is a visibility decision, not a
legal right, and that a source has no learner-facing use while `unverified`.

### R3-06 — The public path had no content it could legally use

**Severity**: P0
**Location**: `02` Q6/Q12; `plan.md` P3; `spec.md` FR-103
**Claim**: S3 (Open Path) exits when an anonymous learner completes a diagnostic,
but the only available content is the HMH corpus, which no rights record clears. The
design mentioned "original or open-licensed content" without a task, count, or
owner.

**Evidence**: `CONTENT-PIPELINE` §3.2; `STATUS.md`; `plan.md` P3.

**Why it matters**: The "one web for both populations" claim would either launch
empty or launch on infringing content. Both are product failures.

**Disposition**: **Fixed.** Added T011: author 40–60 original or open-licensed items
for the public path, with four archetypes and reviewer sign-off. P3's exit now names
the T011 set and excludes internal/HMH content. This is a separate gate from the
class pilot.

### R3-07 — The file count mixed unique content with filesystem entries

**Severity**: P3
**Location**: `README` §3; `materials/training/STATUS.md`
**Claim**: `find materials/source -type f` returns 349 paths; `CORPUS.json` has 341
unique hashes. The difference is not explained, so a reader cannot reconcile the
numbers.

**Evidence**: `find` count 349; `CORPUS.json` length 341; 341 unique SHA-256 and 341
unique paths.

**Why it matters**: Small, but it is the kind of number that gets copied into a
status report.

**Disposition**: **Fixed in STATUS.md**: 341 unique content files; the filesystem
also contains manifests and the register. The README no longer implies the two
counts are identical.

---

## External blockers recorded

| Blocker | Owner | Gate |
|---|---|---|
| B1: no answer keys | Content lead + reviewer | Gate M, any scoring |
| B2: no approved success evidence | Curriculum owner | Gate M, blueprint |
| B3: no phenomena | Content lead | Gate M, S4 |
| B4: no pilot pack or QA snapshot | Content lead | Gate M |
| B5: no original/open public item set | Content lead | S3 |

These are content-production blockers, not design defects. The design now states
them instead of assuming them away.

## Round decision

No open P0 that the design can fix. The package no longer claims a scored bank,
phenomena, a pilot pack, or cleared rights that do not exist. The remaining P0s are
external and have named tasks and owners.
