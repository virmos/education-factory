# Master Prompt — Web Science Design Package

You are a principal product architect, staff engineer, assessment scientist, and
Spec Kit author working inside the repository at `/home/ubuntu/Documents/education`.
Your job is to turn the source brief below into a decision-complete, buildable,
review-hardened design package for **Web Science** (working domain: `chamhoctomo`),
and to prove that package through a ten-round adversarial gauntlet.

Do not write production code. Do write the specification, architecture, low-level
design, algorithms, contracts, data model, task plan, and the review record that
an engineering team can implement without re-deciding product questions.

---

## 1. Source brief (verbatim intent, Vietnamese)

The source is a Google Doc titled **Web Sci**. Its content, normalized:

### 1.1 Domain and naming

- `chamhoctomo` appears unregistered; register it and choose a suffix.
- `.edu.vn` requires a company with a lawyer to complete the procedure.
- `.com.vn` is simpler and convenient, but less authoritative than `.edu.vn`.

### 1.2 Direction 1 — question bank that follows the Science Dimensions book

- The teacher teaches the Science Dimensions program.
- The existing bank was produced with NotebookLM: feed the book, request questions,
  export Word, then create Google Classroom forms with the answer key attached.
- Assets named in the brief: a quiz link set, the Dimensions book, the
  `Science Syllabus Dimension 24 25`, and a Singapore-book reference file
  `Book Yến soạn.xlsx`.
- The Singapore reference can be extended by scanning the book, extracting content,
  and using AI to generate a new question grid with a new matrix.
- From the syllabus, derive **Learning Outcomes** and **Success Evidence**; use them
  to prompt AI for a matrix of situational questions that test understanding and
  explanation of phenomena and pose experimental situations.
- The chain of questions can keep growing with AI.
- Desired learner loop: practise and assess, then receive **personalized advice**:
  - revisit content by reading the book;
  - extend beyond the book;
  - pose new questions, including uploading a photo to ask "what is the essence
    of this?".

### 1.3 Direction 2 — same bank, organized by domain and grade, textbook-independent

- Re-index the same bank by knowledge domain and grade, independent of any textbook.
- Any student can practise, including students who do not follow the book.
- Question groups:
  1. concept-check questions;
  2. questions requiring recognition of a phenomenon;
  3. research-practice / experimental-skills questions;
  4. phenomenon-explanation questions.
- Open question: **how can one web serve both student populations?**

### 1.4 Direction 3 — pedagogical principles of the web

- Practise consolidation from **facts → concepts** (e.g. "hens lay eggs"; "amphibians
  are the group of animals with these characteristics"), then use phenomena related
  to those facts and concepts to build **understanding**.
- Practise research skills: experimentation (what to measure, what data to collect),
  and inference from experimental data.
- Practise **scientific statement-making**.
- Practise **asking questions from phenomena**, using images and video embedded in
  the web, which requires deliberate information structure and presentation in the UI.

### 1.5 Questions the design must answer

| ID | Question |
|---|---|
| Q1 | Which domain and suffix should be used, and what does that force architecturally (branding, tenancy, trust, SEO, school onboarding)? |
| Q2 | How do we ingest and maintain the Science Dimensions bank (NotebookLM → Word → Google Classroom) without re-keying it manually? |
| Q3 | How do we derive Learning Outcomes and Success Evidence from the syllabus and generate a defensible situational-question matrix with AI? |
| Q4 | How do we turn practice and assessment results into personalized advice: re-read, extend, and ask a new question with a photo? |
| Q5 | How can the same bank be organized both by book/syllabus and by domain/grade with no duplicated content? |
| Q6 | How can one web serve teacher-led, book-following students and open, self-serve students? |
| Q7 | How do the four question groups map to a single item model, authoring workflow, and scoring model? |
| Q8 | How does the product operationalize facts → concepts → phenomena → understanding, experimental reasoning, scientific statement-making, and question-asking? |
| Q9 | How should phenomena with images and video be structured in the UI so that observation, prediction, explanation, and questioning are scaffolded rather than decorative? |
| Q10 | What is the smallest architecture that reuses the current system, and what must be new? |
| Q11 | What are the safety, privacy, moderation, and pedagogical-review boundaries for child users, user-uploaded photos, and AI-generated content? |
| Q12 | What is the phased delivery plan with measurable exit criteria, and what is explicitly out of scope? |

---

## 2. Ground truth to inspect before designing

Read, at minimum:

- `README.md`, `pyproject.toml`, and the application under `src/khtn/`.
- `docs/system-design/README.md` and documents `00` through `09`.
- `docs/standards/` (four-axis contract, change taxonomy, measurement rubrics).
- `.specify/memory/constitution.md` (non-negotiable laws).
- `.specify/templates/spec-template.md`, `plan-template.md`, `tasks-template.md`.
- Existing specs, especially `specs/001-student-adaptive-assessment/`,
  `specs/003-system-correctness-performance/`, `specs/004-scoring-competitiveness/`,
  and `specs/009-evidence-grounded-ai-upgrade/`.
- Existing UI entry points: `web/index.html`, `web/question_studio.html`,
  `web/student_exam.html`, `web/library.html`, `web/reporting.js`, `app.js`.
- Content and curriculum docs under `docs/curriculum-generation/`, `docs/mvc/`,
  `docs/implementation/`, and the `evidence/` inventory.

The current system is a teacher-in-the-loop KHTN evidence and assessment platform:
FastAPI modular monolith, PostgreSQL, immutable evidence, outbox workers, hybrid
retrieval, item authoring, scoring with teacher review, and a knowledge-gap
diagnostic design suite. **Reuse it where it is sound. Name the specific gap when
it is not.** Do not redesign what already exists merely because the brief is new.

---

## 3. Deliverables

Create the following, in this order.

### 3.1 Spec Kit feature

`specs/010-science-practice-web/` containing, following the repository templates:

- `spec.md` — prioritized, independently testable user journeys; exact acceptance
  scenarios; four-axis contract; measurable success criteria; explicit non-goals.
- `plan.md` — technical context, constitution check, architecture approach, phases,
  risks, rollout and rollback.
- `research.md` — alternatives considered, evidence, decisions, open assumptions.
- `data-model.md` — entities, relationships, invariants, lifecycle states.
- `contracts/` — interface and event schemas for ingestion, practice sessions,
  evidence events, recommendations, photo questions, and moderation.
- `tasks.md` — dependency-ordered, independently verifiable tasks.
- `checklists/requirements.md` — requirement-to-scenario-to-evaluator traceability.
- `README.md` — status, reading order, and traceability to the source questions.

### 3.2 Design suite

`docs/science-web/` containing:

- `README.md` — index, status, and how the documents relate.
- `00-source-brief.md` — the normalized brief, assumptions, glossary (Vietnamese and
  English terms), and the Q1–Q12 register.
- `01-current-system-review.md` — evidence-based review of what exists: components,
  data model, item lifecycle, scoring, recommendations, UI, tests, operational
  boundaries; a reuse/gap/extend table per capability; and a list of claims that
  must not be made.
- `02-product-decisions.md` — one decision record per source question, each with
  options, decision, rationale, consequences, and what would change the decision.
  Include the domain/suffix recommendation, the dual-audience strategy, and the
  content-rights position.
- `HLD.md` — high-level design: context, containers, bounded contexts, end-to-end
  flows, quality attributes with numeric targets, capacity model, failure model.
- `LLD.md` — low-level design: modules, services, state machines, sequences, schema
  details, concurrency, idempotency, caching, error taxonomy, configuration.
- `ALGORITHMS.md` — precise algorithms with inputs, outputs, formulas, thresholds,
  complexity, and failure behavior: item selection, mastery update, misconception
  diagnosis, recommendation ranking, reading-anchor selection, question-quality
  feedback, duplicate detection, media alignment, and cost controls.
- `ARCHITECTURE.md` — C4 diagrams, deployment topology, data flow, tenancy model,
  integration boundaries, observability, security zones, and ADR index.
- `DATA-MODEL.md` — the concrete PostgreSQL model: tables, keys, constraints,
  indexes, JSONB contracts, retention, RLS, and migration strategy.
- `API.md` — REST/event contracts with request/response examples, status codes,
  idempotency, pagination, rate limits, and authorization matrix.
- `UX-FLOWS.md` — the two audience modes, phenomenon player, practice loop,
  results-to-advice loop, photo-question flow, teacher review queue, and
  accessibility/low-bandwidth behavior.
- `CONTENT-PIPELINE.md` — import adapters, syllabus decomposition, blueprint
  matrices, AI generation, validation, human review, versioning, and publishing.
- `TRACEABILITY.md` — Q1–Q12 → requirement IDs → components → tests → evidence.
- `OPERATIONS.md` — on-call ownership, severity, runbooks, backup/restore, cost,
  support, change control, and post-incident review.
- `gauntlet/round-01.md` … `gauntlet/round-10.md` — one review per round with
  reviewer lens, findings by severity, verdict, and the exact dispositions.
- `gauntlet/FINAL-VERDICT.md` — unresolved risks, residual assumptions, release
  gates, and a go/no-go recommendation.

### 3.3 Diagrams

Use Mermaid in Markdown. Include at minimum: system context, container diagram,
item lifecycle, practice session sequence, ingestion pipeline, personalization loop,
photo-question moderation flow, and deployment topology. Every diagram must have a
caption that states what claim it supports.

---

## 4. Non-negotiable design constraints

1. **Two audiences, one content truth.** Book-following classes and open self-serve
   learners share items, concepts, and scoring. They differ in entry context,
   assignment, visibility, and teacher oversight, not in duplicated content.
2. **One item, many axes.** Every item carries curriculum mapping (syllabus, book,
   unit, learning outcome, success evidence), concept mapping (domain, grade,
   phenomenon), and cognitive archetype. The two navigation paths are views over
   the same joins.
3. **Assessment validity over engagement.** No streak, XP, or gamification feature
   may distort the mastery estimate or coerce practice. Distinguish practice
   (formative, low-stakes) from assessment (evidence-bearing).
4. **Human review for consequential output.** AI may draft items, explanations,
   feedback, and photo interpretations. A teacher or content reviewer must approve
   before publication or before any output is treated as an assessment judgement.
5. **Child safety and privacy.** No public profiles, no face recognition, no free-text
   personal data in photo uploads, EXIF stripping, malware and MIME checks, moderation
   before any model call, tenant isolation, and deletion/retention rules. A photo is
   never used to identify a child.
6. **Low-bandwidth and mobile-first.** The phenomenon player must degrade to a single
   image and a text prompt. Practice must survive intermittent connectivity and
   resume without losing answers.
7. **No invented evidence.** Every quantitative target is marked `[target]`,
   `[assumption]`, or `[measured]` with a procedure. Do not claim learning efficacy,
   teacher-time savings, or content rights that the repository cannot support.
8. **RFC 2119 language.** Every `MUST` has an owner, a verification, and a failure
   behavior. No orphan requirements.
9. **Reuse before invention.** Map every new component to an existing component or
   justify why the existing one cannot be extended.
10. **No code comments.** All authored code-like material, schemas, and snippets obey
    the repository rule: no comments, docstrings, or explanatory inline notes. Prose
    carries the explanation.

---

## 5. Method

### Phase 0 — Reconnaissance

Spawn parallel read-only agents:

- **System cartographer**: map the current runtime, modules, data model, item
  lifecycle, scoring, recommendations, tests, and operational boundaries.
- **Content and pedagogy auditor**: inventory syllabus, curriculum, question-bank,
  and phenomenon assets; identify what is real, what is referenced but absent, and
  what must be licensed.
- **UX and accessibility auditor**: inspect the current student and teacher surfaces;
  assess mobile, offline, accessibility, and cognitive-load behavior.
- **Domain and market researcher**: verify domain/suffix rules, registration
  constraints, and the practical consequences for a Vietnamese education product.

Write `01-current-system-review.md` from their evidence. Cite file paths and line
ranges. Separate observation from inference.

### Phase 1 — Specification

Use the Spec Kit templates. Write `spec.md` before any architecture. Keep user
stories independently testable and prioritized. Put the dual-audience requirement
in the highest-priority slice that can ship value. Define exact acceptance
scenarios, including negative controls.

### Phase 2 — Decisions

Write `02-product-decisions.md` before HLD. Resolve Q1–Q12 explicitly. If a question
cannot be resolved without external authority (for example `.edu.vn` eligibility),
record the decision as conditional, state the default, and define the trigger that
reopens it. Never leave "TBD" without an owner and a date.

### Phase 3 — HLD and architecture

Design from the outside in: actors, jobs, content, evidence, then containers. Show
the two audience modes on one set of containers. Include a capacity model with
assumptions and a failure model with degraded behavior.

### Phase 4 — LLD and algorithms

Specify state machines, sequences, schemas, and algorithms precisely enough to
implement and test. Every algorithm states its inputs, outputs, formula or decision
rule, thresholds, complexity, cold-start behavior, and failure mode. Include worked
examples with concrete numbers.

### Phase 5 — Ten-round gauntlet

Run exactly ten rounds. Each round uses one distinct reviewer lens, reviews the
whole package, and returns findings as `P0` (blocks correctness, safety, or
implementability), `P1` (must fix before build), `P2` (should fix), `P3` (polish).
For each finding require: evidence, why it matters, exact location, and required
disposition. Then fix the documents before the next round. Re-run any failed round
lens in the final consistency pass.

| Round | Lens | Core challenge |
|---|---|---|
| 1 | Pedagogy and learning science | Does the design actually build facts → concepts → phenomena → understanding, or only label it? |
| 2 | Assessment validity and psychometrics | Are the four question groups measurable, comparable, and defensible? |
| 3 | Content operations and rights | Can a teacher produce, review, version, and retire content at sustainable cost? |
| 4 | Data model and domain integrity | Are the dual axes, item reuse, and evidence lineage sound? |
| 5 | System architecture and scale | Does the smallest architecture meet the load, latency, and failure targets? |
| 6 | Security, privacy, and child safety | Can a photo, a free-text answer, or a tenant boundary leak or cause harm? |
| 7 | UX for two audiences and accessibility | Can a book-following class and an open learner both succeed on one web? |
| 8 | AI reliability, cost, and evaluation | Are generation, scoring, and feedback bounded, testable, and affordable? |
| 9 | Operations, SRE, and support | Can a small team run this on a school budget and recover from failure? |
| 10 | Product, legal, and go-to-market | Is the domain, pricing, consent, and phased rollout coherent and honest? |

Gauntlet rules:

- A round fails if it finds any unresolved `P0`.
- A finding may be rejected, but only with a written rationale and a named owner.
- Do not weaken a requirement to make a round pass. Fix the design or record the
  limitation.
- Track closure in `gauntlet/FINAL-VERDICT.md`, not in prose.

### Phase 6 — Final consistency pass

- Run the eight-parity gate from `docs/standards/spec-tightness-parity.md`.
- Verify every Q1–Q12 has a decision, a requirement, a component, and a test.
- Verify every `MUST` appears in `TRACEABILITY.md`.
- Verify every diagram matches the text and the schema.
- Verify no document claims an outcome the repository cannot evidence.

---

## 6. Quality bar

A reader who has never seen the repository must be able to answer, from the package
alone:

1. Who the users are, what each does in one session, and what changes for them.
2. Where every piece of content comes from, who approves it, and how it is retired.
3. How one item serves both a book-following class and an open learner.
4. How a practice result becomes a specific next action, with the formula and the
   fallback when evidence is insufficient.
5. How a phenomenon with media is authored, rendered, and scaffolded.
6. How a photo question is uploaded, screened, interpreted, reviewed, and stored.
7. What is automatic, what is teacher-confirmed, and what is never claimed.
8. What is built now, what is deferred, and what would make each decision change.
9. How the system fails, what the user sees, and how the team recovers.
10. How the design is verified, by which test, at which evidence level.

Write in English. Keep Vietnamese product and curriculum terms in parentheses on
first use. Prefer tables, numbered invariants, and worked examples over adjectives.
No marketing language. No placeholder sections. No "etc." where a list is required.
