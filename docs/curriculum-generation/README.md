# Curriculum Generation & Pedagogical Compilation Architecture

Welcome to the comprehensive technical documentation on the **Curriculum Generation Algorithms and Models** within this education system.

This documentation explains how official natural sciences standards (Grade 6–8 KHTN, CT GDPT 2018) are converted into structured ontologies, retrieved via hybrid machine learning models, and compiled into mathematically verified, classroom-feasible lesson plans.

---

## Document Index & Reading Guide

The documentation is organized into four modular chapters:

```
docs/curriculum-generation/
├── README.md                     <-- (You are here) Master navigation index
├── 01-overview.md                <-- High-level pipeline, decoupled architecture, core invariants
├── 02-detailed-algorithms.md     <-- Mathematical specifications & pseudo-code for compilers
├── 03-models-and-retrieval.md    <-- ML models: Scope gate, BM25, E5, Cross-Encoder, Losses
├── 04-validation-and-safety.md   <-- 6-Stage validation pipeline, repair loops, promotion gates
├── 05-e2e-walkthrough-example.md <-- Complete trace-level E2E walkthrough with real data
├── 06-architecture-diagram.md    <-- Complete Mermaid flowcharts & sequence diagrams
├── 07-query-to-claims-dataflow.md<-- Query -> Backend -> DAG -> Claims data-flow trace
└── 08-hld-algorithm-c4-model.md  <-- High-Level Design, Algorithm & complete C4 Model
```

---

### [Chapter 1: Overview & Pipeline (`01-overview.md`)](file:///home/ubuntu/Documents/education/docs/curriculum-generation/01-overview.md)
* **Executive Summary**: Why unconstrained LLM curriculum generation fails (hallucinations, impossible logistics, fake Bloom taxonomy tags).
* **The Decoupled Architecture**: Separation of discrete compilers (timing, groups, apparatus) from textual phrasing.
* **The Self-Ungrounding Invariant**: Why verifiers cannot certify their own ungrounded statements.
* **The Three Generation Paths**: Standards alignment, deterministic lesson assembly, and source-grounded question synthesis.

---

### [Chapter 2: Detailed Algorithms (`02-detailed-algorithms.md`)](file:///home/ubuntu/Documents/education/docs/curriculum-generation/02-detailed-algorithms.md)
* **Algorithm 1: Curriculum Graph & Prerequisite Sequencing**:
  - The canonical `CurriculumIR` schema.
  - Kahn's topological sorting with deterministic heap tie-breakers.
  - Breadth-First Search (BFS) prerequisite traversal and diagnostic bottleneck bands (`CORROBORATED`, `PRELIMINARY`, `CONFLICTED`).
* **Algorithm 2: PRE Pedagogical Strategy Selection & Logistics Compiler**:
  - Candidate strategy catalog ($A \dots F$).
  - Boolean Constraint Satisfaction (CSP) feasibility pruning.
  - Multi-factor integer utility function $U(c) = 35M + 30C + 20T + 15E$ ($0 \dots 400$).
  - The counterfactual fallback ("Plan B") context mutation engine.
* **Algorithm 3: Discrete Integer Dynamic Programming Scheduler**:
  - Minute-by-minute period allocation for 45-minute and 90-minute blocks.
  - Bounded quadratic penalty dynamic programming ($O(A \cdot B \cdot D)$ complexity).
  - Deterministic lexicographic duration-vector tie-breaking.
* **Algorithm 4: Content, Differentiation & Assessment Compilation**:
  - Reviewed operator templates (Observation, Worked Example, Recall, Transfer).
  - The 5-fold unbroken activity binding ($\text{Objective} \to \text{Task} \to \text{Product} \to \text{Criterion} \to \text{Source}$).
  - 3-tier cognitive differentiation (Support, Core, Extension).

---

### [Chapter 3: Models & Semantic Retrieval (`03-models-and-retrieval.md`)](file:///home/ubuntu/Documents/education/docs/curriculum-generation/03-models-and-retrieval.md)
* **Sub-Millisecond Scope Gate Filter**: Regex and semantic blocking of administrative, prompt-injection, unrelated subject, and privacy queries.
* **Inverted BM25 Lexical Model**: Deterministic exact-term matching for scientific terminology.
* **Multilingual E5 Dense Bi-Encoder**: Prototype vector cosine similarity, query/passage prefixes, and masked mean pooling.
* **Deep Cross-Encoder Transformer**: Pairwise deep attention for high-precision concept relevance.
* **Hybrid Ranking via Weighted RRF**: Merging rank positions without mixing score scales.
* **All-Label Contrastive Loss ($L_{\text{all}}$)**: Ensuring secondary concepts are represented rather than masked by a single dominant positive.
* **Constrained Provider Mode**: How generative LLMs are strictly bounded by read-only `SelectedExecutionSpec` contracts.

---

### [Chapter 4: Validation, Safety & Release Gates (`04-validation-and-safety.md`)](file:///home/ubuntu/Documents/education/docs/curriculum-generation/04-validation-and-safety.md)
* **The 6-Stage Validation Pipeline**:
  1. Transport Schema & Number Bounds
  2. Structural, Timing, and Seat Invariants
  3. Source Integrity & SHA-256 Hashes
  4. Scientific Consistency, SI Units & Compulsory Safety Caveats
  5. Cognitive Demand & Rubric Alignment
  6. Independent Cryptographic Multi-Reviewer Signatures
* **The Independent Activity Validator**: Re-deriving apparatus and student counts from narrative text to prevent metadata deception.
* **Bounded Non-Destructive Repair Loops**: Single retry with targeted error diagnostics; failure preserves the active parent revision.
* **Production Promotion Gates**: Why recent experimental models received an automated **`NO-GO`** release decision when tested on realistic Vietnamese stress cohorts.

---

### [Chapter 5: End-to-End Walkthrough Example (`05-e2e-walkthrough-example.md`)](file:///home/ubuntu/Documents/education/docs/curriculum-generation/05-e2e-walkthrough-example.md)
* **Trace-Level Walkthrough**: From raw teacher prompt to exported official document.
* **Concrete Scenario**: Class 8A (32 students, 45 minutes) studying **Archimedes' Buoyant Force** ($F_A = d \cdot V$).
* **Exact Intermediate States**:
  - Scope gate JSON decision in $0.42\text{ ms}$.
  - Prerequisite DAG resolution and atomic claim retrieval.
  - Boolean CSP feasibility evaluation & integer utility scoring ($350\text{ pts}$).
  - Integer DP scheduler preview vector $[5, 15, 9, 9, 7]$.
  - 3-tier differentiated tasks (scaffolded worksheet, core problem, conceptual transfer).
  - 6-stage validation report & Independent Activity Validator log.
  - **Export**: Generated into standard Vietnam MOET Công văn 5512/BGDĐT with fallback Plan B card.

---

### [Chapter 6: System Architecture Diagram (`06-architecture-diagram.md`)](file:///home/ubuntu/Documents/education/docs/curriculum-generation/06-architecture-diagram.md)
* **High-Level Flowchart**: Complete end-to-end Mermaid diagram linking all 7 system layers.
* **Runtime Sequence Diagram**: Step-by-step trace between Teacher, Scope Gate, Graph, PRE, DP Scheduler, LLM, Validator, and Database.
* **Subsystem Breakdown & Latency Matrix**: Technology stack, execution latencies ($< 1\text{ ms}$ to $2\text{ s}$), and strict boundary guarantees.

---

## Quick Reference: Core System Specifications
- Feature Specification: [`specs/003-system-correctness-performance/spec.md`](file:///home/ubuntu/Documents/education/specs/003-system-correctness-performance/spec.md)
- Curriculum Generation Algorithms: [`specs/003-system-correctness-performance/algorithms/curriculum-generation.md`](file:///home/ubuntu/Documents/education/specs/003-system-correctness-performance/algorithms/curriculum-generation.md)
- Model Training & Protocol: [`specs/003-system-correctness-performance/algorithms/model-training.md`](file:///home/ubuntu/Documents/education/specs/003-system-correctness-performance/algorithms/model-training.md)
- PRE Reference Implementation: [`specs/002-lesson-plan-generator/tools/pre_reference.py`](file:///home/ubuntu/Documents/education/specs/002-lesson-plan-generator/tools/pre_reference.py)

