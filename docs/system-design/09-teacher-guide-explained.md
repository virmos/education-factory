# The Assessment & Ingestion Pipeline, Explained: A Teacher's Guide to Why We Built It This Way

## About This Document

This guide is written for a high-school teacher in Vietnam working within the GDPT 2018 curriculum: someone who is smart and motivated, wants to understand the Automated Assessment & Ingestion Pipeline deeply, and may be asked to commission or lead its construction, but who is not a software engineer. It is question-driven on purpose: every concept is introduced by a real question you would ask, followed by a short answer, why the design exists, how it works, a worked example, what you actually do, and what breaks if the step is skipped. Read it front to back for the full picture, or jump to any chapter through the table of contents; it is a plain-language companion to the system design specifications (`00-system-overview.md` and its numbered siblings `01` through `08`, cited as, for example, `01 §5.1`).

## Executive Summary

- **What it is.** A pipeline that turns the Word documents, PDFs, and spreadsheets a teacher already uses into a living, queryable question bank, then turns student answers into specific, defensible teaching actions.
- **The problem it solves.** It closes the gap between a pile of marked answers and a concrete next step: which concepts the class missed, which misconceptions are widespread, and which students need which prerequisite revisited.
- **Four linked records.** Every assessment produces a structured item ("what was asked, exactly?"), a lossless response ("what did the student actually produce?"), a criterion-level evaluation ("where did the reasoning break?"), and a probabilistic prerequisite hypothesis ("what might be underneath this?").
- **Three promises.** *Fidelity*: extracted text matches the source, subscripts and all. *Failsafe validation*: seven gates must pass before publication. *Human authority*: every machine output is a suggestion a teacher confirms.
- **The machine suggests; the teacher decides.** The pipeline ends at "Teacher review & staging"; nothing reaches the question bank without a teacher action.
- **Getting questions in.** Files pass an intake gate (allowlist, MIME sniff, zip-bomb ratio, size caps, sandboxed XML parsing, antivirus), are parsed by format-specific parsers, segmented into stems, options, and solutions by a deterministic state machine, deduplicated by text and image fingerprints, and staged item-by-item so one bad equation cannot kill a 40-question upload.
- **What a question tests.** Each item is mapped to curriculum concepts by a three-stage retrieval-and-rerank ensemble: dense semantic similarity (weight 0.40), a lexical keyword prior (weight 0.15), and a calibrated LLM judgment (weight 0.45). The system accepts a mapping only if the fused score is at least 0.62 and it beats the runner-up by at least 0.08; otherwise it abstains and asks you.
- **The marking guide.** For open-ended items the system drafts an analytic rubric whose criteria sum exactly to the item's maximum score, under seven machine-checked constraints, and repairs its own arithmetic in a generate–validate–repair loop.
- **Seven safety gates.** Math compiles, rubric sums, concepts resolve, answer key verifies, prerequisite graph stays acyclic, duplicates are caught, and the answer is not leaked in the stem.
- **Fairness and guessing.** `guessing_penalty` is set to `0.0` because this is a diagnostic tool: penalizing wrong answers teaches students to leave blanks, and a blank hides the misconception the system exists to reveal.
- **Calibration.** An LLM's raw confidence is not an honest probability. The system fits one temperature $T$ on teacher accept/reject judgments so that stated confidence matches real accuracy, and it certifies the result with Expected Calibration Error at or below 0.05.
- **Why model confidence cannot be trusted.** Reinforcement-learning stages in modern models (including Codex-, Claude-, and DeepSeek-style systems) shape models to sound confident, pushing raw probabilities toward 0 or 1. Calibration restores honesty without retraining the model.
- **The teacher stays at the center.** In the calibration loop you make one binary decision per proposed concept mapping — ACCEPT or REJECT — and the machine converts your clicks into the statistics.
- **Failing safe.** If calibration fails, the system reduces the LLM's weight, leans on retrieval, and abstains with `LOW_CONFIDENCE_TAGGING` rather than attaching a wrong concept.
- **History is immutable.** Published questions never change in place; edits create new versions, and each assessment pins the rubric snapshot it was scored under, verified by content hash.
- **Guiding principle.** The machine suggests; the teacher decides. Every automatic decision carries a confidence and a status, and only a teacher promotes it.

## Table of Contents

- **Part I: The Big Picture**
  - [1. What the System Is, and the Three Promises It Makes](#1-what-the-system-is-and-the-three-promises-it-makes)
  - [2. The Big Picture: Why Build This At All?](#2-the-big-picture-why-build-this-at-all)
- **Part II: Getting Questions In**
  - [3. Getting Documents In: Safe Intake and Math Extraction](#3-getting-documents-in-safe-intake-and-math-extraction)
  - [4. Block Segmentation: Turning a Messy Document into Items](#4-block-segmentation-turning-a-messy-document-into-items)
  - [5. Deduplication: Recognizing the Same Item Twice](#5-deduplication-recognizing-the-same-item-twice)
  - [6. Partial Success: Why One Bad Equation Does Not Kill the Upload](#6-partial-success-why-one-bad-equation-does-not-kill-the-upload)
  - [7. Structured Ingestion: Spreadsheets, CSV, and Rosters](#7-structured-ingestion-spreadsheets-csv-and-rosters)
  - [8. The Accumulator Pattern: Watching a Question Grow Up](#8-the-accumulator-pattern-watching-a-question-grow-up)
- **Part III: Understanding What a Question Tests**
  - [9. Concept Tagging: Finding the Curriculum Idea Behind a Question](#9-concept-tagging-finding-the-curriculum-idea-behind-a-question)
- **Part IV: Building the Marking Guide**
  - [10. Rubric Synthesis: Turning an Answer Key into a Fair Marking Guide](#10-rubric-synthesis-turning-an-answer-key-into-a-fair-marking-guide)
- **Part V: The Seven Safety Gates**
  - [11. Validation Gates: The Seven Checks Before Publication](#11-validation-gates-the-seven-checks-before-publication)
- **Part VI: Fairness and Guessing**
  - [12. Guessing Penalties: Should a Wrong Answer Cost You Points?](#12-guessing-penalties-should-a-wrong-answer-cost-you-points)
- **Part VII: Calibration**
  - [13. The Two Meanings of "Calibration"](#13-the-two-meanings-of-calibration)
  - [14. Why an LLM's Raw Confidence Is Not a Probability](#14-why-an-llms-raw-confidence-is-not-a-probability)
  - [15. What Reinforcement Learning Is, and Why the Final Training Steps Use It](#15-what-reinforcement-learning-is-and-why-the-final-training-steps-use-it)
  - [16. Calibration in Practice: How To Do It With Real Teachers](#16-calibration-in-practice-how-to-do-it-with-real-teachers)
  - [17. Fusion Weights and the "LLM Dictatorship" Problem](#17-fusion-weights-and-the-llm-dictatorship-problem)
  - [18. Temperature Scaling, Step by Step](#18-temperature-scaling-step-by-step)
  - [19. ECE: How We Audit Whether Confidence Tells the Truth](#19-ece-how-we-audit-whether-confidence-tells-the-truth)
- **Part VIII: Running It Safely Over Time**
  - [20. Versioning and Immutability: Why a Rubric Edit Cannot Rewrite History](#20-versioning-and-immutability-why-a-rubric-edit-cannot-rewrite-history)
  - [21. Copyright and Licensing: What We Store and What We Do Not](#21-copyright-and-licensing-what-we-store-and-what-we-do-not)
  - [22. Observability and Operational Limits](#22-observability-and-operational-limits)
  - [23. Verification: The Claims Table and Why Each Target Exists](#23-verification-the-claims-table-and-why-each-target-exists)
- **Appendices**
  - [Appendix A. Plain-language glossary](#appendix-a-plain-language-glossary)
  - [Appendix B. Ten questions a teacher will ask](#appendix-b-ten-questions-a-teacher-will-ask)
  - [Appendix C. What a teacher actually does, week to week](#appendix-c-what-a-teacher-actually-does-week-to-week)
  - [Appendix D. How to tell whether a vendor's system is trustworthy](#appendix-d-how-to-tell-whether-a-vendors-system-is-trustworthy)

## Part I: The Big Picture

## 1. What the System Is, and the Three Promises It Makes

Before we get to any machinery, here is the whole thing in one paragraph. This platform turns the documents and spreadsheets a teacher already uses into a living, queryable question bank: it reads a Word file, a PDF, or a spreadsheet, pulls out each question together with its formulas, figures, options, and answer key, guesses which curriculum idea that question is really testing, drafts a marking guide for questions that cannot be marked by a single letter, then runs a battery of automatic checks before anything is allowed to reach students. Everything the machine decides is labeled as a *suggestion*; a teacher confirms it. The point of all this effort is not to replace the teacher. It is to shorten the distance between *a student answering a question* and *a teacher taking a defensible instructional action* — to make the teacher's next move (reteach this, move on, pull these five students aside) quick, evidence-based, and easy to defend to a parent or a department head.

This chapter is written as a chain of questions. Each question is one a smart, busy teacher would reasonably ask — "why do we have this at all?", "what does that word mean?", "what breaks if we skip it?". Every claim below traces back to the design documents that specify this system.

### Q. What does "Fidelity" mean as a design property, and why is it listed first?

**Short answer.** Fidelity means the text that comes out of ingestion must match the text that went in — including subscripts, fractions, tables, and figures. A dropped subscript is treated as a scoring defect, not a cosmetic blemish.

**Why this exists.** The downstream scoring engine cannot tell the difference between a question that was authored wrong and a question that was *extracted* wrong. If a formula silently loses its subscript, the answer key may no longer match the stem, and a correct student can be marked incorrect. Fidelity is the property that keeps the machine honest about the source.

**How it works.** The intake, extraction, and math-conversion stages (Chapters 3 and 4) each preserve the original as an attachment or a quarantine entry whenever they cannot represent something faithfully (see `01 §1` and `01 §3.3`). Nothing is silently dropped. This is why the system keeps a `raw_omml_attachments` field and a warning like `MATH_UNSUPPORTED_NODE` carrying the exact source span: the original information survives even when the automatic conversion is imperfect.

**What the teacher actually does.** Nothing, at first. Later, during review, the teacher sees a warning badge next to any item where fidelity was at risk, and can open the original side by side.

**Common misunderstanding.** "Close enough" is not close enough. In a physics question, `v` and `v_0` are different quantities. Fidelity treats them as different.

### Q. What does "Failsafe validation" mean, and why can't we trust the pipeline to be correct on its own?

**Short answer.** Failsafe validation means no item reaches the question bank with an unresolved concept mapping, a rubric that does not sum, or an unverifiable answer key. Seven gates (Chapter 11) must all pass.

**Why this exists.** The pipeline includes a large language model (LLM — a text-generating AI model). LLMs are fluent and confident but not guaranteed to obey arithmetic. A rubric whose points add to 1.25 instead of 1.00 would make every student's score slightly wrong in a way that is hard to notice. A concept that does not exist in the curriculum graph would poison the student diagnostics that depend on it.

**How it works.** The system separates *proposing* from *checking*. The LLM proposes; a deterministic (repeatable, rule-based, arithmetic) validator checks. The item is publishable only if the boolean predicate

$$\text{Valid}(I) = G_1 \wedge G_2 \wedge G_3 \wedge G_4 \wedge G_5 \wedge G_6 \wedge G_7$$

is true. The symbol $\wedge$ means AND: every single gate must hold. If any gate fails, the item is rejected, blocked, or escalated to human review, depending on the gate.

**What the teacher actually does.** Reviews anything the gates escalate, with the exact reason shown.

**If you skip this, what breaks.** You get a bank that looks fine until a parent disputes a grade, and then nobody can explain why the rubric added up to 1.25.

### Q. What does "Human authority" mean if the machine is doing all this work?

**Short answer.** Every automatic decision — tagging a concept, synthesizing a rubric — is a *suggestion* presented for confirmation. Nothing is published without a teacher action.

**Why this exists.** Two reasons. First, accountability: a named human must own what students see. Second, correctness: the machine is good at narrowing 1,000 concepts down to a shortlist, or drafting a rubric skeleton, but the teacher knows the class, the local exam style, and the subtle intent behind a question.

**How it works.** The pipeline ends in a staging state, not a published state. The last step in the flow is literally called "Teacher review & staging". The question bank is written only after that human step.

**What the teacher actually does.** Accepts, edits, or rejects each staged item. The machine's confidence is shown so the teacher knows where to look first.

**Common misunderstanding.** "Human authority" does not mean the teacher types everything by hand. It means the teacher *approves* what the machine prepared, which is a much faster job than authoring from a blank page.

### Q. What does the pipeline look like from end to end?

**Short answer.** Files enter through an intake gate, are parsed by format-specific parsers, are enriched (segmented, converted to math notation, tagged, given rubrics), pass through validation gates, and land in teacher review before the question bank.

**Why this exists.** Seeing the whole flow at once makes the later chapters easier to place. Each box below is a chapter of this guide.

**How it works.** Here is the flow:

```mermaid
flowchart TD
    subgraph IN["Inputs"]
        DOCX[".docx"]
        XLSX[".xlsx / .csv"]
        PDF[".pdf"]
        EDITOR["Interactive editor"]
    end
    subgraph GATE["Intake gate"]
        AV["AV scan + MIME sniff + size caps"]
        NORM["Format normalization + content hash"]
    end
    subgraph PARSE["Extraction"]
        P1["Word parser"]
        P2["Sheet parser"]
        P3["PDF layout analyzer"]
    end
    subgraph ENRICH["Enrichment"]
        SEG["Block segmentation"]
        EQ["OMML to LaTeX + KaTeX compile"]
        TAG["Concept tagging (retrieve + rerank)"]
        RUB["Rubric synthesis"]
    end
    subgraph VALIDATE["Validation gates"]
        V["G1..G7 predicate suite"]
    end
    STAGE["Teacher review & staging"]
    BANK[("Question bank")]

    DOCX --> AV
    XLSX --> AV
    PDF --> AV
    EDITOR --> STAGE
    AV --> NORM --> P1 & P2 & P3
    P1 & P2 & P3 --> SEG --> EQ --> TAG --> RUB --> V
    V --> STAGE --> BANK
```

**Plain-language walkthrough.** Inputs arrive as `.docx`, `.xlsx`/`.csv`, `.pdf`, or typed directly in the interactive editor. The intake gate scans for viruses, checks that the file's declared type matches its actual bytes, and enforces size limits. Formats are normalized and a content fingerprint (a short digital fingerprint, explained in Chapter 5) is computed for duplicate detection. The extraction stage routes each file to a parser built for that format. Enrichment then splits the raw text into blocks (stems, options, solutions), converts Word's equation format into LaTeX (the standard math typesetting language), maps the item to curriculum concepts, and drafts a rubric for open-ended items. The validation gates apply seven checks. Only after that does the item reach the teacher, and only after the teacher acts does it enter the question bank.

**Common misunderstanding.** The editor path skips extraction because a human is already providing structured input — but it still goes through validation and teacher staging. Enrichment and validation are not optional for any path.

### Q. What kinds of question can the system hold, and why does that matter?

**Short answer.** Five item types: single-answer multiple choice, multi-answer multiple choice, numerical-with-unit, fill-in-the-blank, and open-ended. They share a common base and differ only in how the answer is specified.

**Why this exists.** A single "question" object with one answer field would force every subject and every assessment style into one shape. A physics numerical answer needs a target value and a tolerance; a multiple-choice answer needs options and a key; an open-ended answer needs a sample solution and required steps. Separating them keeps the data honest and the scoring paths distinct.

**How it works.** Every item shares `BaseQuestion` and specializes `answer_specification`. The schema is enforced on write by a JSON Schema validator in the API layer, which means a malformed item is refused at the door rather than discovered later (see `05`).

```mermaid
classDiagram
    class BaseQuestion {
        UUID id
        UUID tenant_id
        String external_code
        String item_type
        String cognitive_level
        String[] concept_ids
        Float max_score
        Integer active_rubric_version
    }
    class MultipleChoice {
        Option[] options
        String[] correct_option_ids
        Boolean allow_multiple
        Float guessing_penalty
    }
    class NumericalUnit {
        Float target_value
        Float tolerance_abs
        Float tolerance_rel
        String target_unit
        String[] unit_synonyms
    }
    class FillBlank {
        String template
        BlankEntry[] blanks
    }
    class OpenEnded {
        String sample_solution
        StepRequirement[] required_steps
        FormulaConstraint[] required_formulas
        MisconceptionTrigger[] triggers
    }
    BaseQuestion <|-- MultipleChoice
    BaseQuestion <|-- NumericalUnit
    BaseQuestion <|-- FillBlank
    BaseQuestion <|-- OpenEnded
```

**Item type semantics.**

| Code | Input surface | Scoring path | Primary diagnostic signal |
|---|---|---|---|
| `MCQ_SINGLE` | Radio group | Deterministic exact match | Distractor to misconception mapping |
| `MCQ_MULTI` | Checkbox group | Deterministic partial credit | Under- versus over-generalization |
| `NUMERICAL_UNIT` | Number + unit parser | Symbolic + dimensional | Precision versus dimension versus concept failure |
| `FILL_BLANK` | Inline fields | Normalized string / SymPy equivalence | Recall slip versus terminology confusion |
| `OPEN_ENDED` | Rich text + KaTeX + image | Semantic rubric | Criterion-level deficiency |

**What the teacher actually does.** Picks the type that matches the question she is authoring. The type determines what she will be asked to provide (options, tolerance, required steps) and what diagnostic signal she will get back.

**Common misunderstanding.** The type is not cosmetic. A question marked `MCQ_SINGLE` when it is really multi-answer will have its scoring logic and its partial-credit behavior be wrong.

### Q. What is a "misconception code," and why is it called the cheapest signal?

**Short answer.** A misconception code is a short tag attached to a wrong multiple-choice option that names the specific mistake a student makes by choosing it. When a student selects that option, the system learns the misconception directly, with no inference at all.

**Why this exists.** Most diagnostic systems have to *infer* what a student misunderstood from patterns of wrong answers. That inference is probabilistic and can be wrong. A misconception code sidesteps inference entirely: the teacher already knows that a student who picks `5 N` when the answer is `6 N` is adding vectors wrongly, so the teacher labels that option once and the system gets a clean signal forever.

**How it works.** An MCQ option MAY carry a `misconception_code`. When present, selecting it emits a diagnostic observation directly, bypassing inference. The design documents call this "the cheapest and most reliable source of misconception signal in the system," and authoring tools should prompt for it.

**Worked example.** In the Newton's-second-law item we will follow throughout this guide, option A is `$4\text{ N}$` tagged `MISC_INCORRECT_SUBTRACTION`, option B is `$5\text{ N}$` tagged `MISC_VECTOR_ADD_FALLACY`, option D is `$1.5\text{ N}$` tagged `MISC_INVERSE_RELATION`, and the correct option C has `misconception_code: null`.

**What the teacher actually does.** When authoring options, writes one short code for each distractor that reflects a real, nameable student error. It takes seconds and pays off every time that question is used.

**Common misunderstanding.** This metadata is optional, so it is tempting to skip. But skipping it means those distractors become silent — the system knows the student was wrong, not *how* she was wrong.

## 2. The Big Picture: Why Build This At All?

### Q. What problem does this system actually solve?

**Short answer.** It shortens the loop between *a student answering a question* and *a teacher taking a defensible instructional action*.

**Why this exists.** Every teacher already collects answers. The expensive part is the gap between the pile of answers and a concrete, justified next step. Marking 40 open-ended scripts by hand takes hours and produces numbers ("6 out of 10") that say little about *what* to reteach. By the time a pattern is visible, the class has moved on. The system exists to close that gap: after an assessment, it should be obvious which concepts the class missed, which specific misconceptions are widespread, and which students need which prerequisite revisited — and that picture should be available within minutes, with evidence attached.

**How it works.** The system produces four linked records for every assessment: a structured item, a lossless response, a criterion-level evaluation, and a probabilistic prerequisite hypothesis. "Lossless" here means the student's actual answer is stored without being flattened into a score, so a teacher can always go back to the source. "Criterion-level" means an open-ended answer is not just 7/10 but 0.25 for stating the formula and 0.25 for the correct unit, so the deficiency is named. "Probabilistic prerequisite hypothesis" means the system does not claim "this student does not understand division"; it says "the evidence raises the probability that this student's gap is in fraction arithmetic" — a hypothesis, clearly labeled.

**Worked example.** Twenty students miss a Newton's-second-law question. Instead of "twenty wrong," the teacher sees: eleven chose the `MISC_VECTOR_ADD_FALLACY` distractor, six chose `MISC_INCORRECT_SUBTRACTION`, and criterion-level scoring of the open-ended version shows most earned the formula point but lost the substitution point. The instructional action — reteach substitution with worked examples, not the whole topic — is now defensible and specific.

**Common misunderstanding.** This is not an early-warning surveillance system. The overview explicitly states the system does not infer medical, psychological, family, or motivational state, and such features are prohibited at the schema level (see `08`). It reasons about *academic* evidence only.

### Q. Why four linked records? Could we not just store the score?

**Short answer.** A score alone cannot answer "why," and "why" is the only thing a teacher can act on. The four records are structured item, lossless response, criterion-level evaluation, and prerequisite hypothesis.

**Why this exists.** Each record answers a different question. The **structured item** answers "what was asked, exactly?" — which matters because a score is meaningless without the exact text and figure. The **lossless response** answers "what did the student actually produce?" — needed for appeals, for re-scoring, and for richer diagnostics later. The **criterion-level evaluation** answers "where in the reasoning did it break?" — the difference between "wrong" and "weak on units." The **prerequisite hypothesis** answers "what might be underneath this?" — a probabilistic guess about an earlier skill, with an explicit insufficient-evidence state.

**How it works.** These four records are written and linked by identifier so that a report can trace from a prerequisite hypothesis all the way back to the exact student sentence that produced it.

**What the teacher actually does.** Reads the highest-level view (class gaps, then student gaps) and drills down to the raw answer only when she wants to check the machine or discuss a specific student.

**If you skip this, what breaks.** You get a gradebook, not a diagnostic system — and gradebooks already exist.

### Q. Why not just use Google Forms, or the LMS the school already has?

**Short answer.** Those tools collect answers. They do not ingest a teacher's existing Word/PDF documents with formulas and figures, they do not map questions to a curriculum graph, and they do not evaluate open-ended reasoning at the criterion level.

**Why this exists.** This is the first question any administrator asks, so it deserves a concrete answer rather than a slogan. The gap is not "online quizzes" — Google Forms and learning management systems (LMSs) do that well. The gap is the whole chain *before* a question can be answered (converting real teaching materials into validated items) and *after* (turning answers into named misconceptions and prerequisite hypotheses).

**How it works.** Where the alternatives stop:
- A form tool gives you a blank form. The teacher still retypes every formula, re-uploads every figure, and hand-marks every open-ended answer.
- An LMS tracks completion and can auto-mark selected-response. It does not know that `MISC_VECTOR_ADD_FALLACY` is a thing, does not synthesize a rubric, and does not build a prerequisite graph over the local curriculum.
- Neither enforces that every item is mapped to an *active* curriculum concept before students can see it.

**Common misunderstanding.** "We could build this in a spreadsheet." You can run an assessment in a spreadsheet. What you cannot do cheaply in a spreadsheet is guarantee that every formula compiles, every rubric sums to the item's maximum score, every concept resolves in the curriculum graph, and duplicate items are flagged — all automatically, every time, for every teacher.

### Q. Where is the teacher still genuinely in charge?

**Short answer.** Everywhere that matters. The machine proposes; the teacher disposes. Automatic decisions are suggestions, and nothing publishes without a teacher action.

**Why this exists.** The design treats "provisional by default" as a principle: every machine output carries a confidence and a status, and only a teacher promotes it. This is both an ethical stance and a practical safeguard, because no automated scorer is reliable enough to be the final word on a student.

**How it works.** Tagging produces a primary concept with a confidence and a provenance trail showing how each retrieval stage voted. Rubric synthesis produces a draft. The validation gates can escalate an item to `REQUIRES_REVIEW`. In every case, the final promotion to the question bank is a teacher action, and the design's own runtime flow ends at "Teacher review & staging."

**What the teacher actually does.** Confirms, edits, or rejects. She is the last line and the owner of the decision.

**Common misunderstanding.** Being "in charge" does not mean doing all the work. It means spending her scarce attention on judgment calls — the borderline tag, the ambiguous distractor, the rubric criterion that does not fit the class — while the machine handles the mechanical 90%.

### Q. What is explicitly *not* in scope, so we do not over-promise?

**Short answer.** No general handwriting recognition (OCR — optical character recognition of arbitrary handwriting), and no ingestion of full copyrighted textbook text.

**Why this exists.** Stating non-goals prevents the project from quietly ballooning. Handwritten-source support is described as "a later, constrained capability," not a promise. Copyright is treated as a liability to be managed, not a feature: the engine stores official outcomes, licensed metadata, and page pointers rather than wholesale textbook content (see `08`).

**How it works.** The intake allowlist simply does not include photographed handwritten scripts. Content licensing is recorded per source, and publisher-licensed excerpts, when present, carry an expiry and are excluded from training or calibration unless the licence explicitly allows it.

**What the teacher actually does.** Uses digital authoring formats for the automated path, and keeps handwritten work in whatever manual process she already trusts.

**Common misunderstanding.** "No handwriting OCR" does not mean the system cannot accept an image *inside* a question — it does, as a figure. It means it will not try to read a student's handwritten essay from a photograph.

## Part II: Getting Questions In

## 3. Getting Documents In: Safe Intake and Math Extraction

### Q. Why does a simple file upload need an "intake gate" with six controls?

**Short answer.** Because uploaded documents are untrusted input. A `.docx` is a compressed archive of XML — a small file can hide a decompression bomb, an external-entity attack, or malware. The intake gate is the set of rules that makes parsing safe.

**Why this exists.** If the parser is fed a malicious document, the harm is not limited to a bad extraction: it can exhaust the server's memory, read local files, or run unbounded computations. The design principle is "untrusted input end to end" (see `01 §3.1` and `08`). Each control closes a specific attack.

**How it works.** Before parsing, every upload passes these controls:

| Control | Rule |
|---|---|
| Extension allowlist | `.docx`, `.xlsx`, `.csv`, `.pdf` only; macro-enabled formats rejected |
| MIME sniff | Magic bytes must agree with the extension; disagreement is a hard reject |
| Compressed-size ratio | Reject if $\text{uncompressed}/\text{compressed} > 100$ (zip bomb) |
| Absolute size | Reject $> 25$ MB; abort parsing past $2\times10^6$ XML nodes |
| XML parser | External entities and DTDs disabled; parser runs in a sandboxed subprocess with no network, a CPU-time cap, and a memory cap |
| AV | ClamAV scan with signature freshness check |

**Plain-language gloss of each line.**
- *Extension allowlist:* only the four file types we know how to parse safely. A macro-enabled format (like `.docm`) is rejected because macros are executable code. This is like a nightclub with a guest list.
- *MIME sniff:* "MIME" is the technical name for a file's declared content type. "Magic bytes" are the first few bytes of a file that reveal its true format. A file named `exam.docx` whose bytes say "I am actually an executable" is rejected — renaming does not fool the gate.
- *Compressed-size ratio:* Office files are zip archives. A "zip bomb" is a tiny file that expands to an enormous one when unzipped. Rejecting anything that expands more than 100 times stops the bomb before it detonates. The rule $>$100 is the threshold.
- *Absolute size and XML node cap:* even a legitimately large file should not consume unlimited resources. 25 MB is the ceiling for the upload; $2$ million XML nodes is the ceiling during parsing.
- *Sandboxed parser:* the parser runs in a separate, restricted process with no network access and hard caps on time and memory. If it misbehaves, it is killed without taking the main server down. "External entities and DTDs disabled" blocks a classic XML attack (XXE) where a document tricks the parser into reading local files.
- *Antivirus:* ClamAV, an open-source virus scanner, with a check that its signature database is fresh. A stale scanner is nearly useless.

**What the teacher actually does.** Just uploads. When a file is rejected, the reason is specific ("this file expands 400 times when unzipped"), not a generic error.

**If you skip this, what breaks.** One malicious or merely enormous upload can take the platform down for every teacher in the school.

### Q. Once a document is accepted, how is it actually taken apart?

**Short answer.** In four ordered steps: structure walk, math extraction, media extraction, and reading order resolution.

**Why this exists.** A Word document is a stream of paragraphs, tables, and floating objects — not a list of questions. We need to map that visual stream into meaningful content without losing position information, and we need to handle the things that do not sit neatly in the stream.

**How it works.**
1. **Structure walk.** Iterate the document body's children in document order, preserving paragraph style, numbering, and table position. "Document order" is simply the order a reader would read top to bottom. Style and numbering matter because the segmentation stage uses them to tell a stem from an option.
2. **Math extraction.** Inline and display equations are stored in OMML (Office Math Markup Language — Word's internal equation format). Each is transformed into LaTeX by the rules in the next question.
3. **Media extraction.** Embedded images are hashed, deduplicated, uploaded to object storage, and replaced in the extracted markdown by a stable placeholder token. So the text keeps a reference like an image link, and the image itself lives in storage.
4. **Reading order.** Text boxes and floating objects are attached to their nearest anchor paragraph. Objects that cannot be anchored are returned in a *quarantine list* for teacher placement rather than silently dropped.

**Worked example.** A physics question has a floating "apparatus" diagram to the right of the stem. During extraction the image is hashed, uploaded, and replaced by a token; during reading order it is anchored to the paragraph it visually belongs to, so the extracted markdown shows the stem, then the figure, then the question sentence — matching how a student reads it.

**What the teacher actually does.** Normally nothing. If an object could not be placed, she sees a quarantine list and drags it into position.

**Common misunderstanding.** Quarantine is a feature, not a failure. Silently attaching a figure to the wrong paragraph would be worse than asking the teacher one quick question.

### Q. What is OMML, and why convert equations to LaTeX at all?

**Short answer.** OMML is Word's proprietary equation format. LaTeX is the portable, standard math typesetting language that browsers can render (via KaTeX) and that scoring tools can inspect. We convert so the math survives leaving Word.

**Why this exists.** If we stored OMML, the formula would only be readable by Microsoft tools and invisible to the scoring engine, to search, and to the browser. LaTeX is plain text, universally understood, and can be compiled for display. A formula that cannot be rendered on the student's screen is not a formula; it is a gap.

**How it works.** The transform is a *structural rewrite of a tree*, not a find-and-replace on characters. This distinction matters: tree rewriting understands nesting (a fraction inside a square root inside a fraction), whereas naive text substitution breaks on nesting. Formally, given the OMML tree $\mathcal{T}$:

$$\text{LaTeX}(n) = \begin{cases}
\text{op}(n) & n \text{ is a text run} \\
\operatorname{fold}\big(\text{macro}(n),\ [\text{LaTeX}(c) \mid c \in \text{children}(n)]\big) & \text{otherwise}
\end{cases}$$

In plain language: if the node is a plain piece of text, its LaTeX is just that text. Otherwise, we look up the LaTeX command for that OMML element (its `macro`), recursively convert each child, and fold the converted children into the command in the right slots. For example, an `m:f` (fraction) node becomes `\frac{num}{den}`, where `num` and `den` are the recursively converted children.

The element mapping:

| OMML | LaTeX | OMML | LaTeX |
|---|---|---|---|
| `m:f` (fraction) | `\frac{num}{den}` | `m:rad` | `\sqrt[deg]{body}` |
| `m:sSup` | `{base}^{sup}` | `m:sSub` | `{base}_{sub}` |
| `m:nary` | `\sum_{}^{}` / `\int_{}^{}` | `m:func` | `\sin`, `\log`, … |
| `m:d` (delimiter) | `\left(…\right)` | `m:m` (matrix) | `\begin{matrix}…\end{matrix}` |

**Guarantees and limits.**
- The output MUST compile under KaTeX. KaTeX is the fast browser math renderer. "Compiles" means it turns into valid rendered math with no error. If the transform cannot map a node, it emits a `MATH_UNSUPPORTED_NODE` warning carrying the source span (the exact location in the document), and preserves the raw OMML as an attachment so no information is lost.
- Ambiguous constructs are emitted with explicit empty limits rather than guessed. The canonical example is an `m:nary` (a summation or integral sign) with no lower bound; instead of inventing a bound, the transform produces empty limits and raises a warning. Guessing would quietly change the mathematics.
- The transform is **idempotent** — a ten-dollar word for a simple property: running it again on its own output yields the same result. This makes retries and reprocessing safe.
- A property test asserts that for a corpus of document/math pairs, converting and compiling succeeds, and the rendered math is structurally equal to the source rendering. The documented target is at least 99% exact equality and 100% compilation.

**Worked example.** The Newton item's solution contains $F = m \cdot a$. Word stored that as OMML. The transform rewrites it to clean inline LaTeX, and the warning from an ambiguous operator is recorded as `AUTO_REPAIRED_TO_INLINE_MATH`.

**What the teacher actually does.** Reviews the item and sees the formula rendered exactly as in her Word file. If something could not be converted, she sees a warning and the original is preserved.

**If you skip this, what breaks.** Formulas appear as raw markup or vanish entirely, and the math gate (G1) has nothing valid to check.

## 4. Block Segmentation: Turning a Messy Document into Items

### Q. Why do we need to "segment" at all? The document already has a structure.

**Short answer.** To a human, a Word document visibly contains stems, options, and answer keys. To a parser, it is just a long list of paragraphs. Segmentation is the stage that decides which paragraphs belong to which item and which role each paragraph plays.

**Why this exists.** Without segmentation, extraction would produce one giant blob of text per file. The scoring engine needs to know where the stem ends, which lines are options, and where the solution begins.

**How it works.** Segmentation is a **deterministic finite-state machine** (FSM) over paragraph features. An FSM is a small set of states plus rules for moving between them, like a board game: based on what you see, you move to the next square. "Finite" means there are only a handful of states (here: Idle, Stem, Options, Solution). "Deterministic" means the same input always produces the same output — no randomness, no model guessing.

Let the feature vector for paragraph $p_i$ be

$$f_i = (\text{text}_i,\ \text{style}_i,\ \text{num}_i,\ \text{match}_i)$$

where $\text{text}_i$ is the paragraph's text, $\text{style}_i$ is its Word style (heading, list, body), $\text{num}_i$ is its numbering/indentation level, and $\text{match}_i$ classifies the paragraph's leading token against the delimiter lexicons:

| Class | Vietnamese | International |
|---|---|---|
| `STEM_START` | `Câu 3:`, `Bài 2.` | `Question 3:`, `Problem 2.` |
| `OPTION` | `A.`, `B.` | `(A)`, `B)` |
| `SOLUTION` | `Lời giải:`, `Đáp án:` | `Solution:`, `Answer:` |
| `INSTRUCTION` | `Hãy`, `Cho` + imperative | `Calculate`, `Explain` |

A "lexicon" here is just the finite list of words and symbols the system recognizes as markers of each type. It includes both Vietnamese and international forms so a teacher can paste materials from either tradition.

**The state machine.** The transitions:

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Stem: match(STEM_START)
    Stem --> Stem: no delimiter
    Stem --> Options: match(OPTION)
    Options --> Options: match(OPTION) or continuation
    Options --> Solution: match(SOLUTION)
    Solution --> Stem: match(STEM_START)
    Solution --> [*]: end
    Stem --> Stem: continuation paragraph
```

**Plain-language reading of the diagram.** The machine starts Idle. When it sees a stem-start marker (`Câu 3:`), it moves to Stem. While in Stem, any paragraph without a delimiter is treated as continuation of the stem. Seeing an option marker (`A.`) moves to Options, and further options or continuation lines stay in Options. Seeing a solution marker (`Lời giải:`) moves to Solution. A new stem-start moves back to Stem for the next item, or the end of the document finishes. This is exactly how a teacher's eye moves down the page.

**Worked example.** Consider:

```
Câu 3: Một vật có khối lượng m = 2 kg ...
A. 4 N
B. 5 N
C. 6 N
D. 1.5 N
Lời giải: Áp dụng định luật II Newton ...
Câu 4: ...
```

The machine goes Idle to Stem at `Câu 3:`, Stem to Options at `A.`, stays in Options through `D.`, moves to Solution at `Lời giải:`, then back to Stem at `Câu 4:`.

### Q. What happens when the document is ambiguous? Real exams are messy.

**Short answer.** Two disambiguation rules handle the common mess, and anything still unclear is escalated with a `SEGMENTATION_UNCERTAIN` marker rather than guessed.

**Why this exists.** Real materials contain multi-part questions where `A.` and `B.` appear *inside* a stem as sub-parts, not as answer options. A naive machine would read them as options and destroy the item.

**How it works.** The two documented rules:
- A paragraph beginning with an option token that also appears inside the stem is attached to the stem when its indentation exceeds the stem's *and* no prior options were open. In plain terms: if it is indented deeper than the stem and we have not yet started collecting options, it is a sub-part, not an option.
- If section content still cannot be assigned unambiguously, the block is emitted with `SEGMENTATION_UNCERTAIN` and the whole region is escalated to human review rather than guessed.

**What the teacher actually does.** Fixes the few uncertain regions in the editor. The vast majority of clean documents need no intervention.

**Common misunderstanding.** Escalation is not the machine failing; it is the machine refusing to be silently wrong. The documented precision target for stem/option boundaries is at least 0.98 on a hand-labeled exam corpus, and the uncertain path exists to keep errors out of that 0.02.

### Q. Why a deterministic state machine instead of just asking the AI to segment it?

**Short answer.** Reproducibility. A deterministic FSM gives the same segmentation for the same input every time, which is what makes ingestion *diffs* meaningful.

**Why this exists.** Imagine re-uploading a document after fixing one typo. If segmentation were LLM-driven, the model might assign boundaries slightly differently on the second run, and the system would report that dozens of items "changed" when really only one did. That noise destroys a teacher's ability to see what actually changed and destroys the software's ability to verify itself.

**How it works.** Because the FSM is deterministic, given the same input it produces the same segmentation. The design documents state this directly: the FSM is deterministic, and that is "what makes ingestion diffs meaningful."

**Common misunderstanding.** Deterministic does not mean dumb. The lexicons and the indentation rules encode real editorial knowledge; the point is that the rules are inspectable and repeatable, unlike a model's internal guess.

**If you skip this, what breaks.** Every re-upload becomes a confusing storm of spurious changes, and you can never trust that "nothing else changed."

## 5. Deduplication: Recognizing the Same Item Twice

### Q. Duplicates are annoying but harmless, right? Why make a whole stage of it?

**Short answer.** Duplicates inflate storage and, more importantly, confuse item diffs and diagnostic counts. The same question appearing twice can be counted as two independent pieces of evidence about a student.

**Why this exists.** Teachers reuse questions across years and classes, and copy-paste creates near-copies. Left unchecked, the bank fills with the same item under slightly different whitespace, and every downstream analysis double-counts it. Storage is the least of the problems.

**How it works.** Two content fingerprints are computed:

1. **Textual fingerprint.** A hash (a short fixed-length code computed from content, like a fingerprint) of the normalized stem: math replaced by canonical LaTeX, whitespace collapsed, case folded for Latin text. "Canonical LaTeX" means the same mathematical expression always produces the same string. "Whitespace collapsed" means runs of spaces become one. "Case folded" means capitalization is ignored for Latin letters. Within a tenant (a tenant is one school's isolated data space), an exact hash match is a duplicate, and the importer offers "link to existing" instead of insert.
2. **Visual fingerprint.** A 64-bit perceptual hash (pHash) per extracted image. A perceptual hash is a fingerprint of how an image *looks*, so two versions of the same diagram match even if the file bytes differ. Hamming distance $\le 6$ is treated as the same figure. Hamming distance is the count of differing bits between two fingerprints; 6 is the tolerance.

**Worked example.** The Newton item's stem hashes to `a8f9c1e2d4...` and its apparatus image has phash `0x7f8c12e9b04f32a1`. If a teacher re-uploads the same file, the text hash matches exactly and the image's Hamming distance is 0, so the importer links rather than inserts. If she uploads a re-cropped version of the same diagram, the pHash still differs by only a few bits (at most 6), so it is still recognized as the same figure.

**What the teacher actually does.** When a duplicate is detected, chooses "link to existing" or confirms it is genuinely a different item. The check provides a warning and a link, not a silent deletion.

**Common misunderstanding.** The visual threshold is deliberately loose (6 bits) because hand-cropped diagrams vary. The textual check is deliberately strict (exact match) because text differences often *are* meaningful.

## 6. Partial Success: Why One Bad Equation Does Not Kill the Upload

### Q. What happens when the system chokes on one item in a 40-question file?

**Short answer.** The other 39 still go through. Ingestion is not all-or-nothing; every item independently reports one of four statuses.

**Why this exists.** Imagine a teacher uploads a 40-question midterm, the one hundredth formula has a construct the converter cannot map, and the whole upload is rejected. She would have to find and fix the mystery before re-uploading — and would rightly conclude the system is not worth using. The design states the requirement plainly: a batch with three bad items MUST still stage the remaining good items.

**How it works.** The response reports, per item, one of:
- `EXTRACTED` — clean success.
- `EXTRACTED_WITH_WARNINGS` — success, but something needs attention (for example, a math node was repaired). The Newton item carries this status while its equation warning sits alongside it.
- `REQUIRES_REVIEW` — the pipeline could not make a safe automatic decision (for example, an unresolved concept), so a human must decide.
- `REJECTED` — the item cannot be used (for example, the answer key is inconsistent with the options).

Each status comes with a machine-readable reason code, and spreadsheet failures carry their exact cell coordinate.

**Worked example.** A 40-question upload returns 37 `EXTRACTED`, two `EXTRACTED_WITH_WARNINGS` (an auto-repaired equation, and a floating object in quarantine), zero `REQUIRES_REVIEW`, and one `REJECTED` because its MCQ key cites option E but only A–D exist. The teacher fixes the one rejected item and proceeds with the other 39 immediately.

**What the teacher actually does.** Works through the short list of non-clean items. The good items are already staged.

**Common misunderstanding.** `EXTRACTED_WITH_WARNINGS` is not "failed." It means "usable, but look here." Treating warnings as failures would defeat the entire purpose of partial success.

## 7. Structured Ingestion: Spreadsheets, CSV, and Rosters

### Q. Why support spreadsheets at all if Word/PDF ingestion is so much harder and richer?

**Short answer.** Because many teachers already keep a clean spreadsheet of items, and spreadsheets give the machine structured data with far less guessing. It is the lowest-effort, highest-fidelity path.

**Why this exists.** A spreadsheet has named columns and typed values, so there is no segmentation problem and no equation-discovery problem. Supporting it converts a teacher's existing workflow into a validated bank without forcing her to rewrite anything.

**How it works.** The importer expects this schema (see `05`):

| Column | Type | Required | Constraint |
|---|---|---|---|
| `external_code` | string | yes | unique per tenant |
| `item_type` | enum | yes | taxonomy of the item types above |
| `concept_code` | string | yes | resolves to an active node, else `REQUIRES_REVIEW` |
| `cognitive_level` | enum | yes | Bloom revised |
| `stem_markdown` | text | yes | all math must compile |
| `options_json` | JSON | conditional | required for MCQ; 2–8 options |
| `correct_answer` | text | yes | must be consistent with `item_type` |
| `unit` | string | conditional | required for `NUMERICAL_UNIT` |
| `tolerance_abs` / `tolerance_rel` | float | optional | $\ge 0$, not both zero |
| `rubric_json` | JSON | optional | synthesized if absent |
| `max_score` | float | yes | $> 0$ |

Some of these terms deserve a gloss. `external_code` is the teacher's own question label (like `Câu 3`), unique within her school. `concept_code` is the identifier of a curriculum node. `cognitive_level` uses the revised Bloom taxonomy — a standard ladder of thinking skills from recall to creation — and the system uses the Vietnamese four-level revision. `stem_markdown` is the question text in Markdown (a lightweight formatting notation), with math in LaTeX. `options_json` is the list of answer choices in JSON (a text data format that machines read reliably). `max_score` is the item's total point value.

**How it works, continued.** The parser *streams* rows, meaning it reads one row at a time and does not hold the whole sheet in memory (constant memory even for huge files). It validates the whole sheet before staging anything, so errors are collected rather than causing an abrupt abort. A malformed row is reported with its spreadsheet coordinate rather than killing the import.

**Worked example.** Row 14 has `item_type = NUMERICAL_UNIT` but leaves `unit` blank. The response says, in effect: "Row 14: `unit` is required for `NUMERICAL_UNIT`." The teacher fills cell F14 and re-imports; rows 1–13 still validated the same way and nothing was half-committed.

**Common misunderstanding.** "Streaming" and "validate the whole sheet first" sound contradictory but are not: the parser streams to avoid memory blowup, then reports all validation failures together before any item is staged.

### Q. Is CSV treated as a special case, and why care about encodings?

**Short answer.** CSV is treated as a single-sheet spreadsheet, with a dialect detector for delimiter, quote character, byte-order mark (BOM), and encoding. Encoding is assumed UTF-8, and a failed decode is escalated, never "mojibake'd."

**Why this exists.** Vietnamese text is full of diacritics, and a file saved in the wrong encoding turns meaningful characters into garbage. "Mojibake" is the name for that garbage (literally, character corruption). If the system silently accepted it, every formula and every Vietnamese term could be corrupted in the bank.

**How it works.** A "dialect detector" inspects the file's shape: is the separator a comma or a semicolon? Are fields quoted? Is there a BOM at the start? What encoding is it? If decoding fails, the file is escalated to a human rather than guessed at.

**What the teacher actually does.** Uploads the CSV. If the encoding is not UTF-8, she is told so explicitly and can re-export.

**Common misunderstanding.** CSV is not "just commas." Depending on locale, the delimiter may be a semicolon, and decimal separators may use commas. The dialect detector exists precisely so the teacher does not have to think about this.

### Q. What is the roster/result import, and how is it different?

**Short answer.** It imports *already-scored outcome codes* from school processes. That path never determines correctness; it ingests `(student_ref, item_ref, outcome_code)` and maps to concepts. It is the default, lowest-risk integration.

**Why this exists.** Many schools already score assessments in their own systems. Forcing those schools through this platform's scoring engine would be a barrier. The roster path lets the platform contribute diagnostics even when it is not the scorer.

**How it works.** Three fields go in: which student, which item, and what outcome code (correct/incorrect/partial, as the school defined it). The platform maps those to curriculum concepts and folds them into the mastery picture. Crucially, it does not re-derive whether the student was right — it trusts the school's determination.

**Common misunderstanding.** Because it never determines correctness, this path is deliberately the least capable and the safest. There is no risk of the platform second-guessing a school's grades.

## 8. The Accumulator Pattern: Watching a Question Grow Up

### Q. What is the "accumulator pattern," and why does the data grow as it moves?

**Short answer.** A raw item enters as a thin payload and gains metadata blocks — status, warnings, fingerprints, tags, cognitive level — as it moves through each phase. Each block answers a question the previous stage could not.

**Why this exists.** If all stages wrote into one flat, final record, you would lose the *provenance* of each decision: which stage added a warning, which stage repaired it, what each retrieval stage scored. The accumulator pattern preserves the whole history in one evolving object, so a reviewer can see exactly how the machine reached its conclusion.

**How it works.** Stage 0 (ingestion) adds extraction output and warnings. Stage 1 (sanitization) repairs artifacts and updates remediation status. Stage 2 (tagging) adds curriculum alignment and a cognitive dimension. Later stages add rubric and validation results. The object is enriched, not replaced.

### Q. What does the payload actually look like when it exits Stage 2?

**Short answer.** Here is the full Stage 2 payload for the Newton item, reproduced exactly from the design notes. We will explain every block afterward.

```json
{
  "item_index": 3,
  "external_code": "Câu 3",
  "status": "CONCEPT_TAGGED",
  "pipeline_version": "2.4.0",
  "warnings": [
    {
      "code": "MATH_UNSUPPORTED_NODE",
      "span": "m:nary[sub='']",
      "message": "Encountered ambiguous n-ary operator without lower limit; emitted empty limits.",
      "remediation_status": "AUTO_REPAIRED_TO_INLINE_MATH"
    }
  ],
  "content_fingerprint": {
    "stem_hash": "a8f9c1e2d4...",
    "media_phashes": ["0x7f8c12e9b04f32a1"]
  },
  "item_type": "MCQ_SINGLE",
  "stem_markdown": "Một vật có khối lượng $m = 2\\text{ kg}$ chuyển động với gia tốc $a = 3\\text{ m/s}^2$. Lực tác dụng vào vật như hình vẽ sau:\n\n![apparatus_1](media://tenants/tenant-1/media/img_a1b2c3.png)\n\nTính độ lớn lực tác dụng $F$.",
  "media_attachments": [
    {
      "id": "img_a1b2c3",
      "uri": "media://tenants/tenant-1/media/img_a1b2c3.png",
      "phash": "0x7f8c12e9b04f32a1",
      "mime_type": "image/png"
    }
  ],
  "answer_specification": {
    "options": [
      { "id": "A", "text": "$4\\text{ N}$", "misconception_code": "MISC_INCORRECT_SUBTRACTION" },
      { "id": "B", "text": "$5\\text{ N}$", "misconception_code": "MISC_VECTOR_ADD_FALLACY" },
      { "id": "C", "text": "$6\\text{ N}$", "misconception_code": null },
      { "id": "D", "text": "$1.5\\text{ N}$", "misconception_code": "MISC_INVERSE_RELATION" }
    ],
    "correct_option_ids": ["C"],
    "allow_multiple": false,
    "guessing_penalty": 0.0
  },
  "raw_solution_text": "Áp dụng định luật II Newton: $F = m \\cdot a = 2 \\cdot 3 = 6\\text{ N}$. Chọn đáp án C.",
  "curriculum_alignment": {
    "framework_id": "VN_MOET_GDPT_2018",
    "subject": "PHYSICS",
    "grade": 10,
    "domain": "DYNAMICS",
    "primary_concept": {
      "concept_id": "PHY_DYN_002",
      "canonical_name": "Định luật II Newton",
      "curriculum_code": "10.2.1.2",
      "confidence": 0.865,
      "tag_provenance": {
        "dense_score": 0.85,
        "lexical_prior": 0.92,
        "calibrated_llm_p": 0.86
      }
    },
    "secondary_concepts": [
      {
        "concept_id": "PHY_DYN_005",
        "canonical_name": "Khối lượng và Lực",
        "relation_type": "PREREQUISITE",
        "confidence": 0.72
      }
    ]
  },
  "cognitive_dimension": {
    "framework": "BLOOMS_REVISED_VN_4LEVEL",
    "level": "THONG_HIEU",
    "level_code": "L2_COMPREHENSION",
    "rationale": "Yêu cầu học sinh nhận biết công thức F = m.a và áp dụng tính toán trực tiếp với các đại lượng cơ bản."
  }
}
```

### Q. What does each block mean, and why is it there? (Walk through the payload block by block.)

**Short answer.** Each key is a promise about the item, added by a specific stage. Here is the plain-language meaning of every one, in the order they appear.

**Why this exists.** The payload is the item's medical chart: you should be able to read it and reconstruct what happened to the question and why.

**How it works, block by block.**
- `item_index` — the item's position in this batch (here, the third). It lets the system refer to "item 3 of this upload" even before a permanent identifier exists.
- `external_code` — the teacher's own label, `Câu 3`. The teacher finds *her* items by their labels, not by UUIDs.
- `status` — the item's lifecycle state, here `CONCEPT_TAGGED`. Statuses change as the item advances, and the status is what the teacher sees in the review queue.
- `pipeline_version` — the version of the pipeline that produced this payload (`2.4.0`). If the behavior of extraction ever changes, we can tell which items were processed by which logic.
- `warnings` — the list of things that were not perfect. The single entry here records that an ambiguous n-ary operator (a summation/integral with no lower limit) was encountered, with its exact source `span`, a human-readable `message`, and a `remediation_status` of `AUTO_REPAIRED_TO_INLINE_MATH`. Note that warnings *accumulate*: later stages can append, and the remediation status records what happened *to* the warning. This block is why a teacher can trust the system even when it warns.
- `content_fingerprint` — the deduplication fingerprints from Chapter 5: a `stem_hash` for the text and a list of `media_phashes` for the figures.
- `item_type` — `MCQ_SINGLE`, the taxonomy code that tells every downstream stage how to treat the item.
- `stem_markdown` — the question text, with LaTeX math and an image placeholder (`![apparatus_1](media://...)`) where the figure sits. Note the placeholder uses a stable `media://` URI rather than embedding the image, so the text stays lightweight and the figure can be deduplicated.
- `media_attachments` — the actual images, each with an `id`, a `uri`, its `phash`, and its `mime_type`. This is the other half of the placeholder: the text points, this list holds the real asset.
- `answer_specification` — everything about the answer. `options` lists each choice with its text and optional `misconception_code`; `correct_option_ids` names the key (`["C"]`); `allow_multiple` is `false` because this is single-answer; `guessing_penalty: 0.0` means standard scoring (a wrong choice simply earns nothing). The guessing penalty is a scoring concept covered in Chapter 12; for now, note only that it is recorded per item.
- `raw_solution_text` — the worked solution, stored as text so the system (and the teacher) can see the reasoning, not just the key.
- `curriculum_alignment` — the tagging result. It names the framework (`VN_MOET_GDPT_2018`, the Vietnamese Ministry of Education and Training's 2018 general education curriculum), subject, grade, and domain; then the `primary_concept` with its confidence and `tag_provenance`. The provenance is the key idea: `dense_score: 0.85`, `lexical_prior: 0.92`, and `calibrated_llm_p: 0.86` show exactly how each of the three retrieval stages voted. The `secondary_concepts` list holds related concepts; here `PHY_DYN_005` (Mass and Force) is marked as a `PREREQUISITE` with confidence 0.72.
- `cognitive_dimension` — the Bloom level. The framework is `BLOOMS_REVISED_VN_4LEVEL`, the level is `THONG_HIEU` (understanding/comprehension), the code is `L2_COMPREHENSION`, and the `rationale` explains *why*: the student must recognize the formula $F = m.a$ and apply it directly with basic quantities. This rationale is what makes the label auditable rather than arbitrary.

**Common misunderstanding.** The `confidence` of `0.865` is not three numbers averaged. It is the *fused* score from Chapter 9, computed as $\alpha s_k + \beta \hat{b}_k + \gamma p_k$ with the weights $0.40$, $0.15$, and $0.45$. The provenance block preserves the inputs so anyone can recompute it.

### Q. Trace "Câu 3" from Stage 0 to Stage 2. What actually changed at each step?

**Short answer.** At Stage 0 the equation is parsed and a warning is raised. At Stage 1 the sanitizer repairs the warning's artifact. At Stage 2 the item is tagged and gains its curriculum alignment and cognitive dimension.

**Why this exists.** Following one item end to end is the fastest way to understand the accumulator pattern.

**How it works, step by step.**
1. **Stage 0 (Ingestion).** The Word/OMML equation is parsed. Because the equation contains an ambiguous operator, the system generates the warning `MATH_UNSUPPORTED_NODE` for `m:nary[sub='']`. The item now exists with a warning and its extracted content.
2. **Stage 1 (Sanitization).** The AST (abstract syntax tree — the parsed tree of the expression) sanitizer converts the OMML artifact into clean inline LaTeX ($F = m \cdot a$). The warning's `remediation_status` becomes `AUTO_REPAIRED_TO_INLINE_MATH`. The item's status advances.
3. **Stage 2 (Tagging).** The three retrieval stages produce dense $s_1 = 0.85$, lexical $\hat{b}_1 = 0.92$, and LLM $p_1 = 0.86$, which fuse to `score_1 = 0.865`. This accepts concept `PHY_DYN_002` (Định luật II Newton) as the primary mapping, and the cognitive level is set to `THONG_HIEU`.
4. **Stage 3 (Rubric Synthesis).** An analytic rubric summing to $1.0$ point is generated with discrete criteria.
5. **Stage 4 (Validation Gates).** The item passes $G_1$ through $G_7$.
6. **Stage 5 (Teacher Review).** The teacher verifies and approves the item into the production bank.

**What the teacher actually does.** Sees the item in review with its warning (already auto-repaired), its proposed concept, its confidence, and its cognitive level. She approves or edits.

**If you skip this, what breaks.** You lose the audit trail. When someone asks "why did the system think this was about Newton's second law?", the provenance block is the answer.

## Part III: Understanding What a Question Tests

## 9. Concept Tagging: Finding the Curriculum Idea Behind a Question

### Q. Why bother mapping every item to a curriculum concept?

**Short answer.** Because nearly all useful diagnostics are concept-level, not item-level. "Student missed question 7" is almost never actionable; "student is weak on Newton's second law but solid on kinematics" is.

**Why this exists.** A question bank is a list of items; a curriculum is a graph of ideas. To move between them — to build mastery estimates, prerequisite backtracking, and gap matrices — every item must be attached to the concepts it assesses (see `01 §5.1` and `04`). Without that attachment, the platform can count correct answers but cannot say anything about learning.

**How it works.** Tagging is posed as a *retrieval plus re-ranking* problem: given the normalized item text $q$, propose the curriculum concepts it assesses. The system does this in three stages, then fuses their votes and applies a strict acceptance rule.

### Q. What is the three-stage tagging architecture, at a glance?

**Short answer.** Dense retrieval (semantic similarity), lexical prior (exact keyword rarity), and LLM re-ranking with abstention; then a weighted fusion and a threshold decision.

**Why this exists.** Each stage covers the others' blind spots. Dense retrieval understands paraphrases but blurs similar principles; lexical matching is precise on rare terms but blind to paraphrase; the LLM can read for intent but is overconfident. Fusing all three is more robust than trusting any one.

**How it works.**

```mermaid
flowchart TD
    Q["Input item text q"] --> S1
    subgraph S1["Stage 1: Dense Retrieval"]
        E1["Embed q into vector space (d = 1024)"]
        E2["HNSW cosine similarity: s_k = <e(q), e(c_k)>"]
        E3["Top-m candidates (default m = 10)"]
        E1 --> E2 --> E3
    end
    S1 --> S2
    subgraph S2["Stage 2: Lexical Prior"]
        L1["Exact curriculum terms and token matching"]
        L2["Sparse score: b_k = sum of idf(t)"]
        L1 --> L2
    end
    S2 --> S3
    subgraph S3["Stage 3: LLM Re-ranking with Abstention"]
        R1["Label each candidate: PRIMARY, SUPPORTING, or NO"]
        R2["Calibrated probability p_k in [0, 1]"]
        R1 --> R2
    end
    S3 --> F
    subgraph F["Hybrid Fusion Score"]
        FS["score_k = alpha s_k + beta b_hat_k + gamma p_k"]
        FP["Defaults: alpha = 0.40, beta = 0.15, gamma = 0.45"]
        FS --> FP
    end
    F --> D["Decision rule and abstention"]
```

**Common misunderstanding.** The three stages are not three independent answers to pick from. They are three *signals* that are combined arithmetically, and the strict acceptance rule can still reject the result.

### Q. Stage 1: What is an embedding, what is cosine similarity, and what does "dense retrieval" mean?

**Short answer.** An embedding turns a sentence into a list of numbers (a vector) that encodes its meaning. Cosine similarity measures the angle between two such vectors: close in meaning means a small angle. Dense retrieval means searching by that meaning rather than by exact words.

**Why this exists.** A student can write "a 2 kg object accelerates at 3 m/s², find the force" while the syllabus says "Newton's second law: F = ma." The words barely overlap, but the meaning is identical. Dense retrieval catches this; keyword search alone would not.

**How it works.** Embed $q$ and each active concept description with a shared encoder into $\mathbb{R}^d$ (the suite assumes $d = 1024$, meaning 1,024-dimensional vectors). "Shared encoder" means the same model converts both questions and concepts, so their vectors live in the same meaning-space and can be compared. With $\ell_2$-normalized vectors (vectors scaled to length 1), similarity is the cosine:

$$s_k = \langle e(q),\, e(c_k) \rangle = \frac{e(q)\cdot e(c_k)}{\lVert e(q)\rVert\,\lVert e(c_k)\rVert}$$

Here $e(q)$ is the vector for the question, $e(c_k)$ is the vector for candidate concept $k$, the dot product measures directional alignment, and dividing by the lengths removes any bias from vector length. $s_k \approx 1.0$ means high semantic alignment (angle near $0^\circ$); $s_k \approx 0.0$ means orthogonal, i.e., unrelated (angle near $90^\circ$). The system retrieves the top $m$ candidates by approximate nearest neighbour (HNSW — Hierarchical Navigable Small World, a graph index that finds close vectors quickly without comparing against all of them), with $m = 10$ by default.

**Worked example (the full 3D calculation).** Suppose a simplified 3D space with axes `[Dynamics/Forces, Biology, Units/Math]`.

- Query $q$ ("A 2 kg object accelerates at 3 m/s², find force"): $e(q) = [3.0, 0.0, 1.0]$
- Concept $c_1$ (Newton's 2nd Law, $F=ma$): $e(c_1) = [4.0, 0.0, 2.0]$
- Concept $c_2$ (Plant Photosynthesis): $e(c_2) = [0.0, 5.0, 0.0]$

For **Concept 1**:
1. Dot product: $e(q) \cdot e(c_1) = (3 \times 4) + (0 \times 0) + (1 \times 2) = 14.0$
2. Magnitudes: $\lVert e(q)\rVert = \sqrt{3^2 + 0^2 + 1^2} = \sqrt{10} \approx 3.162$ and $\lVert e(c_1)\rVert = \sqrt{4^2 + 0^2 + 2^2} = \sqrt{20} \approx 4.472$
3. Cosine score: $s_1 = \dfrac{14.0}{3.162 \times 4.472} = \dfrac{14.0}{14.142} \approx \mathbf{0.990}$ (a match)

For **Concept 2**: $e(q) \cdot e(c_2) = (3 \times 0) + (0 \times 5) + (1 \times 0) = 0.0 \implies s_2 = \mathbf{0.0}$ (no match)

The point of the example: even a large biology vector (length 5) scores zero because it points in an unrelated direction. Direction, not magnitude, is what matters.

**Common misunderstanding.** Two sentences can be semantically similar without sharing a single word, and that is exactly why dense retrieval exists. It is the search-engine intuition: type a plain-language query and get conceptually relevant pages, not only pages containing your exact words.

### Q. Stage 2: What is IDF, and why add a lexical prior on top of embeddings?

**Short answer.** IDF (inverse document frequency) measures how rare a term is across the curriculum; rare terms carry more signal. The lexical prior rewards exact overlap with the curriculum's own terminology, because that precision is what embeddings sometimes blur.

**Why this exists.** Embeddings understand paraphrase but can blur distinctions between related principles — Newton's first, second, and third laws all live near each other in meaning-space. An exact keyword match on "định luật II" (second law) is a strong, precise signal that the embedding might miss or dilute. The lexical prior grounds retrieval in exact matches, weighting each matched word by its global rarity.

**How it works.** The sparse score is

$$b_k = \sum_{t \in T(q) \cap T(c_k)} \text{idf}(t)$$

where $T(q)$ is the set of terms in the question, $T(c_k)$ is the set of terms in concept $k$, and the sum runs over their intersection. Each shared term contributes its IDF weight. IDF is high for rare terms and low for common ones; the standard formula (used by BM25) is

$$\text{IDF}(t) = \ln\left(1 + \frac{N - \text{df}(t) + 0.5}{\text{df}(t) + 0.5}\right)$$

where $\text{df}(t)$ is the number of concept records containing term $t$.

**Worked example (the IDF calculation).** Let corpus size $N = 1,000$ concepts. Question terms: `{"vật", "khối lượng", "gia tốc", "lực"}`. Concept terms: `{"Định luật II", "Newton", "khối lượng", "gia tốc", "lực", "vật"}`. The intersection is `{"vật", "lực", "khối lượng", "gia tốc"}`. With the simplified illustrative weights:

- $\text{idf}(\text{"vật"}) = \ln(1000/800) = 0.22$ (very common across physics)
- $\text{idf}(\text{"lực"}) = \ln(1000/300) = 1.20$ (moderate frequency)
- $\text{idf}(\text{"khối lượng"}) = \ln(1000/150) = 1.90$ (specialized term)
- $\text{idf}(\text{"gia tốc"}) = \ln(1000/50) = 3.00$ (narrow technical term)

Score: $b_k = 0.22 + 1.20 + 1.90 + 3.00 = \mathbf{6.32}$.

Notice the effect: "gia tốc" (acceleration) is worth almost fourteen times as much as "vật" (object). That is the whole point of IDF — it automatically discounts words that appear everywhere and amplifies words that mean something.

**Common misunderstanding.** IDF is not computed over the incoming question. It is fixed in advance.

### Q. Does the incoming question affect IDF? What is $N$?

**Short answer.** No, the incoming question never affects IDF. IDF is computed strictly on the static curriculum database — the concept catalogue. $N$ is the total number of distinct concept descriptions in the curriculum index ($|\mathcal{C}|$, or `len(concepts)` in the code).

**Why this exists.** The code comment states the rule: corpus statistics use concept descriptions only, never held-out observations. The incoming question is an *ephemeral query*. Letting it change IDF would cause non-determinism (the same question could score differently depending on what else was asked), data leakage (a single question would leak information about itself into the statistics), and query latency overhead (you would have to recompute statistics on every query).

**How it works.** Concept descriptions and their term frequencies are computed offline and frozen. At query time, the system only looks up the precomputed weights.

**Common misunderstanding.** "Corpus" does not mean "all the questions." It means the concept catalogue. This keeps the lexical signal stable and reproducible.

### Q. What is BM25, and how does term-frequency saturation work?

**Short answer.** BM25 is the standard modern keyword-ranking formula. It adds two refinements to raw IDF: it *saturates* term frequency (repeating a word helps, but with diminishing returns) and it *penalizes* long documents.

**Why this exists.** The naive approach, linear TF-IDF, multiplies a term's weight by how many times it appears. Repeat "force" ten times and the score multiplies by ten. That is wrong for text: a teacher who happens to write "force" four times does not make the question four times more relevant to Newton's law. BM25 replaces the linear multiplier with a curve that rises quickly then flattens.

**How it works.**

$$\text{Score}_{\text{BM25}}(Q, D) = \sum_{t \in Q \cap D} \text{IDF}(t) \cdot \frac{f(t, D) \cdot (k_1 + 1)}{f(t, D) + k_1 \cdot \left(1 - b + b \cdot \frac{|D|}{\text{avgdl}}\right)}$$

Core parameters: $k_1 = 1.2$ governs term-frequency saturation; $b = 0.75$ governs document-length penalization; $|D|$ is the length (total word count) of concept $D$; $\text{avgdl}$ is the average concept word count across the syllabus.

**The saturation table.** The term-frequency multiplier is bounded at $(k_1 + 1) = 2.2$:

- 1 occurrence: multiplier $\approx 1.0$
- 2 occurrences: multiplier $\approx 1.38$
- 5 occurrences: multiplier $\approx 1.77$
- 100 occurrences: multiplier $\approx 2.18$ (hard cap at $2.2$)

This is the "diminishing returns" curve in numbers. Going from one occurrence to two improves the score by 38%; going from five to one hundred improves it by only another 23% and never exceeds 2.2. Contrast this with linear TF-IDF, where 100 occurrences would multiply the score by 100.

**Worked example.** For an average-length concept ($|D| = \text{avgdl}$) with a single occurrence of the term, the multiplier is $\frac{1 \cdot (k_1 + 1)}{1 + k_1} = 1.0$, exactly. So for average documents and single occurrences, BM25 reduces to pure IDF weighting — which is precisely the design's simple $b_k$ formula.

**Common misunderstanding.** Saturation does not mean "repetition never matters." It means repetition matters with decreasing returns, which matches how language actually works.

### Q. In BM25, what is the difference between "$f(t, D)$" and "the length of the concept"?

**Short answer.** They are different things and must not be mixed up. $|D|$ is the concept's total token count, living in the denominator's length-normalization term. $f(t, D)$ is how many times one specific term appears in that concept.

**Why this exists.** The formulas look superficially similar, so it is easy to confuse a term-frequency factor with a document-length factor. The design notes state the distinction as an explicit inequality: $f(t, D) \cdot (k_1 + 1) \neq \text{length of concept}$.

**How it works.** Three pieces:
- $|D|$ (concept length): the total token count of the concept text, appearing exclusively in the denominator under $\frac{|D|}{\text{avgdl}}$. Its job is to stop a long concept from dominating just by containing more words.
- $f(t, D)$ (term frequency): how many times term $t$ appears in concept $D$. Its job is to reward repeated mentions of the *same* term.
- $(k_1 + 1)$: a mathematical calibration constant ensuring that for an average document ($|D| = \text{avgdl}$), a single-word occurrence ($f = 1$) produces an exact multiplier of $1.0$: $\frac{1 \cdot (k_1 + 1)}{1 + k_1} = 1.0$.

**Common misunderstanding.** The number $k_1 + 1 = 2.2$ is not a length. It is the ceiling of the term-frequency multiplier.

### Q. Why does the production code sometimes use simple binary term overlap instead of full BM25?

**Short answer.** For very short texts — exam questions and syllabus standards of about 20 to 30 words — what matters is the *presence or absence* of rare vocabulary, not how many times a word repeats. The code therefore uses binary term presence in the overlap measure, matching the classical Binary Independence Model (BIM).

**Why this exists.** Counting repetitions in short prompts causes distortion. A teacher repeating "force" four times does not make the question four times more relevant to Newton's law. Presence of the rare term is the signal.

**How it works.** In the design spec and evaluator, term overlap uses binary presence. The reference implementation:

```python
def lexical(text, concepts):
    terms = set(normalized(text).split())
    return {
        cid: len(terms & set(normalized(description).split()))
        / max(len(set(normalized(description).split())), 1)
        for cid, description in concepts.items()
    }
```

**Prose explanation of the code.** The function takes the item text and a dictionary of concepts. It normalizes and splits the text into a set of words, so repetition is discarded (a set keeps each word at most once). Then, for each concept, it intersects the question's word set with the concept description's word set, counts the shared words, and divides by the number of distinct words in the concept description (guarding against division by zero with `max(..., 1)`). The result is a per-concept overlap ratio in $[0, 1]$: the fraction of the concept's vocabulary that the question also uses. Because sets are used on both sides, this is binary TF in practice — matching the BIM rationale.

**Common misunderstanding.** This does not contradict the BM25 discussion. The design spec formulates Stage 2 as an unweighted sum of IDFs to capture the *idea* of a lexical prior; the production engine implements full BM25 with $k_1 = 1.2$ and $b = 0.75$. When term frequency is 1 and lengths are uniform, BM25 reduces to $b_k = \sum \text{idf}(t)$. The binary-overlap helper is the short-text evaluation path. They are consistent layers of the same idea, and the relationship is spelled out in the next question.

### Q. How does the design spec's $b_k$ relate to the production BM25 engine?

**Short answer.** The spec's $b_k = \sum \text{idf}(t)$ is the conceptual core; production BM25 is the full formula that reduces to it in the uniform case. Raw BM25 scores are unbounded, so they are min-max normalized to $[0, 1]$ as $\hat{b}_k$ before fusion.

**Why this exists.** A design document needs a clear, explainable formula; a production engine needs robustness to term frequency and document length. Rather than pick one, the system documents the relationship so reviewers can verify they are the same idea.

**How it works.**
- **System design spec:** formulates Stage 2 as an unweighted sum of IDFs ($b_k = \sum \text{idf}(t)$) to capture the concept of a lexical prior.
- **Production engine:** implements full BM25 ($k_1 = 1.2$, $b = 0.75$). When term frequency $f(t, c_k) = 1$ and lengths are uniform, BM25 reduces directly to $b_k = \sum \text{idf}(t)$.
- **Normalization:** because BM25 produces unbounded raw scores ($0 \dots 25+$), they are min-max normalized to $[0, 1]$ before linear combination with $s_k$ and $p_k$. Min-max normalization rescales the smallest raw score in the candidate set to 0 and the largest to 1, with everything else proportionally in between.

**Common misunderstanding.** $\hat{b}_k$ is not the same number as $b_k$. The hat marks the normalized version, and only $\hat{b}_k$ is safe to add to cosine similarities and probabilities, which already live in $[0, 1]$.

### Q. Stage 3: What does the LLM actually do, and what is "abstention"?

**Short answer.** The LLM reads each top candidate and labels it `PRIMARY`, `SUPPORTING`, or `NO`, quoting the evidence span. It produces a calibrated probability $p_k\in[0,1]$ that the candidate is `PRIMARY` or `SUPPORTING`. Abstention means the LLM (and the system as a whole) is allowed to say "none of these," rather than being forced to choose.

**Why this exists.** Dense and lexical retrieval produce a shortlist of plausible concepts; the LLM reads for intent and can separate the genuinely central concept from mere topical overlap. Abstention is essential: forcing a choice would create false positives, and a wrong concept tag corrupts diagnostics far more than a missing one.

**How it works.** The model is asked to label each candidate and to quote the specific span of the item that supports its label. The evidence span matters because it makes the machine's reasoning checkable by a teacher. The probability $p_k$ is *calibrated* — meaning the system corrects the LLM's raw confidence so that a stated 80% really corresponds to about 80% agreement in practice. (How that correction works is Part VII.)

**Worked example.** For "Câu 3," the LLM labels `PHY_DYN_002` (Định luật II Newton) as `PRIMARY`, quoting the solution line "Áp dụng định luật II Newton: $F = m \cdot a$," and assigns $p_1 = 0.86$.

**Common misunderstanding.** The evidence span is not decoration. If the validator later checks a rubric criterion's decidability, or a teacher asks why a tag was proposed, the evidence span is the receipt.

### Q. Score fusion: Why add the three scores instead of multiplying them?

**Short answer.** Three reasons: IDFs are already logarithms, multiplication behaves as a hard AND that can zero out a correct answer, and a weighted sum with weights summing to one is guaranteed to stay in $[0,1]$, which makes the thresholds stable.

**Why this exists.** It is tempting to think "combine signals" means "multiply confidences" — that is what naive probabilistic systems do. But a hard AND is brittle: if any signal is zero, everything is zero.

**How it works.** The fused score is

$$\text{score}_k = \alpha s_k + \beta \hat{b}_k + \gamma p_k, \qquad \alpha + \beta + \gamma = 1$$

with defaults $\alpha = 0.40$, $\beta = 0.15$, $\gamma = 0.45$. Three justifications:

1. **Log-space odds ($\sum \text{idf}$).** IDF values are logarithms ($\ln$). In probability theory, multiplying probabilities equals adding their logarithms: $\ln(P_1 \times P_2) = \ln(P_1) + \ln(P_2)$. Adding IDFs corresponds to multiplying probabilities. So the additive form is not arbitrary — it is the natural scale for the lexical signal.
2. **Preventing the conjunctive ("zero-kill") failure.** Multiplication behaves as a hard Boolean AND. If a student writes an informal question with zero exact keyword overlap with the syllabus definition, then $\hat{b}_k = 0$:
   - Multiplying: $\text{score} = s_k \times 0 \times p_k = \mathbf{0}$ — a false negative, rejecting a correct match.
   - Adding: $\text{score} = 0.40(0.92) + 0.15(0.0) + 0.45(0.95) = \mathbf{0.795} \ge 0.62$ — accurate detection.
3. **Convex combination bounded in $[0,1]$.** Because $\alpha + \beta + \gamma = 1$, the composite score remains strictly in $[0, 1]$, enabling stable calibration thresholds ($\tau_{\text{acc}} = 0.62$) and separation margins ($\delta = 0.08$).

The numeric example is the heart of it: a perfect semantic match (0.92) and a confident LLM (0.95) should not be discarded merely because a student phrased things informally and produced no exact keyword overlap. Addition lets the two strong signals carry the decision; multiplication would let one zero veto everything.

**What the teacher actually does.** Benefits without knowing: an informally worded but clearly on-topic question still gets tagged correctly.

**Common misunderstanding.** $\alpha + \beta + \gamma = 1$ is not cosmetic. It is what bounds the output and keeps the threshold meaningful across items.

### Q. What is the decision rule, and why require *both* a high score and a gap?

**Short answer.** Accept concept $k$ only if its fused score is at least $\tau_{\text{acc}} = 0.62$ AND it beats the runner-up by at least $\delta = 0.08$.

**Why this exists.** A high score alone is not enough. If two concepts both score around 0.70, the system is genuinely unsure which one the item tests, and picking the higher one would be a coin flip that corrupts diagnostics. The margin requirement forces the system to be not only confident but *distinctly* confident. A wrong primary mapping corrupts student diagnostics far more than a missing one — so the system abstains.

**How it works.**

$$\text{accept } k \iff \text{score}_k \ge \tau_{\text{acc}} = 0.62 \ \wedge\ (\text{score}_{(1)} - \text{score}_{(2)}) \ge \delta = 0.08$$

where $\text{score}_{(1)},\text{score}_{(2)}$ are the top two scores. If no candidate passes, the item is staged with **no** primary mapping and an explicit `LOW_CONFIDENCE_TAGGING` warning.

**Worked example.** In the Newton case, the fused score for `PHY_DYN_002` is $0.865$, comfortably above $0.62$. If the next-best candidate scores $0.78$, the gap is $0.085 \ge 0.08$, so it is accepted. If the next-best scored $0.80$, the gap would be $0.065 < 0.08$, and the item would abstain — even though the top score is high.

**What the teacher actually does.** When she sees `LOW_CONFIDENCE_TAGGING`, she assigns the concept herself. The system deliberately asked her rather than guessing.

**Common misunderstanding.** Abstention is not a system failure. The design calls it a feature and reports a target abstention rate of at most 15% on a held-out adjudicated set, with top-1 accuracy of at least 0.85 on the items it does accept.

### Q. Why Multilingual E5 for the dense encoder, and why were the alternatives rejected?

**Short answer.** Multilingual E5 is small (~118M parameters), fast on CPU (<10 ms), has asymmetric search-aware training, supports Vietnamese, and can be served in constant time by caching concept vectors. The alternatives are either weaker on retrieval, heavier, slower, or violate the no-external-API constraint.

**Why this exists.** The encoder is the one model that must run on every item, locally, cheaply, without sending data out. Choosing it is a real engineering decision with measurable tradeoffs, and the design documents the comparison so the choice is auditable (see `2.md §11`).

**How it works.** The dense retriever in Stage 1 uses Multilingual E5 (`multilingual-e5-small`). Four reasons:
1. **Asymmetric training.** It uses `query: ` and `passage: ` task prefixes designed specifically for search, matching questions to standards. "Asymmetric" means the two sides of the comparison are different things (a short question versus a longer standard), and the model was trained to bridge that gap.
2. **Vietnamese language support.** Strong multilingual pre-training covering Vietnamese scientific terminology.
3. **Local CPU footprint.** About 118M parameters and under 10 ms latency on CPU, with no GPU and no paid external API.
4. **$O(1)$ serving via vector caching.** Concept vectors $e(c_k)$ are precomputed offline. At runtime the system only encodes $e(q)$ and performs a dot product. "$O(1)$" means the per-query cost does not grow as the number of concepts grows — because the expensive part was done once, in advance.

**The alternatives table.**

| Model | Speed / Footprint | Strengths | Drawbacks / Why Rejected as Primary |
|---|---|---|---|
| Multilingual E5-small | Very fast (<10 ms CPU) | Asymmetric search pretraining; strong Vietnamese representation | Candidate evaluated and implemented |
| MiniLM-L12-v2 | Ultra-fast | Low latency | Symmetric STS only; scored poorly on benchmark top-1 (45.65%) |
| PhoBERT | Fast | Native Vietnamese language depth | Requires complex syllable segmenter (`PyVi`); AGPL-3.0; lacks retrieval pretraining |
| BGE-M3 | Slow on CPU | Dense + sparse + multi-vector; state-of-the-art | 568M parameters; too heavy for edge CPU |
| Cross-Encoder | Extremely slow ($O(N)$) | Full cross-attention; highest accuracy | Cannot cache concept vectors; requires $N$ forward passes per query; reserved for Stage 3 re-ranking |
| Proprietary APIs (OpenAI / Cohere) | Network bound | Zero local hosting | Violates strict local-only, zero-data-leakage, and no-cost invariants |

**Plain-language gloss of the rejections.** MiniLM is fast but was trained for symmetric similarity ("are these two similar?") rather than asymmetric search ("find the passage that answers this query?"), and its benchmark top-1 was only 45.65% — too weak. PhoBERT knows Vietnamese deeply but needs an extra syllable segmenter, carries the AGPL-3.0 licence (a strong copyleft licence that would constrain the product), and was not pretrained for retrieval. BGE-M3 is state-of-the-art but 568M parameters is simply too heavy for a school's CPU. A Cross-Encoder is the most accurate but must re-process the question against every concept ($O(N)$ forward passes), so it cannot be cached — it is reserved for the small top-$m$ shortlist in Stage 3. Proprietary APIs would send school data to a third party and cost money; both violate explicit invariants.

**Common misunderstanding.** "Local-only" is not just a cost preference. It is a data-governance requirement: student-derived text must not leave the boundary unnecessarily, and the design treats PII (personally identifiable information) egress as a critical risk.

## Part IV: Building the Marking Guide

## 10. Rubric Synthesis: Turning an Answer Key into a Fair Marking Guide

### Q. Why does the system synthesize rubrics instead of just using the teacher's answer key?

**Short answer.** An answer key says whether the final result is right. A rubric says *where in the reasoning* the student succeeded. For open-ended questions, criterion-level detail is the entire diagnostic value, and hand-writing a good rubric for every open-ended item is slow.

**Why this exists.** If an open-ended answer is judged only by whether it matches a sample solution, the system can say "wrong" but not "specifically, you set up the formula correctly and then substituted the wrong value." That specificity is what lets a teacher reteach precisely. Writing rubrics by hand is genuinely time-consuming, so the system drafts one and the teacher confirms.

**How it works.** For open-ended or dual-format questions, the system synthesizes an analytic rubric (see `01 §5.3`). "Analytic" means the score is built from separate criteria rather than a single holistic judgment. Each criterion has a weight $w_i$, required elements $\text{RE}_i$, and quality tiers. The synthesizer's objective is to maximize criterion coverage of the item's learning outcome subject to hard constraints:

$$\max_{k,\,w,\,D} \ \ \text{coverage}(D) \quad \text{s.t.} \quad \sum_{i=1}^{k} w_i = M,\ \ w_i > 0,\ \ k \le k_{\max} = 6,\ \ D \models \mathcal{C}$$

where $M$ is `max_score`, $D$ is the generated rubric, $k$ is the number of criteria, and $\mathcal{C}$ is the constraint set below. In words: cover as much of the outcome as possible, but the criterion weights must sum exactly to the item's maximum score, each weight must be positive, there can be at most six criteria, and the rubric must satisfy all constraints.

**Worked example.** For the Newton item, the final rubric has four criteria at 0.25 each, totaling $1.00$:
- `CRIT_FORMULA`: 0.25 pt (states $F = m \cdot a$)
- `CRIT_SUBSTITUTION`: 0.25 pt (substitutes $F = 2 \cdot 3$)
- `CRIT_CALCULATION`: 0.25 pt (result $= 6$, with error-carried-forward enabled)
- `CRIT_UNIT`: 0.25 pt (units stated as N)

"Error-carried-forward" means a student who slips in arithmetic but used the right formula is not punished twice: the calculation point accounts for the slip, but the unit point can still be earned.

**Common misunderstanding.** The weights are not the teacher's opinion of importance alone. They must satisfy the constraint that they sum exactly to the maximum score, so the synthesis is a constrained optimization, not a free-form suggestion.

### Q. What is the generate–validate–repair loop, and what does the 1.25-to-1.00 example show?

**Short answer.** The LLM drafts a rubric, a deterministic validator checks it, and if a constraint fails, the validator returns the exact violated constraints and the LLM repairs. In the example, a draft summing to 1.25 fails the sum constraint and is repaired to 1.00.

**Why this exists.** The LLM cannot be trusted to satisfy additive constraints exactly. It can produce beautiful prose and still add up to the wrong number. Rather than trusting the model's arithmetic, the system checks it and asks for a fix.

**How it works.** The loop:
1. **Generate.** The LLM drafts criteria, for example $0.5 + 0.5 + 0.25 = 1.25$ pts.
2. **Validate.** The deterministic validator fails constraint C1 (total exceeds $M = 1.0$ pt by $+0.25$).
3. **Repair.** The LLM receives a targeted defect report and redistributes points.
4. **Pass.** Re-validated, the rubric cleanly sums to $1.00$ pt with the four 0.25-pt criteria above.

The loop terminates on success or after $R = 3$ iterations, at which point the rubric is staged as `REQUIRES_REVIEW`.

**What the teacher actually does.** Sees a rubric that already sums correctly and reads naturally. If three repair attempts failed, she gets it flagged and finishes it herself.

**If you skip this, what breaks.** Rubrics that do not sum produce systematically wrong total scores, and there is no clean way to fix them after the fact.

### Q. What are the constraints C1–C7, and why does each exist?

**Short answer.** Seven constraints, each closing a specific failure. They range from "the points must add up" to "the rubric must not leak the answer."

**Why this exists.** A rubric is a scoring contract. If any of these properties is missing, the contract is not enforceable by the scoring engine.

**How it works.** The full constraint set:

| ID | Constraint | Rationale |
|---|---|---|
| C1 | $\sum_i w_i = M$ within $10^{-6}$ | Scores must be storable as a total |
| C2 | Tiers strictly increase in score and in described quality | Enables monotone interpretation |
| C3 | Tier scores $\in [0, w_i]$ | A criterion cannot exceed its weight |
| C4 | Misconception deduction $\le w_i$ | Prevents negative criterion scores |
| C5 | Every `required_element` is decidable from text or a formula | Otherwise evidence quoting fails |
| C6 | Each item learning outcome is covered by at least one criterion | Prevents under-specification |
| C7 | No criterion text contains a literal model answer in full | Prevents prompt leakage into feedback |

**Plain-language gloss.**
- **C1** is arithmetic: the weights must sum to the item's maximum score, to within one millionth. Otherwise the total is not storable consistently.
- **C2** means a higher tier must be better in *both* numbers and meaning. If a tier gives more points but describes worse work, the rubric is internally contradictory.
- **C3** says a single criterion's tier cannot award more than that criterion's weight. You cannot award 0.5 out of a criterion worth 0.25.
- **C4** says a misconception deduction cannot push a criterion below zero. A student should not score negative on one criterion.
- **C5** is the decidability requirement: every required element must be checkable from the student's text or a formula. If it is not checkable, the scorer cannot quote evidence, and the criterion is unusable.
- **C6** prevents under-specification: every stated learning outcome of the item must be covered by at least one criterion, so no part of the intended skill goes unmeasured.
- **C7** prevents leakage: no criterion may contain the full model answer verbatim, or feedback (and potentially the student's view) would give away the solution.

**Common misunderstanding.** These are not style guidelines. They are machine-checked predicates; an item that violates them cannot pass the publish gate.

## Part V: The Seven Safety Gates

## 11. Validation Gates: The Seven Checks Before Publication

### Q. What exactly must be true for an item to be publishable?

**Short answer.** All seven gates must hold:

$$\text{Valid}(I) = G_1 \wedge G_2 \wedge G_3 \wedge G_4 \wedge G_5 \wedge G_6 \wedge G_7$$

**Why this exists.** This single predicate is the system's definition of "safe to use." It is deliberately conservative: every gate is a way an item could silently harm a student.

**How it works.** Here is the gate table, with the predicate and the failure disposition (see `01 §6`):

| Gate | Predicate | Failure disposition |
|---|---|---|
| G1 Math compiles | Every `$…$` span compiles under KaTeX | Reject with span + error |
| G2 Rubric sums | C1 of the rubric constraints holds | Block publish |
| G3 Concepts resolve | Every `concept_id` and prerequisite exists and is `ACTIVE` | `REQUIRES_REVIEW` |
| G4 Answer key verifiable | MCQ key $\subseteq$ options; numeric target finite and tolerance $0 \le \varepsilon < \lvert\text{target}\rvert$ | Reject |
| G5 DAG acyclicity | Adding proposed prerequisite edges keeps the graph acyclic | Block mapping |
| G6 Duplicate | Content hash not present for the tenant, or explicitly linked | Warn / link |
| G7 No answer leakage | `correct_answer` not a substring of the stem | Reject |

**What the teacher actually does.** Only sees items that passed, plus a short worklist of items each gate escalated with a specific reason.

### Q. Why does each gate exist, and what disaster does it prevent? (Gate by gate.)

**Short answer.** Each gate maps to one specific, painful failure mode. Together they cover math rendering, scoring arithmetic, curriculum integrity, answer validity, prerequisite-graph sanity, duplication, and accidental answer giveaways.

**Why this exists.** The gates are easier to trust when you can name the disaster each one averts. Here they are one at a time.

**How it works, gate by gate.**

- **G1 — Math compiles.** *What it checks:* every LaTeX span renders without error under KaTeX. *Why it exists:* if a formula does not compile, the student sees raw markup or an error box instead of the equation. *Disaster prevented:* a physics question that is unanswerable because the equation is broken on screen. *Failure:* reject, with the exact span and error.
- **G2 — Rubric sums.** *What it checks:* the rubric weights sum to the item's maximum score (constraint C1). *Why it exists:* the total score must be storable and comparable across items. *Disaster prevented:* every score for that item is systematically wrong, and nobody notices because the rubric looks reasonable. *Failure:* block publish.
- **G3 — Concepts resolve.** *What it checks:* every `concept_id` and prerequisite exists and is `ACTIVE` in the taxonomy graph. *Why it exists:* diagnostics are built on concept links; a link to a nonexistent or retired concept is a dead end. *Disaster prevented:* student mastery data attached to a concept that cannot be reported or reasoned about. *Failure:* `REQUIRES_REVIEW`.
- **G4 — Answer key verifiable.** *What it checks:* for MCQ, the correct option is actually among the options; for numeric items, the target is finite and the tolerance is sane ($0 \le \varepsilon < \lvert\text{target}\rvert$). *Why it exists:* a key pointing to option E when only A–D exist is unusable; a tolerance as large as the target would accept absurd answers. *Disaster prevented:* a question where no student can ever be marked correct, or where almost any value is accepted. *Failure:* reject.
- **G5 — DAG acyclicity.** *What it checks:* adding the proposed prerequisite edges keeps the prerequisite graph acyclic. *Why it exists:* a "DAG" is a directed acyclic graph — a dependency graph with no loops. Prerequisites must form one: if A requires B and B requires A, the diagnostic backtracking logic has no valid order and can loop forever. *Disaster prevented:* the prerequisite engine entering a cycle and either hanging or producing nonsense remediation plans. *Failure:* block the mapping. G5 is enforced by a reachability check on insert, meaning the system verifies that the new edge's target cannot already reach its source.
- **G6 — Duplicate.** *What it checks:* the content hash is not already present for the tenant, or the item is explicitly linked to the existing one. *Why it exists:* duplicates double-count evidence and clutter the bank. *Disaster prevented:* the same question driving two independent "data points" about a student's mastery. *Failure:* warn and offer a link, rather than delete.
- **G7 — No answer leakage.** *What it checks:* the correct answer is not a substring of the stem. *Why it exists:* a stem that accidentally contains the answer turns an assessment into a reading exercise. *Disaster prevented:* invalid results and lost trust when someone notices the answer was visible all along. *Failure:* reject.

**Common misunderstanding.** A gate failure is not necessarily a bug in the item; often it is exactly the item the teacher should look at. The disposition column ("reject" versus "review" versus "warn/link") encodes how much human judgment is needed.

### Q. Which gates have automated negative tests, and what does "negative test" mean here?

**Short answer.** G2 through G7 each have a negative test in the verification suite, and G5 is additionally enforced by a reachability check on insert.

**Why this exists.** A gate that has never been observed to fail is not a verified gate — it might be dead code. A *negative test* deliberately feeds the system an input that should fail a specific gate, and checks that it does. This is the difference between "we wrote a check" and "we proved the check fires."

**How it works.** The verification suite includes a case for each of G2–G7: a rubric that does not sum, an unresolved concept, an invalid answer key, a prerequisite cycle, a duplicate item, and a leaked answer — each must produce the documented disposition. G5's acyclicity is also checked at runtime by reachability before any edge is inserted.

**What the teacher actually does.** Nothing directly. This is the machinery that lets her trust the gate list rather than take it on faith.

**If you skip this, what breaks.** Gates can silently stop working after a refactor, and the first evidence is a bad item in front of a class.

## Part VI: Fairness and Guessing

Parts I through V followed a question from the moment a teacher uploads a file to the moment a validated item waits for her approval. We covered the three promises (Fidelity, Failsafe validation, Human authority), safe intake and math extraction, segmentation into stems and options, deduplication, partial success, spreadsheet and roster ingestion, the accumulator payload, and the three retrieval stages that propose a curriculum concept. We also covered how a rubric is drafted and repaired, and all seven gates an item must pass.

This part picks up where marking begins. It explains how an item is scored once students answer — including the scoring weight `guessing_penalty` seen in the payload — and why this diagnostic system deliberately chooses not to punish wrong answers. Part VII then takes on the deepest question of all: can you trust what the system tells you about your students? That is the machinery of calibration: temperature scaling, Expected Calibration Error, and the human adjudication by teachers that makes confidence honest.

## 12. Guessing Penalties: Should a Wrong Answer Cost You Points?

### Q. What is `guessing_penalty`, and where does it appear?

**Short answer.** It is the number of points the system subtracts when a student picks an incorrect option on a multiple-choice question. In this system it is `0.0`, so wrong choices simply score nothing.

**Why this exists.** Multiple-choice questions have a loophole: a student with no idea can still be right by luck. Classical test theory invented negative marking (formula scoring) to remove that free advantage, so a score reflects knowledge rather than luck. The field exists so each item declares its scoring rule explicitly instead of hiding it in code (see `01 §2`).

**How it works.** The field sits beside the options, the key, and the multiple-answer flag. Here is the exact Stage-0 payload for our running example. Stage 0 is right after extraction, before tagging or rubric work, hence the `EXTRACTED_WITH_WARNINGS` status and the single warning:

```json
{
  "item_index": 3,
  "external_code": "Câu 3",
  "status": "EXTRACTED_WITH_WARNINGS",
  "warnings": [
    {
      "code": "MATH_UNSUPPORTED_NODE",
      "span": "m:nary[sub='']",
      "message": "Encountered ambiguous n-ary operator without lower limit; emitted empty limits."
    }
  ],
  "content_fingerprint": {
    "stem_hash": "a8f9c1e2d4...",
    "media_phashes": ["0x7f8c12e9b04f32a1"]
  },
  "item_type": "MCQ_SINGLE",
  "stem_markdown": "Một vật có khối lượng $m = 2\\text{ kg}$ chuyển động với gia tốc $a = 3\\text{ m/s}^2$. Lực tác dụng vào vật như hình vẽ sau:\n\n![apparatus_1](media://tenants/tenant-1/media/img_a1b2c3.png)\n\nTính độ lớn lực tác dụng $F$.",
  "media_attachments": [
    {
      "id": "img_a1b2c3",
      "uri": "media://tenants/tenant-1/media/img_a1b2c3.png",
      "phash": "0x7f8c12e9b04f32a1",
      "mime_type": "image/png"
    }
  ],
  "answer_specification": {
    "options": [
      { "id": "A", "text": "$4\\text{ N}$", "misconception_code": "MISC_INCORRECT_SUBTRACTION" },
      { "id": "B", "text": "$5\\text{ N}$", "misconception_code": "MISC_VECTOR_ADD_FALLACY" },
      { "id": "C", "text": "$6\\text{ N}$", "misconception_code": null },
      { "id": "D", "text": "$1.5\\text{ N}$", "misconception_code": "MISC_INVERSE_RELATION" }
    ],
    "correct_option_ids": ["C"],
    "allow_multiple": false,
    "guessing_penalty": 0.0
  },
  "raw_solution_text": "Áp dụng định luật II Newton: $F = m \\cdot a = 2 \\cdot 3 = 6\\text{ N}$. Chọn đáp án C.",
  "raw_omml_attachments": []
}
```

`correct_option_ids` names the key (`["C"]`), `allow_multiple` restricts to one choice, and `guessing_penalty` sets the cost of a wrong pick. `0.0` means standard scoring: `C` earns full points, and `A`, `B`, or `D` earn nothing. Each wrong option still carries a `misconception_code` that fires a diagnostic signal when selected.

**What the teacher actually does.** Leave the penalty at zero in the authoring tool. You do not maintain a points table; an importer from another system maps its convention into this field, and the review screen shows the rule in plain words.

### Q. Why would a test punish a wrong answer at all?

**Short answer.** To remove the expected advantage of blind guessing. A four-option item with +1 for correct and 0 for wrong gives a coin-flipper an average of a quarter point. A penalty can push that expectation to exactly zero.

**Why this exists.** This is classical **psychometrics**, the science of measuring knowledge with tests. A raw score mixes what a student knows with how willing they are to gamble; two equally knowledgeable students can differ purely by boldness. Negative marking removes the "no knowledge" advantage.

**How it works.** For a four-choice item: a pure guesser is right with probability $1/4 = 25\%$. Without a penalty:

$$\mathbb{E}[\text{Score}] = \frac{1}{4}(1) + \frac{3}{4}(0) = +0.25$$

Classic formula scoring sets

$$\text{Penalty} = \frac{\text{Item Points}}{k - 1} = \frac{1}{4 - 1} \approx 0.333 \text{ points (or } 0.25 \text{ points)}$$

where $k$ is the number of options. With a $1/3$-point deduction the expectation is exactly zero:

$$\mathbb{E}[\text{Score}] = \frac{1}{4}(1) - \frac{3}{4}\left(\frac{1}{3}\right) = 0$$

**Worked example, both derivations.** The source's parenthetical "$0.25$" is the same formula for a five-option item. Derive both from $\mathbb{E}[\text{Score}] = 0$. Four-option: $\frac{1}{4}(1) - \frac{3}{4}(x) = 0 \Rightarrow x = \frac{1}{3} = \frac{1}{k-1}\big|_{k=4}$. Five-option (the historic SAT case): $\frac{1}{5}(1) - \frac{4}{5}(x) = 0 \Rightarrow x = \frac{1}{4} = \frac{1}{k-1}\big|_{k=5}$. So deduct $\frac{1}{k-1}$ of the item value per wrong answer and a pure guesser breaks even; smaller leaves guessing profitable, larger makes it a loser.

**What the teacher actually does.** For a negative-marking exam, teach elimination: eliminating even one option usually makes answering worthwhile.

### Q. Why does this system set `guessing_penalty` to `0.0`?

**Short answer.** Because this is a **formative diagnostic** tool, not a ranking exam. Penalizing wrong answers teaches students to leave blanks, and a blank hides the misconception the system exists to detect.

**Why this exists.** A selection exam wants a clean rank order, so it may discourage guessing. A diagnostic system wants maximum information about what each student misunderstands. A rational unsure student will skip once wrong answers are penalized; skipping produces no choice, no `misconception_code`, and no evidence. The teacher then sees a low score with no explanation.

**How it works.** With `0.0`, scoring is exact match: a selected option in `correct_option_ids` earns full credit, otherwise zero. Each distractor is a trap for a specific error — A is `MISC_INCORRECT_SUBTRACTION`, B is `MISC_VECTOR_ADD_FALLACY`, D is `MISC_INVERSE_RELATION`, and C is the key. Selecting A, B, or D is the system working: the wrong click names the misconception to remediate.

**Worked example.** Two students both score 0/1 because both left the item blank under a penalty. Under zero penalty, one picks B, and the teacher learns to reteach vector addition. Same raw score, completely different instructional value.

**What the teacher actually does.** Encourage attempts even when unsure, and treat misconception codes as the real output of the assessment.

**If you skip this, what breaks.** A nonzero penalty raises blank rates, erases misconception codes, and leaves student analytics showing "low mastery" with no actionable cause.

### Q. How do real human testing systems handle negative marking?

**Short answer.** JEE and NEET (India) use $+4/-1$; GATE uses $-1/3$ for one-mark items and $-2/3$ for two-mark items; ÖSYM/YKS (Turkey) uses a $0.25$ deduction so four wrongs cancel one right; the historic SAT used $-0.25$ until 2016, then removed it.

**Why this exists.** At their scale even a small guessing bias reshuffles millions of ranks. The constants differ because option counts and scoring philosophies differ, not because one is more correct.

**How it works.** The formula $\frac{1}{k-1}$ explains each case:

| System | Item value | Wrong-answer penalty | Effect |
|---|---|---|---|
| JEE & NEET (India, ~3M candidates/yr) | $+4$ | $-1$ | 25% penalty |
| GATE (India), 1-mark items | $+1$ | $-1/3$ | Neutralizes a four-option guess |
| GATE (India), 2-mark items | $+2$ | $-2/3$ | Neutralizes a four-option guess on the higher-value item |
| ÖSYM / YKS (Turkey) | $+1$ | $-0.25$ | Four wrong answers cancel one correct |
| SAT (USA, historic until 2016) | $+1$ | $-0.25$ | Five-option item; guess breaks even |

GATE's two tiers show the penalty scaling with item value, exactly as $\frac{1}{k-1}\times\text{Item Points}$ predicts.

**Worked example, JEE.** On a 4-mark item the break-even penalty is $\frac{4}{3} \approx 1.333$, but JEE uses $-1$. A blind guesser therefore still earns $\frac{1}{4}(4) - \frac{3}{4}(1) = +0.25$ on average. JEE traded mathematical purity for a memorable integer penalty — real systems tune to human factors.

**What the teacher actually does.** Advise students to eliminate options, since eliminating one usually swings expected value toward answering.

### Q. What happens if you apply negative marking to an AI benchmark?

**Short answer.** Almost nothing. On a forced-choice benchmark like standard MMLU, where the model must pick A, B, C, or D, a linear penalty is just a monotonic rescaling of accuracy:

$$\text{Score}_{\text{penalized}} = \frac{k \cdot \text{Accuracy} - 1}{k - 1}$$

It changes no model ranking and stops no guessing, because the AI answers every item regardless.

**Why this exists.** The human penalty works because humans can skip. A benchmark harness forces an answer, so the skip option does not exist; the penalty is cosmetic.

**How it works.** With accuracy $A$ and the neutral penalty $\frac{1}{k-1}$, per-item expected score is $A - (1-A)\frac{1}{k-1} = \frac{kA - 1}{k-1}$. Since $k$ is fixed, this is an affine function of $A$: model order is preserved and gaps rescale by $\frac{k}{k-1}$.

**Worked example.** Two models at $70\%$ and $60\%$ on a four-option benchmark: penalized they score $\frac{1.8}{3} = 0.60$ and $\frac{1.4}{3} \approx 0.467$, still separated by exactly $\frac{4}{3}$ times the original $0.10$ gap. No new insight.

**What the teacher actually does.** Be suspicious of "guess-penalized AI accuracy." Ask instead whether the model may abstain.

### Q. How do you score an AI allowed to say "I don't know"?

**Short answer.** With **selective prediction** (abstention): correct $+1.0$, abstain $0.0$, confident wrong $-1.0$ or worse. The model then answers only when

$$P(\text{correct}) > \frac{\text{Penalty}}{1 + \text{Penalty}}$$

**Why this exists.** In safety-critical settings a confident hallucination is worse than admitted ignorance. Selective prediction turns calibration into a scored behavior: the model is rewarded for knowing its limits.

**How it works.** Answering correctly earns $+1$, wrongly earns $-P$, abstaining earns $0$. The expected value of answering, $p(+1) + (1-p)(-P)$, exceeds $0$ only when $p(1+P) > P$, i.e. $p > \frac{P}{1+P}$. With $P = 1$ the bar is $50\%$; with $P = 3$ it is $75\%$.

**Worked example.** A model reports a concept mapping at $60\%$ confidence. With $P = 1$ it answers (threshold $0.5$); if its true rate in the $60\%$ bin is only $40\%$, it loses points and is pushed to abstain there. The scoring rule manufactures calibration pressure.

**What the teacher actually does.** Recognize `LOW_CONFIDENCE_TAGGING` as the system declining to answer — a safety feature, not an error.

### Q. What are proper scoring rules, and why do they matter here?

**Short answer.** A proper scoring rule rewards honest probabilities: it is optimized by reporting your true belief, so it cannot be gamed by always saying "99%." Because AI models output full distributions, benchmarks use **Brier score**, **Negative Log-Likelihood (NLL)**, and **Expected Calibration Error (ECE)**.

**Why this exists.** An AI's output is a probability per option, so we can ask not just "was it right?" but "did its confidence match reality?" A proper scoring rule is the correct way to grade that.

**How it works.**
- **Brier:** $\text{Brier} = \frac{1}{N}\sum_{i=1}^{N}(\hat{p}_i - y_i)^2$, with truth $y_i \in \{0,1\}$; lower is better.
- **NLL:** $-\sum_i (y_i \ln \hat{p}_i + (1-y_i)\ln(1-\hat{p}_i))$; it punishes confident errors brutally and is smooth and differentiable, which is why it fits the temperature $T$.
- **ECE:** average confidence versus average accuracy per bin; interpretable but non-differentiable, used as the acceptance contract.

**Worked example.** A model says $0.9$ and is right, then $0.9$ and is wrong: Brier $= \frac{1}{2}((0.9-1)^2 + (0.9-0)^2) = 0.41$. A second model says $0.6$ both times: Brier $= 0.26$. The second is better calibrated despite identical hit rate.

**What the teacher actually does.** Insist a vendor report a proper scoring rule and ECE, not just accuracy.

**If you skip this, what breaks.** A confidently wrong model looks identical to an accurate one on a plain accuracy report — the exact trap this part exists to prevent.

## Part VII: Calibration

## 13. The Two Meanings of "Calibration"

### Q. When this guide says "calibration", which one does it mean?

**Short answer.** Two different things. **Psychometric calibration** concerns a test question (how often students get it right, how well it separates them). **Machine-learning confidence calibration** concerns whether a model's stated probability is honest. This system does both, on separate code paths.

**Why this exists.** The word migrated from psychometrics into machine learning, and the two communities rarely talk. A teacher reading "the system calibrates items" and an engineer reading "the system calibrates probabilities" may think they describe one pipeline. Confusing them asks the wrong people for the wrong data (students versus teachers) and measures the wrong thing (difficulty versus honesty).

**How it works.**

| Dimension | Psychometric calibration | Machine-learning confidence calibration |
|---|---|---|
| Object | The question item | The LLM's probability $p_k$ |
| Input data | Student responses | Human accept/reject judgments on concept mappings |
| Output | Item difficulty and discrimination parameters | A temperature $T$ and an ECE number |
| Ground truth | Students (a cohort) | Teachers (adjudicators) |
| Used for | Student diagnostics and mastery tracing | Score fusion and abstention |
| Acceptance test | Distractor behavior and fit | $\text{ECE} \le 0.05$ |

**Worked example.** `Câu 3` has facility $p_{\text{correct}} = 0.64$ and distractor rate $p_B = 0.21$ (psychometric facts). Separately, the LLM might map it to a concept with confidence $0.86$; whether that number is honest is a confidence-calibration question, answered with teachers. Same item, two truths.

**What the teacher actually does.** Contribute student pilot responses to one pipeline and accept/reject judgments to the other; they are not interchangeable.

**Common misunderstanding.** An item can be easy for students while the AI is wildly overconfident, or hard while the AI is perfectly calibrated. The two numbers are independent.

### Q. What is psychometric item calibration, in plain terms?

**Short answer.** It measures how a question behaves in a population: **facility** (the pass rate), **discrimination** (how well it separates able from less able), and **distractor effectiveness** (how attractive each wrong option is). Here it yields choice probabilities $p_k$ across options $k \in \{A, B, C, D\}$, estimated partly from a synthetic cohort of simulated students.

**Why this exists.** A question is not just "a question." An item everyone passes tells you nothing; so does one everyone fails; an item whose wrong options are never chosen does not surface misconceptions. Calibration tells the system which questions are diagnostically valuable.

**How it works.** For our item the design reports facility $p_{\text{correct}} = 0.64$ and distractor effectiveness $p_B = 0.21$. The system fits a three-parameter logistic (**3PL**) **Item Response Theory (IRT)** model:

$$P(\text{correct} \mid \theta) = c + \frac{1 - c}{1 + \exp\!\big(-a(\theta - b)\big)}$$

with fitted $a = 1.15$, $b = -0.38$, $c = 0.22$.

**Worked example.** For a student with $\theta = -1.0$:

$$P(\text{correct}\mid -1) = 0.22 + \frac{0.78}{1 + \exp(1.15 \times 0.62)} \approx 0.22 + \frac{0.78}{3.04} \approx 0.48$$

A below-average student still has roughly a $48\%$ chance, lifted by the guessing floor; a student at $\theta = +1.0$ is well above $60\%$. The curve converts a wrong answer into an ability estimate.

**What the teacher actually does.** Check whether reported facility matches your classroom intuition; a mismatch signals a subtle or defective item.

**Common misunderstanding.** Facility is just the pass rate, not a validity score. Discrimination $a$ tells you whether the item is informative at all.

### Q. What do the 3PL parameters a, b, and c actually mean?

**Short answer.** $a$ = **discrimination** (how sharply the item separates students), $b$ = **difficulty** (where it sits on the ability scale), $c$ = **guessing floor** (the success probability of a near-zero-ability student).

**Why this exists.** Two items can share a facility but behave differently: one separates sharply, another barely separates. Two can share a difficulty but differ in guessability. These parameters capture that.

**How it works.**
- **$a = 1.15$:** the slope. Higher means a steeper wrong-to-right transition and a sharper instrument; $a$ near zero means an almost flat, useless item (often ambiguous or with two defensible answers).
- **$b = -0.38$:** the ability at which a no-guessing student has $50\%$ success. Negative means easier than average.
- **$c = 0.22$:** the lower asymptote. It should sit near $1/k$; here $1/4 = 0.25$, so $0.22$ is reassuringly close and suggests students are not exploiting the options.

**Worked example.** With $c = 0.22$ the curve never dips below $22\%$: even the weakest student is expected to answer about one item in five correctly. The rise from $22\%$ to near $100\%$ happens mostly between $\theta = -1.5$ and $+1.5$ because $a = 1.15$ is moderate; at $a = 3.0$ it would be a near step, at $a = 0.2$ barely a slope.

**What the teacher actually does.** Rewrite items with $a$ below about $0.5$, $b$ far outside your class's range, or $c$ far above $1/k$.

**If you skip this, what breaks.** You cannot compare item difficulty, and you cannot tell a diagnostic item from one students simply happen to pass.

### Q. How is the synthetic cohort built, and why bother?

**Short answer.** The system simulates $N = 300$ personas with abilities $\theta \sim \mathcal{N}(0, 1)$ and fits the 3PL parameters from their simulated responses. Real pilot data is scarce, slow, and privacy-sensitive; a synthetic cohort gives a reproducible first estimate at no cost to students.

**Why this exists.** A new item bank needs preliminary difficulty estimates before deployment, and waiting for hundreds of real responses is unacceptable.

**How it works.** Each persona draws $\theta$ from a standard normal. For given $(a, b, c)$, its probability of a correct response comes from the 3PL curve, an outcome is drawn, and aggregation recovers facility and distractor rates. The reported $a = 1.15$, $b = -0.38$, $c = 0.22$, facility $0.64$, and $p_B = 0.21$ are the output of this process.

**Worked example.** Because $b = -0.38$ sits left of the ability distribution, more than half the personas are above the item's difficulty, consistent with facility above $0.5$; the observed $0.64$ is lifted further by the $c = 0.22$ guessing floor. The numbers are internally coherent.

**What the teacher actually does.** Treat synthetic estimates as provisional; real responses refine them.

### Q. Why should a teacher care about item difficulty calibration?

**Short answer.** It turns a page of questions into a measurement instrument. A calibrated item lets the system say not just "wrong" but "wrong on a moderately easy item whose most common error is vector addition" — directly actionable.

**Why this exists.** Your time is the scarcest resource. Without calibration, every score is context-free and you must inspect each question to guess what went wrong.

**How it works.** Facility and discrimination feed concept-mastery estimates. A low facility on an easy item is more alarming than the same facility on a hard item. Distractor rates show which error is spreading.

**Worked example.** If facility drops to $0.40$ next term on this easy item, the drop is about the students, not the question. A new harder item at $0.40$ is expected. Without calibration both read "40% got it."

**What the teacher actually does.** Read calibrated difficulty as context and use distractor rates to choose what to reteach.

**If you skip this, what breaks.** You cannot distinguish "struggled on an easy item" from "did fine on a hard item," and remediation becomes guesswork.

### Q. What breaks if you confuse the two calibrations?

**Short answer.** You ask the wrong people for the wrong data. Teachers give opinion, not measured difficulty; students give no ground truth about concept mappings. The pipelines are deliberately separate.

**Why this exists.** Both produce numbers between $0$ and $1$ about "how often is this right?", but item difficulty is a property of a question in a population, while confidence calibration is a property of model probability statements.

**How it works.** Psychometrics consumes response matrices and yields IRT parameters. Machine-learning calibration consumes `(candidate_concept, teacher_decision)` pairs and yields a temperature $T$ and ECE.

**Worked example.** Asking teachers to rate question difficulty produces a survey, not a calibration: no machine predictions with confidence, no correctness labels, so $T$ cannot be fit and ECE cannot be computed.

**What the teacher actually does.** When asked to "calibrate," ask whether it is the item (student responses) or the machine (accept/reject clicks).

## 14. Why an LLM's Raw Confidence Is Not a Probability

### Q. Why can't we trust the model when it says it is 99% sure?

**Short answer.** A large language model was never trained for honest probabilities, and some training actively pushes them toward the extremes. "99%" usually means "fluent continuation," not "true 99 times in 100." **Calibration** repairs the gap between stated confidence and real correctness.

**Why this exists.** Models are trained to predict the next token, then fine-tuned to produce liked text, then (for some) optimized by reinforcement learning for helpfulness and safety. None of these objectives says "make your internal probability equal your accuracy." The result is informative but numerically distorted confidence, which the system must repair before fusing it with other evidence.

**How it works.** The model emits a **logit** (an unbounded score), a **sigmoid** turns it into a probability, and the probabilities run systematically too high or low. The repair is one scalar, the **temperature** $T$, fit on held-out human-adjudicated examples; Chapters 18 and 19 make it concrete.

**Worked example.** If raw $p_k$ is always $0.99$ or $0.01$, the model becomes the dominant voice whenever retrieval is weak, since $0.45$ is the largest single weight in the blend. It cannot by itself override strong, agreeing retrieval, but it can tip a borderline item. A calibrated $p_k = 0.65$ when genuinely unsure keeps the model's influence proportionate.

**What the teacher actually does.** Read the calibrated confidence, never the raw one, and rely on the abstention flag when even that is weak.

**Common misunderstanding.** Confidence and correctness correlate but are not literal. A confidently wrong model is the most dangerous output in the system.

### Q. What is a logit, and what is the sigmoid?

**Short answer.** A **logit** is an unbounded score a model produces before turning it into a probability. The **sigmoid** squashes it into $[0,1]$. They are invertible: if $\sigma(z) = p$, then $z = \ln\!\left(\frac{p}{1-p}\right)$.

**Why this exists.** Probabilities must stay in $[0,1]$, but a network's arithmetic is natural on the whole real line. The logit is the raw signal, the sigmoid is the bridge, and temperature scaling acts on the logit then converts back.

**How it works.**

$$\sigma(z) = \frac{1}{1 + e^{-z}}, \qquad z = \ln\!\left(\frac{p}{1-p}\right)$$

The ratio $\frac{p}{1-p}$ is the **odds** ($p = 0.9$ gives $9$ to $1$), and the logit is its natural log. Large positive $z$ means near-certain yes; large negative means near-certain no; $z = 0$ means $50/50$.

**Worked example.** $p = 0.86$ gives odds $\frac{0.86}{0.14} \approx 6.14$ and logit $z = \ln(6.14) \approx 1.815$. Passing $1.815$ back through the sigmoid returns $0.86$, confirming the two operations are exact inverses.

**What the teacher actually does.** Nothing by hand, but know that the `calibrated_llm_p` reported in `tag_provenance` began as an unbounded internal score, not a measured frequency.

**Common misunderstanding.** Logit and probability are monotone transforms of each other, but a linear change in logit space is a nonlinear, well-behaved change in probability space — the basis of temperature scaling.

## 15. What Reinforcement Learning Is, and Why the Final Training Steps Use It

This is the deepest background chapter. To understand calibration, you have to understand where overconfidence comes from.

### Q. What is reinforcement learning, in one honest paragraph?

**Short answer.** **Reinforcement learning (RL)** is training by trial and error. An **agent** takes **actions**, receives **rewards**, and adjusts its **policy** — its rule for choosing actions — to maximize expected reward. Nobody hands it the correct action; it discovers good actions by seeing what pays off.

**Why this exists.** Some objectives are easier to check than to demonstrate. You can verify a math answer far more easily than write the ideal reasoning. RL lets you train against the check (the reward) instead of a fixed target — how systems learn games, control robots, and increasingly how language models are pushed toward correctness and safety.

**How it works.** Observe state, act per policy, receive reward, update the policy to favor reward-yielding actions. In language models the action is a token or a whole response, the policy is the model, and a scorer supplies reward, updated by **PPO** or **GRPO**. A **KL divergence** penalty keeps the policy from drifting into a reward-hacking corner of language space.

**Worked example.** A coding model generates a solution; unit tests pass or fail for reward $+1$ or $0$; the policy is nudged toward token choices that produced passing code. Nobody wrote the ideal solution; the tests supplied the signal.

### Q. How is RL different from pretraining and supervised fine-tuning?

**Short answer.** **Pretraining** predicts the next token on enormous text, building broad capability but optimizing text imitation. **Supervised fine-tuning (SFT)** imitates human-written demonstrations, teaching format. **RL** is the stage that most directly optimizes a measured outcome by trial and error, so it is powerful and saved for last.

**Why this exists.** The stages solve different problems. Pretraining gives knowledge and fluency; SFT gives compliance and shape; RL gives outcome-directed behavior. A model can ace a knowledge test yet be a poor assistant, or be polite and well-formatted yet frequently wrong.

**How it works.**

| Stage | Signal | What it optimizes | Typical scale |
|---|---|---|---|
| Pretraining | Next-token prediction on raw text | Text likelihood / imitation | Trillions of tokens |
| Supervised fine-tuning | Human-written ideal responses | Imitation of demonstrations | Thousands to millions of examples |
| RLHF / RLAIF | Human or AI preference comparisons | Human- or AI-judged helpfulness and style | Tens of thousands of comparisons |
| RLVR | Automatic correctness checks (tests, exact answers) | Verifiable correctness | Task-dependent, often large |

Pretraining cannot optimize "be correct" because next-token prediction usually has no correctness label; SFT cannot exceed its demonstrations; RL can optimize any measurable outcome.

**Worked example.** A pretrained model recites Newton's laws fluently but may fail a multi-step problem. SFT on worked solutions teaches the shape. RLVR with a checker accepting only the correct final answer pushes it to actually solve, because only correct answers pay.

### Q. What are a reward model, a policy, and preference comparisons?

**Short answer.** The **policy** is the model's behavior function. A **reward model** is a learned scorer predicting how much a human would like a response. **Preference comparisons** are human judgments "A is better than B," the raw material for training the reward model.

**Why this exists.** For open-ended tasks like "explain this clearly," there is no unit test. RLHF substitutes a learned proxy: predict human preferences, then use that score as reward. This turns subjective qualities into a trainable signal.

**How it works.** Collect pairs where annotators chose the better response, train $r_\phi$ so $r_\phi(A) > r_\phi(B)$ when humans preferred $A$, then optimize the policy to maximize $r_\phi$ while staying near the original model via the KL penalty. The proxy can be gamed, which is why the leash and periodic human evaluation exist.

**Worked example.** Between a terse correct answer and a warm, well-structured correct answer, annotators prefer the latter, so the reward model learns that style. If annotators systematically prefer confident phrasing, the policy learns to sound confident even when wrong — the seed of the overconfidence problem.

### Q. What is RLHF, and what is RLAIF?

**Short answer.** **RLHF** uses human preference comparisons to train a reward model. **RLAIF** replaces the human labeler with an AI that critiques or compares responses against written principles. Anthropic's **Constitutional AI** is the best-known RLAIF approach.

**Why this exists.** Human feedback is high quality but slow, expensive, and hard to scale. AI feedback is cheap and fast but inherits the critiquing model's blind spots. Most frontier systems mix both; exact private recipes are not public.

**How it works.** RLHF: humans rank responses, a reward model fits the ranks, the policy optimizes against it. RLAIF: an AI given principles judges or revises outputs; Constitutional AI runs a critique-and-revise loop and uses the AI's preferences to train the policy.

**Worked example.** A technically fine but subtly unkind draft is prompted with "choose the most helpful, least harmful response," critiqued, and rewritten. The preference between drafts becomes training data, scaling safety tuning without a human catching every case.

### Q. What is RLVR, and why is it special for math and code?

**Short answer.** **RLVR** (Reinforcement Learning with Verifiable Rewards) uses rewards checkable automatically and objectively — unit tests, exact answers, a compiler's verdict. It cannot be sweet-talked. This family powered the o1-style reasoning models and DeepSeek-R1, and it can genuinely improve calibration where correctness is checkable.

**Why this exists.** RLHF's reward model is a gameable proxy; RLVR's reward is the task itself. It gives a clean signal and automatic labeling at enormous volume, which is why math and competitive programming improved so fast.

**How it works.** Generate a candidate, run the verifier, assign reward, update the policy, repeat at scale — often with many candidates per problem (**GRPO** shines here). If the verifier is wrong or exploitable (e.g. hardcoding output), the policy will exploit it, so verifier quality is critical.

**Worked example.** A problem asks for $F = m \cdot a$ with $m = 2$, $a = 3$. The verifier accepts any response ending in $6$; over many samples the policy learns to multiply, regardless of explanation style.

### Q. PPO and GRPO: what is the difference?

**Short answer.** **PPO** (Proximal Policy Optimization) is the classic RLHF algorithm: small clipped updates plus a separate **value network**. **GRPO** (Group Relative Policy Optimization) drops the value network and scores each response relative to a group of responses to the same prompt, saving memory and compute. DeepSeek-R1 used GRPO-style large-scale RL.

**Why this exists.** RL for language models is expensive and unstable; PPO's value network doubles memory. GRPO compares within a group, making large-scale RL practical. Both answer "given several attempts, which should become more likely?"

**How it works.** PPO computes advantages from the value network and applies a clipped gradient update. GRPO samples $G$ responses to a prompt, normalizes their rewards within the group for relative advantages, and updates without a value network — natural for RLVR, where passing solutions stand out from failures.

**Worked example.** Four samples, one passes the tests ($+1$) and three fail ($0$). GRPO reinforces the passer as above the group average and relatively penalizes the rest, with no value network needed.

### Q. Why is RL applied at the very END of training?

**Short answer.** Pretraining builds capability but optimizes text imitation; SFT teaches format but only imitates demonstrations; RL is the stage that most directly optimizes a measurable outcome by trial and error. It is expensive, unstable, and needs a strong base model and reliable reward, so it comes last.

**Why this exists.** Order matters. Useful RL needs a base model that already produces good behavior often enough to learn from, and a shaped model that reliably emits structured outputs for the reward pipeline. RL is the most resource-hungry and failure-prone stage, so capability and format are built first.

**How it works.** Pretraining's signal is "next token," abundant but imitative. SFT's signal is "match the demonstration," which cannot exceed its examples. RL's signal is a score — the actual objective (helpfulness, correctness, safety, tool use). The base model supplies ability; RL steers it. A weak reward yields reward hacking, hence the KL leash and reward-quality requirements.

**Worked example.** For a coding assistant, pretraining yields plausible autocomplete, SFT teaches a good answer's shape, and only RL with compilation and tests teaches code that runs and passes.

### Q. What do Codex, Claude, and DeepSeek-R1 actually do?

**Short answer.** Publicly: modern agentic coding models (the current Codex and o-series coding agents) use **verifiable rewards** because code compiles and tests, while the original 2021 Codex was primarily supervised fine-tuning on code; Claude used **RLHF and RLAIF**, with Constitutional AI a documented RLAIF method; DeepSeek-R1 used **large-scale RL / RLVR with GRPO-style optimization**. Caveat: exact private pipelines are not fully public, so treat specifics as published research or reported behavior, not gospel.

**Why this exists.** Teachers deserve a truthful account that includes uncertainty. Papers and model cards disclose much but not everything; the point is to identify each system's training class, because that class determines its confidence behavior.

**How it works.**
- **Modern agentic coding models (for example current Codex and o-series coding agents):** objective signal (compile, tests, expected output). Private details of data mixing, reward shaping, and algorithm variants are not fully public.
- **Claude-style assistants:** Constitutional AI and RLHF/RLAIF shape helpfulness and harmlessness; the exact human-to-AI feedback ratio and full pipeline are not fully public.
- **DeepSeek-R1-style reasoning:** publicly described large-scale RL with verifiable rewards, using GRPO. Detailed but not the entire recipe.

**Worked example.** A coding model trained with RLVR on tests can be reasonably calibrated within coding; a preference-trained assistant tuned to sound authoritative can be badly overconfident on open-ended judgment. The system's calibration targets the second case.

### Q. How does RL cause overconfidence, and how does calibration fix it?

**Short answer.** RLHF on human preferences trains models to sound authoritative and persuasive, pushing probabilities toward $0$ and $1$. RLVR improves calibration where correctness is checkable. For unverifiable work like mapping a local-language question to a local curriculum, the raw probability is distorted, so the pipeline applies **temperature scaling**.

**Why this exists.** This is the root cause. Next-token-only training might be miscalibrated but smoothly; human-preference RL adds systematic pressure toward confidence, because sounding sure is what people like — producing the extreme clustering described in the calibration notes.

**How it works.** No fine-tuning. Fit one scalar $T$ by minimizing NLL on a held-out human-adjudicated set, then at runtime divide the external log-probability by the stored $T$. The certifying metric is ECE, at or below $0.05$.

**Worked example.** An RLHF-tuned model may report $0.99$ for a mapping it gets right only $75\%$ of the time. At $99\%$ the raw logit is $\ln(99) \approx 4.595$; halved by $T = 2$ to $2.297$, the sigmoid gives $\approx 0.909$ — a large downward correction.

## 16. Calibration in Practice: How To Do It With Real Teachers

This is the part teachers should own. The system needs your judgment, but it must ask for it in the smallest, least intrusive form, and use it correctly.

### Q. What exactly does a teacher do in the calibration loop?

**Short answer.** You make one **binary decision** per proposed concept mapping: ACCEPT ($y_i = 1$) or REJECT ($y_i = 0$). You never enter a percentage, a slider, or a continuous score. The computer converts your clicks into accuracy numbers that calibrate the model's confidence.

**Why this exists.** People are unreliable at producing well-calibrated numeric probabilities — we anchor, round, and disagree with ourselves — but reliable at a clear yes/no judgment against a stated definition. Pushing the statistics onto the machine and asking only for the decision protects both data quality and teacher time.

**How it works.** Each audit item shows the stem, the candidate concept, the model's confidence, and the quoted evidence span. You click ACCEPT or REJECT; the pair `(confidence, y_i)` is recorded and later grouped by confidence bin. The disagreement between average confidence and average acceptance rate is the calibration error.

**Worked example.** The model proposes that a Grade 10 physics item assesses `PHY_DYN_002` ("Định luật II Newton") at confidence $0.86$, quoting the $F = m \cdot a$ stem phrase. You agree and click ACCEPT — record `(0.86, 1)`. Next, a chemistry concept is proposed at $0.83$ with irrelevant evidence; you REJECT — record `(0.83, 0)`.

**What the teacher actually does.** Read the stem, the proposed concept, and the quoted evidence, then click. Accept if the mapping is defensible under the definition; reject otherwise. Do not estimate a probability.

**Common misunderstanding.** Don't accept only when completely certain. Accept if the mapping is correct under the definition; your click is ground truth, not a confidence rating.

### Q. What is the worked bin example?

**Short answer.** Predictions with confidence in $80$–$90\%$ form one **bin**. If $n_b = 100$ land there and teachers accepted $78$, then accuracy is $0.78$, confidence is $0.85$, and the gap is $0.07$ — the quantity ECE accumulates.

**Why this exists.** A single prediction says nothing about calibration. Calibration is a property of a group of predictions at similar confidence; binning compares promise to delivery.

**How it works.** The source gives exactly:

$$\text{acc}(b) = \frac{78}{100} = \mathbf{0.78 \quad (78\%)}$$
$$\text{conf}(b) = \mathbf{0.85 \quad (85\%)}$$
$$\text{Gap} = |0.78 - 0.85| = \mathbf{0.07 \quad (7\%)}$$

**Worked example.** With ten bins, each gap is weighted by its share of data: if this bin holds $100$ of $N = 1{,}000$ pairs, it contributes $0.10 \times 0.07 = 0.007$ to the ECE. An overall ECE of $0.05$ means an average five-point gap, the acceptance ceiling.

**What the teacher actually does.** Just click; binning is invisible. But bin size matters — a five-item bin gives a noisy gap, so each bin needs tens of samples.

**Common misunderstanding.** The gap is not the error rate. The $0.78$ accuracy already means the model was wrong $22\%$ of the time in this bin; the gap is the seven-point miscalibration.

### Q. What is the step-by-step protocol for a school?

**Short answer.** Ten steps: (1) freeze model/prompt and define "correct"; (2) build a stratified audit set; (3) have multiple teachers adjudicate independently and measure agreement; (4) get enough samples per bin and split by item; (5) fit $T$ by minimizing NLL on the calibration split with cross-validation; (6) report ECE, a reliability diagram, and Brier on an untouched evaluation split, requiring $\text{ECE} \le 0.05$; (7) if it fails, reduce weight or abstain, never ship; (8) re-calibrate on schedule and on drift; (9) protect teacher workload and credit; (10) keep an audit trail.

**Why this exists.** Ad-hoc calibration — "ask a few teachers and eyeball it" — yields fictitious confidence. A protocol makes results reproducible, auditable, and defensible to a principal, parent, or inspector, and prevents leakage, tiny bins, and rubber-stamping.

**How it works.**
1. **Freeze configuration and define "correct."** One model version, prompt template, retrieval snapshot, and a one-sentence rule such as "the concept's learning outcome is genuinely assessed by this item, not merely mentioned." Freeze before collecting judgments.
2. **Build a stratified audit set.** Sample across subjects, grades, item types (`MCQ_SINGLE`, `NUMERICAL_UNIT`, `FILL_BLANK`, `OPEN_ENDED`), difficulty bands, and concept families — not only easy or only physics items.
3. **Adjudicate independently, then measure agreement.** At least two teachers per item, separately, against the written definition. Compute inter-rater agreement (Cohen's kappa for two raters, Fleiss' kappa for more); adjudicate disagreements and log them. Low agreement usually means an ambiguous definition.
4. **Collect enough samples and split by item.** Aim for roughly $30$–$100$ predictions per bin and a few hundred to about $1{,}000$ adjudicated pairs. Split calibration versus evaluation by item, not by pair; all candidate pairs for one item stay on the same side.
5. **Fit $T$ on the calibration split with cross-validation.** One scalar, checked with K-fold to ensure stability, reporting the spread.
6. **Report ECE, reliability diagram, and Brier on the untouched evaluation split, requiring $\text{ECE} \le 0.05$.** The reliability diagram plots bin confidence against bin accuracy; a calibrated model lies on the diagonal.
7. **If it fails, do not ship.** Reduce $\gamma$ (e.g. $0.45 \to 0.15$), collect more data, or abstain with `LOW_CONFIDENCE_TAGGING`.
8. **Re-calibrate on schedule and drift.** Once per term and immediately after any model, prompt, language, or curriculum change.
9. **Protect workload and credit.** Cap reviews per teacher per week, rotate the set, record contributions, credit them formally.
10. **Keep an audit trail.** Dataset, model, prompt versions, adjudications, agreement stats, fitted $T$, ECE, and the reliability diagram.

**Worked example.** A school collects $800$ pairs. The $80$–$90\%$ bin has $120$ items at accuracy $0.78$; fitting yields $T = 2.0$ with cross-validation spread $\pm 0.2$. ECE on the untouched evaluation half is $0.07$, above ceiling, so they do not ship. They demote $\gamma$ to $0.15$, collect $400$ more pairs, refit, and reach $0.04$ before production.

**What the teacher actually does.** Adjudicate assigned batches promptly and consistently, flag ambiguous cases, attend the short norming session, and stay within the cap.

**If you skip this, what breaks.** You cannot tell whether confidence is honest, and the system may confidently attach wrong concepts, corrupting the diagnostics that depend on them.

### Q. How many teacher judgments do we need, and how do we split them?

**Short answer.** Roughly $30$–$100$ predictions per bin, and a few hundred to about $1{,}000$ pairs total initially. Split calibration versus evaluation **by item**, never by pair.

**Why this exists.** Small samples are noisy — ten items in a bin can show a $0.20$ gap by chance. Worse, leakage (the same item on both sides) makes reported ECE artificially low and ships a system worse than advertised.

**How it works.** Choose bin width (commonly $B = 10$ bins of $0.1$); if a bin is thin, widen bins or collect more items. Split items $60/40$ or $70/30$, stratified by subject and item type, keeping all candidate pairs of an item together.

**Worked example.** An item with candidates at $0.86$, $0.61$, $0.30$ sends all three pairs to the same side. Splitting by pair leaks the model's own prediction across the boundary — the difference between a real measurement and a reassuring fiction.

**What the teacher actually does.** Nothing; seeing the same question twice with the same proposed mapping is expected, since those are one item's several candidates.

**Common misunderstanding.** More data helps, but independent data helps more: a thousand pairs from fifty reused items is worth less than four hundred from four hundred distinct items.

### Q. How do we fit T and check ECE?

**Short answer.** Fit $T > 0$ by minimizing NLL on the calibration split, then compute ECE on the evaluation split and require $\le 0.05$. Fitting and acceptance use different data.

**Why this exists.** NLL is smooth and differentiable, so it can be optimized; ECE involves non-differentiable binning, so it cannot be optimized directly. NLL fits, ECE certifies. Using one dataset for both is grading your own exam with the key.

**How it works.**

$$\min_{T > 0}\; -\sum_{i=1}^{N}\Big(y_i \ln \hat{p}_i(T) + (1 - y_i)\ln(1-\hat{p}_i(T))\Big)$$

over the calibration split, then

$$\text{ECE} = \sum_{b=1}^{B}\frac{n_b}{N}\,\big|\text{acc}(b) - \text{conf}(b)\big| \le 0.05$$

on the evaluation split, plus the reliability diagram. Chapter 18 works the temperature math; Chapter 19 defines every ECE variable.

**Worked example.** A grid search from $0.5$ to $5.0$ in steps of $0.05$ finds the NLL minimum near $T = 2.0$; applied to the evaluation split, ECE is $0.04$, with points slightly below the diagonal in high bins (mild residual overconfidence within tolerance).

**What the teacher actually does.** Provide labels. A failed check means more adjudications, and possibly a reduced fusion weight or more abstention meanwhile.

**If you skip this, what breaks.** Fitting and reporting on the same data gives an excellent ECE that means nothing, and a confidently wrong system.

### Q. What if calibration fails?

**Short answer.** The system degrades safely: $\gamma$ is automatically demoted (e.g. $0.45 \to 0.15$), it leans on dense and lexical retrieval, and unmet thresholds cause abstention with `LOW_CONFIDENCE_TAGGING` rather than polluting analytics.

**Why this exists.** A miscalibrated confidence is dangerous precisely because fusion trusts it heavily. Failing safe means reducing the model's influence and ultimately declining to map. A missing mapping is recoverable; a wrong one corrupts diagnostics and remediation.

**How it works.** Acceptance requires both a fused-score threshold and a separation margin:

$$\text{accept } k \iff \text{score}_k \ge \tau_{\text{acc}} = 0.62 \ \wedge\ (\text{score}_{(1)} - \text{score}_{(2)}) \ge \delta = 0.08$$

Otherwise the item is staged with no primary mapping plus a `LOW_CONFIDENCE_TAGGING` warning. Demoting $\gamma$ shrinks the model's share of `score_k`, making the threshold harder for shaky predictions to clear.

**Worked example.** Before failure, $s_k = 0.85$, $\hat{b}_k = 0.92$, $p_k = 0.86$ give `score_1` $= 0.40(0.85)+0.15(0.92)+0.45(0.86) = 0.865$, accepted. With $\gamma = 0.15$ the model contributes far less, and a borderline item that used to clear $0.62$ may now abstain, flagging a human instead of mislabeling.

**What the teacher actually does.** Expect more review flags after a failed calibration; rising abstention signals drift and re-calibration.

**Common misunderstanding.** Abstention is not a bug; it is the designed safety behavior. A system that never abstains is always guessing.

### Q. How do we re-calibrate over time?

**Short answer.** On a fixed schedule (e.g. each term) and immediately after any model, prompt, language, or curriculum change. Monitor drift through the abstention ratio and periodic ECE spot checks.

**Why this exists.** A temperature is valid only for the configuration it was fit on. Swap the provider, reword the prompt, add a language, or revise the syllabus, and $T$ goes stale; confidence drifts away from honesty.

**How it works.** Version the calibration artifacts with dataset, model, prompt, and fitted $T$. On any input change, mark the calibration stale and hold production at the safer setting (demoted $\gamma$ or abstention) until a fresh calibration passes. Use `tagging_abstention_ratio` as an early warning.

**Worked example.** Term 1: $T = 2.0$, ECE $0.04$. The provider silently updates the model; abstention jumps from $8\%$ to $19\%$. The team reruns the audit and finds the new model needs $T = 2.6$ for ECE $0.05$; without drift monitoring the school would run miscalibrated for a full term.

**What the teacher actually does.** Re-run a small adjudication batch when asked, and report sudden review-flag spikes. Your eyes are the drift sensor for the curriculum only you know.

**If you skip this, what breaks.** Confidence silently diverges from reality, fusion trusts a stale model, and wrong mappings accumulate unnoticed.

### Q. How do we protect teacher workload and credit?

**Short answer.** Cap reviews per teacher per period, spread them across staff, treat the clicks as real ground-truth labor, record contributions, and credit them. Tired, rushed teachers rubber-stamp, and rubber-stamped ground truth destroys calibration.

**Why this exists.** Calibration quality depends entirely on label honesty. Overworked teachers click ACCEPT to clear the queue; accuracy rises toward $1.0$; the fitted temperature goes wrong in the dangerous direction — looking well calibrated while being confidently wrong. Workload protection is data integrity, not just kindness.

**How it works.** Set a weekly cap, rotate the audit set, present short focused sessions with a clear definition, track per-teacher agreement against consensus, and record and credit adjudications.

**Worked example.** One teacher given all $800$ pairs in one sitting starts clicking blindly by pair $200$; bin accuracy inflates to $0.97$, $T$ collapses toward $1.0$, and ECE looks like $0.02$ — fiction. Spread across eight teachers at $100$ each over two weeks, the distribution is realistic and $T$ trustworthy.

**What the teacher actually does.** Work within the cap, take breaks, and use "ambiguous — needs discussion" rather than guessing.

**Common misunderstanding.** The machine learns from the quality of your clicks, not their speed. Fast, careless clicks teach the wrong lesson.

### Q. How do we calibrate psychometric difficulty with real teachers and students?

**Short answer.** Pilot the item with real students, collect responses, estimate facility and distractor behavior, fit or update the 3PL parameters, compare to the synthetic-cohort estimate ($N = 300$, $\theta \sim \mathcal{N}(0,1)$), and reconcile. Teachers interpret; students generate the numbers.

**Why this exists.** The synthetic cohort is a bootstrap. Only real students reveal whether the item is as easy as modeled, whether distractors attract the intended misconceptions, and whether $c$ sits near $1/k$.

**How it works.** Run a low-stakes pilot, estimate $p_{\text{correct}}$ and per-option proportions (here $p_{\text{correct}} = 0.64$, $p_B = 0.21$), fit $(a, b, c)$ against the prior $(1.15, -0.38, 0.22)$, and compare. A distractor barely chosen may be implausible; a facility far above estimate means the item is easier than expected. Teachers judge whether the observed error pattern matches the misconception codes.

**Worked example.** The synthetic model predicted $p_B = 0.21$; the pilot shows option B chosen by $0.33$ and option D by only $0.02$. Conclusion: vector addition is far more common here than modeled, and option D is nearly inert. The teacher emphasizes vector addition and may rewrite D.

**What the teacher actually does.** Administer the pilot, read the facility/distractor report, and judge whether the error pattern matches your classroom.

**Common misunderstanding.** A synthetic-versus-real disagreement does not mean the synthetic model is broken; your cohort may genuinely differ, and the disagreement is information.

### Q. What are the common pitfalls to avoid?

**Short answer.** Same data for fit and report; too few samples per bin; rubber-stamping; ambiguous guidelines; ignoring low-confidence abstentions; treating ECE as accuracy.

**Why this exists.** The math is simple, so an invalid procedure is easy to trust. These are process failures, most likely under time pressure.

**How it works.**
- **Same data for fit and report:** use an item-level evaluation split.
- **Too few samples per bin:** target $30$–$100$ per bin, or widen bins.
- **Rubber-stamping:** cap workload, rotate, track agreement.
- **Ambiguous definition:** write a one-sentence rule and run a norming session.
- **Ignoring abstentions:** report the abstention ratio next to ECE and treat spikes as drift.
- **ECE as accuracy:** report accuracy, ECE, and a proper score together; a model can be accurate with high ECE (confidently wrong) or inaccurate with low ECE (honestly unsure).

**Worked example.** A vendor reporting "ECE = 0.01, accuracy 99%" on a hard labeling task is a red flag if the model abstains on almost everything and accuracy is computed only on the confident remainder. Ask for the abstention rate and per-bin counts.

**What the teacher actually does.** Ask three questions of any report: Was the split item-level? How many samples per bin? What was the abstention rate?

**If you skip this, what breaks.** The system ships a counterfeit ECE, and every downstream promise — safe abstention, trustworthy fusion, clean analytics — rests on a number that was never real.

## 17. Fusion Weights and the "LLM Dictatorship" Problem

### Q. What is "LLM dictatorship" in score fusion?

**Short answer.** The mapping score fuses three signals:

$$\text{score}_k = 0.40\,s_k + 0.15\,\hat{b}_k + 0.45\,p_k$$

If raw $p_k$ is always $0.99$ or $0.01$, the model dominates the blend whenever vector search and keyword matching are weak or disagree, because $45\%$ is the largest single weight. Calibration forces $p_k$ to behave as a well-proportioned probability so the other signals keep their say.

**Why this exists.** The weights encode a division of labor: dense retrieval ($s_k$) captures meaning, lexical matching ($\hat{b}_k$) grounds exact terms, the LLM ($p_k$) supplies judgment. If one input saturates, the weights become meaningless and the ensemble collapses to one opinion — the second source reason external LLMs need post-hoc calibration.

**How it works.** Raw $p_k = 0.99$ contributes $0.4455$; even with weak retrieval the model dominates. Raw $p_k = 0.01$ contributes $0.0045$ no matter how strong the retrieval evidence. Calibrated to $0.62$, it contributes $0.279$ and leaves room for other signals. Because $\alpha + \beta + \gamma = 1$, the fused score stays in $[0,1]$ and thresholds $\tau_{\text{acc}} = 0.62$ and $\delta = 0.08$ remain stable.

**Worked example.** A biology item mentioning "lực" metaphorically: $s_k = 0.80$, $\hat{b}_k = 0.10$, and an uncalibrated LLM insisting on physics with $p_k = 0.98$ gives $0.32 + 0.015 + 0.441 = 0.776$ — physics wins. With calibrated $p_k = 0.55$: $0.32 + 0.015 + 0.2475 = 0.5825$, below $0.62$. The physics mapping is now rejected, and because no candidate clears both acceptance conditions, the item abstains with `LOW_CONFIDENCE_TAGGING` instead of publishing a confident wrong concept. Calibration changed the outcome in the right direction by preventing an error.

**What the teacher actually does.** Nothing visible, but when a mapping looks like the model overriding obvious retrieval evidence, suspect a dictatorship problem.

**If you skip this, what breaks.** The ensemble quietly becomes a single-model system, and the $40\%$ and $15\%$ weights are decorative.

### Q. Why does local curriculum alignment matter?

**Short answer.** External LLMs do not know the exact syllabus boundaries of local frameworks such as Vietnam's MoET GDPT 2018. Calibration aligns the model's certainty with local standards rather than general training text.

**Why this exists.** A model trained mostly on foreign curricula may be confident but wrong about which concept a Grade 10 item belongs to, because "Grade 10" and "Newton's Second Law" map to different scope boundaries in different countries.

**How it works.** The audit set is drawn from local items and concepts, and teachers adjudicate against the local curriculum, so the fitted temperature reflects overconfidence on this syllabus in this language. The pipeline records `framework_id: VN_MOET_GDPT_2018`, subject, grade, domain, and the `curriculum_code` (for `PHY_DYN_002`, `10.2.1.2`).

**Worked example.** An international model is $0.97$ confident an item belongs to broad "Mechanics," but the local syllabus wants the narrower `PHY_DYN_002` ("Định luật II Newton", `10.2.1.2`). After local calibration the confidence drops enough for dense and lexical signals, which have seen local concept descriptions, to correct the mapping.

**What the teacher actually does.** Your review defines the local standard; you are teaching the machine your syllabus boundary, not just checking it.

**Common misunderstanding.** Vietnamese language ability is not curriculum-boundary knowledge. The model learns language; the teacher defines the boundary.

### Q. How is this implemented without fine-tuning the LLM?

**Short answer.** The backend never retrains the external model. It divides the API's log-probability by the stored temperature $T$ — one scalar per configuration, applied at inference.

**Why this exists.** Fine-tuning is expensive, slow, provider-specific, and risks degrading general ability. One temperature is cheap, reversible, auditable, and provider-agnostic — the right size of tool for trustworthy concept mapping.

**How it works.** The gateway reads the raw logit/log-probability, divides by the stored $T$ (a configuration value, not a sampling temperature), passes it through the sigmoid, and records `calibrated_llm_p`. The model is untouched; $T$ is versioned with the model and prompt so it can be audited and rolled back.

**Worked example.** Raw $0.90$ for `PHY_DYN_002`: $z = \ln\frac{0.90}{0.10} = \ln 9 \approx 2.197$, divided by stored $T = 2$ gives $1.0986$, whose sigmoid is $0.75$ — the value that enters fusion (worked fully in Chapter 18).

**What the teacher actually does.** Nothing different; the takeaway is that calibration needs data and one scalar, not a new model or a large budget.

**Common misunderstanding.** Calibration does not require retraining; it requires teacher adjudications and a single fitted scalar.

## 18. Temperature Scaling, Step by Step

### Q. What is the temperature scaling formula?

**Short answer.**

$$\hat{p}_k = \sigma\!\left(\frac{z_k}{T}\right)$$

where $z_k$ is the raw logit and $T > 0$ is a scalar fit on held-out data. Higher $T$ softens confidence toward $0.5$; $T = 1$ leaves it unchanged; lower $T$ sharpens it.

**Why this exists.** The raw model is systematically overconfident, so we need one knob that shrinks confidence without changing which answer it prefers. Dividing the logit by $T$ does exactly that: the sigmoid is monotone and $T > 0$, so ranking is preserved and only the confidence is resized. Temperature scaling therefore cannot make the model less accurate, only more honest — which is why it is the standard post-hoc method.

**How it works.** Convert $p$ to a logit with $z = \ln\!\left(\frac{p}{1-p}\right)$, divide by $T$, convert back with the sigmoid. $T$ is found by minimizing NLL, next.

**Worked example.** Raw $0.90$ at $T = 2$ becomes $0.75$; raw $0.51$ becomes about $0.505$, because its logit is about $0.04$ and halving it barely moves the middle. Temperature scaling corrects the extremes far more than the center.

**What the teacher actually does.** Supply the labels that determine $T$. A larger $T$ means the system judged the model more overconfident and will trust its confident claims less.

### Q. What NLL objective is minimized to find T?

**Short answer.**

$$\min_{T > 0} \; -\sum_{i=1}^{N}\Big(y_i \ln \hat{p}_i(T) + (1 - y_i)\ln(1 - \hat{p}_i(T))\Big)$$

where $y_i \in \{0,1\}$ is the teacher decision and $\hat{p}_i(T)$ the temperature-scaled probability. It is smooth and differentiable in $T$, so the optimum is easy to find.

**Why this exists.** We need a principled criterion for $T$, and NLL is standard. It rewards high probability on what actually happened and brutally punishes confident errors, strongly motivating the optimizer to temper overconfidence. With only one parameter, the minimization is trivial compared with model training.

**How it works.** Grid-search or use a gradient method: transform every raw logit for each candidate $T$, compute NLL, pick the minimum. On this one-dimensional problem the minimum is stable.

**Worked example.** For a model saying $0.99$ on a rejected item ($y = 0$), the term $-\ln(1-0.99) = -\ln(0.01) \approx 4.605$ is enormous. Raising $T$ pulls $0.99$ to $0.909$ and the term to $-\ln(0.091) \approx 2.40$; across many such pairs the optimizer settles on the best $T$.

**What the teacher actually does.** Every accept/reject click is one term in this sum; consistent labels directly determine $T$.

**If you skip this, what breaks.** $T$ would be chosen by guesswork, making calibration arbitrary rather than measured.

### Q. Worked example: how does 90% become 75%?

**Short answer.** Invert the sigmoid to get $z = \ln 9 \approx 2.197$, divide by $T = 2$ to get $\ln 3 \approx 1.0986$, then apply the sigmoid to get $0.75$.

**Why this exists.** This is the canonical illustration of the whole mechanism; understanding it means understanding what post-hoc calibration does to every confidence.

**How it works.**

**Step 1 — Invert the sigmoid to find the logit $z$:**

$$\sigma(z) = 0.90 \implies z = \ln\!\left(\frac{p}{1-p}\right) = \ln\!\left(\frac{0.90}{0.10}\right) = \ln(9) \approx 2.197$$

**Step 2 — Apply the temperature $T = 2$:**

$$\frac{z}{T} = \frac{\ln(9)}{2} = \ln(\sqrt{9}) = \ln(3) \approx 1.0986$$

**Step 3 — Compute the calibrated probability $\hat{p}$:**

$$\hat{p} = \sigma\!\left(\frac{z}{2}\right) = \frac{1}{1 + e^{-\ln(3)}} = \frac{1}{1 + \frac{1}{3}} = \frac{3}{4} = \mathbf{0.75 \quad (75\%)}$$

**Worked example.** The raw $90\%$ becomes $75\%$ — a fifteen-point correction from an overconfident model down to what a calibrated model would report.

**What the teacher actually does.** Nothing; this runs in the backend. But when a colleague says "it's 90%, so basically certain," you know why that is unreliable before calibration.

**Common misunderstanding.** Dividing by $2$ halves the logit, not the probability. At the extremes the probability change is much larger: raw $99\%$ drops further than raw $90\%$.

### Q. What is the odds shortcut?

**Short answer.**

$$\text{New Odds} = (\text{Old Odds})^{1/T}$$

At $90\%$ the old odds are $9$ to $1$; with $T = 2$, $\sqrt{9} = 3$, i.e. $3$ to $1$, which is $75\%$.

**Why this exists.** It is the same computation expressed in odds rather than logs, and it makes the "square root" effect vivid: $T = 2$ means take the square root of the odds.

**How it works.** Odds $o = \frac{p}{1-p}$, logit $\ln o$. Dividing by $T$ gives $\ln(o^{1/T})$, so new odds are $o^{1/T}$; convert back to a probability. It works out cleanly on the standard example: odds $9$, square root $3$, so $\frac{3}{3+1} = 0.75$.

**Worked example.** For $p \approx 0.995$ (odds about $199$), $T = 2$ gives $\sqrt{199} \approx 14.11$, so $p = \frac{14.11}{15.11} \approx 0.934$. A raw near-certainty becomes a modest $93.4\%$: the more extreme the claim, the harder it is pulled back.

**What the teacher actually does.** Use the shortcut to sanity-check a calibrated number: take the odds, take the $1/T$-th root, convert back.

### Q. What about 72%?

**Short answer.** A calibrated $72\%$ corresponds to $T \approx 2.33$, a stronger correction than $T = 2$ on the same raw $90\%$.

**Why this exists.** The pair ($90\% \to 75\%$ at $T = 2$) and ($90\% \to 72\%$ at $T \approx 2.33$) shows how the fitted temperature controls correction strength. A larger fitted $T$ means the model was more overconfident on your data.

**How it works.** Old odds $9$; desired new odds $o' = \frac{0.72}{0.28} \approx 2.571$. From $o' = 9^{1/T}$: $T = \frac{\ln 9}{\ln o'} = \frac{2.1972}{0.9445} \approx 2.326 \approx 2.33$.

**Worked example.** With $T = 2.33$, new odds $= 9^{1/2.33} = 9^{0.429} \approx 2.57$, giving $\frac{2.57}{3.57} \approx 0.72$, consistent with the intended correction.

**What the teacher actually does.** You do not choose $T$; the NLL fit does. Knowing "larger $T$ = more overconfidence found on my data" makes the report interpretable.

## 19. ECE: How We Audit Whether Confidence Tells the Truth

### Q. What is Expected Calibration Error?

**Short answer.**

$$\text{ECE} = \sum_{b=1}^{B}\frac{n_b}{N}\,\big|\text{acc}(b) - \text{conf}(b)\big| \le 0.05$$

The ceiling is $0.05$: reported confidence may not lie by more than about five percentage points on average.

**Why this exists.** NLL fits well but is hard to explain to a school board. ECE is the interpretable promise: "when it says 85%, it is right about 85% of the time, give or take five points." It converts a statistical property into an operational guarantee.

**How it works.** Partition $[0,1]$ into $B$ bins; per bin compare average confidence to empirical accuracy, take the absolute gap, weight by the bin's share, and sum. A perfectly calibrated model has all gaps zero, so $\text{ECE} = 0$.

**Worked example.** The source bin: $n_b = 100$, $\text{acc}(b) = 0.78$, $\text{conf}(b) = 0.85$, gap $0.07$. If it holds one tenth of the data it contributes $0.007$; ten similar bins give ECE near $0.07$, failing the ceiling and triggering the failure response.

**What the teacher actually does.** Treat ECE above $0.05$ as "not yet trustworthy," and ask that it be computed on an untouched evaluation split.

### Q. What do N, B, b, n_b, conf(b), acc(b) mean?

**Short answer.** The source defines each term of the ECE formula:

- **$N$:** total `(question, candidate_concept)` pairs in the human-adjudicated audit set.
- **$B$:** number of confidence bins partitioning $[0,1]$ (e.g. $B = 10$).
- **$b$:** an individual bin (e.g. $[0.8, 0.9)$).
- **$n_b$:** number of predictions in bin $b$.
- **$\frac{n_b}{N}$:** proportion of samples in bin $b$.
- **$\text{conf}(b)$:** average predicted model confidence in bin $b$.
- **$\text{acc}(b)$:** ground-truth agreement rate by human adjudicators in bin $b$.
- **$|\text{acc}(b) - \text{conf}(b)|$:** the calibration gap in bin $b$.
- **$\le 0.05$:** the acceptance threshold ($5\%$ average error ceiling).

**Why this exists.** Precise definitions stop "ECE" from being a buzzword vendors compute differently, and let a school demand a reproducible calculation.

**How it works.** Predictions are sorted into bins by confidence, not correctness. Each bin reports what the model claimed (average confidence) and what happened (acceptance rate); the weighted absolute difference is the ECE.

**Worked example.** With $B = 10$, confidence $0.86$ falls in $[0.8, 0.9)$. If $120$ predictions land there and $94$ are accepted, $\text{acc}(b) = 0.783$, $\text{conf}(b) \approx 0.85$, gap $\approx 0.067$. Wider bins ($B = 5$) hold more data and are less noisy; finer bins ($B = 10$) resolve more but need more samples.

**What the teacher actually does.** Check that per-bin sample counts are reported and reasonably large; a dense reliability diagram signals serious calibration, ten bins of four items does not.

**Common misunderstanding.** Bins are sorted by confidence, not accuracy — essential, because calibration asks whether confidence predicts accuracy.

### Q. Why do we need both NLL and ECE?

**Short answer.** NLL is smooth and differentiable, so it fits $T$. ECE involves non-differentiable binning, so it cannot be optimized directly; it is the safety audit. Accuracy says how often the model is right; ECE says how self-aware it is.

**Why this exists.** NLL alone gives no interpretable safety guarantee; ECE alone gives no tractable fitting objective. Accuracy alone is insufficient because a model can be accurate overall while wildly overconfident in the bins where it is wrong.

**How it works.** The fitting loop minimizes NLL over $T$. The acceptance loop computes ECE on held-out data. The reasoning runs: (1) minimizing NLL over $T$ is the mechanic, because ECE cannot be optimized by calculus; (2) checking $\text{ECE} \le 0.05$ is the safety inspector, because the best $T$ does not guarantee production safety.

**Worked example.** A fitted $T$ might reduce NLL substantially yet leave ECE $0.08$ because the model is overconfident in the $0.9$–$1.0$ bin where high-stakes decisions happen. NLL improved in aggregate, yet the system fails the safety audit where it matters — so both are required.

**What the teacher actually does.** Insist on accuracy, a proper score (NLL or Brier), and ECE together; any report with only one is incomplete.

### Q. What happens to the system when ECE fails?

**Short answer.** It degrades safely: $\gamma$ is automatically demoted (e.g. $0.45 \to 0.15$), retrieval carries the load, and unmet thresholds cause abstention with `LOW_CONFIDENCE_TAGGING` rather than polluting analytics.

**Why this exists.** A failed calibration means the model's confidence cannot be trusted, so its influence must shrink and uncertain items must go to humans. The source's principle is "abstention is a feature": a wrong primary mapping corrupts diagnostics far more than a missing one, so failing closed is the only acceptable behavior.

**How it works.** Demoting $\gamma$ shrinks the LLM's share of `score_k`, so shaky predictions are less likely to clear the acceptance rule (score $\ge 0.62$ and margin $\ge 0.08$). If nothing passes, the item carries no primary mapping and a `LOW_CONFIDENCE_TAGGING` warning, routed to review. Retrieval keeps the system useful meanwhile.

**Worked example.** A borderline candidate previously scored $0.865$ and was accepted; with $\gamma$ demoted it may fall below $0.62$ or fail the $0.08$ margin, so it abstains. The teacher sees a review flag instead of a wrong concept, and analytics stay clean.

**What the teacher actually does.** Treat rising `LOW_CONFIDENCE_TAGGING` flags as an honest request for calibration or human help, and adjudicate more rather than loosening thresholds.

**If you skip this, what breaks.** Confident errors flow into fusion, produce wrong mappings, and corrupt the diagnostics the platform promises. The failure response is what makes the $0.05$ ceiling meaningful.

## Part VIII: Running It Safely Over Time

## 20. Versioning and Immutability: Why a Rubric Edit Cannot Rewrite History

### Q. What does "published questions are immutable" mean?

**Short answer.** Once published, a question never changes in place. Any edit creates a **new version row** and the old version is retained. An assessment pins a `rubric_version_snapshot` per item at publish time, and scoring must use that pinned snapshot. The snapshot is content-addressed by its hash, and workers verify the hash before scoring, failing closed on a mismatch.

**Why this exists.** Grades must be historically stable and legally defensible. If a teacher improves a rubric mid-term, students already graded under the old rubric must not be silently re-evaluated under the new one. Immutability plus pinned snapshots makes "the grade was computed by the rubric in force at the time" a verifiable fact rather than a hope.

**How it works.** Editing is append, not update: the new version becomes active for future assessments while existing ones keep their pinned snapshot. Before scoring, a worker recomputes the snapshot's content hash and compares; a mismatch means the content changed underneath it, so the worker refuses to proceed (fails closed) and surfaces the discrepancy instead of issuing a grade. This prevents a corrupted or tampered rubric from silently producing results (see `05 §6`).

**Worked example.** A published item's rubric splits $1.0$ point into four equal criteria. In week six the teacher adds a fifth criterion. The edit creates a new version for new assessments, but the week-three assessment still points to the original snapshot hash; its scoring job verifies the hash, matches, and scores under the original rubric. A tampered rubric would fail the hash check and the worker would fail closed rather than issue a wrong grade.

**What the teacher actually does.** Edit freely between assessments; historical results will not change, which is the point. A genuinely wrong past result is an explicit override with a reason and actor, recorded immutably — not a side effect of an edit.

**Common misunderstanding.** "Fixing a typo in a rubric should fix the old grades." It should not. Corrections are new records, so the audit trail stays honest; silent retroactive changes are exactly what the hash checks prevent.

### Q. Why does the immutable design matter for teachers and students?

**Short answer.** It protects students from arbitrary grade changes, protects teachers from accusations of inconsistency, and makes the system auditable: every score traces to an exact rubric, prompt, and model version.

**Why this exists.** "The computer changed my grade" is unacceptable in a high-stakes setting. The append-only design follows the platform's principles — append-only evidence, provisional-by-default machine output, auditable overrides — and makes debugging possible.

**How it works.** Scores, overrides, and audit events are immutable; corrections are new records. The pinned snapshot ties each item's scoring to a specific rubric, and the audit chain records the actor and reason for every override.

**Worked example.** A parent asks why an essay scored $6/10$. The teacher shows the pinned rubric snapshot, its date, and the criteria applied, all traceable to a content hash. A later criterion override is a separate, timestamped record with a reason. Nothing is ambiguous.

**What the teacher actually does.** Review the snapshot to justify a grade, and use the override path with a reason when a machine evaluation is genuinely wrong — the record protects you and the student.

**If you skip this, what breaks.** Rubric edits would silently alter historical grades, the audit trail would be unreliable, and the system would fail basic governance expectations for records touching students.

## 21. Copyright and Licensing: What We Store and What We Do Not

### Q. Does the system copy copyrighted textbooks?

**Short answer.** No. It stores curriculum **outcomes**, **licensed metadata**, and **page pointers**. Full textbook text is indexed only under an explicit content licence recorded in the content registry. Item provenance records the source, the licence reference, and the ingestion actor, so a takedown can be traced to every derived item.

**Why this exists.** Textbook copyright is a real risk, and a platform ingesting teacher documents could accidentally become a redistribution channel. Storing the minimum needed for curriculum alignment rather than the copyrighted expression keeps exposure low (see `08 §7`).

**How it works.** Instead of full text, it keeps the official learning outcome, licensed metadata, and a page pointer. Publisher-licensed excerpts carry an expiry and are kept out of any training or calibration dataset unless the licence explicitly permits it. Provenance links each derived item to its source and licence so takedowns can reach every derived artifact.

**Worked example.** An item derived from a teacher's Word document citing a chapter stores the outcome alignment and a page pointer, not the chapter prose. A publisher takedown traverses provenance to the source, licence, and every derived item, which can then be removed or delinked.

**What the teacher actually does.** Upload your own materials confidently; if you include a licensed excerpt, note its licence so expiry and training-exclusion apply correctly.

**Common misunderstanding.** Indexing is not reproduction: full text is indexed only under explicit licence, and licensed excerpts are excluded from training and calibration unless permitted.

### Q. Why does licensing affect calibration?

**Short answer.** The audit and calibration datasets must not contain publisher-licensed excerpts unless the licence allows that use; otherwise the calibration itself becomes a liability.

**Why this exists.** Calibration requires human adjudication on real items, some of which may include licensed excerpts, so the system tracks licences to exclude them.

**How it works.** The content registry records licence and expiry per item. When the calibration set is assembled, items whose licence forbids training or calibration are filtered out, or the excerpt is excluded while the rest of the item is retained; provenance makes the filter auditable.

**Worked example.** A geography item with a licensed map excerpt expiring at year end is excluded from the adjudication corpus unless the licence permits it, and the exclusion is logged; the calibration remains valid without it.

**What the teacher actually does.** Flag licensed content on upload; the system keeps it out of calibration unless allowed.

**If you skip this, what breaks.** Calibration data could incorporate unlicensed content, creating legal exposure and potentially invalidating the results.

## 22. Observability and Operational Limits

### Q. What metrics does the system expose, and what do they tell a teacher?

**Short answer.** Six metrics, each an early warning about pipeline health and item-bank quality:

| Metric | What it means | Why a teacher should care |
|---|---|---|
| `ingest_batch_duration_seconds` (by format) | How long a batch takes, per format | Detects parser regression; slowdowns may mean malformed documents jamming the queue |
| `ingest_gate_failures_total` (by gate, reason) | How often validation gates reject or block items | Authoring-quality feedback; shows systematic failures in your uploads |
| `ingest_items_requiring_review_ratio` | Fraction of items needing human review | Tagging/synthesis health; a rising ratio means the machine is struggling |
| `omml_transform_unsupported_total` | Formula nodes the OMML-to-LaTeX transform could not map | Formula coverage gap; shows which equations need manual attention |
| `tagging_abstention_ratio` | Fraction of items with no confident concept mapping | Threshold drift; a sudden rise signals the model or curriculum moved |
| `ingest_quarantined_objects_total` | Layout objects the parser could not place | Items returned for teacher placement rather than silently dropped |

**Why this exists.** A silently degrading system is worse than one that fails loudly. These metrics surface parser regressions, rising review burden, and threshold drift before they corrupt diagnostics — the operational analogue of ECE.

**How it works.** Each metric is a counter or ratio grouped by the dimension that makes it actionable (format, gate, reason). Operators alert on trends; teachers read the review and abstention ratios as workload and trust signals.

**Worked example.** Abstention sits at $8\%$ all term. After a holiday model update it jumps to $19\%$, with review ratio climbing too. An operator reads drift, triggers re-calibration, and finds the new model needs a different temperature. Without the metric, the school would blame its own content.

**What the teacher actually does.** Watch the abstention and review ratios; if review flags spike, report it — it usually means re-calibration, not a bad upload.

**Common misunderstanding.** Metrics are not only for engineers: two of the six directly determine teacher workload and the completeness of the item bank.

### Q. What are the rate limits, and why do they exist?

**Short answer.** Ingestion is rate-limited per tenant, for example 60 batch uploads per hour and 20 MB per minute, to protect the shared parser pool.

**Why this exists.** Parsing is the most resource-intensive and security-sensitive stage. One aggressive tenant could starve every other tenant, and a burst of large files could exhaust memory even though each file passes the size cap.

**How it works.** Limits apply per tenant, not per user, so a large school cannot monopolize the pool. They sit alongside per-file checks (extension allowlist, MIME sniff, compressed-size ratio, absolute size, sandboxed XML parsing, antivirus), so neither one malicious file nor a flood can take the service down.

**Worked example.** A department uploads 200 documents during exam week; the system accepts up to the hourly cap, queues or rejects the rest with a clear retry time, and other tenants continue unaffected. Nothing is lost because the batch is persisted.

**What the teacher actually does.** Upload in normal batches; if you hit a limit, wait for the window or split the work.

**If you skip this, what breaks.** One upload burst could degrade ingestion for every school, and a malicious flood could exhaust the parser.

## 23. Verification: The Claims Table and Why Each Target Exists

### Q. What does the system claim, and how is each claim verified?

**Short answer.** Eight concrete, testable claims, each with a method and a numeric target — the promises a school can hold the system to.

**Why this exists.** "We are accurate" is not verifiable; a claims table with methods and targets is. Each target is tight enough to matter yet attainable.

**How it works.** The source's verification table:

| Claim | Method | Target |
|---|---|---|
| OMML→LaTeX correctness | Corpus of $\ge 500$ formula pairs; structural MathML equality | $\ge 99\%$ exact; 100% compile |
| Segmentation precision | Hand-labeled exam corpus | `STEM_START`/`OPTION` boundary precision $\ge 0.98$ |
| Tagging top-1 accuracy | Held-out adjudicated items | $\ge 0.85$; abstention $\le 15\%$ |
| Tagging calibration | Reliability diagram | ECE $\le 0.05$ |
| Rubric constraint satisfaction | Generate 1,000 rubrics offline | 100% satisfy C1–C4 after repair; $\le 2\%$ reach $R=3$ |
| Zip-bomb / XXE resistance | Malicious corpus | 100% rejected, no unbounded resource use |
| Partial success | Batch with injected failures | Good items staged; failures reported with coordinates |
| Dedup | Duplicate-heavy upload | No duplicate insert without explicit link |

**Why each target exists.**

- **OMML→LaTeX $\ge 99\%$ exact, 100% compile.** A dropped subscript is a scoring defect, and an uncompilable formula renders as an error in front of students.
- **Segmentation precision $\ge 0.98$.** A boundary error merges a stem with an option or a key with a question, corrupting every downstream field.
- **Tagging top-1 $\ge 0.85$ with abstention $\le 15\%$.** Accuracy ensures the mapping is usually right; the abstention ceiling prevents achieving it by refusing to map most items. Both must hold simultaneously.
- **ECE $\le 0.05$.** The calibration contract: confidence may not lie by more than five points on average, the level at which fusion and abstention stay safe.
- **Rubric constraints: 100% satisfy C1–C4 after repair, $\le 2\%$ reach $R=3$.** Scores must be storable and interpretable, so additive/tier constraints always hold; the iteration cap ensures the repair loop rarely thrashes.
- **Zip-bomb/XXE resistance 100%.** One successful attack could take down the platform or exfiltrate data, so the target is absolute.
- **Partial success.** A few bad items must not force re-uploading a 40-question document.
- **Dedup.** Duplicates inflate banks and confuse item diffs, so none may be inserted without an explicit link.

**Worked example.** A model abstaining on $60\%$ of items could post high accuracy on the remainder but fails the $15\%$ abstention ceiling, so it fails the tagging claim.

**What the teacher actually does.** Ask for these verification results with their methods; a vendor unwilling to show a reliability diagram or a held-out ECE has not earned trust.

**Common misunderstanding.** $100\%$ compile means a formula renders, not that it is correct; structural equality against the source is the correctness test, and compilation is the floor.

## Appendices

### Appendix A. Plain-language glossary

- **3PL (three-parameter logistic):** An Item Response Theory model where the probability of a correct answer depends on discrimination, difficulty, and guessing.
- **abstention:** Declining to answer when not confident enough; here, the `LOW_CONFIDENCE_TAGGING` state.
- **accuracy:** The fraction of answers that are correct.
- **Brier score:** A proper scoring rule measuring mean squared error between predicted probabilities and outcomes.
- **calibration (machine-learning):** Making a model's stated probabilities match its empirical correctness rate.
- **calibration (psychometric):** Measuring an item's difficulty, discrimination, and distractor behavior.
- **confidence bin:** A range such as $[0.8, 0.9)$ into which predictions are grouped by confidence; ECE is computed bin by bin.
- **content-addressed hash:** A fingerprint computed from content itself, used to verify a pinned rubric snapshot.
- **discrimination ($a$):** How sharply an item separates more-able from less-able students.
- **distractor:** A wrong option; an effective one attracts a specific misconception.
- **ECE:** Weighted average gap between confidence and accuracy across bins; must be $\le 0.05$.
- **facility:** The fraction of students answering correctly; here $p_{\text{correct}} = 0.64$.
- **fail closed:** On detecting a problem, refuse to proceed rather than risk a wrong result.
- **guessing penalty (negative marking / formula scoring):** Points deducted for a wrong answer; here $0.0$.
- **IRT (Item Response Theory):** Models the probability of a correct response as a function of ability and item parameters.
- **KL divergence:** A measure of distance between distributions; the leash keeping an RL policy near its starting model.
- **logit:** The unbounded score $z = \ln(\frac{p}{1-p})$; the sigmoid's input.
- **misconception code:** A distractor tag naming the error, e.g. `MISC_VECTOR_ADD_FALLACY`.
- **NLL (Negative Log-Likelihood):** A smooth, differentiable loss punishing confident errors; fits temperature $T$.
- **odds:** $\frac{p}{1-p}$; for $p = 0.9$, $9$ to $1$.
- **policy (RL):** The behavior rule an agent follows; in language models, the model itself.
- **PPO:** A classic RL algorithm using clipped updates and a value network.
- **proper scoring rule:** A rule optimized by reporting true beliefs, such as Brier or NLL.
- **psychometrics:** The science of measuring knowledge, ability, and item behavior with tests.
- **reward model:** A learned scorer predicting human preferences, used as the RLHF reward.
- **RLAIF:** Reinforcement Learning from AI Feedback, as in Constitutional AI.
- **RLHF:** Reinforcement Learning from Human Feedback via preference comparisons.
- **RLVR:** Reinforcement Learning with Verifiable Rewards, such as unit tests or exact answers.
- **rubric_version_snapshot:** The frozen rubric pinned to an item at publish time.
- **selective prediction:** Allowing a model to abstain instead of always answering.
- **SFT:** Supervised fine-tuning; imitating human-written example responses.
- **sigmoid:** $\sigma(z) = \frac{1}{1+e^{-z}}$, mapping a logit to a probability.
- **temperature ($T$):** A scalar dividing the logit before the sigmoid, softening overconfidence; fitted by minimizing NLL.
- **theta ($\theta$):** Latent student ability in IRT; the synthetic cohort draws $\theta \sim \mathcal{N}(0,1)$.
- **value network:** In PPO, an auxiliary model estimating expected reward from a state; GRPO removes it.

### Appendix B. Ten questions a teacher will ask

**Q1. Do I type a percentage when I review the AI's work?** No. You click ACCEPT or REJECT; the machine converts clicks into calibration accuracy.

**Q2. What if I am only 70% sure a mapping is correct?** Accept if it is correct under the written definition; your click is ground truth, not a confidence rating.

**Q3. Why does the system flag a question instead of mapping it?** It abstains when not confident enough (`LOW_CONFIDENCE_TAGGING`); a missing mapping is safer than a wrong one.

**Q4. Why does a wrong answer not cost points?** Because this is diagnostic. Penalties teach students to leave blanks, hiding the misconceptions the system detects.

**Q5. What is ECE in plain words?** How honest the confidence is: ECE $0.05$ means it is off by at most about five points on average.

**Q6. Is the AI's 99% confidence really 99%?** Not before calibration; preference training pushes confidence toward the extremes, so the raw number is inflated.

**Q7. What is reinforcement learning, in one sentence?** Training by trial and error: act, receive reward, and adjust behavior to earn more reward next time.

**Q8. Why is RL done last?** Pretraining and SFT build capability and format but only imitate; RL is the stage that most directly optimizes a measured outcome, and it needs a strong base model and reliable reward.

**Q9. Do my clicks actually matter?** Yes. They are the ground truth that fits the calibration temperature; careless clicks produce a fake calibration.

**Q10. What happens if calibration fails?** The system reduces the AI's influence, leans on retrieval, and abstains on uncertain items rather than attaching wrong concepts.

### Appendix C. What a teacher actually does, week to week

1. **Author or import items as usual.** Leave `guessing_penalty` at `0.0`; add `misconception_code` tags to distractors whenever possible.
2. **Review your flagged queue.** When an item carries `LOW_CONFIDENCE_TAGGING`, decide the mapping yourself.
3. **Do calibration adjudications within the cap.** Read the stem, proposed concept, and evidence; click ACCEPT or REJECT against the definition.
4. **Keep decisions consistent.** Reread the one-sentence definition per session and take breaks so fatigue does not bias clicks.
5. **Pilot new items when asked.** Administer low-stakes, then review facility and distractor reports.
6. **Use the distractor report for instruction.** Let misconception counts choose what to reteach.
7. **Watch two metrics.** The abstention ratio and review-required ratio; report sudden spikes.
8. **Trust the snapshot, not memory.** Check the pinned rubric version rather than assuming the rubric was always current.
9. **Override only with a reason.** When a machine evaluation is wrong, state why; that record is your protection.
10. **Never rubber-stamp.** If too tired or busy to judge carefully, stop and return later.

### Appendix D. How to tell whether a vendor's system is trustworthy

1. **"What is your ECE, and on what held-out data?"** Look for $\le 0.05$ on data not used to fit $T$.
2. **"Was the split by item or by prediction pair?"** By item; by pair means leakage and inflated results.
3. **"How many adjudicated pairs and samples per bin?"** Hundreds to about a thousand pairs, roughly $30$–$100$ per bin.
4. **"Who adjudicated, how trained, what agreement?"** Multiple independent teachers, a written definition, a reported agreement statistic.
5. **"Do you report accuracy, a proper score, and ECE together?"** Only accuracy is a red flag; ask for Brier or NLL too.
6. **"What is your abstention rate?"** Look for real low-confidence behavior and an abstention ceiling near $15\%$.
7. **"Can raw LLM confidence override retrieval?"** Expect calibrated fusion weights ($0.40$ retrieval, $0.15$ lexical, $0.45$ LLM) and bounded confidence.
8. **"What happens when calibration fails?"** The right answer: reduce the model's weight, lean on retrieval, abstain, never ship.
9. **"How do you handle rubric versioning?"** Immutable published items, new version rows, pinned `rubric_version_snapshot`s, content-addressed hashes, fail-closed workers.
10. **"How do you handle copyright?"** Outcomes, licensed metadata, and page pointers rather than full text; provenance for takedowns; expiring licensed excerpts excluded from training and calibration unless permitted.

A system that answers with numbers and methods can begin to earn trust. A system that answers with adjectives is one you should calibrate yourself.
