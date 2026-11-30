# Curriculum Generation: Detailed Algorithms

This document provides the mathematical specifications, data structures, and algorithmic logic for the core compilers that synthesize the educational curriculum and structured lesson plans.

---

## Algorithm 1: Curriculum Graph & Prerequisite Sequencing

Educational curricula are structured as Directed Acyclic Graphs (DAGs), where vertices represent scientific concepts and directed edges represent prerequisite dependencies ($A \to B$ means concept $A$ must be understood before concept $B$).

### 1.1 The Canonical `CurriculumIR` Data Contract

Curriculum packets are admitted through a closed, hash-locked intermediate representation (`CurriculumIR`):

```
CurriculumIR = {
  packet_version: String,
  sha256: HexString(64),
  status: "PUBLISHED" | "INTERNAL_DRAFT",
  concepts: [
    {
      id: String,                         // e.g., "khtn8_archimedes"
      official_unit_id: String,           // e.g., "unit_15_pressure_liquids"
      title: String,                      // e.g., "Lực đẩy Archimedes"
      domain: "FACTUAL" | "CONCEPTUAL" | "PROCEDURAL" | "METACOGNITIVE",
      prerequisites: [ConceptID],         // Immediate prerequisite IDs
      prerequisites_complete: Boolean,    // True if all prerequisites are enumerated
      claims: [
        {
          id: String,                     // e.g., "CLAIM-ARCH-01"
          kind: "FACT" | "ANSWER" | "SAFETY" | "PROCEDURE",
          text: String,
          source_id: String,              // Must match source_records
          sha256: HexString(64)           // Cryptographic hash of claim text
        }
      ],
      misconceptions: [
        {
          id: String,
          incorrect_claim: String,
          corrective_claim_ids: [ClaimID]
        }
      ],
      source_records: [
        {
          id: String,
          title: String,
          edition: String,
          page_locators: String
        }
      ]
    }
  ]
}
```

### 1.2 Prerequisite Closure & Topological Sequencing (Kahn's Algorithm)

To generate a multi-lesson sequence or determine the correct progression of concepts across a semester, the system executes Kahn's topological sorting algorithm with a deterministic tie-breaker:

```
ALGORITHM: TopoSortCurriculum(V: Concepts, E: PrerequisiteEdges)
INPUT: Set of concept vertices V, directed edges E where (u, v) in E indicates u is prerequisite for v
OUTPUT: Ordered list L of concepts, or CYCLE_DETECTED error

1. Initialize in_degree[v] = 0 for all v in V
2. For each edge (u, v) in E:
       in_degree[v] = in_degree[v] + 1
       
3. PriorityQueue Q = new MinHeap(ordered by (grade, official_unit_id, concept_id))
4. For each v in V:
       If in_degree[v] == 0:
           Q.push(v)

5. List L = []
6. While Q is not empty:
       u = Q.pop_min()
       L.append(u)
       For each neighbor v where (u, v) in E:
           in_degree[v] = in_degree[v] - 1
           If in_degree[v] == 0:
               Q.push(v)

7. If len(L) != len(V):
       ImplicatedNodes = { v in V | in_degree[v] > 0 }
       Raise GraphCycleError(implicated=ImplicatedNodes)

8. Return L
```

- **Complexity**: $O(|V| + |E|)$ time, or $O(|V| \log |V| + |E|)$ with the heap tie-breaker.
- **Cycle Invariant**: If a circular dependency is detected (e.g., $A \to B \to C \to A$), the algorithm halts and returns `HTTP 422` with the exact cycle trace. The system **never guesses an arbitrary order**.

### 1.3 Prerequisite Path Traversal & Diagnostic Bottleneck Detection

When diagnosing a student's difficulty with a target concept $T$, the system searches outward from $T$ using Breadth-First Search (BFS) to identify shortest prerequisite dependency paths (`src/khtn/domain/curriculum.py`):

```python
def _paths(content, target, maximum=3):
    incoming = {}
    for edge in sorted(content['edges'], key=lambda e: (e['dependent'], e['prerequisite'], e['id'])):
        incoming.setdefault(edge['dependent'], []).append(edge)
    
    found, seen = {}, {target}
    queue = deque([(target, [])])
    
    while queue:
        node, path = queue.popleft()
        if len(path) >= maximum:
            continue
        for edge in incoming.get(node, []):
            candidate = edge['prerequisite']
            if candidate in seen:
                continue
            seen.add(candidate)
            next_path = path + [edge]
            found[candidate] = next_path
            queue.append((candidate, next_path))
            
    return found
```

Every identified prerequisite candidate is paired with confirmed teacher evidence:
- $\ge 2$ confirmed independent negative observations $\to$ `CORROBORATED` bottleneck.
- 1 negative observation $\to$ `PRELIMINARY` difficulty.
- 0 negative observations $\to$ `INSUFFICIENT` evidence.
- Contradictory observations $\to$ `CONFLICTED` status.

---

## Algorithm 2: Pedagogical Strategy Selection & Logistics Compiler (PRE)

The Pedagogical Recommendation Engine (PRE) selects the optimal teaching methodology and group structure based on empirical classroom constraints.

### 2.1 The Candidate Catalog ($\mathcal{M}$)

The system defines 6 standardized pedagogical strategies ($A \dots F$):

| ID | Strategy Code | Framework | Grouping Structure | Min Time ($T_{\min}$) | Critical Prerequisites |
|:---:|---|---|---|:---:|---|
| **A** | `FIVE_E_LAB_POE` | 5E Model | Numbered Heads Together (Teams 3–4) | 35 min | Observable lab phenomenon; `FULL_LAB_KITS`; Movable desks / benches. |
| **B** | `FIVE_E_DEMO_POE` | 5E Model | Think-Pair-Share (Pairs $n=2$) | 30 min | Observable phenomenon; 1 demo kit available; Front display. |
| **C** | `FIVE_E_SIM_POE` | 5E Model | Think-Pair-Share (Pairs $n=2$) | 30 min | Verified digital simulation; Projector + (Internet or offline media). |
| **D** | `GUIDED_WORKED_DUAL` | Gagné 9 Events | Think-Pair-Share (Pairs $n=2$) | 25 min | Worked example steps exist; Visual diagram; Board or printouts. |
| **E** | `EXPLICIT_RETRIEVAL` | Gagné 9 Events | Solo $\to$ Neighbor TPS | 24 min | Factual / spoken outcomes; Zero physical equipment needed. |
| **F** | `JIGSAW_TRANSFER` | Gagné 9 Events | Jigsaw Expert + Home Teams | 60 min | Double period only ($T=90$m); Movable desks; $N \ge 6$; Noise allowed. |

### 2.2 Stage 1: Boolean Feasibility CSP Pruning

Candidates are first subjected to hard boolean constraints:

$$\text{required}(r, c) = \text{per\_group\_quantity}(r, c) \times \text{applicable\_group\_count}(c) + \text{whole\_class\_quantity}(r, c)$$

$$\text{Feasible}(c, \vec{X}) = \text{Admitted}(c) \land \text{TimeFit}(c) \land \text{RoomFit}(c) \land \text{NoiseFit}(c) \land \left( \forall r, \, \text{required}(r, c) \le \text{available}(r) \right)$$

If any single clause fails, candidate $c$ is pruned with an explicit structured reason code (e.g., `RESOURCE_SHORTAGE`, `ROOM_MOVEMENT`, `TIME_MINIMUM`).

### 2.3 Stage 2: Multi-Factor Integer Utility ($U$)

Surviving candidates are ranked using an integer scoring function ($0 \dots 400$):

$$U(c) = 35 \cdot M(c) + 30 \cdot C(c) + 20 \cdot T(c) + 15 \cdot E(c)$$

Where all factors are discrete integers in $0 \dots 4$:
- **$M(c)$ (Misconception Resolution)**: Max score ($4$) for Predict-Observe-Explain (A, B, C) when tackling severe empirical misconceptions; $3$ for worked non-examples (D); $2$ for direct instruction (E).
- **$C(c)$ (Cognitive Load Fit)**: When cognitive load is high ($ICL \ge 4$) or class needs support, Guided Worked Examples (D) score $4$ (Dual Coding scaffolding), while unguided group work (F) drops to $1$.
- **$T(c)$ (Time Slack)**: Buffer minutes $\text{slack} = T - T_{\min}(c)$. If $\text{slack} \ge 10\text{m} \to 4$; if $5\text{m} \le \text{slack} < 10\text{m} \to 3$; otherwise $2$.
- **$E(c)$ (Active Engagement)**: Structural engagement index: Labs = 4, Jigsaw = 4, Worked Example TPS = 3, Solo Retrieval = 3, Teacher Demo = 2.

### 2.4 Deterministic Selection & Lexicographic Tie-Break

$$\text{choice} = \min\left(\text{viable}, \, \text{key}=(-\text{score}, \, \text{transition\_minutes}, \, \text{candidate\_id})\right)$$

### 2.5 Counterfactual Fallback Algorithm ("Plan B")

The fallback must never simply be the runner-up of the initial list. Instead:
1. Clone context: $\vec{X}_{\text{fallback}} = \text{deepcopy}(\vec{X})$.
2. Zero out the primary candidate's required apparatus in $\vec{X}_{\text{fallback}}$.
3. Set `equipment_tier = TEACHER_DEMO_ONLY` (if demo supplies exist) or `NO_EQUIPMENT_DIGITAL_ONLY`.
4. Exclude the primary candidate ID.
5. Re-execute the complete Boolean CSP and utility scoring over $\vec{X}_{\text{fallback}}$.

---

## Algorithm 3: Discrete Integer Dynamic Programming Scheduler

Instructional periods in lower secondary schools are fixed 45-minute blocks. The scheduler distributes minutes to activities deterministically.

### 3.1 Problem Definition
Given $A$ activities ($A \le 18$) with:
- Integer duration $d_i \in [l_i, u_i]$ (minutes).
- Locked durations $d_k = \text{locked}_k$ (where specified by the teacher or curriculum protocol).
- Preferred pedagogical durations $\text{preferred}_i$.
- Priority weights $w_i > 0$.
- Target sum $\sum_{i=1}^A d_i = 45$.

The reviewed bounds $[l_i, u_i]$ already account for setup, transition cues, and cleanup. Outside-class activities are excluded from the 45-minute budget.

### 3.2 Dynamic Programming Formulation

Let $DP[i, b]$ represent the minimum quadratic penalty for scheduling the first $i$ activities within a total budget of $b$ minutes ($0 \le b \le 45$):

$$DP[i, b] = \min_{d \in [l_i, u_i], \, b - d \ge 0} \left\{ DP[i - 1, b - d] + w_i \cdot (d - \text{preferred}_i)^2 \right\}$$

$$\text{Base Case: } DP[0, 0] = 0, \quad DP[0, b] = \infty \quad (\forall b > 0)$$

```
ALGORITHM: IntegerScheduleDP(Activities, Budget = 45)
1. Initialize table DP[0..A, 0..45] = INFINITY
2. Initialize parent table Parent[0..A, 0..45] = null
3. DP[0, 0] = 0

4. For i from 1 to A:
       min_d = locked[i] if is_locked[i] else l[i]
       max_d = locked[i] if is_locked[i] else u[i]
       
       For b from 0 to 45:
           For d from min_d to max_d:
               If b - d >= 0 and DP[i - 1, b - d] != INFINITY:
                   cost = DP[i - 1, b - d] + w[i] * (d - preferred[i])^2
                   If cost < DP[i, b]:
                       DP[i, b] = cost
                       Parent[i, b] = d
                   Else If cost == DP[i, b]:
                       # Tie-breaker: lexicographically smaller duration vector
                       If LexicographicallyEarlier(d, Parent[i, b]):
                           Parent[i, b] = d

5. If DP[A, 45] == INFINITY:
       Raise InfeasibleScheduleError(code=422, "TIME_ALLOCATION_IMPOSSIBLE")

6. Backtrack from Parent[A, 45] to recover vector (d_1, d_2, ..., d_A)
7. Return (d_1, d_2, ..., d_A)
```

- **Complexity**: $O(A \cdot B \cdot D)$ where $A \le 18$, $B = 45$, $D \le 45$. Total operations $\approx 36,450$, executing in **$< 2\text{ ms}$**.
- **Double Periods ($90\text{m}$)**: For 90-minute blocks, period 1 and period 2 are each solved independently ($2 \times 45\text{m} = 90\text{m}$).

---

## Algorithm 4: Content, Differentiation, and Assessment Compilation

Once the `SelectedExecutionSpec` and period schedule are frozen, the content compiler materializes the activities.

### 4.1 Reviewed Operator Templates

Each instructional stage is compiled using certified templates:
- **Observation Stage**: Must bind to an admitted empirical phenomenon (e.g., observing temperature plateaus during water boiling).
- **Worked Example Stage**: Must present explicit steps: Input variables $\to$ Formula $\to$ Unit conversion $\to$ Intermediate step $\to$ Final grounded answer.
- **Recall Stage**: Prompt designed so that students cannot answer by simply copying text currently visible on screen.
- **Transfer Stage**: Scenario context is altered (e.g., from lab beaker to cooking at high altitude) while the core scientific law is strictly held constant.

### 4.2 The 5-Fold Pedagogical Activity Binding

Every generated activity establishes an unbroken 5-fold chain of custody:

$$\text{Objective} \longrightarrow \text{Task} \longrightarrow \text{Expected Product} \longrightarrow \text{Criterion} \longrightarrow \text{Source/Evidence}$$

If any link is broken (e.g., an activity lists a task without an explicit expected student product, or a criterion lacks a source citation), the compiler rejects the plan.

### 4.3 3-Tier Cognitive Differentiation Compilation

For each activity, the compiler generates three distinct tiers for the same core learning target:

```
TIER 1 (Scaffolded Support)
  • Target: Same conceptual outcome.
  • Scaffolding: Graphic organizer, sentence frames, hints, or formula prompts.
  • Expected evidence: Completed scaffolded worksheet.

TIER 2 (Core / Independent)
  • Target: Baseline national standard outcome.
  • Scaffolding: None. Standard unassisted execution.
  • Expected evidence: Independent problem solution or lab summary.

TIER 3 (Extension / Transfer)
  • Target: Same conceptual outcome.
  • Scaffolding: Removed; task increases in cognitive demand (non-routine transfer, counterfactual critique).
  • Expected evidence: Scientific justification, error analysis, or novel scenario explanation.
```

- **Cognitive Demand Integrity**: The compiler asserts that Tier 1, Tier 2, and Tier 3 address the **same scientific claim**. Tier 3 is not allowed to simply assign a completely different topic.
- **Label Independence**: Superficial Bloom verbs (e.g., pasting "Evaluate" onto a multiple-choice question) are rejected by structural rubric validation.

