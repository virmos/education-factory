# Pedagogical Algorithms, Execution Compilation, and Continuous Correctness Architecture

## Overview & Executive Summary

In educational technology and lesson planning systems, naive implementations typically delegate logistical reasoning, scheduling, and curriculum generation to an unconstrained large language model (LLM). This inevitably leads to hallucinations: impossible classroom schedules, phantom lab apparatus, generic activities disguised under Bloom's taxonomy buzzwords, and uncalibrated grading.

This architecture enforces an entirely different paradigm: **Deterministic Compilers and Verifiable Contracts with Constrained Machine Learning**. 

The system decouples discrete mathematics, physical constraints, and curriculum ontologies from text generation. Discrete logistics (equipment feasibility, seat grouping, minute-by-minute scheduling) are solved by exact deterministic algorithms in milliseconds. Generative models are restricted to schema-bound phrasing of allowed text fields under strict immutable constraints. Meanwhile, machine learning models are applied strictly where learning is appropriate (semantic concept retrieval and evidence extraction), governed by rigorous data custody, component-disjoint partitioning, and cryptographic promotion gates.

```
                  ┌─────────────────────────────────────────────────────────┐
                  │ Teacher Input: Concept, Class Context, Equipment Chips  │
                  └────────────────────────────┬────────────────────────────┘
                                               │
                                               ▼
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│ 1. PRE SELECTION ENGINE (§4, AR-009)                                                          │
│   • Hard Boolean CSP Pruning: required(r,c) <= available(r, context)                          │
│   • Multi-Factor Utility: U(c) = 35·M(c) + 30·C(c) + 20·T(c) + 15·E(c)                        │
│   • Deterministic Choice: min(feasible, key=(-U, transition_minutes, candidate_id))           │
│   • Counterfactual Fallback: Deep-copy context, drop resource, re-prune, re-rank              │
└──────────────────────────────────────────────┬────────────────────────────────────────────────┘
                                               │
                                               ▼
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│ 2. SELECTED EXECUTION SPEC COMPILER                                                           │
│   • Freezes: Phases, observation mode, group/seat topology, exact kit counts, durations       │
│   • Locks: Safety/source claim IDs, allowed tier operators, period assignments                │
└──────────────────────────────────────────────┬────────────────────────────────────────────────┘
                                               │
                                               ▼
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│ 3. INTEGER DYNAMIC PROGRAMMING SCHEDULER (§5, AR-010)                                         │
│   • Per-period exact 45-minute allocation: sum(d_i) == 45                                     │
│   • DP[i, b] = min sum(w_j · (d_j - preferred_j)^2) s.t. l_i <= d_i <= u_i, sum(d_j) = b      │
│   • Deterministic lexicographic duration-vector tie breaking; O(A · B · D) complexity         │
└──────────────────────────────────────────────┬────────────────────────────────────────────────┘
                                               │
                                               ▼
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│ 4. CONTENT, DIFFERENTIATION & ASSESSMENT COMPILATION (§6, AR-011/AR-020)                      │
│   • Reviewed Operator Templates (Observation, Worked Example, Recall, Transfer)               │
│   • Deep Binding: Objective -> Task -> Expected Product -> Criterion -> Source/Evidence      │
│   • 3-Tier Differentiation (Tier 1: Scaffolds, Tier 2: Core, Tier 3: Transfer Reasoning)      │
│   • Dual Mode: Deterministic TEMPLATE vs. Constrained PROVIDER_DRAFT (temp=0.0)              │
└──────────────────────────────────────────────┬────────────────────────────────────────────────┘
                                               │
                                               ▼
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│ 5. MULTI-STAGE INDEPENDENT VALIDATION PIPELINE                                                │
│   • Stage 1: Transport Schema        • Stage 4: Scientific Consistency (Units/Equations)      │
│   • Stage 2: Structural/Timing/Roles • Stage 5: Cognitive Demand & Rubric Alignment           │
│   • Stage 3: Source Integrity/Hashes • Stage 6: Multi-Signature Reviewer Authorization        │
│   • Independent Activity Validator derives actual counts from activities vs. Spec             │
└───────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 1. PRE Selection = Execution Compiler (§4, AR-009)

The **Pedagogical Recommendation Engine (PRE)** selects the optimal teaching strategy and classroom grouping model for a given pedagogical objective and physical classroom environment.

### 1.1 Feasibility as Hard Boolean Pruning (Not Soft Scoring)

A common mistake in recommendation systems is to include logistics into a unified objective function as soft penalty terms (e.g., subtracting points if equipment is lacking). This allows a "highly engaging" lab activity to be selected even if the school has zero lab kits.

In this architecture, **feasibility is a strict boolean constraint satisfaction problem (CSP)** that prunes candidates before any scoring occurs:

$$\text{required}(r, c) = \text{per\_group\_quantity}(r, c) \times \text{applicable\_group\_count}(c) + \text{whole\_class\_quantity}(r, c)$$

$$\text{feasible}(c) \iff \forall r \in \text{Resources}, \quad \text{required}(r, c) \le \text{available}(r, \text{selected\_context})$$

#### Pruning Pipeline Invariants:
1. **Curriculum Admission Barrier**: The strategy candidate $c$ must be admitted for the specific concept in the verified curriculum ontology (`eligible_candidate_ids`).
2. **Time Barrier**: The candidate's absolute minimum duration $T_{\min}(c)$ cannot exceed the scheduled period time $T \in \{45, 90\}$ minutes. (For example, Candidate F *Jigsaw Transfer* requires $T_{\min} = 60\text{ min}$, meaning it is immediately pruned in any 45-minute period).
3. **Room Layout & Movement Barrier**: Group work requiring mobile teams (Candidates A and F) is immediately pruned if desks are fixed (`FIXED_ROWS`) or if room movement is prohibited (`movement_allowed == False`).
4. **Observation Modality Barrier**: Candidate A (`FIVE_E_LAB_POE`) requires student lab kits and observable phenomena; Candidate B (`FIVE_E_DEMO_POE`) requires demonstrator kits; Candidate C (`FIVE_E_SIM_POE`) requires digital simulation assets + projector + internet/offline media; Candidate D (`GUIDED_WORKED_DUAL`) requires visual diagrams and worked example steps.
5. **Discrete Equipment Inequality**: Every required item $r$ must satisfy $\text{required}(r, c) \le \text{available}(r, \text{context})$. If a lab requires 8 kits for 8 student groups and the inventory lists 7, Candidate A is pruned with code `RESOURCE_SHORTAGE`.

### 1.2 Multi-Factor Integer Utility Function

Candidates that survive hard pruning are evaluated by a transparent, versioned integer utility function $U(c) \in [0, 400]$:

$$U(c) = 35 \cdot M(c) + 30 \cdot C(c) + 20 \cdot T(c) + 15 \cdot E(c)$$

| Factor | Weight | Name | Domain | Definition and Rationale |
|---|---|---|---|---|
| **$M(c)$** | **35** | Misconception Resolution | $0 \dots 4$ | Evaluates the strategy's power to overcome student misconceptions. If an empirical misconception has `HIGH` severity, POE (Predict-Observe-Explain) strategies (A, B, C) receive 4; guided practice receives 3; solo retrieval receives 2. |
| **$C(c)$** | **30** | Cognitive Load Fit | $0 \dots 4$ | Evaluates how well the instructional architecture supports intrinsic cognitive load ($ICL$). For high-load concepts ($ICL \ge 4$) or classes marked `NEEDS_SUPPORT`, Guided Worked Dual (Candidate D) scores 4, while high-split-attention methods (like Jigsaw) score 1. |
| **$T(c)$** | **20** | Time Feasibility Slack | $0 \dots 4$ | Measures logistical buffer: $\text{slack} = T - T_{\min}(c)$. If $\text{slack} \ge 10\text{ min}$, $T=4$; if $\text{slack} \ge 5\text{ min}$, $T=3$; otherwise $T=2$. Prevents selecting tight, rush-prone strategies. |
| **$E(c)$** | **15** | Active Engagement | $0 \dots 4$ | Inherited structural engagement index from the strategy catalog (e.g., student-led lab = 4; jigsaw = 4; teacher demo = 2; solo retrieval = 3). |

> [!IMPORTANT]
> **Utility is an Ordinal Preference Score, Not a Probability or Academic Grade:**
> $U(c)$ is strictly an internal optimization metric for ranking feasible strategies. It is never exposed as an academic achievement grade, teacher competency mark, or student learning probability.

### 1.3 Deterministic Selection & Lexicographic Tie-Breaking

The primary selection is obtained deterministically:

$$\text{choice} = \min\left(\text{feasible}, \, \text{key}=(-\text{score}, \, \text{transition\_minutes}, \, \text{candidate\_id})\right)$$

- First key: Maximum score ($-\text{score}$).
- Second key: Minimum classroom disruption / transition time ($\text{transition\_minutes}$).
- Third key: Deterministic canonical string ID (`candidate_id`) to ensure zero jitter.

### 1.4 Counterfactual Fallback ("Plan B") Engine

In a real school, equipment breaks, projectors fail, or kits go missing on the morning of class. The system must provide a guaranteed "Plan B" (fallback recommendation).

#### The "Yesterday's Runner-Up" Fallacy:
Naive systems simply pick the 2nd-ranked candidate from the initial ranking. **This is mathematically and logistically invalid.** For example, if Candidate A (`FIVE_E_LAB_POE`, score 400) was primary, and Candidate F (`JIGSAW`, score 380) was runner-up, but the failure is that the school lost glassware kits, Candidate F might still fail room layout constraints, or Candidate B (`FIVE_E_DEMO_POE`) might now become the true optimal choice because it shares the same POE pedagogical core while requiring only 1 demonstrator kit.

#### The Fallback Algorithm:
1. **Deep-Copy Context**: Clone the classroom context $\vec{X}_{\text{fallback}} = \text{deepcopy}(\vec{X})$.
2. **Simulate Resource Depletion**:
   - If Primary was Candidate A: Zero out student lab kits in inventory (`count = 0`), and downgrade `equipment_tier` to `TEACHER_DEMO_ONLY` (if demo materials exist) or `NO_EQUIPMENT_DIGITAL_ONLY`.
   - If Primary was another apparatus-dependent method: Zero out the primary's critical bottleneck resource.
3. **Exclude Primary**: Add primary candidate ID to the exclusion filter.
4. **Re-run Feasibility and Ranking**: Re-execute the complete boolean CSP pruning and utility ranking over $\vec{X}_{\text{fallback}}$.
5. **Result**: A verified, actionable Plan B that guarantees pedagogical continuity without teacher panic.

```
Example Fallback Scenario (32 Students, Lab Kits Missing):
- Primary (Candidate A - Student Lab):
    Groups: 8 teams of 4 students (Numbered Heads Together).
    Apparatus: 8 student kits required.
- Mutated Context: Student kits = 0.
- Fallback Execution (Candidate B - Teacher Demo):
    Groups: 16 pairs of 2 students (Think-Pair-Share).
    Apparatus: 1 teacher demonstration set required.
    Pedagogy: Preserves Predict-Observe-Explain (POE) cognitive cycle.
```

### 1.5 The `SelectedExecutionSpec` Contract & Independent Validation

Before any text is generated, the choice is compiled into an immutable, frozen data contract called `SelectedExecutionSpec`:

```json
{
  "spec_id": "spec-20260911-khtn8-boiling-001",
  "candidate_id": "B",
  "strategy": "FIVE_E_DEMO_POE",
  "observation_mode": "TEACHER_DEMO",
  "period_assignment": [1],
  "durations": [5, 15, 9, 9, 7],
  "student_grouping": {
    "structure": "THINK_PAIR_SHARE",
    "group_count": 16,
    "group_size": 2,
    "assigned_roles": ["SPEAKER", "SCRIBE"]
  },
  "resource_commitments": [
    {"resource_id": "thermometer_celsius", "quantity": 1, "basis": "WHOLE_CLASS"},
    {"resource_id": "beaker_500ml", "quantity": 1, "basis": "WHOLE_CLASS"}
  ],
  "safety_claim_ids": ["SAFE-BOIL-HOT-SURFACE-01"],
  "allowed_tier_operators": ["SCAFFOLD_HINT", "REMOVE_SUPPORT", "CONCEPTUAL_TRANSFER"]
}
```

#### Independent Activity Validator:
The downstream content generator (whether deterministic template or LLM provider) is **strictly forbidden from modifying these fields**. 
The final validator independently inspects the generated activity graph:
- It sums the actual student seats in the activity text and verifies seat conservation ($16 \times 2 = 32$).
- It derives the actual apparatus mentioned in tasks and verifies exact matching against `resource_commitments`.
- It re-sums the minutes assigned to each phase and checks $\sum d_i = 45$.
- **Metadata-only matching fails**: If the JSON metadata claims "16 pairs" but the text body instructs students to "work in 8 groups of 4", the validator raises a fatal invariant rejection.

---

## 2. Integer Scheduling (§5, AR-010)

Educational periods are fixed discrete blocks: 45 minutes for a single period, or two 45-minute blocks (90 minutes) for a double period. Time allocation cannot be solved with floating-point approximations.

### 2.1 Problem Formulation

For a sequence of $A$ ordered activities ($i = 1 \dots A$) in period $p$:
- Solve for integer durations $d_i \in \mathbb{N}$ (minutes).
- Each activity has reviewed lower and upper bounds: $l_i \le d_i \le u_i$.
- Certain activities may have locked durations: $d_k = \text{locked}_k$ (e.g., a standardized 15-minute lab protocol).
- The period sum must be exact: $\sum_{i=1}^A d_i = 45$.
- **Overhead Invariant**: The reviewed bounds $[l_i, u_i]$ already encompass setup, student movement, role transitions, and cleanup. The instructional core cannot consume overhead twice.
- **Outside-class exclusion**: Homework, pre-reading, or asynchronous tasks are flagged `outside_class = true` and do not count toward the 45-minute budget.
- **Prerequisite Ordering**: Activities form a directed acyclic graph (DAG); prerequisite activities must precede dependent activities within and across periods.

### 2.2 Deterministic Bounded Dynamic Programming

To minimize distortion from the pedagogically ideal durations ($\text{preferred}_i$) under quadratic loss, the scheduler executes a discrete Dynamic Program:

$$DP[i, b] = \min \sum_{j \le i} w_j \cdot (d_j - \text{preferred}_j)^2$$

$$\text{subject to } \quad l_j \le d_j \le u_j, \quad d_{\text{locked}} = \text{locked}, \quad \sum_{j=1}^i d_j = b$$

Where:
- $i \in \{1 \dots A\}$ is the activity index ($A \le 18$).
- $b \in \{0 \dots 45\}$ is the accumulated minute budget.
- $d_i \in [l_i, u_i]$ is the integer duration step.
- $w_j$ is the priority weight of activity $j$.
- $\text{preferred}_j$ is the frozen pedagogical baseline vector.

```
Recurrence Relation:
DP[i, b] = min_{d \in [l_i, u_i], b - d >= 0} { DP[i - 1, b - d] + w_i · (d - preferred_i)^2 }
```

#### Lexicographic Tie-Breaking:
If multiple duration vectors yield the exact same minimum cost $\sum w_j (d_j - \text{preferred}_j)^2$, the tie is broken deterministically by choosing the **lexicographically earliest duration vector** $(d_1, d_2, \dots, d_A)$. This guarantees 100% reproducible execution across different servers, operating systems, and replays.

### 2.3 Complexity and Infeasibility Handling

- **Time Complexity**: $O(A \cdot B \cdot D)$, where $A \le 18$, $B = 45$, and $D = \max(u_i - l_i + 1) \le 45$. The maximum number of operations per period is:
  $$18 \times 45 \times 45 \approx 36,450 \text{ operations}$$
  This executes in **$< 2\text{ ms}$** in pure Python, well within the system's $p95 \le 5\text{ ms}$ solver budget.
- **Unfixed Period Assignments**: When assigning activities across a 90-minute double period without fixed boundaries, the scheduler enumerates only reviewed template stage boundaries rather than arbitrarily moving core prerequisite tasks.
- **Infeasibility (HTTP 422)**: If $\sum l_i > 45$ or $\sum u_i < 45$, or if locked constraints conflict with bounds, the solver immediately returns `HTTP 422 Unprocessable Entity` with structured diagnostics:
  ```json
  {
    "error_code": "TIME_ALLOCATION_IMPOSSIBLE",
    "period_index": 1,
    "target_minutes": 45,
    "minimum_required": 48,
    "conflicting_activities": ["act-02-explore-locked-15", "act-03-explain-min-12"],
    "action": "UNCHANGED_REVISION"
  }
  ```
  The active approved lesson revision is left completely untouched.

### 2.4 Verified Fixture: Explore=15

Consider the standardized 5E single-period lesson (Engage, Explore, Explain, Elaborate, Evaluate):
- Pedagogical preferred vector: $[5, 10, 10, 12, 8]$.
- Teacher locks `Explore = 15` (e.g., hands-on apparatus requires 15 uninterrupted minutes).
- Remaining budget: $45 - 15 = 30\text{ minutes}$.
- DP solver redistributes the remaining 30 minutes across $\{Engage, Explain, Elaborate, Evaluate\}$ respecting bounds and integer shares.
- Resulting deterministic preview vector: **$[5, 15, 9, 9, 7]$**.
- For 90-minute double periods, periods 1 and 2 are each independently solved for $45\text{ minutes}$ ($\sum d_i^{(1)} = 45$ and $\sum d_i^{(2)} = 45$).

---

## 3. Content, Differentiation, and Assessment Compilation (§6, AR-011/AR-020)

Once the `SelectedExecutionSpec` and the integer schedule are finalized, the content compiler materializes the actual lesson activities, differentiated tasks, and assessment criteria.

### 3.1 Stage Compiler & Reviewed Operator Templates

Instructional stages are assembled using reviewed, certified operator templates:
1. **Observation Stage**: Must reference an admitted empirical procedure and observable phenomenon. Cannot invent unseen chemical reactions or unverified laboratory events.
2. **Worked Example Stage**: Must supply a mathematically and scientifically verified step sequence, showing explicit inputs, applied equations, dimensional unit conversions, and grounded numerical results.
3. **Recall Stage**: Requires active student response generation without echoing or verbatim copying text displayed on screen.
4. **Transfer Stage**: Alters the scenario context (e.g., from boiling water in a lab to altitude cooking on a mountain) while strictly preserving the underlying scientific law.

### 3.2 Deep 5-Fold Activity Binding

To guarantee pedagogical accountability, every single activity must establish an unbroken 5-fold binding:

$$\text{Objective} \longrightarrow \text{Task} \longrightarrow \text{Expected Product} \longrightarrow \text{Criterion} \longrightarrow \text{Source/Evidence}$$

```
[Objective: State Law of Conservation of Mass]
       │
       ▼
[Task: Measure reactants before and after precipitation in closed flask]
       │
       ▼
[Expected Product: Student recording sheet showing m_initial == m_final]
       │
       ▼
[Criterion: Numeric equivalence within balance precision + zero gas escape explanation]
       │
       ▼
[Source/Evidence: KHTN 8 Textbook Ch. 2, Section 3, Citation Loc: p.24-26]
```

### 3.3 Cognitive Differentiation Tiers

The system enforces 3-tier instructional differentiation for each learning task:

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│ TIER 1: SCAFFOLDED                                                              │
│ • Target Concept: Same target learning outcome.                                 │
│ • Modification: Adds scaffolds, sentence frames, structured calculation tables. │
├─────────────────────────────────────────────────────────────────────────────────┤
│ TIER 2: CORE / INDEPENDENT                                                      │
│ • Target Concept: Baseline curriculum expectation.                              │
│ • Modification: Standard unassisted task execution.                             │
├─────────────────────────────────────────────────────────────────────────────────┤
│ TIER 3: EXTENSION / TRANSFER                                                    │
│ • Target Concept: Same target learning outcome.                                 │
│ • Modification: Requires non-routine transfer, deep reasoning, or critique.    │
└─────────────────────────────────────────────────────────────────────────────────┘
```

> [!WARNING]
> **Labels Alone Cannot Certify Cognitive Demand:**
> Simply prepending *"Analyze"* or *"Synthesize"* to a simple recall question does not make it higher-order thinking. The compiler verifies cognitive demand structurally:
> - Difficulty $\ne$ Cognitive Demand.
> - Tier 1, Tier 2, and Tier 3 must share the **same core concept**, differing only in scaffolding and reasoning demands, not by assigning a completely different topic.

### 3.4 Dual Execution Modes & Provenance Tracking

The system operates in two explicit execution modes, strictly tracked in metadata:

| Mode | Provenance Code | Generation Mechanism | Safety & Invariants |
|---|---|---|---|
| **Deterministic Template Mode** | `TEMPLATE` | Assembled directly from human-reviewed, pre-approved activity templates. | Zero LLM calls. 100% deterministic, instant execution. Ideal for standard textbook lessons. |
| **Constrained Provider Mode** | `PROVIDER_DRAFT` | External LLM (e.g., Gemini) fills in allowed text descriptions at `temperature = 0.0`. | The LLM receives the `SelectedExecutionSpec` as an **immutable read-only system prompt**. All structural variables (times, seats, roles, apparatus counts) are outside the LLM's writable schema. Token budgets and retry attempts are strictly bounded. |

### 3.5 The 6-Stage Independent Validation Pipeline

Every synthesized lesson plan must pass six independent validation gates in strict sequence:

```
[ Generated Draft ]
        │
        ▼
[ Gate 1: Transport Schema ] ──────────► Checks JSON schema, field types, rejects NaN / nulls
        │
        ▼
[ Gate 2: Structural & Timing ] ───────► Asserts sum(durations) == 45, seat conservation, group roles
        │
        ▼
[ Gate 3: Source Integrity ] ──────────► Verifies SHA-256 digests and exact canonical passage locators
        │
        ▼
[ Gate 4: Scientific Consistency ] ────► Checks SI units, physical equations, safety contraindications
        │
        ▼
[ Gate 5: Cognitive Demand ] ──────────► Validates 3-tier differentiation and rubric-criterion alignment
        │
        ▼
[ Gate 6: Multi-Reviewer Auth ] ───────► Cryptographic verification of independent teacher reviews
        │
        ▼
[ Approved & Published Revision ]
```

#### The Self-Ungrounding Invariant:
**A verifier cannot mark its own ungrounded statement true.** A separate LLM call cannot act as an authoritative verifier of another LLM call. Verification of facts, citations, units, and equipment must be performed against deterministic databases and human-verified source citations.

#### Bounded Non-Destructive Repair Loop:
- If a draft fails at any validation gate, the engine triggers **at most one bounded repair attempt**.
- The repair prompt contains only the specific failed field diagnostics (e.g., *"Activity 3 duration was 12, expected 9"*).
- The repair cannot alter physical inventory, curriculum outcomes, or pedagogical policy.
- If the repair fails or times out, the draft is marked `REJECTED_DRAFT` or `NEEDS_REVIEW`.
- **Under no circumstances does a failed draft overwrite or corrupt an existing approved revision.**

---

## 4. How the System Gets Data to Train and Improve Correctness

A fundamental strength of this platform is that **it does not treat educational correctness as a magical property that emerges from scaling generative model parameters**. Instead, correctness is maintained and continuously improved through a closed-loop data architecture with rigorous custody and separation of concerns.

### 4.1 What Is Trained vs. What Is Deterministic

To understand data acquisition, one must first understand what the machine learning models actually do:

| Component | Architecture | Role in System | Trained by Data? |
|---|---|---|---|
| **PRE Strategy Selector** | Deterministic CSP + Integer Utility | Selects teaching strategy & fallback | **NO.** Pure deterministic compiler based on pedagogical science. |
| **Period Scheduler** | Integer Dynamic Program | Allocates 45-minute lesson timings | **NO.** Exact mathematical solver. |
| **Lesson Plan Generator** | Template Compiler / Constrained LLM | Synthesizes activity text | **NO.** Guided by immutable schema constraints and reviewed templates. |
| **Concept Relevance Retriever** | Multilingual E5 Bi-Encoder & Cross-Encoder | Maps classroom observations / text to curriculum concepts | **YES.** Trained on vetted educational data. |
| **Assessment Evaluator** | Deterministic Parsers + Teacher Review | Evaluates student rubric evidence | **NO runtime model grading.** Deterministic checks with human teacher confirmation. |

Thus, **data training is specifically targeted at semantic concept retrieval, curriculum alignment, and diagnostic evidence extraction**.

---

### 4.2 Data Acquisition Channels

The system acquires data through five controlled, ethically vetted channels:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 1. Official National Curriculum Frameworks & Standards                                 │
│    • MOET Decision 3588/QĐ-BGDĐT: "Kết nối tri thức với cuộc sống"                     │
│    • Grades 6–8 Natural Sciences (KHTN): 41 units, 43 core ontology concepts.          │
│    • Intermediate Representation: CurriculumIR with canonical passage SHA-256 hashes.  │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ 2. Public Open-Source Scientific Benchmarks                                            │
│    • AllenAI OpenBookQA: Apache-2.0 licensed elementary science QA repository.         │
│    • Preserved repository revisions (commit b519716...) and archive hashes (82368cf0...).│
│    • Serves as out-of-domain transfer diagnostic to measure conceptual retrieval.      │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ 3. Parametric Quantitative Generation with Mathematical Oracles                        │
│    • Algorithmic generation across 6 core physical law families:                       │
│      Density (D = m/V), Solid Pressure (p = F/S), Liquid Pressure (p = d·h),           │
│      Buoyancy (F_A = d·V), Moment of Force (M = F·d), Conservation of Mass.           │
│    • Python symbolic oracles compute exact ground truth values, tolerances, and units. │
│    • Model learns concept relevance, not arithmetic calculations.                      │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ 4. Controlled Linguistic & Diacritic Noise Augmentation                               │
│    • Vietnamese accent-stripping ("tiếng Việt không dấu") to mirror mobile/chat input. │
│    • Privacy Quarantine Filter: Strips words whose accent removal causes collision     │
│      with sensitive vocabulary (e.g., "thước" -> "thuoc" quarantined).                 │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ 5. Human Teacher Interaction Data (Teacher-in-the-Loop)                                │
│    • Label-blind review manifests (`teacher-review-blank.csv`) filled by educators.    │
│    • Classroom scoring confirmations, corrections, and retractions.                    │
│    • Strict Privacy Gate: Zero student PII; minimum 10 students and 80% coverage       │
│      required for anonymous classroom aggregates; otherwise marked UNKNOWN.           │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

### 4.3 Data Partitioning, Custody, and Anti-Leakage Invariants

In educational AI, evaluation leaks frequently produce misleading 100% test accuracy. The system enforces strict architectural defenses against data contamination:

#### Component-Disjoint Family Splitting:
Data points are organized into dependency graphs based on:
- Author ID
- Source textbook page
- Scenario template family
- Paraphrase variants
- Diacritic augmentation parent/child relationships

A connected-components algorithm guarantees that **no two related records ever cross partition boundaries**. If an observation is assigned to `TRAIN`, all its paraphrases, numeric variations, and accentless versions are forced into `TRAIN`.

```
         [ Scenario Family: Archimedes Buoyancy in Brine ]
                                │
        ┌───────────────────────┴───────────────────────┐
        ▼                                               ▼
[ Variant 1: 500ml Beaker ]                   [ Variant 2: Accentless ]
        │                                               │
        └───────────────────────┬───────────────────────┘
                                │
                                ▼
         MUST RESIDE ENTIRELY IN A SINGLE PARTITION (e.g., TRAIN)
         NEVER SPLIT ACROSS TRAIN / CALIBRATION / TEST!
```

#### The Four Disjoint Partition Roles:

| Partition Role | Accessible by Optimizer? | Purpose | Integrity Enforcement |
|---|---|---|---|
| **`TRAIN`** | **YES** | Backpropagation and parameter updates. | Contains only admitted, published curriculum data. |
| **`SELECTION`** | **NO** | Checkpoint and hyperparameter selection. | Prevents picking models that overfit training loss. |
| **`CALIBRATION`** | **NO** | Fitting temperature scaling, conformal prediction set sizes, and score margins. | Completely isolated from training and model selection. |
| **`SEALED`** | **NO** | Final held-out benchmark evaluation. | **SQLite Transactional Ledger**: Each row can be claimed and evaluated exactly once. A consumed row is locked forever and cannot be re-mined. |

#### Published Content Admission Preflight:
Both training pipelines (`ml/train.py` and `ml/train_embedding.py`) enforce a mandatory preflight validation check. If an input observation is not marked `PUBLISHED` or lacks verified human reviewer signatures, the preflight **aborts before initializing the tokenizer or constructing the neural network**.

---

### 4.4 Training Algorithms & Loss Formulations

The concept retrieval engine uses two complementary model families:
1. **Cross-Encoder Transformer**: Deep cross-attention over observation-concept pairs (`src/khtn/ai/relevance_model.py`).
2. **Multilingual E5 Bi-Encoder**: High-throughput vector embedding retrieval with `query:` and `passage:` prefix formatting (`ml/train_embedding.py`).

#### Multi-Label Retrieval vs. Complete Tagging Loss:
In real classrooms, a single observation may touch multiple concepts (e.g., both "Density" and "Buoyant Force"). 

Standard contrastive learning uses an **any-positive retrieval loss**:

$$L_q = \text{logsumexp}_{c}\left(\frac{s_{qc}}{\tau}\right) - \text{logsumexp}_{c \in P}\left(\frac{s_{qc}}{\tau}\right) + \log |P|$$

*Problem*: If an observation has two relevant concepts with scores $[0.9, 0.1]$, this loss is satisfied by raising the first positive to $0.95$ while completely ignoring the second positive ($0.1$).

To solve this for complete educational concept tagging, the system introduces the **All-Label Balanced Contrastive Loss**:

$$L_{\text{all}}(q) = -\frac{1}{|P|} \sum_{p \in P} \log \left( \frac{\exp(s_{qp}/\tau)}{\sum_{c} \exp(s_{qc}/\tau)} \right) + \lambda_o \cdot \text{softplus}\left(\max_{c} s_{qc} - m_o\right)$$

- **Equal Positive Gradient**: Every verified positive concept receives an independent gradient signal, forcing the encoder to represent secondary concepts.
- **Out-of-Scope (OOS) Penalty**: The smooth $\text{softplus}$ term penalizes models that emit high cosine similarities for non-scientific or unapproved conversational inputs (where $m_o = 0.25$ is the maximum allowed background margin).

#### Training / Serving Prototype Parity:
The prototype vectors for concepts are cached. A critical flaw identified in naive pipelines is training against a capped prototype subset while serving against the full catalog. 

The architecture enforces:
- `training_catalog_hash` and `serving_catalog_hash` must be explicitly declared and tracked.
- Selection and calibration must always evaluate against the **full serving prototype catalog**.

#### Deterministic Hardware Controls:
All model training enforces strict reproducibility:
```python
os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
torch.use_deterministic_algorithms(True)
# Runs repeated across three fixed seeds: 17, 29, 43
```

---

### 4.5 Continuous Improvement & Promotion Gates

How does the system ensure that updates actually improve correctness rather than introducing regressions?

```
[ Model Candidate Trained (Seeds 17, 29, 43) ]
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ AUTOMATED MECHANICAL & ADVERSARIAL GAUNTLET                 │
│ • Shuffled labels test (must yield chance performance)      │
│ • Zero-vector OOS abstention (10/10 unapproved topics blocked)│
│ • Negative cosine tie checks & dimensional unit assertions  │
│ • Prototype catalog completeness check                      │
└──────────────────────────────┬──────────────────────────────┘
                               │ Passes
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ PREREGISTERED METRIC GATES                                  │
│ • Raw Top-3 Retrieval Accuracy >= 90.0%                     │
│ • Calibrated Selective Top-1 Accuracy >= 85.0%              │
│ • Minimum In-Scope Coverage >= 70.0%                        │
│ • Out-of-Scope (OOS) False Suggestion Rate <= 5.0%          │
│ • 2,000-Replicate Paired Cluster Bootstrap 95% CI > Baseline │
└──────────────────────────────┬──────────────────────────────┘
                               │ Meets all thresholds
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ CRYPTOGRAPHIC RELEASE REGISTRY                              │
│ • Binds: Model weights SHA-256 + Tokenizer hash             │
│ • Binds: Prototype catalog hash + Calibration policy hash   │
│ • Requires: Human Educational Reviewer Digital Signature     │
│ • Marked: PROMOTED (Default is NO-GO)                       │
└──────────────────────────────┬──────────────────────────────┘
                               │ Committed
                               ▼
[ Deployed to Production Serving with Non-Destructive Rollback ]
```

#### Why Recent Candidates Were Given a "NO-GO" Release Decision:
In a recent review (`docs/implementation/production-ml-readiness-20260906.md`), newly trained models achieved $93.5\%$ accuracy on training data and $86.5\%$ on generated dev sets. 

However, when tested against a new Vietnamese linguistic stress cohort, top-3 accuracy dropped to $67.5\%$ (below the $90.0\%$ target), and diacritic-free top-1 dropped to $40.0\%$. 

**Because promotion gates are enforced mathematically by the production factory, the release decision was an immediate, automated NO-GO.** The system refused to promote the checkpoint, preserving the active stable baseline and keeping teachers safe from uncalibrated predictions.

---

## 5. Architectural Summary & Comparison

The following table summarizes the core differences between a conventional unconstrained AI approach and this verified compiler-driven system:

| Dimension | Conventional LLM Approach | This Architecture (003-Correctness) |
|---|---|---|
| **Classroom Logistics** | LLM guesses group counts and equipment in prompt prose. | **Boolean CSP Pruning**: Mathematically proves physical equipment feasibility before generation. |
| **Strategy Selection** | Unpredictable prompt hallucination. | **Multi-Factor Integer Utility ($0 \dots 400$)**: Versioned, transparent, and reproducible. |
| **Emergency Fallback** | Re-prompts the model or picks runner-up. | **Counterfactual Context Mutation**: Deep-copies context, simulates kit loss, re-prunes, and re-solves. |
| **45-Minute Timing** | Model outputs arbitrary times (often summing to 50 or 60 min). | **Bounded Integer Dynamic Programming**: Exact $\sum d_i = 45\text{ min}$ allocation with lexicographic tie-breaking. |
| **Differentiation** | Superficial Bloom label rewording. | **3-Tier Operator Templates**: Deep binding of objective $\to$ task $\to$ product $\to$ criterion $\to$ evidence. |
| **Model Role** | End-to-end unconstrained text generation & grading. | **Strictly Scoped ML**: Semantic concept retrieval & evidence parsing; deterministic core for everything else. |
| **Training Data Custody** | Web scraping, data leakage across train/test splits. | **Component-Disjoint Splitting**: Author/family graph isolation; one-time atomic consumption via SQLite ledger. |
| **Production Promotion** | Pushed if dev loss looks lower. | **Cryptographic Multi-Stage Gates**: Strict $90\%$ top-3, $85\%$ selective top-1, $\le 5\%$ OOS false suggestions, and human review signatures. |
| **System Failures** | Overwrites user data with corrupted outputs. | **Non-Destructive Rollback**: Failed repairs emit HTTP 422 / `NEEDS_REVIEW` and preserve approved revisions. |

