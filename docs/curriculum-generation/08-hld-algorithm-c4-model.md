# High-Level Design (HLD), High-Level Algorithm & C4 Architectural Model

This document specifies the **High-Level Design (HLD)**, the **High-Level Algorithmic Pipeline**, and the complete **C4 Architectural Model** (Context, Container, Component, and Code) for the Curriculum Generation and Pedagogical Compilation Platform.

---

## 1. High-Level Design (HLD)

### 1.1 Mission & Architectural Philosophy
The platform is designed to assist secondary school science teachers (specifically Lower Secondary Natural Sciences / KHTN Grade 6–8) in generating scientifically verified, physically feasible, and classroom-adapted lesson plans and learning units.

Rather than relying on unconstrained generative AI, the system enforces a **Decoupled Compiler Architecture**:
1. **Mathematical & Logistical Rigor**: Seating, grouping, apparatus counts, and 45-minute lesson schedules are solved by exact discrete algorithms (Boolean CSP and Dynamic Programming).
2. **Pedagogical Science**: Method selection is governed by an integer multi-criteria utility function ($U = 35M + 30C + 20T + 15E$) grounded in Cognitive Load Theory and Conceptual Change Theory.
3. **Safety & Factual Immutability**: All scientific facts, equations, and safety caveats are stored as atomic, SHA-256 hashed records (`CurriculumIR`) tied to national curriculum standards.
4. **Constrained Phrasing**: LLMs are restricted to phrasing allowed text fields under read-only structural specifications at `temperature = 0.0`.

### 1.2 System Characteristics & Non-Functional Requirements (NFRs)
- **Sub-Millisecond Scope Rejection**: Administrative, injection, and off-topic queries rejected in $< 1\text{ ms}$.
- **Discrete Solver Performance**: PRE strategy selection and DP scheduling execute in $< 5\text{ ms}$ on CPU.
- **100% Deterministic Reproducibility**: Given identical inputs, the system emits the exact same specification, schedule, and fallback plan across runs.
- **Independent Verification**: A 6-stage validation pipeline inspects all outputs; a narrative text scraper re-derives apparatus and seat counts to defeat metadata deception.
- **Audit Compliance**: Cryptographic multi-signatures required before publication; full audit trail stored in PostgreSQL.

---

## 2. High-Level Algorithm

The end-to-end generation process operates as a deterministic 7-step compilation pipeline:

```
[ Teacher Query & Class Profile ]
                │
                ▼
┌─────────────────────────────────────────────────────────────┐
│ STEP 1: SCOPE GATING & SANITIZATION                         │
│ Fast regex and keyword filter; rejects non-curricular spam  │
│ in < 1 ms; emits CANDIDATE status.                          │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STEP 2: HYBRID SEMANTIC CONCEPT RETRIEVAL                   │
│ Sparse BM25 + Dense Multilingual E5 Bi-Encoder + RRF        │
│ rank fusion + Cross-Encoder reranker -> Canonical Concept ID│
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STEP 3: CURRICULUM DAG & PREREQUISITE CLOSURE               │
│ Kahn's topological sort verifies acyclic dependencies O(V+E)│
│ BFS traversal extracts shortest prerequisite paths.         │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STEP 4: PRE STRATEGY SELECTION & COUNTERFACTUAL FALLBACK    │
│ • Boolean CSP: required(r,c) <= available(r)                │
│ • Utility: U(c) = 35M + 30C + 20T + 15E (0..400)            │
│ • Fallback Engine: Zero out kits, re-prune -> Plan B        │
│ • Emits immutable SelectedExecutionSpec contract            │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STEP 5: INTEGER DYNAMIC PROGRAMMING SCHEDULER               │
│ Exact 45m (or 90m) allocation: sum(d_i) == 45               │
│ DP[i, b] = min sum w_j(d_j - pref_j)^2 via lexicographic DP │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STEP 6: INDISPENSABLE SOURCE SET-COVER & CONTENT COMPILATION│
│ Guarantees 100% safety caveats and mandatory claims.        │
│ Dual Mode: TEMPLATE vs PROVIDER_DRAFT (temp=0.0).           │
│ Compiles 3-tier cognitive differentiation (Tier 1, 2, 3).   │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STEP 7: 6-STAGE VALIDATION PIPELINE & CERTIFIED EXPORT      │
│ Schema -> Timing -> Source Hashes -> Units -> Reviewers     │
│ Independent Activity Validator scans narrative prose.       │
│ Published to MOET CV 5512 DOCX/PDF with Plan B card.        │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. The C4 Architectural Model

The C4 model decomposes the system across four hierarchical levels: Context, Container, Component, and Code.

---

### Level 1: System Context Diagram

The System Context diagram illustrates the platform boundaries, primary human actors, and external system integrations.

```mermaid
flowchart TD
    subgraph Users["Human Actors"]
        Teacher["Teacher<br/>[Primary User]<br/>Plans lessons, selects chips,<br/>reviews fallbacks, teaches class"]
        Reviewer["Independent Reviewer<br/>[Peer Educator]<br/>Audits scientific claims &<br/>cryptographically signs releases"]
        Admin["School Administrator<br/>[School Lead]<br/>Configures lab inventory,<br/>furniture layout & class rosters"]
    end

    subgraph SystemBoundary["Pedagogical Compilation & Curriculum System [Software System]"]
        Platform["Curriculum Generation &<br/>Lesson Compilation Platform<br/>(Deterministic discrete compilers,<br/>semantic retrieval & safety gates)"]
    end

    subgraph External["External Systems & Standards"]
        MOET[("Vietnam MOET Curriculum<br/>(CT GDPT 2018 Standards,<br/>Decision 3588/QĐ-BGDĐT)")]
        LMS["School LMS / LTI Platform<br/>(Canvas / Moodle / Google Classroom)"]
        LLMProvider["External LLM Provider<br/>(Google Gemini / Vertex AI<br/>at Temperature 0.0)"]
    end

    Teacher -->|"Inputs queries, toggles sliders,<br/>downloads CV 5512 lesson plans"| Platform
    Reviewer -->|"Audits scientific claims,<br/>signs cryptographic releases"| Platform
    Admin -->|"Manages apparatus inventory,<br/>class sizes, and desk layouts"| Platform

    Platform -->|"Pulls approved curriculum<br/>standards and learning outcomes"| MOET
    Platform -->|"Syncs confirmed grades &<br/>exported lesson packages"| LMS
    Platform -->|"Requests constrained phrasing<br/>for whitelisted text fields only"| LLMProvider
```

---

### Level 2: Container Diagram

The Container diagram shows the high-level deployable units (applications, databases, and microservices).

```mermaid
flowchart TD
    subgraph ClientLayer["Client Layer"]
        WebSPA["Web SPA Dashboard<br/>[JavaScript / HTML5 / CSS3]<br/>Responsive teacher UI, real-time<br/>slider updates (< 2ms), plan viewer"]
    end

    subgraph AppServer["Application & Backend Services"]
        APIGateway["FastAPI Web API<br/>[Python / Uvicorn]<br/>REST endpoints, JWT auth, tenancy scope,<br/>input validation, rate limiting"]
        
        DiscreteEngine["Discrete Compilation Engine<br/>[Pure Python, Zero LLM]<br/>Boolean CSP Pruning, Utility Scorer,<br/>DP Integer Scheduler, Kahn DAG Resolver"]
        
        SemanticService["Semantic Retrieval Service<br/>[PyTorch / Safetensors / CPU-GPU]<br/>ScopeGate, BM25 Index, Multilingual E5 Bi-Encoder,<br/>128-token Cross-Encoder Reranker"]
        
        ValidatorService["6-Stage Validation Pipeline<br/>[Python / Pydantic]<br/>Schema invariants, unit checker, narrative<br/>activity text scraper, repair loop controller"]
    end

    subgraph StorageLayer["Data & Persistence Layer"]
        Postgres[("PostgreSQL Primary DB<br/>[Relational + JSONB]<br/>CurriculumIR, classroom profiles,<br/>immutable plan revisions, audit trail")]
        
        ArtifactStore[("Document & Artifact Store<br/>[Local / S3 Compatible]<br/>Generated CV 5512 DOCX, PDF,<br/>and cryptographic release dossiers")]
        
        SealedLedger[("Sealed Test Ledger<br/>[SQLite / Transactional]<br/>Single-use evaluation test rows<br/>with atomic consumption locks")]
    end

    subgraph ExternalProvider["External Providers"]
        LLM["Google Gemini API<br/>[Remote SaaS]<br/>Runs at temp=0.0 for whitelisted<br/>descriptive text phrasing"]
    end

    WebSPA -->|"HTTPS / JSON API<br/>(REST, WebSocket status)"| APIGateway
    
    APIGateway -->|"Dispatches requests"| DiscreteEngine
    APIGateway -->|"Query matching"| SemanticService
    APIGateway -->|"Validation checks"| ValidatorService
    
    DiscreteEngine -->|"Reads curriculum & inventory"| Postgres
    SemanticService -->|"Loads cached embeddings"| Postgres
    ValidatorService -->|"Saves approved revisions"| Postgres
    ValidatorService -->|"Stores exports & dossiers"| ArtifactStore
    SemanticService -->|"Evaluates held-out benchmarks"| SealedLedger

    APIGateway -->|"Constrained phrasing request<br/>(Read-only Spec)"| LLM
```

---

### Level 3: Component Diagram (Inside Backend & Compiler)

The Component diagram details the internal software components of the **Discrete Compilation Engine** and **Validation Service**.

```mermaid
flowchart TD
    subgraph CoreBackend["Discrete Compilation & Verification Container"]
        direction TB
        
        C_ScopeGate["ScopeGateComponent<br/>(Regex & keyword filter,<br/>sub-millisecond rejection)"]
        
        C_Graph["CurriculumGraphResolver<br/>(Kahn's TopoSort, BFS prerequisite<br/>closure, cycle detection)"]
        
        C_Retriever["HybridRetrieverComponent<br/>(BM25, E5 prototype cosine,<br/>Weighted RRF rank fusion)"]
        
        C_CSP["CSPPruningEngine<br/>(Boolean feasibility: time,<br/>room movement, apparatus count)"]
        
        C_Utility["UtilityScoringEngine<br/>(Integer score U = 35M + 30C + 20T + 15E)"]
        
        C_Fallback["CounterfactualFallbackEngine<br/>(Context cloning, simulated kit loss,<br/>Plan B calculation)"]
        
        C_DPScheduler["DPSchedulerComponent<br/>(Bounded DP, sum d_i == 45m,<br/>lexicographic tie-break)"]
        
        C_SetCover["SetCoverSelector<br/>(Indispensable safety & fact<br/>claims guaranteed reservation)"]
        
        C_Generator["ContentSynthesisCoordinator<br/>(Mode router: TEMPLATE vs PROVIDER_DRAFT)"]
        
        C_Validator["ValidationPipelineController<br/>(6-stage gates + narrative text scraper<br/>+ bounded repair loop)"]
    end

    APIRequest["Incoming Request<br/>(Concept, Class Context)"] --> C_ScopeGate
    C_ScopeGate -->|CANDIDATE| C_Retriever
    C_Retriever --> C_Graph
    C_Graph --> C_CSP
    C_CSP --> C_Utility
    C_Utility --> C_Fallback & C_DPScheduler
    C_Graph --> C_SetCover
    
    C_Fallback & C_DPScheduler & C_SetCover --> C_Generator
    C_Generator --> C_Validator
    C_Validator --> FinalPlan["Verified Published Lesson Plan<br/>+ Plan B Card"]
```

---

### Level 4: Code / Data Contract Diagram

Level 4 defines the core data contracts and schemas passed between compiler components.

```mermaid
classDiagram
    class ClassroomProfile {
        +UUID id
        +int class_size
        +int duration_minutes
        +String room_layout
        +boolean movement_allowed
        +String equipment_tier
        +List~InventoryItem~ inventory
        +String pace
        +String context_sha256
    }

    class CurriculumIR {
        +String packet_version
        +String sha256
        +List~ConceptNode~ concepts
        +List~PrerequisiteEdge~ edges
        +List~AtomicClaim~ claims
    }

    class AtomicClaim {
        +String id
        +String kind
        +String text
        +String source_id
        +String sha256
    }

    class SelectedExecutionSpec {
        +String candidate_id
        +String strategy
        +String framework
        +String observation_mode
        +List~int~ period_totals
        +GroupingConfig grouping
        +List~ResourceCommitment~ resources
        +List~String~ safety_claim_ids
    }

    class PlanContent {
        +String title
        +String concept_id
        +int duration_minutes
        +int class_size
        +List~Activity~ activities
        +PlanContent fallback_plan_b
        +String revision_sha256
    }

    class Activity {
        +int order
        +String stage
        +int duration_minutes
        +boolean duration_locked
        +List~String~ claim_refs
        +List~TierItem~ tiers
        +LogisticsConfig logistics
    }

    ClassroomProfile --> SelectedExecutionSpec : Pruned & Scored by PRE
    CurriculumIR *-- AtomicClaim : Contains
    CurriculumIR --> SelectedExecutionSpec : Resolved by Graph
    SelectedExecutionSpec --> PlanContent : Freezes Structural Bounds
    PlanContent *-- Activity : Contains 5 Activities
```

---

## 4. Architectural Traceability Matrix

| Architectural Goal | Addressed In | Technical Mechanism |
|---|---|---|
| **Zero Hallucinated Apparatus** | Level 3 (C_CSP) & Level 4 (`SelectedExecutionSpec`) | Boolean CSP verifies discrete equipment counts ($\sum \text{req} \le \text{avail}$) *before* generation. |
| **Exact 45-Minute Period Clock** | Level 3 (C_DPScheduler) | Bounded Dynamic Programming solves $\sum d_i = 45$ with lexicographic duration tie-breaking in $< 2\text{ ms}$. |
| **100% Safety Rule Coverage** | Level 3 (C_SetCover) | Indispensable Set-Cover algorithm guarantees compulsory safety claims are reserved in context. |
| **Defeating Metadata Deception** | Level 2 (ValidatorService) & Level 3 (C_Validator) | Independent Activity Validator re-parses narrative activity prose to derive executed equipment and seats. |
| **Emergency Fallback Readiness** | Level 3 (C_Fallback) | Counterfactual engine deep-copies context, zeroes out apparatus, and mathematically proves Plan B. |
| **Sub-Millisecond Protection** | Level 3 (C_ScopeGate) | Regex/keyword pre-filter blocks administrative, injection, and off-topic requests in $< 1\text{ ms}$. |
| **Decree 142 Regulatory Audit** | Level 2 (Postgres, ArtifactStore) | Every published lesson is bound to an immutable SHA-256 hash and two independent human signatures. |

