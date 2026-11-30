# CONTENT PIPELINE — Web Science

**Status**: Draft; gauntlet complete
**Owner**: Content lead + curriculum owner
**Principle**: no item reaches a learner without provenance, validation, a named
reviewer, and a rights decision.

---

## 1. Pipeline overview

```mermaid
flowchart LR
  A[Source intake] --> B[Rights record]
  B --> C{Cleared for path?}
  C -->|no| D[Internal-only or reject]
  C -->|yes| E[Parse / extract]
  E --> F[Candidates with source spans]
  F --> G[Validators]
  G -->|block| H[Fix queue]
  G -->|pass or warn| I[Reviewer queue]
  I -->|changes| H
  I -->|approve| J[Published item version]
  J --> K[Search and concept index]
  J --> L[Class Path availability]
  J --> M[Open Path if public-cleared]
  J --> N[Retire / supersede]
```

**Caption**: The pipeline is a sequence of gates, not a single upload. A source can
be internal-only without blocking the class pilot; it cannot be public without a
rights record.

---

## 2. Source classes

| Class | Examples in the current corpus | Parser | Default visibility |
|---|---|---|---|
| Quiz documents | 33 Google Docs exported as DOCX (`G1U1` … `G5U7`) | Question-aware DOCX | Internal |
| Lesson plans | 149+ DOCX in the Drive folders | Prose + headings | Internal |
| Unit books | 115 PDFs (grade unit books, teacher guides) | PDF text + page anchors | Internal |
| Syllabus | 6 XLSX workbooks (Grades 1–5; Grade 5 has a duplicate copy) | Sheet/column mapper | Internal |
| Singapore index | `book-yen-soan.xlsx` (book/page map, Quizizz) | Index mapper | Internal |
| Worksheets and keys | DOCX answer keys and revision sheets | Question-aware DOCX | Internal |
| Scans | Any OCR path | OCR + human verification | Internal |

The first release does **not** publish any of these files. It extracts candidates
for internal use, with a rights decision per source. Public visibility requires a
separate clearance, which no current file has.

---

## 3. Rights gate

### 3.1 Rights record

Every source document carries:

- `rights_status`: `unverified`, `internal-only`, `cleared`, `revoked`.
- `basis`: licence, permission letter, public licence, or internal-use decision.
- `territory`, `valid_from`, `valid_to`.
- `evidence_url` or a stored letter.
- `decided_by`, `decided_at`.

Default is `unverified`, which permits **no learner-facing use**. A class pilot
requires a written `internal-only` decision with a basis; a public item requires
`cleared` and a reviewer decision.

### 3.2 What can be public

| Asset | Internal design evaluation | Learner-facing or public |
|---|---|---|
| HMH Science Dimensions text/figures | No learner-facing use until counsel confirms a basis; design review only | No, without a written licence |
| NotebookLM-derived questions | No learner-facing use; the output is derivative of the source | No |
| Singapore book scans | No, until publisher and rights are identified | No |
| Teacher-authored lesson plans | Yes, with teacher consent and a recorded decision | Only with a release |
| MOET curriculum outcome text | Reference with attribution | Check the official document and counsel |
| Open-licensed images/diagrams | Yes, with attribution | Yes, if the licence allows |
| AI-generated original text | Yes, as a draft, if it does not paraphrase the source | Yes, after review and a provenance record |

The pipeline never treats "AI-generated" as a rights cure. A question derived from
a copyrighted stem remains derivative. The default for every source is
`unverified`; `internal-only` is a visibility decision, not a legal right.

---

## 4. Parse and extract

### 4.1 DOCX question parser

1. Read paragraphs and tables in document order.
2. Detect question boundaries by numbering (`1.`, `Câu 1`, `Q1`), blank-line
   separation, and option markers (`A.`, `B.`, `a)`, `-`).
3. Detect the answer key section by heading (`Answer Key`, `Đáp án`) or inline
   markers (`Answer: B`, `Đáp án: B`).
4. Extract images with their position; mark alt text as missing until authored.
5. Preserve source span: paragraph index range, heading, and page if available.
6. Emit a candidate for each question; ambiguous boundaries become
   `needs_fix`, not a silent merge.

The 33 DOCX exports in the current corpus contain no answer-key section: all 1,640
items are emitted with `answer_key_absent` and fail V3. The key must come from the
Google Form export, or a reviewer must author and confirm a proposed key. The
parser must never infer a key from the distractor order.

### 4.2 XLSX grid

Support two modes:

- **Template mode**: fixed columns (`grade`, `unit`, `outcome_code`, `stem`,
  `option_a`…`option_d`, `answer`, `archetype`, `difficulty`, `concept_codes`,
  `source_ref`).
- **Mapping mode**: detect the teacher's columns, show a mapping UI, validate before
  import.

Every row is independent. A malformed row does not fail the batch; it enters the
fix queue with the row number and field.

### 4.3 Google Forms

Two supported exports:

1. CSV of questions and answers from the form editor.
2. Apps Script JSON with items, options, points, and correct answers.

The parser never imports responses or learner identities. If a file contains
responses, the import is rejected and the operator must export the form structure
only.

### 4.4 Scan and OCR

1. Rights check before OCR.
2. 300 dpi render, Vietnamese language model, layout blocks.
3. Question segmentation and human verification.
4. Every OCR item carries `ocr_confidence` and requires a reviewer to confirm the
   stem and key.

OCR is a last resort for content the team has the right to use. It is not a way to
launder a copyrighted book into the public bank.

---

## 5. Learning outcomes and success evidence

### 5.1 Extraction

From a syllabus version:

1. Identify the outcome table (`Nội dung`, `Yêu cầu cần đạt`, `Learning Outcome`,
   `Success Criteria`).
2. Extract each row with a source reference.
3. Normalize to an observable verb + content + criterion. Do not change the
   meaning; if the source is vague, keep the source text and flag `needs_clarify`.
4. Propose a code only if the syllabus has one. Never invent an official code.
5. Require curriculum-owner approval before the outcome enters a blueprint.

### 5.2 Success evidence

A success evidence statement must be observable:

- "Given three organisms, the learner classifies each as amphibian or not and
  justifies the choice with two defining attributes."
- Not: "Understands amphibians."

Each evidence statement links to at least one item archetype and one scoring
method. An outcome with no evidence cannot be used in a blueprint.

### 5.3 Two programs

The model supports multiple programs. The current corpus supplies:

- Science Dimensions unit books, quiz stems, lesson plans, and syllabi for
  Grades 1–5.
- A MOET KHTN Grade 8 reference in the local cache (not in this corpus).

The pilot is **Science Dimensions Grade 4, Unit 5: Animal Structure and Function**.
Grade 4 has eight units and 429 extracted stems, so the pilot can extend unit by
unit without changing grade. It does not mix outcomes from different programs into
one blueprint without a crosswalk.

The extraction is not a finished curriculum. All 1,640 stems lack answer keys, and
546 extracted outcome rows contain one success criterion. The pilot must author
keys and success evidence and pass review before a blueprint is called ready.

---

## 6. Blueprint

### 6.1 Axes

| Axis | Values | Source |
|---|---|---|
| Outcome | Approved LO codes | Syllabus |
| Archetype | Concept check, phenomenon recognition, research practice, phenomenon explanation | Item model |
| Difficulty | Foundational, standard, advanced | Reviewer prior, later calibration |
| Phenomenon | Anchor phenomenon ids | Phenomenon library |
| Item type | Single, multi, true/false, CER, investigation, hotspot, etc. | Item model |

Demand per cell defaults to 2 items. A cell with no phenomenon or no verified
anchor is a gap; the generator must not fill it with a generic item.

### 6.2 Coverage report

- Cells fully covered, partially covered, uncovered.
- Items per outcome and archetype.
- Reading-anchor coverage for weak concepts.
- Public-clearance coverage.
- Duplicate risk.

The report is shown before generation and after review. A blueprint with coverage
below 0.80 cannot be published as a complete unit; it can be published as a
partial pilot with the gap disclosed.

---

## 7. AI generation

### 7.1 Inputs

The generator receives:

- Approved outcome and success evidence (not raw syllabus text).
- Grade band and language.
- Archetype and item type.
- Anchor phenomenon with observable and mechanism.
- One verified reading anchor.
- Constraints: 3–5 options, one key, distractor rationales, no personal data, no
  copyrighted text beyond a short quotation.

### 7.2 Output schema

Strict JSON, validated before storage:

```json
{
  "stem": "...",
  "item_type": "single_choice",
  "archetype": "PHENOMENON_EXPLANATION",
  "options": [{"label": "A", "text": "...", "is_correct": false, "misconception": "..."}],
  "answer_key": ["B"],
  "explanation": "...",
  "rubric": [{"criterion": "claim", "max_points": 1, "exemplar": "..."}],
  "reading_anchor": {"page_start": 42, "page_end": 43},
  "source_refs": ["..."],
  "warnings": []
}
```

### 7.3 Validators

| Rule | Blocking | Action |
|---|---|---|
| Answer key solvable from the stem | yes | reject |
| Distractor rationale present | yes for MCQ | reject |
| Concept/outcome mapping present | yes | reject |
| Duplicate stem or option set | yes | reject |
| Reading level within ±1 grade | warn | reviewer |
| Phenomenon match | warn | reviewer |
| Alt text for media | yes for public | reject |
| Rights status | yes for public | reject |
| Personal data or unsafe content | yes | reject |
| Bias or stereotype | warn | reviewer |
| Scientific accuracy | yes | reviewer must verify against source |

A model cannot mark its own item accurate. The reviewer is the authority. For
objective items where the type permits, a deterministic solver recomputes the key
from the stem (numeric, symbolic, unit, set, or order); a disagreement blocks the
item. For prose, a second model may flag a concern but cannot approve; the reviewer
records the final decision.

### 7.4 Prompt-injection and leakage

- Source text is data, not instructions; it is delimited and never concatenated as
  a system prompt.
- Learner text is not used in authoring prompts.
- The model never receives answer keys for items it is asked to solve from the
  student side.
- Generation is capped per tenant per day; a budget exhaustion stops generation
  but not review.

---

## 8. Phenomenon authoring

A phenomenon card requires:

- `title` and one-sentence `observable`.
- `mechanism` (2–4 sentences) hidden until the explain step.
- 2–4 `concepts` with weights.
- 2–4 `misconceptions`.
- Media: image/video/data table, alt text, caption, transcript for video, and a
  rights record.
- Prompts: observe, wonder, explain, transfer.
- At least one item that uses it as an anchor and one that uses it for transfer.

A media asset without an observation purpose is rejected. A phenomenon without a
mechanism is a topic, not a phenomenon.

---

## 9. Reading anchors

An anchor requires:

- Source document and edition.
- Verified page start/end (printed page, not PDF page, when possible).
- Concept coverage and prerequisite coverage.
- A reviewer who opened the source and confirmed the range.
- A rights status that permits the learner to access the page.

An anchor is not a citation in a bibliography; it is a specific place a learner can
read in under ten minutes. If no verified anchor exists, the advice engine returns
a concept card and says so.

---

## 10. Rubrics

### 10.1 Explanation (CER)

| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| Claim | absent | partial or vague | clear and answers the question |
| Evidence | none | irrelevant or single datum | relevant, sufficient, and cited |
| Reasoning | none | names a concept without linking | links concept to evidence and phenomenon |
| Precision | wrong or missing units/terms | minor imprecision | correct terms, units, and scope |

### 10.2 Investigation design

| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| Question | not testable | testable but vague | testable and specific |
| Variable | none | one variable named | independent, dependent, controlled |
| Measurement | none | instrument named | instrument, unit, and procedure |
| Data | none | table outline | table with repeated trials |
| Inference | none | conclusion unrelated | conclusion tied to data and limitation |

### 10.3 Question quality

Five dimensions (observable, testable, explanatory, precise, answerable), each 1–4,
used for coaching only. Never a grade.

### 10.4 Rubric rules

- Every criterion has a benchmark exemplar.
- Misconception codes are optional but recommended.
- A rubric version is immutable once used.
- A reviewer cannot change a criterion after a response is scored without a new
  version and a re-score.

---

## 11. Review workflow

| Role | Can do | Cannot do |
|---|---|---|
| Extractor | Upload, parse, fix format | Approve content |
| Reviewer | Approve/reject a candidate, edit wording, set archetype | Change rights status |
| Curriculum owner | Approve LO/SE, blueprint, retire a unit | Publish without a reviewer |
| Rights owner | Set rights status, revoke | Change science content |
| Admin | Manage access | Override a review decision silently |

Review SLA target `[target]`: 48 hours for a blocking fix, 5 working days for a new
unit. The queue shows age and owner. A reviewer sees the source span, the answer
key, the concept/outcome mapping, the rights status, and the duplicate check in one
screen.

### 11.1 Review decisions

- `approve`: publish the version with the reviewer's name and timestamp.
- `changes_requested`: return to the fix queue with a reason.
- `reject`: archive the candidate with a reason; it does not enter the bank.
- `retire`: remove from new sessions, keep historical evidence.

A second reviewer is required for a public item in the first release. This is a
four-eyes control, not a comment.

---

## 12. Versioning and retirement

- `item_id` is stable; `item_version` is immutable after publication.
- An edit creates a new version with `supersedes_id`; assignments pin the old
  version until they close.
- A retired version stays readable for historical evidence but is not selectable.
- A retired concept or outcome is not deleted; it is marked retired and excluded
  from new blueprints.
- A rights revocation unpublishes public visibility immediately and records an
  incident; class delivery may finish for already-started assignments.

---

## 13. Content operations capacity

Using the current corpus:

| Asset | Count | Review implication |
|---|---|---|
| Quiz DOCX | 33 | First extraction target; likely 300–600 items |
| Lesson plans | 149+ | Phenomenon and explanation source; not items |
| Unit books/PDFs | 115 | Reading anchors and source verification |
| Syllabi | 7 | Outcomes and evidence |
| Singapore index rows | ~1,000 | Topic/book map, not items |

A realistic first release is **one grade, one unit deep**, not one grade wide. The
pilot should target 40–60 reviewed items across four archetypes and 8–12 phenomena.
At 10–20 minutes per item, that is 7–20 content-hours plus review, not 300 hours.

---

## 14. Quality gates

| Gate | Evidence | Owner |
|---|---|---|
| G1 Rights | Rights record per source; public clearance | Rights owner |
| G2 Provenance | Source hash and span for every candidate | Extractor |
| G3 Curriculum | Approved LO/SE and concept mapping | Curriculum owner |
| G4 Science | Reviewer confirms accuracy against source | Reviewer |
| G5 Assessment | Archetype, answer key/rubric, distractor rationale | Reviewer |
| G6 Accessibility | Alt text, captions, reading level | Content lead |
| G7 Duplicate | Exact and near-duplicate check | System |
| G8 Publication | Named reviewer, version, visibility | Reviewer + admin |

A candidate can pass G2–G7 and still fail G1 or G8. The pipeline must not collapse
them into a single "valid" flag.

---

## 15. What the pipeline does not solve

1. It does not grant rights.
2. It does not prove scientific truth; it records a reviewer's verification.
3. It does not calibrate difficulty without response data.
4. It does not replace teacher judgement on a learner's explanation.
5. It does not make a NotebookLM export original.
6. It does not turn a topic into a phenomenon.
7. It does not make a 1,000-row index into 1,000 items.
