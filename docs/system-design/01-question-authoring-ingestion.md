# 01. Question Authoring & Ingestion Engine

## 1. Scope and objectives

The authoring and ingestion engine converts teacher intent—expressed as a Word document,
a spreadsheet, a PDF, or direct authoring—into **validated, versioned, curriculum-mapped
question items** that downstream scoring (`03`) and diagnostics (`04`) can rely on.

The engine is judged by three properties:

1. **Fidelity:** extracted content matches the source, including formulas, tables, and
   figures. A dropped subscript is a scoring defect, not a cosmetic one.
2. **Failsafe validation:** no item reaches the question bank with an unresolved concept
   mapping, a rubric that does not sum, or an unverifiable answer key (`01 §6`).
3. **Human authority:** every automatic decision (tagging, rubric synthesis) is a
   *suggestion* presented for confirmation. Nothing is published without a teacher action
   (`01 §1.1`).

### 1.1 Non-goals

- The engine does not perform general handwriting OCR. Handwritten-source support is a
  later, constrained capability (`01 §1.1`).
- The engine does not ingest full copyrighted textbook text. It stores official outcomes,
  licensed metadata, and page pointers (`01 §8`).

### 1.2 Pipeline at a glance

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

---

## 2. Item taxonomy and data contracts

Every item shares `BaseQuestion` and specializes `answer_specification`. The schema is
enforced on write by a JSON Schema validator in the API layer (`06 §1`).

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

### 2.1 Item type semantics

| Code | Input surface | Scoring path (`03`) | Primary diagnostic signal |
|---|---|---|---|
| `MCQ_SINGLE` | Radio group | Deterministic exact match | Distractor → misconception mapping |
| `MCQ_MULTI` | Checkbox group | Deterministic partial credit (`03 §2.1`) | Under- vs over-generalization |
| `NUMERICAL_UNIT` | Number + unit parser | Symbolic + dimensional (`03 §2.2`) | Precision vs dimension vs concept failure |
| `FILL_BLANK` | Inline fields | Normalized string / SymPy equivalence | Recall slip vs terminology confusion |
| `OPEN_ENDED` | Rich text + KaTeX + image | Semantic rubric (`03 §3`) | Criterion-level deficiency |

### 2.2 Distractor metadata (optional, high value)

An MCQ option MAY carry a `misconception_code`. When present, selecting it emits a
diagnostic observation directly, bypassing inference. This is the cheapest and most
reliable source of misconception signal in the system, and authoring tools SHOULD prompt
for it.

---

## 3. Word (`.docx`) ingestion

### 3.1 Threat-controlled intake

Before parsing, every upload passes:

| Control | Rule |
|---|---|
| Extension allowlist | `.docx`, `.xlsx`, `.csv`, `.pdf` only; macro-enabled formats rejected |
| MIME sniff | Magic bytes must agree with the extension; disagreement is a hard reject |
| Compressed-size ratio | Reject if $\text{uncompressed}/\text{compressed} > 100$ (zip bomb) |
| Absolute size | Reject $> 25$ MB; abort parsing past $2\times10^6$ XML nodes |
| XML parser | External entities and DTDs disabled; parser runs in a sandboxed subprocess with no network, a CPU-time cap, and a memory cap |
| AV | ClamAV scan with signature freshness check |

Parsing runs out-of-process so that a malicious document cannot exhaust the API server.

### 3.2 Extraction pipeline

1. **Structure walk.** Iterate `w:body` children in document order, preserving paragraph
   style, numbering, and table position.
2. **Math extraction.** Inline and display equations are stored as OMML (`m:oMath`).
   Each is transformed to LaTeX by `01 §3.3`.
3. **Media extraction.** Embedded images are hashed, deduplicated (`01 §3.5`), uploaded to
   object storage, and replaced by a stable placeholder token in the extracted markdown.
4. **Reading order.** Text boxes and floating objects are attached to their nearest anchor
   paragraph; objects that cannot be anchored are returned in a quarantine list for
   teacher placement rather than silently dropped.

### 3.3 OMML → LaTeX transform

The transform is a structural rewrite, not a regex substitution. It is defined over the
OMML tree $\mathcal{T}$:

$$\text{LaTeX}(n) = \begin{cases}
\text{op}(n) & n \text{ is a text run} \\
\operatorname{fold}\big(\text{macro}(n),\ [\text{LaTeX}(c) \mid c \in \text{children}(n)]\big) & \text{otherwise}
\end{cases}$$

where $\text{macro}(n)$ maps OMML element names to LaTeX commands:

| OMML | LaTeX | OMML | LaTeX |
|---|---|---|---|
| `m:f` (fraction) | `\frac{num}{den}` | `m:rad` | `\sqrt[deg]{body}` |
| `m:sSup` | `{base}^{sup}` | `m:sSub` | `{base}_{sub}` |
| `m:nary` | `\sum_{}^{}` / `\int_{}^{}` | `m:func` | `\sin`, `\log`, … |
| `m:d` (delimiter) | `\left(…\right)` | `m:m` (matrix) | `\begin{matrix}…\end{matrix}` |

**Guarantees and limits:**

- The output MUST compile under KaTeX. Any node the transform cannot map produces a
  `MATH_UNSUPPORTED_NODE` warning carrying the source span; the raw OMML is preserved as
  an attachment so no information is lost.
- Ambiguous constructs (e.g. an `m:nary` with no lower/upper bound) are emitted with
  explicit empty limits rather than guessed.
- The transform is **idempotent**: re-running on its own LaTeX-augmented output yields the
  same LaTeX.

A property test asserts that for a corpus of document/math pairs,
$\text{compile}(\text{LaTeX}(\mathcal{T}))$ succeeds and the rendered MathML is
structurally equal to the source rendering.

### 3.4 Block segmentation state machine

Raw paragraphs contain a mix of stems, options, and answer keys. Segmentation is a
deterministic finite-state machine over paragraph features (text, numbering level,
alignment, leading token class).

Let the feature vector for paragraph $p_i$ be

$$f_i = (\text{text}_i,\ \text{style}_i,\ \text{num}_i,\ \text{match}_i)$$

where $\text{match}_i$ classifies the leading token against the delimiter lexicons:

| Class | Vietnamese | International |
|---|---|---|
| `STEM_START` | `Câu 3:`, `Bài 2.` | `Question 3:`, `Problem 2.` |
| `OPTION` | `A.`, `B.` | `(A)`, `B)` |
| `SOLUTION` | `Lời giải:`, `Đáp án:` | `Solution:`, `Answer:` |
| `INSTRUCTION` | `Hãy`, `Cho` + imperative | `Calculate`, `Explain` |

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

**Disambiguation rules:**

- A paragraph beginning with an option token that *also* appears inside the stem (e.g. a
  list `A.`, `B.` within a multi-part question) is attached to the stem when its
  indentation exceeds the stem's and no prior options were open.
- If section content cannot be assigned unambiguously, the block is emitted with
  `SEGMENTATION_UNCERTAIN` and the whole region is escalated to human review rather than
  guessed.
- The FSM is deterministic; given the same input it produces the same segmentation, which
  is what makes ingestion diffs meaningful.

### 3.5 Deduplication

Two content fingerprints are computed:

1. **Textual:** a hash of the normalized stem (math replaced by canonical LaTeX, whitespace
   collapsed, case folded for Latin text). Within a tenant, an exact hash match is a
   duplicate; the importer offers "link to existing" instead of insert.
2. **Visual:** a 64-bit perceptual hash (pHash) per extracted image. Hamming distance
   $\le 6$ is treated as the same figure, so repeated apparatus diagrams do not inflate
   storage or confuse item diffs.

### 3.6 Partial success contract

Ingestion is **not** all-or-nothing. The response reports, per item, one of
`EXTRACTED`, `EXTRACTED_WITH_WARNINGS`, `REQUIRES_REVIEW`, or `REJECTED`, each with a
machine-readable reason code. A batch with three bad items MUST still stage the remaining
good items; a teacher should not have to re-upload a 40-question document because one
equation failed to compile.

---

## 4. Structured ingestion

### 4.1 Spreadsheet schema

| Column | Type | Required | Constraint |
|---|---|---|---|
| `external_code` | string | yes | unique per tenant |
| `item_type` | enum | yes | taxonomy of `01 §2` |
| `concept_code` | string | yes | resolves to an active node, else `REQUIRES_REVIEW` |
| `cognitive_level` | enum | yes | Bloom revised |
| `stem_markdown` | text | yes | all math must compile |
| `options_json` | JSON | conditional | required for MCQ; 2–8 options |
| `correct_answer` | text | yes | must be consistent with `item_type` |
| `unit` | string | conditional | required for `NUMERICAL_UNIT` |
| `tolerance_abs` / `tolerance_rel` | float | optional | $\ge 0$, not both zero |
| `rubric_json` | JSON | optional | synthesized if absent |
| `max_score` | float | yes | $> 0$ |

The parser streams rows (constant memory) and validates the whole sheet before staging,
so a malformed row is reported with its spreadsheet coordinate rather than aborting the
import.

### 4.2 CSV equivalence

CSV is treated as a single-sheet spreadsheet with a dialect detector (delimiter, quote,
BOM, encoding). Encoding is assumed UTF-8; a failed decode is escalated, never
mojibake'd.

### 4.3 Roster/result import (separate contract)

The platform also imports **already-scored outcome codes** from school processes. That
path never determines correctness; it ingests `(student_ref, item_ref, outcome_code)` and
maps to concepts. Its contract lives in `06 §9` and is the default, lowest-risk
integration.

---

## 5. Concept tagging and rubric synthesis

### 5.1 Concept tagging as retrieval plus re-ranking

Given a normalized item text $q$, tagging proposes the curriculum concepts it assesses.

**Stage 1—dense retrieval.** Embed $q$ and each active concept description with a shared
encoder into $\mathbb{R}^d$ (the suite assumes $d=1024$). With $\ell_2$-normalized
vectors, similarity is cosine:

$$s_k = \langle e(q),\, e(c_k) \rangle = \frac{e(q)\cdot e(c_k)}{\lVert e(q)\rVert\,\lVert e(c_k)\rVert}$$

Retrieve the top-$m$ candidates by approximate nearest neighbour (HNSW), $m = 10$ by
default.

**Stage 2—lexical prior.** Compute a sparse score $b_k$ from curriculum term overlap
(exact codes, keywords, textbook unit), because rare domain terms carry high precision:

$$b_k = \sum_{t \in T(q) \cap T(c_k)} \text{idf}(t)$$

**Stage 3—LLM re-ranking with abstention.** The model is asked to label each candidate
as `PRIMARY`, `SUPPORTING`, or `NO` and to quote the evidence span. Let
$p_k \in [0,1]$ be the calibrated probability that candidate $k$ is `PRIMARY` or
`SUPPORTING`. The fused score is

$$\text{score}_k = \alpha\,s_k + \beta\, \hat{b}_k + \gamma\, p_k, \qquad \alpha+\beta+\gamma = 1$$

with defaults $\alpha=0.4,\ \beta=0.15,\ \gamma=0.45$; $\hat{b}_k$ is min–max normalized.

**Decision rule:**

$$\text{accept } k \iff \text{score}_k \ge \tau_{\text{acc}} = 0.62 \ \wedge\ (\text{score}_{(1)} - \text{score}_{(2)}) \ge \delta = 0.08$$

where $\text{score}_{(1)},\text{score}_{(2)}$ are the top two scores. If no candidate
passes, the item is staged with **no** primary mapping and an explicit
`LOW_CONFIDENCE_TAGGING` warning. Abstention is a feature: a wrong primary mapping
corrupts diagnostics (`04 §7`) far more than a missing one.

### 5.2 Calibration of $p_k$

LLM confidence is not a probability. $p_k$ is produced by fitting a scalar temperature on
a held-out, human-adjudicated set:

$$\hat{p}_k = \sigma\!\left(\frac{z_k}{T}\right)$$

Minimizing negative log-likelihood over $T$ yields a calibrated score. Acceptance
requires Expected Calibration Error

$$\text{ECE} = \sum_{b=1}^{B} \frac{n_b}{N}\,\big|\text{acc}(b) - \text{conf}(b)\big| \le 0.05$$

on the audit set; otherwise the fusion weight $\gamma$ is reduced and the system leans on
retrieval.

### 5.3 Rubric synthesis

For `OPEN_ENDED` items, the synthesizer proposes an analytic rubric. The objective is to
maximize criterion coverage of the item's learning outcome subject to hard constraints.

Let criteria be $\{(w_i, \text{RE}_i, \text{tiers}_i)\}_{i=1}^{k}$. The synthesiser solves

$$\max_{k,\,w,\,D} \ \ \text{coverage}(D) \quad \text{s.t.} \quad \sum_{i=1}^{k} w_i = M,\ \ w_i > 0,\ \ k \le k_{\max} = 6,\ \ D \models \mathcal{C}$$

where $M$ is `max_score`, $D$ is the generated rubric, and $\mathcal{C}$ is the constraint
set of `01 §5.4`. Because the LLM cannot be trusted to satisfy additive constraints
exactly, synthesis is a **generate–validate–repair** loop: the model emits a draft, the
validator returns the exact list of violated constraints, and the model repairs. The loop
terminates on success or after $R=3$ iterations, at which point the rubric is staged as
`REQUIRES_REVIEW`.

### 5.4 Rubric constraints $\mathcal{C}$

| ID | Constraint | Rationale |
|---|---|---|
| C1 | $\sum_i w_i = M$ within $10^{-6}$ | Scores must be storable as a total |
| C2 | Tiers strictly increase in score and in described quality | Enables monotone interpretation |
| C3 | Tier scores $\in [0, w_i]$ | A criterion cannot exceed its weight |
| C4 | Misconception deduction $\le w_i$ | Prevents negative criterion scores |
| C5 | Every `required_element` is decidable from text or a formula | Otherwise evidence quoting fails (`03 §3`) |
| C6 | Each item learning outcome is covered by $\ge 1$ criterion | Prevents under-specification |
| C7 | No criterion text contains a literal model answer in full | Prevents prompt leakage into feedback |

---

## 6. Validation gates

Let a staged item be $I$ with rubric $D$, mappings $Q$, and answer spec $A$. The item is
publishable iff

$$\text{Valid}(I) = G_1 \wedge G_2 \wedge G_3 \wedge G_4 \wedge G_5 \wedge G_6 \wedge G_7$$

| Gate | Predicate | Failure disposition |
|---|---|---|
| G1 Math compiles | Every `$…$` span compiles under KaTeX | Reject with span + error |
| G2 Rubric sums | C1 of `01 §5.4` holds | Block publish |
| G3 Concepts resolve | Every `concept_id` and prerequisite exists and is `ACTIVE` | `REQUIRES_REVIEW` |
| G4 Answer key verifiable | MCQ key $\subseteq$ options; numeric target finite and tolerance $0 \le \varepsilon < \lvert\text{target}\rvert$ | Reject |
| G5 DAG acyclicity | Adding proposed prerequisite edges keeps the graph acyclic | Block mapping |
| G6 Duplicate | Content hash not present for the tenant, or explicitly linked | Warn / link |
| G7 No answer leakage | `correct_answer` not a substring of the stem | Reject |

G5 is enforced by a reachability check on insert (`04 §2.2`). G2–G7 each have a negative
test in the verification suite.

---

## 7. Versioning and immutability

- A published question is immutable. Editing produces a new version row; the previous
  version is retained (`05 §5`).
- An assessment pins a `rubric_version_snapshot` per item at publish time. Scoring MUST
  use the pinned snapshot, so a mid-term rubric edit cannot retroactively change a
  student's evaluation.
- The pinned snapshot is content-addressed by its hash; workers verify the hash before
  scoring and fail closed on mismatch (`03 §7`).

---

## 8. Copyright and content licensing

- The engine stores curriculum **outcomes**, **licensed metadata**, and **page pointers**.
  Full textbook text is indexed only under an explicit content licence recorded in the
  content registry.
- Item provenance records the source, the licence reference, and the ingestion actor, so
  a takedown request can be traced to every derived item.
- Publisher-licensed excerpts, when present, are stored with an expiry and are excluded
  from any training or calibration dataset unless the licence says otherwise.

---

## 9. Observability and operational limits

| Metric | Purpose |
|---|---|
| `ingest_batch_duration_seconds` (by format) | Detect parser regression |
| `ingest_gate_failures_total` (by gate, reason) | Authoring-quality feedback |
| `ingest_items_requiring_review_ratio` | Tagging/synthesis health |
| `omml_transform_unsupported_total` | Formula coverage gap |
| `tagging_abstention_ratio` | Threshold drift over time |
| `ingest_quarantined_objects_total` | Layouts the parser cannot place |

Ingestion is rate-limited per tenant (e.g. 60 batch uploads/hour and 20 MB/min) to protect
the shared parser pool (`06 §8`).

---

## 10. Verification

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
