# System Architecture Diagram: Curriculum Generation & Compilation Engine

This document provides the complete system architecture diagram for the Curriculum Generation, Pedagogical Compilation, and Verification Platform.

---

## 1. High-Level End-to-End Flowchart

```mermaid
flowchart TD
    subgraph S1["1. Inputs & Knowledge Base"]
        direction TB
        Teacher["Teacher Web Client / UI<br/>(Query, Sliders, Chips)"]
        Profile["Classroom Profile<br/>(N=32, Desks, Inventory)"]
        CurriculumDB[("Official CurriculumIR<br/>(MOET KHTN 6-8, Standards,<br/>Atomic Claims, SHA-256)")]
    end

    subgraph S2["2. Fast Gate & Graph Resolver (< 2ms)"]
        direction TB
        ScopeGate{"Scope Gate Filter<br/>(Regex & Semantics)"}
        Blocked["Reject: Out-of-Scope /<br/>Admin / Sensitive / Injection"]
        KahnDAG["Kahn DAG TopoSort & BFS<br/>(Prerequisite Closure &<br/>Acyclic Verification)"]
    end

    subgraph S3["3. Hybrid Concept Retrieval Layer"]
        direction TB
        BM25["Sparse BM25<br/>(Exact Scientific Lexicon)"]
        E5["Dense Multilingual E5<br/>(Prototype Cosine Max)"]
        RRF["Weighted RRF Fusion<br/>(Score = Σ w / 60+rank)"]
        CrossEnc["Cross-Encoder Reranker<br/>(128-token Cross-Attention)"]
    end

    subgraph S4["4. Discrete Execution Compilers (Pure Python, Zero LLM)"]
        direction TB
        CSP{"Boolean CSP Pruning<br/>req(r,c) <= avail(r)"}
        Pruned["Pruned Candidates Pool<br/>(Structured Reason Codes)"]
        Utility["Multi-Factor Utility Scorer<br/>U = 35M + 30C + 20T + 15E<br/>(0 .. 400 Integer Scale)"]
        Fallback["Counterfactual Fallback Engine<br/>(Simulate Kit Loss -> Plan B)"]
        DPScheduler["Integer DP Scheduler<br/>min Σ w_j(d_j - pref_j)²<br/>s.t. Σ d_j == 45m"]
        SetCover["Indispensable Set-Cover<br/>(Guarantee 100% Safety Claims)"]
        Spec[["SelectedExecutionSpec Contract<br/>(Frozen Roles, Apparatus, Times)"]]
    end

    subgraph S5["5. Content & Differentiation Synthesis"]
        direction TB
        ModeRouter{"Mode Router"}
        TemplateMode["Deterministic Template Mode<br/>(Human-Reviewed Text)"]
        ProviderMode["Constrained Provider Mode<br/>(LLM temp=0.0, Writable<br/>Text Fields Only)"]
        Tiers["3-Tier Differentiation Compiler<br/>(Tier 1: Support, Tier 2: Core,<br/>Tier 3: Transfer Reasoning)"]
    end

    subgraph S6["6. 6-Stage Independent Validation Pipeline"]
        direction TB
        G1["Stage 1: Transport Schema (No NaN / Null)"]
        G2["Stage 2: Timing (Σ d_i = 45) & Seats (Σ s = N)"]
        G3["Stage 3: Source SHA-256 Integrity"]
        G4["Stage 4: SI Units & Lab Safety Caveats"]
        G5["Stage 5: Cognitive Demand Verification"]
        G6["Stage 6: Multi-Signature Human Authorization"]
        TextScraper{"Independent Activity Validator<br/>(Re-derive actual counts from text)"}
        RepairLoop{"Bounded Repair Loop<br/>(Max 1 retry, no spec mutation)"}
    end

    subgraph S7["7. Storage & Certified Export"]
        direction TB
        Postgres[("PostgreSQL Database<br/>(Immutable JSONB Revision,<br/>Audit Trail, Cryptographic Hash)")]
        Export["MOET Công văn 5512 Export<br/>(DOCX / PDF + Plan B Fallback Card)"]
    end

    %% Flow Connections
    Teacher --> ScopeGate
    Profile --> CSP
    CurriculumDB --> KahnDAG

    ScopeGate -->|Non-Curricular| Blocked
    ScopeGate -->|CANDIDATE| KahnDAG

    KahnDAG --> BM25 & E5
    BM25 & E5 --> RRF --> CrossEnc
    CrossEnc --> CSP

    CSP -->|Fails Feasibility| Pruned
    CSP -->|Survives| Utility
    Utility --> Fallback
    Utility --> DPScheduler
    Fallback --> Spec
    DPScheduler --> Spec
    CurriculumDB --> SetCover --> Spec

    Spec --> ModeRouter
    ModeRouter -->|PROVENANCE: TEMPLATE| TemplateMode
    ModeRouter -->|PROVENANCE: PROVIDER_DRAFT| ProviderMode
    TemplateMode & ProviderMode --> Tiers

    Tiers --> G1 --> G2 --> G3 --> G4 --> G5 --> G6 --> TextScraper

    TextScraper -->|Mismatch / Schema Error| RepairLoop
    RepairLoop -->|Single Repair Attempt| ProviderMode
    RepairLoop -->|Failed / Exhausted| Blocked

    TextScraper -->|All Passed| Postgres --> Export
```

---

## 2. Sequence Diagram: Teacher Request to Verified Export

The following sequence diagram details the runtime interactions across software boundaries during a single lesson plan generation request:

```mermaid
sequenceDiagram
    autonumber
    actor Teacher as Teacher (Web Client)
    participant SG as Scope Gate Filter
    participant CG as CurriculumIR & Graph (DAG)
    participant PRE as PRE Logistics & Scorer
    participant DP as Integer DP Scheduler
    participant LLM as Constrained Provider (LLM 0.0)
    participant Val as 6-Stage Validator
    participant DB as Immutable Storage (PostgreSQL)

    Teacher->>SG: Submit Prompt ("Dạy Lực đẩy Archimedes cho 32 em, 45m")
    SG-->>SG: Fast Regex & Keyword Scope Check (< 1ms)
    SG->>CG: Resolve Concept & Prerequisite DAG
    CG-->>CG: Kahn TopoSort + BFS Prerequisite Closure
    CG->>PRE: Forward Concept Claims, Safety Rules, Classroom Profile
    
    rect rgb(240, 248, 255)
        Note over PRE: Discrete Optimization Phase (Zero LLM, ~2ms)
        PRE-->>PRE: Boolean CSP Pruning (Apparatus, Time, Room Movement)
        PRE-->>PRE: Calculate Utility Score U = 35M + 30C + 20T + 15E
        PRE-->>PRE: Counterfactual Simulation (Kit Loss -> Plan B)
        PRE->>DP: Solve Minute Allocation (Activities, Preferred Vector, Explore=15m)
        DP-->>DP: Bounded DP: min Σ w_j(d_j - pref_j)² s.t. Σ d_j == 45
        DP-->>PRE: Return Duration Vector [5, 15, 9, 9, 7]
        PRE-->>PRE: Freeze SelectedExecutionSpec Contract
    end

    PRE->>LLM: Dispatch SelectedExecutionSpec + Locked Claims (Read-Only Schema)
    LLM-->>LLM: Synthesize Activity Text at Temperature 0.0 (Provider Mode)
    LLM->>Val: Emit Draft Plan (PROVIDER_DRAFT)

    rect rgb(255, 245, 238)
        Note over Val: Independent Validation & Safety Pipeline
        Val-->>Val: Gate 1: Schema & Numeric Integrity
        Val-->>Val: Gate 2: Assert Σ d_i == 45m & Σ seats == 32
        Val-->>Val: Gate 3: Verify SHA-256 Claim Hashes
        Val-->>Val: Gate 4: Dimensional Units (N, Pa, m³) & Safety Rules
        Val-->>Val: Gate 5: 3-Tier Cognitive Alignment
        Val-->>Val: Text Scraper: Re-derive Apparatus & Groups from Prose Text
    end

    alt Validation Passes
        Val->>DB: Persist Immutable JSONB Revision + Audit Trail
        DB-->>Teacher: Render Lesson Plan + Instant Plan B Fallback Card
    else Validation Fails (e.g., Duration Mismatch)
        Val->>LLM: Single Bounded Repair with Targeted Error Field
        LLM-->>Val: Re-synthesize Corrected Field
        Val->>DB: Persist Corrected Revision
        DB-->>Teacher: Render Verified Plan
    end
```

---

## 3. Subsystem Breakdown & Boundary Contracts

| Subsystem Layer | Primary Technology | Execution Latency | Strict Invariant Guaranteed |
|---|---|:---:|---|
| **Scope Gating** | Deterministic Regex & Keyword Classifier (`scope_gate.py`) | $< 1\text{ ms}$ | Rejects non-curricular, administrative, prompt injection, and PII queries before model dispatch. |
| **Curriculum Graph** | Directed Acyclic Graph (DAG) with Kahn's TopoSort (`curriculum.py`) | $< 2\text{ ms}$ | Enforces acyclic prerequisite ordering and verified textbook SHA-256 citation hashes. |
| **Concept Retrieval** | Inverted BM25 + Multilingual E5 Bi-Encoder + Cross-Encoder (`retrieval.py`) | $10 - 25\text{ ms}$ | Identifies canonical concept IDs; uses all-label contrastive loss to prevent masking secondary concepts. |
| **PRE Logistics Compiler** | Boolean Constraint Satisfaction Problem (CSP) (`pre_reference.py`) | $< 2\text{ ms}$ | Mathematically proves physical equipment feasibility ($\sum \text{required} \le \text{available}$). |
| **Integer DP Scheduler** | Dynamic Program over discrete minutes (`curriculum-generation.md`) | $< 2\text{ ms}$ | Guarantees exact period sum $\sum d_i = 45\text{ min}$ with deterministic lexicographic tie-breaking. |
| **Content Generation** | Schema-bound LLM at `temperature = 0.0` or Human Template (`lesson_provider.py`) | $1 - 3\text{ s}$ (LLM) / $< 1\text{ ms}$ (Template) | Structural variables (seats, apparatus, times) are outside the LLM's writable schema. |
| **Validation Pipeline** | 6-stage programmatic verifiers + text scraper (`04-validation-and-safety.md`) | $< 15\text{ ms}$ | Text scraper extracts apparatus and seats from narrative prose to defeat metadata deception. |
| **Export & Persistence** | PostgreSQL JSONB + Python DOCX/PDF rendering engine | $< 200\text{ ms}$ | Stamped with revision hashes and bundled with an actionable, pre-calculated Plan B card. |

