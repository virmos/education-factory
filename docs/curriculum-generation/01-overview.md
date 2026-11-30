# Curriculum Generation Architecture: Overview & System Pipeline

## 1. Executive Summary

In traditional automated education platforms, "curriculum generation" is often treated as an open-ended prompting problem given to an unconstrained Large Language Model (LLM). This unconstrained approach produces well-documented fatal failure modes:
1. **Curriculum Hallucination**: Fabricating prerequisite connections, inventing non-existent learning standards, or mixing grade levels.
2. **Logistical Impracticability**: Generating 50-minute lab experiments for 45-minute class periods, or demanding specialized laboratory equipment that the school does not possess.
3. **Superficial Differentiation**: Merely attaching Bloom's Taxonomy keywords (e.g., *"Synthesize"* or *"Analyze"*) to simple recall tasks without altering cognitive demand.
4. **Ungrounded Assessment**: Creating test questions that contradict textbook definitions or fail to specify objective evaluation rubrics.

To eliminate these defects, this platform establishes a **Compiler-Driven Curriculum Architecture**. The system decouples discrete mathematics, physical classroom logistics, and standards-grounded ontologies from textual phrasing.

```
                                 THE CURRICULUM PIPELINE
                                 
      [ Official Standards: KHTN 6-8 ]           [ Classroom Reality Profile ]
     (Decision 3588/QĐ-BGDĐT, Textbooks)        (Class Size, Layout, Equipment)
                     │                                         │
                     ▼                                         ▼
      ┌──────────────────────────────┐          ┌──────────────────────────────┐
      │  MODULE 1: CURRICULUM GRAPH  │          │  MODULE 2: PRE STRATEGY      │
      │  • CurriculumIR Ontology     │          │  • Boolean CSP Pruning       │
      │  • Topological Kahn DAG      │          │  • Integer Utility (0..400)  │
      │  • Prerequisite Closure      │          │  • Counterfactual Fallback   │
      └──────────────┬───────────────┘          └──────────────┬───────────────┘
                     │                                         │
                     └────────────────────┬────────────────────┘
                                          │
                                          ▼
                      ┌───────────────────────────────────────┐
                      │  MODULE 3: EXECUTION SPEC COMPILER    │
                      │  • SelectedExecutionSpec Data Contract│
                      │  • Freezes Roles, Apparatus, Modality │
                      └───────────────────┬───────────────────┘
                                          │
                                          ▼
                      ┌───────────────────────────────────────┐
                      │  MODULE 4: INTEGER DP SCHEDULER       │
                      │  • Exact 45m Period Allocation        │
                      │  • Quadratic Deviation Minimization   │
                      │  • Lexicographic Duration Tie-Break   │
                      └───────────────────┬───────────────────┘
                                          │
                                          ▼
                      ┌───────────────────────────────────────┐
                      │  MODULE 5: CONTENT & TIER COMPILER    │
                      │  • Reviewed Operator Templates        │
                      │  • 5-Fold Binding (Task -> Evidence)  │
                      │  • 3-Tier Cognitive Differentiation   │
                      │  • Dual Mode: TEMPLATE vs. PROVIDER   │
                      └───────────────────┬───────────────────┘
                                          │
                                          ▼
                      ┌───────────────────────────────────────┐
                      │  MODULE 6: 6-STAGE VALIDATION GATE    │
                      │  • Transport, Structural, Timing      │
                      │  • Science Consistency & Source Hash  │
                      │  • Independent Human Multi-Signature  │
                      └───────────────────────────────────────┘
```

---

## 2. Core Architectural Principles

### 2.1 The Principle of Decoupled Generation
The system enforces a strict boundary between **deterministic structural compilation** and **content phrasing**:
- **What is compiled deterministically**: Sequence of topics, group topologies, equipment counts, minute-by-minute time allocations, and cognitive tier definitions.
- **What is phrased**: The actual explanatory sentences, student-facing instructions, and teacher cues. This phrasing can come either from pre-approved human templates (`TEMPLATE` mode) or from a schema-constrained LLM running at temperature 0.0 (`PROVIDER_DRAFT` mode).

### 2.2 The Self-Ungrounding Invariant
> *A verifier cannot mark its own ungrounded statement true.*

An LLM cannot act as the final judge of another LLM's factual accuracy. Every scientific fact, chemical equation, apparatus requirement, and safety step must trace its provenance back to an immutable, human-reviewed source passage with an exact SHA-256 locator.

### 2.3 Non-Destructive Lifecycle
Curriculum revisions are version-controlled and append-only. If an updated curriculum packet or provider-drafted lesson fails validation:
- The system returns an explicit error (`HTTP 422 Unprocessable Entity` or `NEEDS_REVIEW`).
- A bounded repair loop attempts correction without mutating physical constraints or curriculum policies.
- If repair fails, the previous approved and published curriculum revision remains active. **A failed draft never overwrites an approved parent.**

---

## 3. The Three Distinct Generation Paths

Within the codebase, generating educational materials follows three separate, specialized paths:

| Generation Path | Source Code References | Input | Output | Model & Algorithm |
|---|---|---|---|---|
| **1. Curriculum Ontology & Standards Alignment** | `src/khtn/domain/curriculum.py`<br>`scripts/build_curriculum_ontology_draft.py`<br>`scripts/admit_curriculum_ontology.py` | Official curriculum texts (KHTN 6–8) | `CurriculumIR` DAG (Concepts, Claims, Prerequisites) | Kahn's Topological Sorting, Breadth-First Prerequisite Paths, SHA-256 Packet Admission. |
| **2. Lesson Plan & Activity Compilation** | `src/khtn/application/lesson_provider.py`<br>`specs/002-lesson-plan-generator/`<br>`specs/003-system-correctness-performance/` | Class context, inventory, concept ID | 45-minute or 90-minute structured lesson plan | Boolean CSP Pruning, Multi-Criteria Integer Utility, Dynamic Programming Scheduler. |
| **3. Assessment & Question Synthesis** | `src/khtn/domain/semantic_evaluator.py`<br>`ml/train.py`, `ml/train_embedding.py` | Learning outcomes, claims, student responses | Graded questions, 3-tier rubrics, diagnostic items | Multilingual E5 Bi-Encoder, Cross-Encoder Transformer, Inverted BM25, Exact Unit Oracles. |

---

## 4. Documentation Roadmap

This modular guide is structured into the following deep-dive documents:

1. **[`01-overview.md`](file:///home/ubuntu/Documents/education/docs/curriculum-generation/01-overview.md)** (This document): Architectural philosophy, high-level pipeline, and invariants.
2. **[`02-detailed-algorithms.md`](file:///home/ubuntu/Documents/education/docs/curriculum-generation/02-detailed-algorithms.md)**: Mathematical and algorithmic specifications for:
   - Curriculum Graph Construction & Prerequisite Sequencing.
   - Pedagogical Strategy Selection (PRE Engine) & Boolean CSP Pruning.
   - Discrete Dynamic Programming Integer Period Scheduling.
   - Content, Differentiation, and Assessment Compilation.
3. **[`03-models-and-retrieval.md`](file:///home/ubuntu/Documents/education/docs/curriculum-generation/03-models-and-retrieval.md)**: AI and Machine Learning models:
   - The Scope Gating Engine.
   - Inverted BM25 Lexical Retrieval.
   - Multilingual E5 Dense Bi-Encoder Retrieval.
   - Deep Cross-Encoder Pairwise Transformer.
   - Weighted Reciprocal Rank Fusion (RRF) and All-Label Contrastive Loss.
4. **[`04-validation-and-safety.md`](file:///home/ubuntu/Documents/education/docs/curriculum-generation/04-validation-and-safety.md)**: Verification pipeline, 6-stage validation gates, cryptographic registries, and promotion policies.

