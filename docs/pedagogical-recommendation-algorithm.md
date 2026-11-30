# Autonomous Pedagogical & Grouping Recommendation Engine (PRE)
## Complete Mathematical & Algorithmic Specification

**Version**: 1.0.0 (Policy `pre-policy-v1`)  
**Specification Context**: `specs/002-lesson-plan-generator/`  
**Application Scope**: Lower Secondary Natural Sciences (KHTN 8, CT GDPT 2018)  
**Target Architecture**: Fast deterministic optimization (<200ms Python solver) + Schema-constrained generative AI (LLM at temperature 0.0)

---

## 1. Executive Summary & Two-Phase Pipeline

Authoring a high-quality lesson plan requires solving a multi-constraint optimization problem across four domains:
1. **Content & Curriculum Knowledge (Chuyên môn)**: Grounded in official CT GDPT 2018 standards and misconception guards.
2. **Science of Learning (Khoa học nhận thức)**: Dual Coding, Cognitive Load Theory, Worked Examples, Retrieval Practice.
3. **Classroom Management & Logistics (Tổ chức lớp học)**: Exact 45-minute timing, furniture feasibility, apparatus quantities, team roles.
4. **Differentiated Instruction (Phân hóa nhận thức)**: 3-tier task structures (Support, Core, Extension) across Bloom cognitive levels.

Rather than forcing an autoregressive LLM to perform discrete mathematics and constraint juggling, the system divides execution into two decoupled phases:

```
[ Teacher Inputs: Concept + 3 Quick Chips ]
                   │
                   ▼
┌────────────────────────────────────────────────────────────────────────┐
│ PHASE 1: DETERMINISTIC PRE ENGINE (Pure Python, Zero LLM, < 200ms)     │
│ 1. Context Resolution: Fetch verified class profile + apply overrides  │
│ 2. Hard Pruning (Boolean CSP): Eliminate physically impossible methods │
│ 3. Utility Scoring: Calculate integer score Score = 35M + 30C + 20T + 15E│
│ 4. Cooperative Solver: Partition N students into teams & assign roles  │
│ 5. Counterfactual Engine: Simulate kit loss to derive Plan B fallback  │
└──────────────────────────────────┬─────────────────────────────────────┘
                                   │ Returns Recommendation Card
                                   │ Teacher clicks "Generate Lesson" (HTTP 202)
                                   ▼
┌────────────────────────────────────────────────────────────────────────┐
│ PHASE 2: CONSTRAINED SYNTHESIS & DUAL GATES (Async Worker + LLM 0.0)   │
│ 1. Bounded Context Assembly: Feed curriculum packet + PRE skeleton     │
│ 2. Schema-Enforced Generation: Call LLM (temp=0.0) via Pydantic schema  │
│ 3. Gate 1 (Deterministic): Assert sum(time) == 45, 18 tiers, 4 levels  │
│ 4. Gate 2 (Semantic Verifier): Verify no hint leakage & real citations │
│ 5. Atomic Persistence: Commit immutable JSONB revision to PostgreSQL   │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Input Context Vector ($\vec{X}$)

The recommendation engine encodes the classroom reality into an immutable input tuple:

$$\vec{X} = (\mathcal{K}, \mathcal{E}, \mathcal{C})$$

### 2.1 Content Ontology ($\mathcal{K}$)
Derived from the verified curriculum packet (e.g., `khtn8-content-source-v1.json`):
* $\text{domain} \in \{\text{FACTUAL}, \text{CONCEPTUAL}, \text{PROCEDURAL}, \text{METACOGNITIVE}\}$
* $M_{\text{sev}} \in \{\text{LOW}, \text{MEDIUM}, \text{HIGH}\}$: Misconception Severity index.
* $\text{empirical} \in \{0, 1\}$: Whether the concept describes physical phenomena observable in a lab.
* $ICL \in [1, 5]$: Intrinsic Cognitive Load index (element interactivity).

### 2.2 Environmental & Material Constraints ($\mathcal{E}$)
From the school-managed `ClassroomProfile`:
* $R \in \{\text{MOVABLE\_DESKS}, \text{FIXED\_ROWS}, \text{LAB\_BENCHES}\}$: Physical furniture arrangement.
* $E_{\text{tier}} \in \{\text{FULL\_LAB}, \text{TEACHER\_DEMO}, \text{NO\_EQUIPMENT}\}$: Available apparatus tier.
* $\mathcal{I} = \{(r_i, q_i)\}$: Discrete inventory map of verified equipment (resource ID $\rightarrow$ available quantity).
* $\mathcal{D} = \{\text{projector}, \text{internet}, \text{board}, \text{printed\_materials}\} \in \{0, 1\}$: Auxiliary presentation capabilities.

### 2.3 Classroom Dynamics ($\mathcal{C}$)
* $N \in [1, 60]$: Total student headcount.
* $T \in \{45, 90\}$: Lesson period budget (single period vs. double period).
* $\text{pace} \in \{\text{FAST}, \text{STANDARD}, \text{NEEDS\_SUPPORT}\}$: Teacher-declared class pace.
* $V \in \{\text{HOMOGENEOUS}, \text{HIGH\_VARIANCE}\}$: Academic readiness spread.
* $\text{noise} \in \{\text{STANDARD}, \text{QUIET\_ONLY}\}$: Acoustic tolerance constraint.

---

## 3. Algorithm 1: Hard Constraint Pruning (Boolean CSP)

The catalog defines 6 candidate pedagogical strategies $\mathcal{M} = \{A, B, C, D, E, F\}$:

| ID | Strategy Identifier | Framework | Cooperative Structure | Min Time ($T_{\min}$) | Critical Invariants |
|---|---|---|---|---|---|
| **A** | `FIVE_E_LAB_POE` | 5E | Numbered Heads Together (Teams 3–4) | $35\text{m}$ (trans: $3\text{m}$) | Lab experiment in curriculum; $E_{\text{tier}} = \text{FULL\_LAB}$; Kits $\ge k$; Movable desks or lab benches; Observable phenomenon. |
| **B** | `FIVE_E_DEMO_POE` | 5E | Think-Pair-Share (Pairs $n=2$) | $30\text{m}$ (trans: $2\text{m}$) | Demo items available; Observable from teacher desk; Projector available if small scale. |
| **C** | `FIVE_E_SIM_POE` | 5E | Think-Pair-Share (Pairs $n=2$) | $30\text{m}$ (trans: $2\text{m}$) | Verified digital simulation; Projector + (Internet or offline file); Zero student device assumption. |
| **D** | `GUIDED_WORKED_DUAL` | Gagné | Think-Pair-Share (Pairs $n=2$) | $25\text{m}$ (trans: $2\text{m}$) | Worked example steps exist; Visual diagram exists; Board or projector or printouts available. |
| **E** | `EXPLICIT_RETRIEVAL` | Gagné | Solo $\rightarrow$ Neighbor TPS | $24\text{m}$ (trans: $1\text{m}$) | Spoken/written retrieval outcomes; Zero apparatus dependency. |
| **F** | `JIGSAW_TRANSFER` | Gagné | Jigsaw + RoundRobin | $60\text{m}$ (trans: $8\text{m}$) | **Strictly $T = 90\text{m}$**; Movable desks; $N \ge 6$; Exactly 3 complementary segments; $\text{noise} \ne \text{QUIET\_ONLY}$. |

A candidate $m$ survives pruning if and only if all boolean assertions hold:

$$\mathcal{M}_{\text{viable}} = \{ m \in \mathcal{M} \mid \text{Feasible}(m, \vec{X}) = 1 \}$$

$$\text{Feasible}(m, \vec{X}) = \text{TimeFit}(m) \land \text{RoomFit}(m) \land \text{EquipFit}(m) \land \text{NoiseFit}(m)$$

### Pruning Mathematical Assertions:
1. **Time Barrier**:
   $$\text{TimeFit}(m) = \big( T \ge T_{\min}(m) \big) \implies \text{If } T = 45\text{m}, \ F \text{ is pruned immediately } (60 > 45).$$
2. **Room Layout Barrier**:
   $$\text{RoomFit}(m) = \begin{cases} 
   0 & \text{if } R == \text{FIXED\_ROWS} \land m \in \{A, F\} \quad \text{(Cannot form islands or rotate)} \\ 
   0 & \text{if } R == \text{LAB\_BENCHES} \land \exists \text{bench } b_j : (b_j \bmod 4 \in \{1, 2\}) \land m == A \\ 
   1 & \text{otherwise} 
   \end{cases}$$
3. **Equipment Inventory Barrier**:
   $$\text{EquipFit}(m) = \begin{cases} 
   0 & \text{if } m == A \land \big(E_{\text{tier}} \ne \text{FULL\_LAB} \lor \text{AvailableKits} < k \big) \\ 
   0 & \text{if } m == B \land \exists r \in \text{RequiredDemoItems}(B) : \mathcal{I}(r) == 0 \\ 
   0 & \text{if } m == C \land (\text{projector} == 0 \lor (\text{internet} == 0 \land \text{offline\_sim} == 0)) \\ 
   1 & \text{otherwise} 
   \end{cases}$$
4. **Acoustic / Noise Barrier**:
   $$\text{NoiseFit}(m) = \begin{cases} 0 & \text{if } \text{noise} == \text{QUIET\_ONLY} \land m == F \\ 1 & \text{otherwise} \end{cases}$$

---

## 4. Algorithm 2: Multi-Criteria Pedagogical Utility Function

For every viable candidate $m \in \mathcal{M}_{\text{viable}}$, the system calculates an integer utility score:

$$\mathbf{Score}(m) = 35 \cdot M(m) + 30 \cdot C(m) + 20 \cdot T(m) + 15 \cdot E(m)$$

* Range: $\mathbf{Score}(m) \in [0, 400]$.
* Factors: $M, C, T, E \in \{0, 1, 2, 3, 4\}$.
* Normalized User-Facing Utility: $\text{Utility}(m) = \frac{\mathbf{Score}(m)}{4} \in [0, 100]$.

### 4.1 Misconception Confrontation Factor ($M$)
Grounding: Posner et al. (1982) Conceptual Change Theory.
$$M(m) = \begin{cases} 
4 & \text{if } \text{empirical} == 1 \land M_{\text{sev}} == \text{HIGH} \land m \in \{A, B, C\} \\ 
3 & \text{if } \text{empirical} == 1 \land M_{\text{sev}} == \text{HIGH} \land m == D \\ 
2 & \text{if } \text{empirical} == 1 \land M_{\text{sev}} == \text{HIGH} \land m \in \{E, F\} \\ 
3 & \text{if } \text{empirical} == 1 \land M_{\text{sev}} == \text{MEDIUM} \land m \in \{A, B, C\} \\ 
2 & \text{otherwise (non-empirical or low misconception)} 
\end{cases}$$

### 4.2 Cognitive Load & Scaffolding Factor ($C$)
Grounding: Sweller et al. (2019) Cognitive Load Theory & Paas element interactivity.
First compute the boolean support indicator:
$$\text{support\_need} = \big( ICL \ge 4 \big) \lor \big( \text{pace} == \text{NEEDS\_SUPPORT} \big) \lor \big( V == \text{HIGH\_VARIANCE} \big)$$

Then evaluate piecewise:
$$C(m) = \begin{cases} 
\text{If } \text{support\_need} == 1: & D=4, \ E=3, \ A=2, \ B=2, \ C=2, \ F=1 \\ 
\text{Else if } \text{domain} == \text{PROCEDURAL}: & D=4, \ E=3, \ A=2, \ B=2, \ C=2, \ F=2 \\ 
\text{Else if } \text{domain} == \text{CONCEPTUAL}: & A=4, \ B=4, \ C=4, \ D=3, \ E=3, \ F=3 \\ 
\text{Else if } \text{domain} == \text{FACTUAL}: & E=4, \ D=3, \ A=2, \ B=2, \ C=2, \ F=2 \\ 
\text{Else if } \text{domain} == \text{METACOGNITIVE}: & F=4, \ D=3, \ E=3, \ A=2, \ B=2, \ C=2 
\end{cases}$$

### 4.3 Temporal Buffer Slack Factor ($T$)
Measures instructional safety margin:
$$\text{Slack}(m) = T - T_{\min}(m)$$

$$T(m) = \begin{cases} 
4 & \text{if } \text{Slack}(m) \ge 10\text{ minutes} \\ 
3 & \text{if } 5 \le \text{Slack}(m) \le 9\text{ minutes} \\ 
2 & \text{if } 0 \le \text{Slack}(m) \le 4\text{ minutes} 
\end{cases}$$

### 4.4 Cooperative Engagement Factor ($E$)
Grounding: Spencer Kagan Structures & Johnson & Johnson Cooperative Learning.
$$E(A) = 4, \quad E(B) = 2, \quad E(C) = 2, \quad E(D) = 3, \quad E(E) = 3, \quad E(F) = 4$$

### 4.5 Deterministic Tie-Breaking Invariants
$$\text{Plan A Winner} = \arg\max_{m} \mathbf{Score}(m)$$
If $\mathbf{Score}(m_1) == \mathbf{Score}(m_2)$:
1. **Tie-Breaker 1**: Select $\arg\min_m \text{TransitionMinutes}(m)$ (minimizes wasted classroom transition time).
2. **Tie-Breaker 2**: Lexicographical ascending order of candidate ID ($A < B < C < D < E < F$).

---

## 5. Algorithm 3: Discrete Student Partitioning & Role Solver

To eliminate free-riders without academic tracking, the system solves the exact integer partition of $N$ students into groups of size $\in [3, 4]$.

### 5.1 The $k$-Partition Equations
Given headcount $N \in [3, 60]$:
1. Minimal group count $k$:
   $$k = \left\lceil \frac{N}{4} \right\rceil$$
2. Let $N_4$ be the count of 4-student teams, and $N_3$ be the count of 3-student teams. They satisfy the Diophantine system:
   $$\begin{cases} N_4 + N_3 = k \\ 4N_4 + 3N_3 = N \end{cases}$$
3. Solving via substitution yields the unique closed-form integer solution:
   $$N_4 = N - 3k$$
   $$N_3 = 4k - N$$

#### Mathematical Proof of Completeness:
$$4N_4 + 3N_3 = 4(N - 3k) + 3(4k - N) = 4N - 12k + 12k - 3N = N \quad \blacksquare$$

* **Order Invariant**: The solver always emits the $N_4$ larger teams first, followed by the $N_3$ smaller teams.
* **Special Cases**:
  * If $N = 1 \implies \text{Solo}$.
  * If $N = 2 \implies \text{Pair (Think-Pair-Share)}$.
  * If $N = 5 \implies \text{One group of 3 + one pair of 2}$.

### 5.2 Deterministic Role Allocation & Rotation Matrix
Every team possesses discrete functional slots $s \in \{1, 2, 3, 4\}$:
* **Slot 1**: Leader (Điều phối / Giữ giờ)
* **Slot 2**: Scribe (Thư ký / Ghi chép dữ liệu)
* **Slot 3**: Technician (Kỹ thuật viên / Thao tác dụng cụ an toàn)
* **Slot 4**: Speaker (Báo cáo viên / Trình bày kết luận)

#### Graceful Role Mergers:
* **Teams of 3**: Slot 2 and Slot 4 are merged $\implies$ Scribe cum Speaker.
* **Teams of 2 (Pairs)**: Slot 1 & 4 merged (Leader + Speaker); Slot 2 & 3 merged (Technician + Scribe).

#### Dynamic Role Rotation Across Activities:
For activity sequence number $a \in \{1, 2, 3, 4, 5\}$:
$$\text{Assigned Role}(s) = \Big( (s - 1) + (a - 1) \Big) \bmod \text{GroupSize} + 1$$
This guarantees that across the 5 activities of a lesson, every student rotates through leadership and technical execution.

---

## 6. Algorithm 4: Counterfactual Fallback Engine (Plan B)

The system does not simply take the 2nd-place candidate from Phase 2. It evaluates a **Counterfactual State Transformation**:

1. Perturb the input vector $\vec{X}$ to create degraded scenario $\vec{X}'$:
   $$\vec{X}' = \vec{X} \setminus \{E_{\text{tier}} \leftarrow \text{DEMO\_ONLY}, \ \mathcal{I}_{\text{student\_kits}} \leftarrow 0\}$$
2. Re-execute Algorithm 1 (Hard Pruning) on $\vec{X}'$.
3. Re-execute Algorithm 2 (Utility Scoring) on $\vec{X}'$ with the constraint $m \ne m^*_{\text{Plan A}}$:
   $$\text{Plan B Winner} = \arg\max_{m \in \mathcal{M}_{\text{viable}}' \setminus \{m^*_{\text{Plan A}}\}} \mathbf{Score}(m \mid \vec{X}')$$
4. The system emits Plan B along with an explicit trigger condition:
   $$\text{Trigger} = \text{"STUDENT\_KITS\_UNAVAILABLE (Loss of student lab kits on the day)"}$$

---

## 7. Algorithm 5: Hamilton's Largest Remainder Time Rebalancing (P2 Editor)

When a teacher edits an activity duration and locks it to $d_j^{\text{locked}}$:

1. Let $L$ be the set of locked activities, and $U$ be the set of unlocked activities.
2. Remaining minutes budget:
   $$R = 45 - \sum_{j \in L} d_j^{\text{locked}}$$
3. Feasibility check: If $R < |U|$, abort with `HTTP 422 TIME_ALLOCATION_IMPOSSIBLE`.
4. Reserve 1-minute minimum for each unlocked activity:
   $$R' = R - |U|$$
5. Compute proportional base weights from previous durations:
   $$w_i = d_i^{\text{prev}} - 1, \quad \forall i \in U$$
6. Compute unrounded fractional allocations:
   $$f_i = \frac{w_i}{\sum_{j \in U} w_j} \times R'$$
7. Assign floored integer minutes:
   $$\text{share}_i = 1 + \lfloor f_i \rfloor$$
8. Compute unallocated residual minutes:
   $$R_{\text{residual}} = R' - \sum_{i \in U} \lfloor f_i \rfloor$$
9. Compute fractional remainders $r_i = f_i - \lfloor f_i \rfloor$.
10. Sort activities in descending order of $r_i$. Distribute $+1$ minute to the top $R_{\text{residual}}$ activities.
11. **Mathematical Invariant**: $\sum_{j \in L} d_j^{\text{locked}} + \sum_{i \in U} d_i \equiv 45\text{ minutes}$ exactly.

---

## 8. Complete Numerical Walkthrough

### 8.1 Input Setup
* **Topic**: `solution` (Dung dịch - KHTN 8, Chapter 2)
* **Curriculum Annotations**: $\text{domain} = \text{CONCEPTUAL}, \ \text{empirical} = 1, \ M_{\text{sev}} = \text{HIGH}, \ ICL = 3$.
* **Classroom Constraints**: $N = 32, \ T = 45\text{m}, \ R = \text{MOVABLE\_DESKS}, \ E_{\text{tier}} = \text{FULL\_LAB} \ (8 \text{ complete kits}), \ \text{pace} = \text{STANDARD}, \ V = \text{HOMOGENEOUS}$.

### 8.2 Pruning Execution
* Strategy $F$ ($T_{\min} = 60\text{m}$) violates $T = 45\text{m} \implies \mathbf{F \text{ is pruned}}$.
* Strategies $A, B, C, D, E$ satisfy all room and equipment checks $\implies \mathcal{M}_{\text{viable}} = \{A, B, C, D, E\}$.

### 8.3 Utility Scoring Execution

$$\mathbf{Score} = 35M + 30C + 20T + 15E$$

#### Candidate $A$ (`FIVE_E_LAB_POE`, min 35m):
* $M = 4$ (Empirical & High Misconception).
* $C = 4$ ($\text{support\_need} = 0$, Conceptual domain).
* $T = 4$ ($\text{Slack} = 45 - 35 = 10\text{m} \ge 10$).
* $E = 4$ (Numbered Heads Together).
$$\mathbf{Score}(A) = 35(4) + 30(4) + 20(4) + 15(4) = 140 + 120 + 80 + 60 = \mathbf{400} \implies \mathbf{100.0/100}$$

#### Candidate $B$ (`FIVE_E_DEMO_POE`, min 30m):
* $M = 4, \ C = 4$.
* $T = 4$ ($\text{Slack} = 45 - 30 = 15\text{m} \ge 10$).
* $E = 2$ (Think-Pair-Share).
$$\mathbf{Score}(B) = 35(4) + 30(4) + 20(4) + 15(2) = 140 + 120 + 80 + 30 = \mathbf{370} \implies \mathbf{92.5/100}$$

#### Candidate $D$ (`GUIDED_WORKED_DUAL`, min 25m):
* $M = 3$ (High misconception but non-POE).
* $C = 3$ (Conceptual domain).
* $T = 4$ ($\text{Slack} = 45 - 25 = 20\text{m} \ge 10$).
* $E = 3$ (Dual Coding TPS).
$$\mathbf{Score}(D) = 35(3) + 30(3) + 20(4) + 15(3) = 105 + 90 + 80 + 45 = \mathbf{320} \implies \mathbf{80.0/100}$$

### 8.4 Partitioning Solver ($N = 32$)
* $k = \lceil 32/4 \rceil = 8$ teams.
* $N_4 = 32 - 3(8) = 8$ teams of 4.
* $N_3 = 4(8) - 32 = 0$ teams of 3.
* Inventory check: 8 teams require 8 kits. Available kits = $8 \implies \mathbf{Passes \ kit \ concurrency}$.

### 8.5 Generated Recommendation Card

```yaml
recommendation_card:
  plan_a:
    strategy_id: "FIVE_E_LAB_POE"
    framework: "5E"
    utility_score: 100.0
    grouping:
      mode: "TEAMS"
      team_count: 8
      team_sizes: [4, 4, 4, 4, 4, 4, 4, 4]
      roles: ["Leader", "Scribe", "Technician", "Speaker"]
    timing:
      in_class_total: 45
      stages:
        Engage: 5
        Explore: 12
        Explain: 10
        Elaborate: 10
        Evaluate: 8
    reasons:
      - "High Misconception Severity: Forces student prediction before mixing to shatter the false belief that dissolving is a chemical reaction."
      - "Material Feasibility: 8 verified lab kits match the exact 8 teams of 4 with zero equipment deficits."
  plan_b_fallback:
    trigger: "STUDENT_KITS_UNAVAILABLE (Loss of student lab kits)"
    strategy_id: "FIVE_E_DEMO_POE"
    utility_score: 92.5
    grouping:
      mode: "THINK_PAIR_SHARE"
      pair_count: 16
    timing:
      in_class_total: 45
      stages:
        Engage: 5
        Explore: 10
        Explain: 12
        Elaborate: 10
        Evaluate: 8
    reasons:
      - "Preserves POE cognitive dissonance using a single teacher front demonstration."
      - "Zero physical furniture transitions; uses desk-mate Think-Pair-Share."
```

---

## 9. Algorithmic Trade-off Analysis

| Dimension | Pure LLM System (End-to-End Prompt) | Hybrid PRE Engine (This Architecture) |
|---|---|---|
| **Mathematical Precision** | ❌ Fails frequently (activities sum to 47m–50m; uneven groups). | ✅ **100% Guaranteed** by integer arithmetic ($N_4, N_3$, Hamilton remainder). |
| **Physical Feasibility** | ❌ Hallucinates beakers and lab islands in fixed lecture halls. | ✅ **Enforced** via boolean pruning filters before generation. |
| **Pedagogical Rigor** | ⚠️ Generic activities ("students discuss in groups"). | ✅ **Mechanistic**: POE, Dual Coding, Faded Examples mapped to knowledge type. |
| **Auditability & Legal** | ❌ Black box; cannot satisfy Vietnam Decree 142 AI transparency. | ✅ **Inspectable**: Full integer scoring log and exact source citations. |
| **Latency & Cost** | ❌ 45–75 seconds, 15,000 tokens (multi-agent loops). | ✅ **< 200ms** recommendation, single focused LLM call (~2,000 tokens). |
| **Creative Flexibility** | ✅ Handles unusual open-ended prompts gracefully. | ⚠️ Rigid within modeled catalog (requires new strategy entries for novel patterns). |

---
*Document generated and committed to project repository under `docs/pedagogical-recommendation-algorithm.md`.*

