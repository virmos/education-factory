# 00 — Source Brief, Scope, and Question Register

**Status**: Draft; gauntlet complete
**Source**: Google Doc "Web Sci" (accessed 2026-11-21)
**Working product name**: Web Science (`chamhoctomo`)
**Owner**: Product and curriculum lead
**Design package**: `docs/science-web/`

---

## 1. What the source asks for

The source is not a conventional product requirements document. It is a teacher's
design intent with three intertwined directions. Read literally, it asks for one web
product that can do all of the following without contradiction.

### 1.1 Direction A — a question bank that follows the taught book

The teacher teaches the **Science Dimensions** program. An existing question bank was
produced with NotebookLM: the book was fed into the tool, questions were requested,
a Word file was exported, and Google Classroom forms were created with answer keys.
The brief names a quiz link set, the Dimensions book, the `Science Syllabus Dimension
24 25`, and a Singapore-book question file `Book Yến soạn.xlsx`.

The teacher wants to keep extending this bank by scanning the Singapore book and
using AI to produce a new question grid and matrix. From the syllabus, the teacher
wants **Learning Outcomes (LO)** and **Success Evidence (SE)** made explicit, then
used as the basis for an AI-generated matrix of situational questions that test
understanding and explanation of phenomena, and that pose experimental situations.

### 1.2 Direction B — the same bank, textbook-independent

The same items should be indexed by **knowledge domain and grade**, not by book.
Any student should be able to practise, including students who do not follow the
book. The brief names four question groups:

1. concept-check questions;
2. questions that require recognising a phenomenon;
3. research-practice and experimental-skills questions;
4. phenomenon-explanation questions.

The open design question is explicit: **how can one web serve both populations?**

### 1.3 Direction C — the pedagogical operating principles

The web is for practice that consolidates **facts → concepts** and then uses related
**phenomena** to build **understanding**. Example from the brief: "hens lay eggs" is a
fact; "amphibians are the group of animals with these characteristics" is a concept.
Practice should also cover:

- experimental reasoning: what to measure, what data to collect, what can be inferred;
- scientific statement-making;
- asking questions from phenomena, using images and video embedded in the web, which
  requires deliberate information structure and presentation in the interface.

### 1.4 The learner loop the teacher describes

Practice and assessment produce results; the results drive personalised advice:

- revisit the content by reading the book;
- extend beyond the book;
- pose new questions, including uploading a photo to ask "what is the essence of this?"

### 1.5 The commercial and identity question

`chamhoctomo` appears unregistered. `.edu.vn` needs a company with a lawyer;
`.com.vn` is easier but less authoritative. The brief does not decide.

---

## 2. What the source does not say

These are real gaps, not omissions to be hidden:

- No learner age range, grade band, or language-of-instruction decision.
- No definition of "personalised advice" beyond three example actions.
- No item counts, session length, or cadence.
- No teacher workflow for reviewing AI-generated items.
- No rights position for the Dimensions book, the Singapore book, NotebookLM output,
  or Google Classroom forms.
- No decision on whether open self-serve learners are anonymous, registered, or
  school-affiliated.
- No assessment claim: practice results are not stated to be grades.
- No budget, team size, launch date, or hosting constraint.
- No definition of "understanding" that could be measured.

The design package must convert each gap into either a decision or a named
assumption with a reopen trigger. It must not silently invent a requirement.

---

## 3. Scope of this design package

### In scope

- A single web product with two entry modes over one content truth: **Class Path**
  (teacher-led, book/syllabus-aligned) and **Open Path** (self-serve, domain/grade).
- A content model for facts, concepts, phenomena, learning outcomes, success evidence,
  items, media, and reading anchors.
- An ingestion and authoring pipeline from existing exports (Word, XLSX, Google Forms,
  scans) and from syllabus-driven AI generation.
- A formative practice runtime with evidence capture and resume.
- A mastery and misconception model that produces specific next actions.
- A personalised advice loop: re-read, extend, ask.
- A moderated photo-question flow.
- A phenomenon player that scaffolds observation, prediction, explanation, and
  question-asking with image and video.
- Teacher review, assignment, and class insight surfaces.
- Safety, privacy, accessibility, low-bandwidth, and operational design.
- A phased delivery plan with measurable exit criteria.

### Out of scope

- Replacing the school's LMS, gradebook, or official assessment record.
- High-stakes examination delivery or proctoring.
- Public social features, leaderboards, or child-to-child messaging.
- Face recognition, identity verification from photos, or emotion detection.
- Automatic publication of AI-generated content without human review.
- Claims of learning efficacy before a controlled study exists.
- Native mobile apps in the first release; the first release is a responsive PWA.

---

## 4. Glossary

| Term | Vietnamese | Meaning in this package |
|---|---|---|
| KHTN | Khoa học tự nhiên | Natural Science, the Vietnamese lower-secondary subject |
| LO | Mục tiêu học tập | Learning Outcome: what a learner should be able to do |
| SE | Minh chứng thành công | Success Evidence: observable evidence that the LO is met |
| Phenomenon | Hiện tượng | An observable event or situation that a concept can explain |
| Fact | Sự kiện | A true, discrete statement ("hens lay eggs") |
| Concept | Khái niệm | A category or relationship with defining attributes ("amphibians") |
| Understanding | Hiểu | The ability to use a concept to explain, predict, or act on a phenomenon |
| Item | Câu hỏi | A scored or unscored prompt with a response contract |
| Item bank | Ngân hàng câu hỏi | The versioned collection of items and their mappings |
| Blueprint | Ma trận đề | A matrix of content × cognitive demand × evidence |
| Class Path | Lộ trình lớp | Teacher-assigned sequence tied to a syllabus and book |
| Open Path | Lộ trình mở | Self-directed sequence tied to domain, grade, and concept |
| Reading anchor | Neo đọc sách | A specific book location that explains the concept behind an item |
| Photo question | Câu hỏi từ ảnh | A learner-uploaded image with a question about its scientific essence |
| Formative | Đánh giá thường xuyên | Low-stakes practice used to guide learning, not to certify |
| Summative | Đánh giá định kỳ | Evidence-bearing assessment with defined consequences |
| Evidence | Minh chứng | A recorded observation supporting a mastery or diagnostic claim |

---

## 5. Question register

Each question must be answered in `02-product-decisions.md` and traced in
`TRACEABILITY.md`.

| ID | Question | Primary owner document | Status |
|---|---|---|---|
| Q1 | Domain and suffix strategy, and its architectural consequences | `02-product-decisions.md` §2 | Answered |
| Q2 | Ingest the existing NotebookLM/Word/Google Classroom bank without re-keying | `CONTENT-PIPELINE.md` | Answered |
| Q3 | Derive LO/SE from the syllabus and generate a defensible situational matrix | `CONTENT-PIPELINE.md`, `ALGORITHMS.md` | Answered |
| Q4 | Turn results into personalised advice: re-read, extend, ask with a photo | `HLD.md`, `ALGORITHMS.md`, `UX-FLOWS.md` | Answered |
| Q5 | One bank, two indexes (book/syllabus and domain/grade) with no duplication | `DATA-MODEL.md`, `LLD.md` | Answered |
| Q6 | One web for teacher-led and open self-serve students | `02-product-decisions.md` §4, `UX-FLOWS.md` | Answered |
| Q7 | Map four question groups to one item model, authoring flow, and scoring model | `DATA-MODEL.md`, `ALGORITHMS.md` | Answered |
| Q8 | Operationalize facts → concepts → phenomena → understanding and the three skill strands | `HLD.md` §Pedagogy, `ALGORITHMS.md` | Answered |
| Q9 | Structure media-rich phenomena so observation, prediction, explanation, and questioning are scaffolded | `UX-FLOWS.md`, `LLD.md` | Answered |
| Q10 | Smallest architecture that reuses the current system | `ARCHITECTURE.md`, `01-current-system-review.md` | Answered |
| Q11 | Safety, privacy, moderation, and human-review boundaries for children, photos, and AI content | `ARCHITECTURE.md` §Security, `LLD.md` §Moderation | Answered |
| Q12 | Phased delivery with measurable exit criteria and explicit non-goals | `specs/010-science-practice-web/plan.md`, `tasks.md` | Answered |

---

## 6. Assumptions

An assumption is not a requirement. Each has a reopen trigger.

| ID | Assumption | Confidence | Reopen trigger |
|---|---|---|---|
| A1 | The teacher has permission to use Science Dimensions material for classroom teaching, but not necessarily for public redistribution | Medium | A rights holder objects, or the product is offered outside the licensed class |
| A2 | `chamhoctomo` is a working brand, not a settled trademark | Low | Trademark search or registration fails |
| A3 | Initial learners are Grades 1–5 (primary); the pilot is Grade 4, Unit 5, ages 9–11. Grades 6–9 are a later MOET KHTN program, not this release. | High | The pilot enrols a different grade or program |
| A4 | Most learners use a smartphone, often on intermittent connectivity | Medium | Pilot telemetry shows otherwise |
| A5 | The existing KHTN platform is the correct codebase to extend, not a greenfield build | Medium | The current data model cannot represent phenomena and dual indexes without a rewrite |
| A6 | Vietnamese is the interface language; English science terms are retained where they are the taught vocabulary | High | The product targets an international or bilingual school |
| A7 | Google Classroom is a distribution channel today, not a required integration | High | A school requires roster or grade sync |
| A8 | "One web for both populations" means shared content and shared runtime, with different entry contexts and governance | High | Open learners need a fully separate public product |
| A9 | Photo questions are formative and never graded or used for identification | High | A teacher asks to assess photo questions summatively |
| A10 | AI inference budget is constrained; generation and scoring must be metered and cacheable | Medium | A sponsor funds unmetered inference |
| A11 | A small team (2–5 engineers plus one content lead) will build and operate the first release | Medium | Staffing changes materially |
| A12 | The current repository's evidence claims are synthetic and must not be presented as school outcomes | High | A real pilot produces audited evidence |

---

## 7. Success definition for this package

The package is successful when:

1. All twelve questions have a decision with rationale and consequences.
2. A build team can implement the first release without asking a product question.
3. Every `MUST` has a verification and a failure behavior.
4. The ten-round gauntlet closes every `P0` and every `P1` that blocks build.
5. The package states what it does not know, and what would change each decision.
6. Nothing in it claims an outcome that the repository cannot evidence.

---

## 8. Document conventions

- `MUST`, `MUST NOT`, `SHOULD`, `MAY` follow RFC 2119.
- `[target]` is a design target to be measured; `[assumption]` is unverified;
  `[measured]` has a procedure and recorded result.
- Identifiers are lowercase UUIDv7 unless stated otherwise.
- Currency is VND; dates are ISO 8601.
- Vietnamese terms appear in parentheses on first use, then English.
- Diagrams are Mermaid and carry a caption naming the claim they support.
- No code comments or docstrings appear in any snippet, per repository policy.
