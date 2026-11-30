# Content and Pedagogy Asset Audit — Web Science

**Scope**: what content and pedagogy material actually exists in
`/home/ubuntu/Documents/education` for the Web Science product described in
`docs/science-web/MASTER-PROMPT.md` and `docs/science-web/00-source-brief.md`, and
what is only named in the brief.

**Method**: read-only inspection of the working tree, `git ls-files`, `find` over
`docs/`, `evidence/`, `specs/`, `data/`, `demo/`, `ml/`, `artifacts/`, `web/`,
`src/khtn/`, and the locally cached `.local/` corpus. Binary files were read for
metadata, page counts and, where text was already cached, extracted text. No
application code was modified.

**Evidence markers**

| Marker | Meaning |
|---|---|
| `[V]` | Verified by direct observation in this repository: file exists, byte size and content inspected, or line cited. |
| `[I]` | Inference, judgement, or arithmetic built on verified facts. Not measured. |
| `[A]` | Explicit assumption that must be tested before it is published as a claim. |

**Audit date**: 2026-11-21. Working tree at commit `af455084`.

---

## 0. Headline findings

1. **The four assets the brief treats as existing are not in the repository.**
   `[V]` No Science Dimensions book, no `Science Syllabus Dimension 24 25`, no
   `Book Yến soạn.xlsx`, no quiz link set, no NotebookLM Word export, and no Google
   Classroom form dump exists anywhere in the tree. The only occurrences of those
   names are the brief documents themselves
   (`docs/science-web/MASTER-PROMPT.md:25-38`, `docs/science-web/00-source-brief.md:17-27`).
   The remaining mentions of a textbook ("Kết nối tri thức", pages 24-26, 68-69)
   are **illustrative examples inside design documents**, not extracted content.

2. **The repository does contain a real, citable source of learning outcomes — for
   the Vietnamese national curriculum, not for Science Dimensions.** `[V]`
   `.local/source-cache/20260906/moet-khtn8-program-v1.pdf` (771,231 bytes, 90
   pages) is the MOET *Chương trình giáo dục phổ thông môn Khoa học tự nhiên*
   (Thông tư 32/2018/TT-BGDĐT). Its Grade 8 section (printed pages 43–58) is a
   two-column table whose right column is literally *Yêu cầu cần đạt* — required
   attainments, the Vietnamese operational equivalent of learning outcomes.

3. **No student-facing question bank exists.** `[V]` The legacy demo database
   `data/demo.db` holds **4 questions**, **6 curriculum nodes**, **5 prerequisite
   edges**, **1 assessment**, **2 classes**, and is untracked (`.gitignore`:
   `data/*.db`). The Postgres application has an item schema but no seeded bank in
   the repository. The repository's own review states plainly: *"No interviews,
   blank school templates, teacher-reviewed item bank, real model benchmark,
   production deployment, or measured customer savings were available."*
   (`docs/mvc/01-current-state-review.md:74`).

4. **What *does* exist is a strong content machine with almost no content in it.**
   `[V]` Document ingestion with page anchors, passage selection, citation-bound
   question drafting, teacher accept/reject/approve, immutable rubrics, an exam
   matrix ("ma trận đề") over the item bank, versioned concept taxonomy, and a
   rights register. This is a genuine reuse asset. It is also configured for
   Vietnamese KHTN Grade 8 with 8–12 concepts per content snapshot.

5. **The four question archetypes are absent from the implementation — they exist
   only in design text written during this engagement.** `[V]` `grep` for
   `CONCEPT_CHECK`, `PHENOMENON_RECOGNITION`, `RESEARCH_PRACTICE`,
   `PHENOMENON_EXPLANATION` matches only `specs/010-science-practice-web/spec.md:239-240`
   and the concurrent design drafts `docs/science-web/HLD.md`,
   `docs/science-web/DATA-MODEL.md`, `docs/science-web/ALGORITHMS.md`. No schema,
   validator, seed row, or UI control contains them. The implemented item model has
   format (`MCQ`, `TRUE_FALSE`, `SHORT_ANSWER`) and difficulty (`FOUNDATIONAL`,
   `STANDARD`, `ADVANCED`) but no cognitive archetype.

6. **There is no phenomenon object and no media on items.** `[V]` The implemented
   `questions` table (`src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:22-33`)
   has no media, figure, image, or video column. No science image or video file
   exists in the repository. The design documents *promise* media
   (`media_attachments JSONB` in `docs/system-design/05-data-models-schemas.md:266`)
   but that table is a design sketch, not an applied migration.

7. **Rights are the binding constraint, and the repository already refuses its own
   best data on rights grounds.** `[V]` The four inspected textbooks are Vietnamese
   **mathematics** books (Toán 8, Toán 9 — Kết nối tri thức), user-supplied, with
   `training_rights: UNCONFIRMED` and `training_eligible: false`
   (`ml/source_intake.json`). The register holds 46 Vietnamese Wikipedia pages under
   CC BY-SA 4.0, yet the 39-excerpt retrieval batch built from them is
   *"intentionally rejected because its rights and reviewer registries are empty"*
   (`ml/data_card.md:50-52`).

8. **Content operations cost is the real product risk, not model quality.** `[I]`
   With 41 official Grade 8 units, four archetypes, and a plausible 6 items per
   unit per archetype, the authoring target is ~984 reviewed items. At 18–29 minutes
   of authoring and review each (§4.3), that is 295–475 teacher-hours before the
   product has a defensible bank. The repository contains 4 legacy items.

---

## 1. Asset inventory

Sizes are bytes on disk. "Rights" is the status recorded **in the repository**, not
a legal opinion. "Usable for Web Science" is the audit judgement `[I]`.

### 1.1 Curriculum and standards assets

| Path | Type / size | What it contains | Provenance | Rights status | Usable for Web Science |
|---|---|---|---|---|---|
| `.local/source-cache/20260906/moet-khtn8-program-v1.pdf` | PDF, 771,231 B, 90 pp | MOET KHTN program, grades 6–9; Grade 8 at printed pp. 43–58 | Downloaded from a school mirror (`thcsandong.haiphong.edu.vn`), reference recorded in `khtn8-curriculum-alignment-v1-20260906.json` | `UNVERIFIED_IN_SOURCE_MIRROR`; `redistribution_allowed: false` `[V]` | **Yes for LO/SE derivation** `[I]`; not redistributable |
| `.local/source-cache/20260906/moet-khtn8-program-v1.txt` | Text, 224,191 B | Full pdftotext extraction, 4,000+ lines | Derived from the PDF above | Same as PDF | Yes for working extraction; page columns are flattened |
| `.local/ml-data/khtn8-curriculum-alignment-v1-20260906.json` | JSON, 25,396 B | **41 official units** with printed page map; catalog audit of 30 concepts, all `objective_fit: partial`; 13 unrepresented units; explicit `model_action: HOLD_NEW_TRAINING` | Built 2026-09-05 against the MOET PDF | `REFERENCE_ONLY_CURRICULUM_ALIGNMENT`, not training-eligible | **Highest-value curriculum asset**; the unit/page map is directly reusable |
| `ml/khtn8-content-source-v1.json` | JSON, 17,504 B | 30-concept draft catalog (`INTERNAL_DRAFT_PENDING_SUBJECT_REVIEW`), each concept with title, Vietnamese description, source page IDs, evaluation contract | Built from Wikimedia topic pages | Draft, pending subject review | Partial: concept names and descriptions are usable drafts; **all 30 concepts share the same 14-source string**, so provenance is not concept-specific `[V]` |
| `.local/ml-data/khtn8-curriculum-ontology-v2-draft-20260906.json` | JSON, 29,957 B | 43-label ontology (13 candidate units) | Draft | Draft | Partial: label set only |
| `.local/ml-data/khtn8-curriculum-content-v2-draft-20260906.json` | JSON, 8,297 B | Content statements aligned to the ontology | Draft | Draft | Low: superseded by v4 rows |
| `ml/source_register_v1.json` | JSON, 103,171 B | **46** Vietnamese Wikipedia sources, revision-pinned (revid, timestamp, content SHA-256), all `CC BY-SA 4.0` | Wikimedia API, 2026-09-05 | Licensed but **not admitted**: redistribution of derived datasets still pending legal review `[V]` | Reference vocabulary only; no outcome, item, or alignment authority |
| `ml/source_intake.json` | JSON, 4,520 B | Four user-supplied textbooks: Toán 8 tập 1, Toán 8 tập 2, Toán 9 tập 1, Toán 9 tập 2 (all KNTT), page counts, SHA-256, PDF metadata | User-provided files at `/home/ubuntu/Downloads/tmp/` (outside the repo) | `training_rights: UNCONFIRMED`, `training_eligible: false`, `source: user-provided file; not independently authenticated` `[V]` | **Not usable as science content** — these are mathematics books |
| `scripts/verify_lesson_document.py` | Python, 431 lines | Lesson-document gate with a GATE 4 "standards provenance" check | Repo code | Repo-owned | **Weak LO register only**: falls back to six hardcoded codes `KHTN8.YCCĐ.1.1, 1.2, 2.1, 2.2, 2.3, 3.1` when no matrix is supplied (`:215-241`) `[V]` |
| `docs/claude-harness-curriculum-guide.md` | Markdown, 17,477 B | Describes a `01_curriculum_standards_matrix.json` with official YCCĐ codes (e.g. `KHTN8.YCCĐ.2.1`) and four companion files | Authoring guide for a Claude Project | Repo-owned text | **Referenced only** — none of the five named files exists `[V]` |

### 1.2 Item bank, questions, and scoring material

| Path | Type / size | What it contains | Provenance | Rights status | Usable for Web Science |
|---|---|---|---|---|---|
| `data/demo.db` | SQLite, 237,568 B, untracked | **4 questions** (`q1`–`q4`), 6 curriculum nodes, 5 edges, 1 assessment `Kiểm tra nhanh · Tính toán theo phương trình`, 2 classes, 48 `evidence_concepts` rows | Legacy demo seed | Repo-owned synthetic | Yes as a **schema and UX reference**; far too small to be a bank |
| `demo/mvc-v1/results-valid.csv` (+3 variants) | CSV, 11,179–13,176 B, **164 data rows** each | Teacher-scored student results with `outcome_code`, `recorded_answer`, `scoring_source`; Vietnamese and English header variants | Synthetic teacher-reviewed responses | Synthetic | Yes as **import-format fixtures**; not items |
| `demo/quiz_results.csv` | CSV, 1,881 B, 43 rows | Legacy quiz results keyed to `q3`, outcome `MISSED_UNIT_CONVERSION` | Synthetic | Synthetic | Low |
| `data/golden_set.json` | JSON, 869 B | 4 concept-mapping probes, 2 hypothesis guardrails, 3 comment-safety cases | Hand-authored | Repo-owned | Yes as **evaluation seeds** |
| `tests/fixtures/scoring/scoring_benchmark_v1.jsonl` | JSONL, 74 rows | Question + rubric + answer + ground-truth ticks for open-response scoring (chemistry examples, e.g. conservation of mass) | `reviewer: synthetic-teacher-v1` | Synthetic | Yes as a **rubric/scoring benchmark**; 74 rows, not a student bank |
| `.local/scoring-data/scoring-synth-v2/{train,dev,test}.jsonl` | JSONL, 1,259 / 262 / 231 rows | Synthetic scoring-training corpus | Generated | Synthetic | ML only |
| `.local/ml-data/khtn8-curriculum-source-derived-v4-20260906.jsonl` | JSONL, 3,732,894 B, 1,200 rows | Concept-relevance rows: **901 source-derived**, **299 out-of-scope**; 43 labels; **`verified_original_scenarios: 0`, `teacher_review_count: 0`** | Generated from VOER OER + Wikimedia | `DOCUMENTED_LICENSE_BASIS_PENDING_SOURCE_AND_SUBJECT_REVIEW`; `admission: REJECTED_SYNTHETIC_ONLY_AND_REVIEW_PENDING` `[V]` | **No** — classifier training only, and currently rejected |
| `.local/ml-data/khtn8-{voer,wikimedia}-prototypes-v1-20260906.json` | JSON, 94,672 / 155,046 B | 30 concepts with concatenated source excerpts used as retrieval vocabulary | Built from the source cache | `promotion_allowed: false`, `reviewed: false` `[V]` | No — rejected prototypes |
| `evidence/codex-library-20260907-01/` | Evidence bundle, many files | The only observed end-to-end generated-item run: a 109-byte `physics.txt` fixture produced **4 drafts of the same cloze**: "Complete the sentence: Density helps compare ____" | Local extractive generator | Repo-owned fixture | **Evidence of capability, not content**; also shows the duplicate-draft weakness `[V]` |

### 1.3 Textbook extractions

| Path | Type / size | What it contains | Provenance | Rights status | Usable for Web Science |
|---|---|---|---|---|---|
| `.local/book-inspection/book-{1..4}-info.txt` | Text, ~334–468 B each | `pdfinfo` metadata: 141, 124, 144, 126 pages; producers Pdftools / Adobe / Haru; 2024 and 2026 mod dates | Inspection of four user-supplied PDFs | `UNCONFIRMED` | Metadata only |
| `.local/book-inspection/book-{1..4}-p{3,4,5}.txt` | Text, ~1.1–2.2 KB each, 12 files | OCR of three interior pages per book. Content is **Vietnamese mathematics**: algebraic fractions, linear systems, parabolas, textbook front-matter | Tesseract OCR (`vie` + `eng` traineddata in `.local/ocr`) | Same as source PDFs | **No science content**; useful only as proof that the extraction path works on real Vietnamese textbooks |
| `.local/book-inspection/book-{1..4}-{cover,p3,p4,p5}.png` | PNG, 20 files, ~8.5 MB total | Page scans of the same four mathematics books | Rendered from PDF | Same | No |
| `.local/source-cache/20260906/voer-oer-candidate-v{1,2}/` | HTML + TXT, 14 + 6 files | Vietnamese open-educational-resource topic pages (pressure units, air, microbiology, scientific method, cells, electrical measurement, lab biosafety) | `voer.edu.vn` cache | `voer-cc-by-3.0-candidate` (candidate, unconfirmed) `[V]` | Reference vocabulary only; not a syllabus and not items |

**Verified absence** `[V]`: the four source PDFs themselves are **not** in the
repository. `ml/source_intake.json` records their paths as
`/home/ubuntu/Downloads/tmp/...`. Only metadata, three OCR pages per book, and page
images remain.

### 1.4 Phenomenon and media assets

| Path | Type / size | What it contains | Rights | Usable |
|---|---|---|---|---|
| `artifacts/*.png` | PNG, 10 files, 1.8 MB total | Legacy application screenshots (dashboard, comments, import modal) | Repo-owned | UI reference, not content |
| `review/*.png` | PNG, 53 files, 5.4 MB | Screenshots of an unrelated product under review | Unknown provenance | **Do not reuse** |
| `.local/book-inspection/*.png` | PNG, 20 files | Mathematics textbook page scans | Unconfirmed | No |
| `docs/system-design/02-student-assessment-runtime.pdf` | PDF, 93,752 B | Design document export | Repo-owned | Design only |

**Verified absence** `[V]`: **zero** science phenomenon images, zero videos, zero
diagrams, zero observation prompts. `grep` for `phenomenon`, `hiện tượng`, `media`,
`image_url`, `video` across `src/khtn/` returns only MIME-type plumbing, print CSS
`@media`, and a video-transcript ingest path — never content.

### 1.5 Referenced but absent

| Named in the brief or design docs | Status | Where it is named |
|---|---|---|
| Science Dimensions book (student edition) | **Absent** | `MASTER-PROMPT.md:30`, `00-source-brief.md:17-22` |
| `Science Syllabus Dimension 24 25` | **Absent** | `MASTER-PROMPT.md:31` |
| `Book Yến soạn.xlsx` (Singapore book questions) | **Absent**; no `.xlsx` in the repo exceeds 6 KB and all are reporting exports | `MASTER-PROMPT.md:32` |
| Quiz link set | **Absent** | `MASTER-PROMPT.md:30` |
| NotebookLM → Word question exports | **Absent**; no `.docx` in the repo contains question text (12 `.docx` files are feedback reports) | `MASTER-PROMPT.md:28-29` |
| Google Classroom forms and answer keys | **Absent** | `MASTER-PROMPT.md:29` |
| `01_curriculum_standards_matrix.json` + 4 companion files | **Absent** | `docs/claude-harness-curriculum-guide.md:50-57` |
| Lesson curriculum packet (reviewed concepts/edges/claims/outcomes) | **Schema specified, no data**; `lesson_curriculum_packets` is a proposed migration in `specs/002-lesson-plan-generator/data-model.md:38-60` | `specs/002-lesson-plan-generator/data-model.md` |
| Any Singapore curriculum, MOE Singapore syllabus, or Singapore textbook | **Absent**; the only Singapore reference is the filename in the brief | — |

### 1.6 Tracked versus untracked, and why it matters

`[V]` determined with `git ls-files --error-unmatch` per path and `.gitignore`.

| Asset | Git state | Consequence |
|---|---|---|
| `.local/**` — MOET PDF and text, curriculum alignment, ontology, prototypes, book inspection, source caches, scoring and ML datasets | **Ignored** (`.gitignore`: `.local/`) | **The entire curriculum source base is invisible to a clean clone.** Re-running the audit requires the original machine or re-downloading from a mirror whose canonical URL was already 404 |
| `data/demo.db` | **Ignored** (`data/*.db`) | The only seeded item bank disappears on clone; the demo must be regenerated |
| `evidence/**` | Mixed: 3,809 files tracked, later runs local | Most receipts survive; recent ones may not |
| `docs/**` | Tracked (113 files), except `docs/science-web/` | The design package is currently uncommitted |
| `specs/010-science-practice-web/` | **Untracked** | The in-flight spec is local only |
| `ml/source_register_v1.json`, `ml/source_intake.json`, `ml/khtn8-content-source-v1.json` | Tracked | Rights and provenance survive a clone |
| `plan.md`, `feature_list.json`, `docs/mvc/`, `docs/system-design/`, `scripts/` | Tracked | The design and verification record survives |
| `kindergarten-reporting/`, `review/`, `.commandcode/` | Untracked | Separate or incidental work |

**Assessment** `[I]`: the highest-value content asset in the repository is the one
least likely to survive handoff. Before any build starts, the MOET PDF, its extracted
text, the alignment audit, and the rights decision should be committed or placed in a
controlled document store with their hashes. Otherwise the LO/SE derivation cannot be
reproduced or defended.

### 1.7 Out of scope, confirmed

`kindergarten-reporting/` is a separate design pack for bilingual preschool
reporting, synthetic data only, and states it is not a production deployment or
pilot (`kindergarten-reporting/README.md:1-12`) `[V]`. It contains no K–12 science
content. Root files `1.md`–`5.md` and `A.md` are engineering study guides on
networking, BM25 and search internals; `employees.md` is a captured UI
accessibility tree. None is curriculum content.

---

## 2. What the current item and content model already supports

This section describes **implemented** behaviour, with citations. Design documents
are flagged separately because in several places the design is far ahead of the
code.

### 2.1 Curriculum codes and taxonomy

- `curriculum_concepts` stores `(tenant_id, concept_id, name, subject, grade)` with
  grade constrained to 1–12 (`src/khtn/persistence/migrations/023_student_adaptive_assessments.sql:8-12`).
- `curriculum_concept_versions` adds an immutable, retireable version per concept
  with `status IN ('ACTIVE','RETIRED')` and a reviewer (`.../044_boundary_taxonomy_versions.sql:1-14`).
- `curriculum_taxonomy_crosswalks` maps a foreign taxonomy (`source_namespace`,
  `source_concept_id`) onto a concept version, with `PENDING → ACTIVATE/RETIRE`
  review by a curriculum owner (`.../049_boundary_taxonomy_crosswalk.sql:4`,
  `src/khtn/domain/taxonomy_crosswalk.py:52-90`). **This is the join a
  Science-Dimensions-to-domain crosswalk would use.**
- `curriculum_graph_imports` / `curriculum_graph_import_edges` accept staged book
  graph proposals with `relation_type` (`LEARNING_PREREQUISITE`,
  `EQUATION_ASSOCIATION`, `UNKNOWN`), direction confidence, review state, and a
  required `source_ref` carrying `page`, `paragraph`, `region`, or `locator`
  (`src/khtn/domain/book_graph.py:38-60`, `:99-125`). Only owner-accepted,
  high-confidence `LEARNING_PREREQUISITE` edges may enter the prerequisite DAG
  (`:126-131`).

**Assessment** `[I]`: the taxonomy layer is genuinely reusable and is the correct
home for a syllabus/LO crosswalk. What is missing is not machinery but an admitted
Science Dimensions taxonomy and a book edition identity.

### 2.2 Outcomes and success evidence

- `questions.expected_outcome` is free text per item
  (`.../023_student_adaptive_assessments.sql:22-33`). It is not a coded learning
  outcome and has no referential integrity.
- Content snapshots carry a per-question `outcomes` map whose keys are outcome
  codes and whose values must be `{direction, assertion_code}` with the strict
  mapping `UNDERSTANDS→demonstrated`, `DIFFICULTY→not_demonstrated`,
  `NEUTRAL→not_observed` (`src/khtn/domain/content.py:69-77`). This is the closest
  thing to a success-evidence vocabulary in the codebase: a small closed set of
  demonstrated / not-demonstrated / not-observed.
- Scoring resolves a result through `question['outcomes'][payload['outcome_code']]`
  (`src/khtn/domain/results.py:35`), and imports reject unknown outcome codes
  (`src/khtn/domain/imports.py:85-86`).

**Assessment** `[I]`: there is a three-state evidence vocabulary, but no *statement*
of what a student must do to earn `demonstrated`, and no link from that statement
to a syllabus clause. That is the LO/SE gap.

### 2.3 Rubrics

Implemented rubric validation is substantial (`src/khtn/domain/assessment_authoring.py:45-140`):

- at least one criterion; `max_points` between 0.5 and 50; name 3–120 characters;
  description 5–1,000 characters;
- **at least one `benchmark_exemplar` string per criterion** — the system will not
  accept a rubric with no worked example of a passing answer;
- optional `misconception_codes` with an uppercase code pattern, plus a separate
  `misconceptions` list carrying name and deduction guideline;
- `item_type` restricted to `MCQ`, `TRUE_FALSE`, `SHORT_ANSWER`; MCQ requires 2–20
  authored choices; TRUE_FALSE requires a boolean target; the answer key must be a
  member of the choice list;
- a shared `tick_scale`, derived total score, and a persisted criterion schema with
  its own hash (`src/khtn/domain/scoring_contract.py`).

**Assessment** `[I]`: this is a *better* rubric model than most commercial item
banks and is directly reusable for concept-check and phenomenon-explanation items.
It has no field for "scientific statement quality", no CER (claim-evidence-reasoning)
structure, and no unit-aware numeric rubric in the implemented path.

### 2.4 Media

- **Implemented item model: none.** No media column on `questions`, no media in the
  learner view, no media in `web/question_studio.js` or `web/student_exam.js`
  (`grep` returns no `media|image|img` in either).
- **Implemented source model: partial.** Teacher library passages carry a
  `location` JSONB that can be `{paragraph, section}`, `{pdf_page, printed_page}`,
  `{slide}`, `{region, box}` for OCR, or `{start, end, turn}` for video transcripts
  (`src/khtn/library/extraction.py:44-101`,
  `src/khtn/application/library_assessments.py:147-210`). `printed_page` is
  currently always `None`; only PDF page is populated.
- **Design only:** `media_attachments JSONB` on `questions` and a `content_licenses`
  table (`docs/system-design/05-data-models-schemas.md:242-290`), plus image
  extraction with perceptual-hash deduplication
  (`docs/system-design/01-question-authoring-ingestion.md:156`, `:245-246`).

**Assessment** `[I]`: media is the single largest *implemented* gap between the
brief and the system. The design already contains the right shapes; they were never
built.

### 2.5 Item types, difficulty, and the exam matrix

- Implemented: 3 item types (`MCQ`, `TRUE_FALSE`, `SHORT_ANSWER`) with explicit
  renderer, answer schema, grading mode and rubric binding
  (`src/khtn/application/assessment_blueprints.py:20-43`). Grading is
  `EXACT_MATCH` for the first two and `HUMAN_ONLY` for short answer.
- Designed but not implemented: `MCQ_SINGLE`, `MCQ_MULTI`, `NUMERICAL_UNIT`,
  `FILL_BLANK`, `OPEN_ENDED` (`docs/system-design/01-question-authoring-ingestion.md:68-124`).
- Difficulty: `FOUNDATIONAL`, `STANDARD`, `ADVANCED` on the question row.
- **Exam matrix exists.** `assessment_blueprints` stores `cells` JSONB plus a
  `status` of `DRAFT / INCOMPLETE / REVIEWABLE / PUBLISHED`
  (`.../034_remediation_integration.sql:99-121`). A cell is
  `{concept_id, item_type, count}`; selection fills cells from the active bank,
  reports `missing` cells, and publish requires completeness
  (`src/khtn/application/assessment_blueprints.py:154-234`, `:256-300`).
  The UI calls it *ma trận đề* (`web/question_studio.js:176-251`).

**Assessment** `[I]`: the matrix mechanism the brief asks for **already ships**.
Its current axes are concept × item type × count. The brief needs outcome ×
archetype × difficulty × phenomenon. That is an axis extension, not a new subsystem.

### 2.6 The library (source → question) pipeline

This is the most complete content pipeline in the repo:

- **Document metadata** already includes `subject`, `grade`, `course`, **`book`**,
  **`edition`**, `chapter`, `topic`, `tags` (`src/khtn/library/contracts.py:11-23`),
  and the UI exposes every one of them (`web/library.js:8`, `:20-28`).
- **Reading anchors** are selectable: `Selection` carries `page_start`, `page_end`,
  `section`, and up to 100 `passage_ids` (`src/khtn/library/contracts.py:45-58`);
  the UI offers "Từ trang PDF / Đến trang PDF" and per-passage checkboxes, and
  summarises the selection as `trang PDF 12–14 · 8 đoạn` (`web/library.js:28`, `:43`).
- **Extraction** is bounded and hostile-input aware: subprocess with rlimits, 25 MB
  cap, 500-page cap, DOCX zip-bomb and macro checks, `OCR_REQUIRED` failure instead
  of silently dropping scanned pages, 2,000-character passages with stable offsets
  (`src/khtn/library/extraction.py:1-120`).
- **Drafting** is citation-bound. `grounding.generate` produces only cloze items and
  explicitly refuses `TRUE_FALSE`, `APPLY` and `ANALYZE`
  (`src/khtn/library/grounding.py:106-110`). Each draft carries a citation with
  document, version, passage, location and passage hash, and an `additions` field
  that discloses "AI-authored cloze wording and distractors; answer and explanation
  quote the source" (`:140-156`).
- **Review** is a three-step teacher decision: `ACCEPT` source, `REJECT` source,
  `APPROVE` question, with `APPROVE` blocked until source support is verified and
  the mapping accepted (`web/library.js:55`; `src/khtn/library/questions.py:215-223`).
- **Scientific binding** supports `EXACT_EXTRACT`, `REVIEWED_PARAPHRASE`,
  `VERIFIED_CALCULATION`, `SAFETY_PROCEDURE`, each requiring claim IDs, a source
  manifest hash, and optional review receipt (`src/khtn/library/contracts.py:96-108`).

**Assessment** `[I]`: this pipeline is the credible replacement for
NotebookLM → Word → Classroom, but only at recall level. It drafts blanks, not
situational questions. It is also **feature-gated** for external AI by school policy
and daily token budget (`src/khtn/library/questions.py:19-36`).

### 2.7 Publication, provenance and immutability

- Content snapshots are `INTERNAL_DRAFT / PUBLISHED / REVOKED`, validated against an
  **8–12 concept, 10–18 edge** window, and published snapshots require reviewer
  attestation (`src/khtn/domain/content.py:35-45`, `:82-89`).
- Evidence revisions are append-only by database trigger; edits create replacements
  (`.../003_evidence_content.sql:44-47`).
- Rubrics are versioned and pinned per item at blueprint publication
  (`.../034_remediation_integration.sql:123-140`).

### 2.8 What the model does **not** have anywhere

`[V]` No entity, column, enum, validator, seed, or UI control for: learning outcome,
success evidence, syllabus version, phenomenon, phenomenon media, item archetype,
reading anchor on an item, item language, alt text, source rights per item, item
difficulty calibration, or domain (physics/chemistry/biology) taxonomy. Subject is a
free string (`KHTN`, `Toán`); domain is not modelled.

---

## 3. Gap analysis against the brief

Severity: **P0** blocks the brief's core promise; **P1** blocks a credible pilot;
**P2** degrades quality; **P3** polish.

| # | Brief requirement | What exists `[V]` | Gap | Severity |
|---|---|---|---|---|
| G1 | Derive Learning Outcomes and Success Evidence from the syllabus | MOET Grade 8 *Yêu cầu cần đạt* text cached: ≈167 dashed statements containing "được" in the Grade 8 block, of which 21 lines mention experiments and 10 mention phenomena (plain-text count; table columns are flattened, so LO-versus-unit-title attribution is heuristic); `expected_outcome` free text; 3-state evidence vocabulary; 6 hardcoded YCCĐ codes | No syllabus entity, no LO entity, no SE entity, no approval workflow, no import of the MOET table, no Science Dimensions syllabus at all | **P0** |
| G2 | AI-generated situational question matrix | Blueprint matrix with concept × item_type × count, missing-cell reporting, publish gate | No outcome axis, no archetype axis, no difficulty-per-cell, no phenomenon axis, no QC-coverage report by outcome | **P0** |
| G3 | Four question archetypes (concept check, phenomenon recognition, research practice, phenomenon explanation) | Only format and difficulty; the four names appear only in design text (`specs/010-science-practice-web/spec.md:239-240` and the concurrent `docs/science-web/` drafts) | No archetype field, no archetype-specific rubric template, no authoring prompt, no coverage check | **P0** |
| G4 | Phenomenon objects with images and video, observation → prediction → explanation | Video-transcript and OCR-region location model in library; `empirical` and `ICL` attributes in the pedagogy design doc (`docs/pedagogical-recommendation-algorithm.md:54-60`) | No phenomenon entity, no media entity, no alt text, no player, no rights per media, no hotspot/annotation | **P0** |
| G5 | Reading anchors to book pages | Library page-range and passage selection; `source_ref` page/paragraph/region on graph edges | Items carry no anchor; `printed_page` is never populated; no edition identity on items; no "re-read this page" recommendation path | **P1** |
| G6 | Singapore-book adaptation (scan → extract → new question grid) | A working PDF/OCR extraction path, proven on Vietnamese mathematics books | No Singapore book, no Singapore syllabus, no rights, no multi-language curriculum model, no item translation workflow | **P1** |
| G7 | NotebookLM → Word → Classroom migration without re-keying | DOCX extraction exists but only produces **prose passages**; question/option/answer-key segmentation exists only as a design (`docs/system-design/01-question-authoring-ingestion.md:133-258`) | No question-aware DOCX parser, no Google Classroom/Forms importer, no answer-key reconciliation | **P1** |
| G8 | Same bank organised by book/syllabus **and** by domain/grade | Concept has subject + grade; crosswalk table exists | No domain taxonomy, no item-level book link, no dual navigation over one item set | **P1** |
| G9 | Practice → personalised advice (re-read, extend, ask with a photo) | Evidence, mastery candidates, pedagogical recommendation engine, photo import for OMR only | No reading-anchor recommendation, no "extend" content path, no student photo-question flow, no image understanding | **P1** |
| G10 | Facts → concepts → phenomena → understanding | Concept graph with typed prerequisite edges; lesson-level 5-fold binding design (`docs/system-algorithm-and-training-explanation.md:253-280`) | No fact layer, no phenomenon layer, no binding from an item to a phenomenon | **P2** |
| G11 | Scientific statement-making and question-asking from phenomena | `SHORT_ANSWER` with benchmark exemplars and misconception codes | No CER or statement-quality rubric template; no unscored question-formulation item type | **P2** |
| G12 | Bilingual / multi-curriculum content | Library supports `vi` and `en` generation (`src/khtn/library/contracts.py:60-70`); questions carry no language field | No item language, no translation provenance, no parallel-form equivalence check | **P2** |

### 3.1 On the "syllabus" question specifically

The brief assumes a `Science Syllabus Dimension 24 25` exists and can be decomposed.
`[V]` It is not in the repository and nothing in the repository records its
publisher, version, page count, or rights.

Two paths follow `[I]`:

1. **Science Dimensions path** — needs the actual syllabus document, its edition, and
   a rights position before LO extraction is lawful or reproducible. Nothing can be
   built from the repository alone except the extraction machinery.
2. **MOET path** — a real Grade 8 outcome table already exists locally with 41 units
   mapped to printed pages. If the pilot can be a Vietnamese KHTN pilot rather than a
   Science Dimensions pilot, LO/SE derivation can start immediately from verified
   text. This is the only path where content work is unblocked today.

The product decision is therefore not "how do we parse the syllabus" but "which
syllabus do we have the right to use". That decision is not made anywhere in the
current design package.

---

## 4. Content-operations assessment

### 4.1 How much content exists

| Category | Count `[V]` | Usable as Web Science content |
|---|---|---|
| Legacy demo questions | 4 | Schema reference only |
| Curriculum nodes in demo | 6 | Yes, as a starter taxonomy |
| Published Postgres items in repo | 0 | — |
| Official Grade 8 units mapped (MOET) | 41 | Yes, as unit skeleton |
| Draft ontology labels | 43 labels across 13 candidate units | Partial |
| Concept catalog entries | 30, all `objective_fit: partial` | Partial |
| Scoring benchmark rows | 74 | Rubric benchmark only |
| Synthetic concept-relevance rows | 1,200 (901 derived + 299 OOS) | No — rejected for admission |
| Generated cloze drafts ever observed | 4, all duplicates of one sentence | No |
| Science phenomenon objects | 0 | — |
| Science images or videos | 0 | — |
| Learning outcomes with codes | 6 hardcoded YCCĐ strings | No — unverified |
| Syllabus documents | 0 for Science Dimensions; 1 cached MOET PDF | MOET only |

### 4.2 Quality controls that exist

**Implemented and enforced** `[V]`:

1. Rubric shape: criterion count, point range, exemplar required, misconception code
   pattern, answer key membership (`assessment_authoring.py:45-140`).
2. Content snapshot shape: 8–12 concepts, 10–18 edges, acyclic graph, template
   purpose/duration/rights required, per-item answer key and rubric version required
   (`content.py:31-77`).
3. Blueprint completeness: `INCOMPLETE` when any cell is under-filled; `PUBLISHED`
   only via an explicit publish action (`assessment_blueprints.py:214-234`, `:300`).
4. Library grounding: citation integrity, source-support verification, and refuse
   generation when the selected text is insufficient (`grounding.py:32-104`, `:106-157`).
5. Teacher review: `ACCEPT` / `REJECT` / `APPROVE` with approval blocked until source
   support and mapping are both accepted (`questions.py:215-223`).
6. Immutability: append-only evidence and rubric versions; pinned rubric per item.
7. Rights registers and admission gates: `ml/source_register_v1.json`,
   `ml/source_intake.json`, manifests with `rights_status` and `admission`.
8. Spec-authoring discipline: obligation/scenario/control gates
   (`docs/standards/authoring-pipeline.md`), which is process quality, not content quality.

**Designed but not implemented** `[V]`: seven ingestion gates G1–G7 including
duplicate detection and answer-leakage checks
(`docs/system-design/01-question-authoring-ingestion.md:379-401`); distractor
misconception metadata (`:124-131`); perceptual-hash figure deduplication (`:245-246`);
OMML→LaTeX conversion (`:162-195`).

**Absent entirely** `[V]`: item-level curriculum-alignment verification, scientific
entailment check, reading-level check, alt-text check, archetype validity check,
difficulty calibration from response data, and bank-level duplicate stem detection.

### 4.3 What a teacher must do per item

`[I]` based on the implemented workflow and the fields the validators demand:

| Step | Concept-check MCQ | Phenomenon explanation (short answer) |
|---|---|---|
| Choose or confirm the outcome and success evidence | 2 min | 3 min |
| Write or edit the stem in Vietnamese | 3 min | 6 min |
| Author choices and mark the key; add distractor misconceptions | 5 min | n/a |
| Write 1–3 rubric criteria, each with a benchmark exemplar | 4 min | 10 min |
| Attach the phenomenon or reading anchor and its rights note | 1 min | 4 min |
| Verify science accuracy against the source | 3 min | 6 min |
| **Total** | **≈18 min** | **≈29 min** |

`[A]` These are estimates, not measurements. No timing study exists in the repo; the
demo rehearsal explicitly says time savings are unsupported
(`docs/implementation/demo-rehearsal.md:97`).

### 4.4 Where AI can and cannot reduce work

**Can reduce, with review** `[I]`:
- drafting stems, plausible distractors, and misconception codes;
- extracting candidate LO statements from a syllabus table and proposing codes;
- proposing rubric criteria and benchmark exemplars from a model answer;
- proposing the phenomenon that best illustrates an outcome;
- translating an existing item to a second language;
- flagging cells of the matrix that have no items;
- cloze generation from an admitted source passage (already implemented).

**Cannot reduce, and must not be represented as solved** `[I]`:
- **rights clearance** — no model can grant a licence;
- **scientific entailment** — the only implemented grounding check is exact-substring
  citation; the code itself says citation integrity is not semantic support
  (`src/khtn/library/grounding.py:338`);
- **official code assignment** — the six YCCĐ codes are unverified, and the code
  fallback silently accepts them (`scripts/verify_lesson_document.py:223-229`);
- **difficulty calibration** — requires response data the product does not have;
- **phenomenon image selection** — requires subject judgement and rights;
- **assessment validity** — no study exists; the repo forbids the claim
  (`docs/mvc/01-current-state-review.md:74`,
  `specs/003-system-correctness-performance/performance-and-evaluation.md:43`).

### 4.5 Throughput arithmetic

`[I]` Using the repo's own scope unit of 41 official Grade 8 units:

- 41 units × 4 archetypes × 6 items = **984 items** for one grade and one subject.
- At 18–29 minutes of teacher time per item: **295–475 hours**.
- At 4 archetypes × 3 items × 41 units = 492 items: **148–238 hours**.
- A single 6-item, 1-phenomenon pilot slice: **2–3 hours** of teacher time.

This is why the pilot slices in §7 are deliberately one unit deep, not one grade wide.

---

## 5. Rights and provenance risks

Nothing here is legal advice. The point is to state what the repository can and
cannot support as a claim.

### 5.1 Science Dimensions

`[V]` Not present in the repository; no licence, permission letter, purchase record,
or publisher terms anywhere. `[I]` Science Dimensions is published as a commercial
basal science program (external knowledge, not verifiable from this repository). Its
student text, images, figures, and item bank are protected expression.

**Cannot be redistributed without permission**: the book text; page scans; figures
and photographs; the NotebookLM Word export in so far as it reproduces book wording;
any item whose stem is a close paraphrase of a book item; any image extracted from
the book. **Can be stored** `[I]`: bibliographic metadata, edition identifiers, page
pointers, and — with care — short outcome statements used for internal alignment,
which is the position the repository already takes
(`plan.md:120-135`, `docs/system-design/01-question-authoring-ingestion.md:413-424`).

### 5.2 Singapore book (`Book Yến soạn.xlsx`)

`[V]` The file does not exist; the publisher, title, edition and licence are unknown;
"Singapore book" is not an identifiable work. `[I]` Scanning a book, extracting its
text, and using AI to generate a "new question grid" is reproduction plus derivative
work. This is the **highest** rights risk in the brief because it proposes
systematic extraction at scale from an unidentified work.

**Cannot be done without permission**: scanning, OCR, indexing, AI ingestion, and
derivative question generation. The repository's own rule already forbids it:
*"Publisher-licensed excerpts, when present, are stored with an expiry and are
excluded from any training or calibration dataset unless the licence says
otherwise"* (`docs/system-design/01-question-authoring-ingestion.md:421-424`).

### 5.3 Vietnamese mathematics textbooks (what is actually in the repo)

`[V]` Four user-supplied PDFs, `training_rights: UNCONFIRMED`,
`training_eligible: false`, `allowed_current_use: User-authorized local experimental
processing; not rights-verified for accepted model or production release`
(`ml/source_intake.json`). The repo also notes that permission for classroom use is
not a commercial AI-ingestion licence (`plan.md:43`).

**Risk** `[I]`: these are the only real textbook scans in the repository, they are
mathematics not science, and they are already restricted. They must not become
"the book" in any demo.

### 5.4 MOET curriculum

`[V]` The PDF came from a school mirror, and the audit record sets
`license: UNVERIFIED_IN_SOURCE_MIRROR`, `redistribution_allowed: false`. A second
register entry records that the MOET canonical URL was a 404 at retrieval time
(`ml/source_register_v1.json:authoritative_curriculum_reference`).

**Risk** `[I]`: redistributing the PDF is unsafe; quoting outcome statements with
attribution for internal alignment is a different and much smaller act. A public
product that displays MOET outcome text verbatim should obtain the official
consolidated document and a legal read before launch.

### 5.5 NotebookLM outputs

`[V]` No NotebookLM artefact exists. `[I]` Provenance is opaque: the model consumed
a copyrighted book, and the export may reproduce or closely paraphrase it. Google's
terms govern the tool, not the underlying work. A Word file produced this way
**cannot be treated as licensed content**, and its rights status cannot be
reconstructed after the fact.

### 5.6 Google Classroom forms

`[V]` None exist. `[I]` Two separate issues: (a) stems and answer keys derived from a
book inherit the book's rights; (b) student responses and identities fall under the
school's Google Workspace for Education agreement and the school's own data
processing terms, not under the product's. Importing forms also imports personal
data unless responses are stripped first.

### 5.7 Wikimedia and VOER

`[V]` 46 pages are CC BY-SA 4.0 with revision IDs and content hashes; VOER pages are
`voer-cc-by-3.0-candidate` (unconfirmed). Both are currently excluded from serving
and training: the 39-excerpt Wikimedia batch is rejected for empty rights and
reviewer registries (`ml/data_card.md:50-52`).

**Risk** `[I]`: CC BY-SA is usable *with* attribution and share-alike, but
share-alike can reach derived datasets and possibly model outputs. This is why the
repo's conservative refusal is the right default.

### 5.8 Clear statement of the redistribution boundary

Without a written permission or licence, the following **cannot** be redistributed
or published: Science Dimensions book text, figures, and photographs; any Science
Dimensions item or close paraphrase; the Singapore book in any extracted form; the
NotebookLM Word exports; Google Classroom forms containing book-derived stems;
the four Vietnamese mathematics PDFs; the MOET PDF as a file. The repository can
safely hold: metadata, page pointers, short attributed quotations for internal
review, original items written by the teacher, and CC-licensed media with
attribution.

---

## 6. Recommended minimum schema extensions

Expressed as concepts, not code. Each extension is the smallest addition that closes
a P0 or P1 gap in §3. The recommendation is deliberately **six new concepts and
four new links**, not a redesign.

### 6.1 New concepts

1. **SyllabusVersion** — one identified, dated, rights-bearing curriculum document
   (publisher, title, edition, effective school year, source file hash, rights
   record, approval state). Everything downstream points at a version, so an
   outcome can never be orphaned from the document that authorised it. Without this,
   "derive LO from the syllabus" is not reproducible.

2. **LearningOutcome** — a coded statement owned by a SyllabusVersion: code,
   verb-led statement, unit, grade, subject, cognitive demand, and a source locator
   (page and paragraph). Two states only: `DRAFT` and `APPROVED`; approval by a
   named curriculum owner. Must be able to exist without any item.

3. **SuccessEvidence** — the observable performance that counts as meeting one
   LearningOutcome: task condition, what the student produces, the criterion, and at
   least one exemplar. This is the field that turns an outcome into something
   markable, and it maps onto the existing three-state evidence vocabulary
   (`demonstrated / not_demonstrated / not_observed`).

4. **Phenomenon** — a named, observable event used to teach one or more concepts:
   title, domain, observation prompt, the misconception it is chosen to confront, and
   the outcomes it can serve. The repository's pedagogy design already assumes this
   object exists (`empirical` flag, observation stage), but never models it.

5. **PhenomenonMedia** — one image or video attached to a Phenomenon: kind, storage
   reference, attribution, licence, alt text, and an optional annotation (crop,
   hotspot, timestamp range). The library's existing `location` shapes
   (`region`, `start/end`) are the right precedent.

6. **RightsRecord** — one record per source document, media asset, and AI generation
   run: licence or permission reference, expiry, whether derivatives are allowed,
   and whether redistribution is allowed. The repo already has this concept in
   manifests; it needs to be an entity that items and media can point at, so a
   takedown can reach every derived artefact — exactly the requirement stated in
   `docs/system-design/01-question-authoring-ingestion.md:413-424`.

### 6.2 New links

7. **Item → LearningOutcome** (required before publish; an item with no approved
   outcome cannot be published, mirroring the existing "no concept, no rubric, no
   answer key" rule).

8. **Item → Phenomenon** with a role (`CONTEXT`, `PROMPT`, `ANSWER_TARGET`), so the
   same phenomenon can drive a recognition item, an explanation item and a
   research-practice item without duplication.

9. **Item → ReadingAnchor** (book edition, printed page, PDF page, section, optional
   passage), reusing the library's page/passage model and `book_graph`'s
   `source_ref`. This is what makes "revisit the content by reading the book"
   implementable without storing book text.

10. **Item → Archetype** (exactly one of the four) plus zero or more skill tags.
    Archetype is pedagogy, not format: a concept check and a phenomenon explanation
    can both be `SHORT_ANSWER`.

### 6.3 Fields to add to existing concepts

`[I]` — small, high-leverage:

- on the item: `language`, `cognitive_demand` separate from `difficulty`, and a
  `rights_record` reference;
- on the blueprint cell: `outcome_id`, `archetype`, `difficulty`, optional
  `phenomenon_id`, in addition to the existing concept/type/count;
- on the concept: `domain` (physics, chemistry, biology, earth/space) and
  `empirical` flag, both of which the pedagogy design already assumes;
- on media: `alt_text` as a required field, not optional.

### 6.4 Explicitly not recommended now

`[I]` Do not build: a fact-level entity separate from concepts until a pilot shows it
is needed; a CER-specific item type before a CER rubric template is validated;
automated scientific entailment; difficulty calibration; a translation memory. Each
adds schema surface without proving the loop.

---

## 7. Three pilot content slices

Each slice is chosen to prove one claim with the least authoring. All three reuse
existing machinery. Effort figures are `[I]`/`[A]`, not measured.

### Slice A — One unit, four archetypes, one matrix

**Claim proved**: LO/SE derivation → archetype matrix → practice → evidence works
end to end on a unit the system already knows.

- **Unit**: MOET Grade 8 chemistry, "Phương trình hoá học" and "Tính toán theo
  phương trình hoá học" — the exact unit already present in `data/demo.db` and the
  one the demo assessment uses.
- **Outcomes**: 4–6 LO statements taken verbatim from the cached MOET Grade 8 table
  (printed pp. 43–44), coded, and approved by the teacher. Success evidence written
  as "student can …", each with one exemplar. Verbatim use is for the internal pilot
  only; public display depends on the paraphrase decision in §8.
- **Items**: 12 — 3 per archetype. Concept checks reuse the existing MCQ and
  TRUE_FALSE rubric path. Phenomenon recognition and explanation use `SHORT_ANSWER`
  with benchmark exemplars. Research-practice items ask what to measure and what the
  data would show; they score on rubric criteria, not on a numeric key.
- **Phenomenon**: one, optional, using a teacher-owned photograph of a reaction or a
  CC0 image. No video.
- **Matrix**: one blueprint with cells `outcome × archetype × difficulty`, reporting
  uncovered cells.
- **Effort**: `[A]` 4–6 hours of teacher time; no new engineering beyond the schema
  extensions. The demo unit already supplies the concept nodes and one worked stem,
  which is why it is cheaper than the per-item estimate in §4.3 suggests.
- **Why this one first**: it needs zero new content sourcing and zero rights
  negotiation, proves the matrix and the archetypes, and produces the first real
  evidence rows.

### Slice B — One phenomenon vertical

**Claim proved**: a phenomenon with media can scaffold observation, prediction,
explanation and question-asking, and can be scored without a new item engine.

- **Phenomenon**: one Grade 8 phenomenon with a strong misconception, e.g. thermal
  expansion of a metal ball and ring, or mass conservation in a closed vessel. Both
  are named in the MOET table and need no book text.
- **Media**: one still image, teacher-owned or CC0, with alt text and attribution.
  No video in the pilot.
- **Items**: 8 — 2 recognition, 3 explanation (CER-style criteria inside the existing
  rubric), 2 research-practice (what to measure, what would falsify), 1 unscored
  "write a question you would ask about this".
- **Scoring**: existing `SHORT_ANSWER` rubric with three criteria (claim, evidence,
  reasoning) and one exemplar each. No new item type.
- **Effort**: `[A]` 3–5 hours, dominated by writing exemplars.
- **Why**: it is the only slice that tests the brief's central pedagogical claim —
  facts → concepts → phenomena → understanding — and it does so with the smallest
  possible media footprint.

### Slice C — Dual-audience replay of A+B

**Claim proved**: the same items serve a book-following class and an open
domain/grade learner with no duplicated content.

- **Content**: exactly the 20 items from A and B. **No new authoring.**
- **Book-following view**: each item carries a reading anchor to the MOET page or the
  teacher's own notes; the class is assigned a unit in syllabus order; results roll up
  by outcome.
- **Open view**: the same items are browsed by domain (chemistry), grade (8) and
  archetype; no book reference is shown; the learner self-selects.
- **Measurement**: verify that both views resolve to the same item IDs and the same
  evidence records.
- **Effort**: `[A]` 1–2 hours, almost entirely configuration and copy.
- **Why last**: it is the cheapest slice and the most persuasive demo, but it is only
  meaningful once A and B exist.

### 7.1 What the three slices deliberately exclude

Science Dimensions content, the Singapore book, NotebookLM exports, Classroom forms,
video, OCR of student work, photo-based question asking, and any grade other than 8.
Each is a later slice with its own rights and engineering dependency.

---

## 8. Open questions for the design owner

1. **Which syllabus is authoritative for the pilot** — Science Dimensions (needs the
   document and a rights position) or MOET Grade 8 (available today)? The current
   design package does not decide, and every LO/SE requirement is blocked on it.
2. **Is the Singapore book a real, identified work** with a publisher and a licence,
   or a personal compilation? The answer changes the entire Direction 1 roadmap.
3. **Who is the curriculum owner** who approves outcomes and success evidence? The
   repo has a `lead`/`administrator` role but no named curriculum authority
   (`src/khtn/domain/taxonomy_crosswalk.py:16-21`).
4. **May MOET outcome statements be displayed verbatim** in a public product, or must
   they be paraphrased? This affects both the schema (`statement` vs `paraphrase`)
   and the rights record.
5. **Is a 6-item-per-archetype unit enough** to claim a usable bank, or does the pilot
   need 10? This sets the authoring budget in §4.5.

---

## Appendix A — Verification log

Commands that produced the counts in this report. All were read-only.

| Claim | Method |
|---|---|
| No Science Dimensions / Yến / syllabus file | `find . -iname '*dimension*' -o -iname '*syllabus*' -o -iname '*yen*'` → only `docs/science-web`; `grep -ril "Yến soạn"` → only the brief |
| 4 demo questions, 6 nodes | `sqlite3 data/demo.db` counts over `questions`, `curriculum_nodes`, `prerequisite_edges`, `assessments`, `classes` |
| 41 official units | `python3` count of `official_units` in `khtn8-curriculum-alignment-v1-20260906.json` |
| Grade 8 outcome bullets | Split `moet-khtn8-program-v1.txt` at `LỚP 8` (line 1045) and `LỚP 9` (line 1467); counted 185 dashed items, 167 containing `được`, 21 lines containing `thí nghiệm`, 10 containing `hiện tượng` |
| 46 CC BY-SA sources | `len(source_register_v1.json["sources"])`; all licences counted |
| 1,200 synthetic rows | `manifest.rows`; `901 + 299` |
| 74 scoring rows | `wc -l tests/fixtures/scoring/scoring_benchmark_v1.jsonl` |
| 164 result rows | `wc -l demo/mvc-v1/results-valid.csv` → 165 lines including header |
| 3 implemented item types | `ITEM_TYPE_CONTRACTS` in `assessment_blueprints.py:20-43`; validator at `assessment_authoring.py:88` |
| No media on items | `grep -n -e media -e image -e img web/student_exam.js web/question_studio.html` → no matches |
| 6 hardcoded YCCĐ codes | `scripts/verify_lesson_document.py:223-229` |
| Books are mathematics | OCR text of `book-{1..4}-p3..p5.txt`; `ml/source_intake.json` filenames |
| Rights refusals | `ml/source_intake.json`, manifests, `ml/data_card.md:50-52`, `plan.md:120-135` |
| Tracked vs untracked | `git ls-files --error-unmatch` per asset; `.gitignore` lines `evidence`, `.local/`, `data/*.db` |

## Appendix B — Files most worth re-reading before building

1. `src/khtn/library/contracts.py` — metadata, selection, generation settings; the
   shape a syllabus/item importer should imitate.
2. `src/khtn/application/assessment_blueprints.py` — the existing matrix; extend its
   cell, do not replace it.
3. `src/khtn/domain/content.py` — the 8–12 concept window that will constrain any
   curriculum import.
4. `src/khtn/domain/assessment_authoring.py` — the rubric validator every new
   archetype must satisfy.
5. `.local/ml-data/khtn8-curriculum-alignment-v1-20260906.json` — the only page-mapped
   curriculum inventory in the repository.
6. `docs/system-design/01-question-authoring-ingestion.md` §2, §6, §8 — the item
   taxonomy, the seven gates, and the copyright position.
7. `plan.md` §2.6 — the existing intellectual-property correction and the list of
   content the product may safely begin with.
