# End-to-End Walkthrough: How the Curriculum Generation System Operates

This document presents a concrete, trace-level **End-to-End (E2E) Walkthrough** showing exactly how the system takes an initial teacher request, executes discrete compilers, applies semantic models, and outputs a certified, classroom-ready lesson plan.

---

## The Scenario

* **School**: Trường THCS Nguyễn Văn Luông, District 6, Ho Chi Minh City.
* **Teacher**: Cô Mai (Subject: KHTN 8, Natural Sciences).
* **Target Lesson**: **Unit 15: Lực đẩy Archimedes (Archimedes' Buoyant Force)**.
* **Class Profile**: Class 8A, 32 students, 45-minute period.
* **Classroom Setup**: Movable desks, 8 student experiment kits, 1 teacher demonstration kit, 1 projector, no student internet.
* **Teacher Input Prompt**:
  > *"Dạy bài Lực đẩy Ác-si-mét cho 32 học sinh lớp 8A làm việc theo nhóm 4 em trong 45 phút, có thực hành đo lực đẩy."*

---

## Step 0: Input Sanitization & Sub-Millisecond Scope Gate

When Cô Mai submits the prompt, it hits the **Scope Gating Engine** (`src/khtn/ai/scope_gate.py`) before any GPU or LLM is touched.

```
[ Teacher Query Text ]
          │
          ▼
┌──────────────────────────────────────────────┐
│ classify_scope(text, supported_topics)       │
│ • Prompt injection check?       ──► FALSE    │
│ • Administrative request?       ──► FALSE    │
│ • Sensitive PII request?        ──► FALSE    │
│ • Unrelated subject?            ──► FALSE    │
│ • Grade 8 catalog keyword match?──► "ác-si-mét" MATCH
└──────────────────────┬───────────────────────┘
                       │
                       ▼
       Decision: {"status": "CANDIDATE", "latency_ms": 0.42}
```

The gate verifies that the prompt is a legitimate Grade 8 science curriculum inquiry in **$0.42\text{ ms}$**.

---

## Step 1: Curriculum Graph Resolution & Prerequisite DAG Traversal

The system maps the topic to the canonical `CurriculumIR` ontology (`src/khtn/domain/curriculum.py`):

1. **Target Concept**: `khtn8_archimedes` (Official Unit 15, Decision 3588/QĐ-BGDĐT).
2. **Prerequisite Graph Traversal (BFS outward from target)**:
   $$\text{Mass } (m) \;\text{and}\; \text{Volume } (V) \longrightarrow \text{Density } (D = m/V) \longrightarrow \text{Liquid Pressure } (p = d \cdot h) \longrightarrow \text{Archimedes Buoyancy } (F_A = d \cdot V)$$
3. **Kahn's Topological Sort**: Checks all edges $(u, v) \in E$; verifies in-degrees and asserts zero cyclic dependencies.
4. **Indispensable Claims Retrieved**:
   ```json
   {
     "concept_id": "khtn8_archimedes",
     "domain": "CONCEPTUAL",
     "claims": [
       {
         "id": "CLAIM-ARCH-01",
         "kind": "FACT",
         "text": "Một vật nhúng trong chất lỏng bị chất lỏng tác dụng một lực đẩy hướng thẳng đứng từ dưới lên, độ lớn bằng trọng lượng phần chất lỏng bị vật chiếm chỗ: F_A = d · V.",
         "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
         "source_id": "KHTN8_KNTT_P68"
       },
       {
         "id": "CLAIM-ARCH-02",
         "kind": "PROCEDURE",
         "text": "Treo vật vào lực kế trong không khí (đo P_1); nhúng chìm vật trong nước (đo P_2); lực đẩy Archimedes F_A = P_1 - P_2.",
         "sha256": "8a3f91b782c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b",
         "source_id": "KHTN8_KNTT_P69"
       }
     ],
     "safety_claim_ids": ["SAFE-GLASSWARE-SPILL-01"]
   }
   ```

---

## Step 2: Pedagogical Recommendation Engine (PRE) Logistics Compilation

The system evaluates the classroom profile $\vec{X}$ against the strategy catalog ($A \dots F$) (`specs/002-lesson-plan-generator/tools/pre_reference.py`):

### 2.1 Boolean CSP Feasibility Pruning
- **Candidate F (Jigsaw)**: $T_{\min} = 60\text{ min} > 45\text{ min} \implies$ **PRUNED** (`TIME_MINIMUM`).
- **Candidate A (`FIVE_E_LAB_POE`)**:
  - Class size: $N = 32$.
  - Partitioning: $k = \lceil 32/4 \rceil = 8$ groups of 4 students.
  - Required apparatus: $8 \times 1\text{ kit} = 8\text{ student kits}$.
  - Available inventory: 8 student kits available.
  - Room layout: `MOVABLE_DESKS` with `movement_allowed = true`.
  - Condition holds: $8 \le 8 \implies$ **FEASIBLE**.
- **Candidate B (`FIVE_E_DEMO_POE`)**: Requires 1 demo kit; 1 available $\implies$ **FEASIBLE**.
- **Candidates C, D, E**: Also **FEASIBLE**.

### 2.2 Multi-Factor Utility Scoring
- Concept involves a severe empirical misconception ($M_{\text{sev}} = \text{HIGH}$, students falsely believe heavier objects always experience less buoyancy or sink faster).
- **Candidate A Scoring**:
  - $M(A) = 4$ (Hands-on POE provides maximum sensory cognitive dissonance).
  - $C(A) = 3$ (Conceptual domain; manageable intrinsic load).
  - $T(A) = 3$ (Slack $= 45 - 35 = 10\text{m} \implies T = 3$).
  - $E(A) = 4$ (Numbered Heads Together teamwork).
  $$\mathbf{Score}(A) = 35(4) + 30(3) + 20(3) + 15(4) = 140 + 90 + 60 + 60 = \mathbf{350\text{ points}}$$
- **Candidate B Scoring**:
  $$\mathbf{Score}(B) = 35(4) + 30(3) + 20(4) + 15(2) = 140 + 90 + 80 + 30 = \mathbf{340\text{ points}}$$
- **Primary Winner**: **Candidate A** (350 points).

### 2.3 Counterfactual Fallback ("Plan B") Compilation
The counterfactual engine simulates kit loss (e.g., student kits broken or unavailable):
1. Deep copies context; sets `student-kit count = 0`.
2. Downgrades equipment tier to `TEACHER_DEMO_ONLY`.
3. Candidate A fails CSP.
4. **Fallback Winner**: **Candidate B (`FIVE_E_DEMO_POE`)**, score 340, with 16 student pairs (Think-Pair-Share) and 1 teacher demo apparatus.

### 2.4 The Compiled `SelectedExecutionSpec`
```json
{
  "spec_id": "spec-20260912-khtn8-arch-01",
  "candidate_id": "A",
  "strategy": "FIVE_E_LAB_POE",
  "framework": "FIVE_E",
  "observation_mode": "STUDENT_LAB",
  "period_totals": [45],
  "grouping": {
    "mode": "TEAMS",
    "structure": "NUMBERED_HEADS_TOGETHER",
    "group_sizes": [4, 4, 4, 4, 4, 4, 4, 4],
    "roles": ["Nhóm trưởng", "Thư ký", "Kỹ thuật", "Phát ngôn"],
    "transition_minutes": 3
  },
  "resources": [
    {"resource_id": "student-kit", "quantity": 8, "scope": "PER_GROUP"}
  ],
  "safety_claim_ids": ["SAFE-GLASSWARE-SPILL-01"]
}
```

---

## Step 3: Discrete Integer Dynamic Programming Scheduling

The system solves the 45-minute period allocation for the 5E framework stages:
$$\text{Stages: } \{\text{ENGAGE, EXPLORE, EXPLAIN, ELABORATE, EVALUATE}\}, \quad \text{Target: } \sum_{i=1}^5 d_i = 45$$

- The teacher locked the lab execution duration: $\text{Explore} = 15\text{ minutes}$ (locked).
- Remaining budget: $45 - 15 = 30\text{ minutes}$.
- Pedagogical bounds:
  - Engage: $[3, 7]$ min (preferred 5)
  - Explain: $[8, 12]$ min (preferred 10)
  - Elaborate: $[8, 12]$ min (preferred 10)
  - Evaluate: $[5, 9]$ min (preferred 8)
- The DP solver runs:
  $$DP[i, b] = \min_{d \in [l_i, u_i]} \left\{ DP[i - 1, b - d] + w_i \cdot (d - \text{preferred}_i)^2 \right\}$$
- **Deterministic Optimal Solution**:
  $$\vec{d} = [5\text{m (Engage)}, \; 15\text{m (Explore)}, \; 9\text{m (Explain)}, \; 9\text{m (Elaborate)}, \; 7\text{m (Evaluate)}]$$
  $$\text{Sum} = 5 + 15 + 9 + 9 + 7 = \mathbf{45\text{ minutes}}$$

---

## Step 4: Content & 3-Tier Differentiation Compilation

Under `PROVIDER_DRAFT` mode, the generative model (running at `temperature = 0.0`) receives the read-only spec. It synthesizes the activities, strictly bound to the claims and schedule:

### Activity 1: Khởi động (Engage — 5 min)
* **Mode**: Whole class $\to$ Neighbor TPS.
* **Task**: Teacher shows a heavy iron bolt and a large wooden block. Drop both into a glass cylinder of water. Wood floats; iron sinks.
* **Misconception Confrontation**: *"Does water only exert an upward push on things that float?"*
* **Student Action**: Each student writes an individual 1-sentence prediction on their worksheet before consulting their neighbor.

### Activity 2: Khám phá (Explore — 15 min, Locked)
* **Mode**: 8 Teams of 4 students (`NUMBERED_HEADS_TOGETHER`).
* **Roles**:
  - *Nhóm trưởng*: Directs the procedural sequence.
  - *Kỹ thuật*: Hangs metal weight on spring balance, reads $P_1$ in air, slowly submerges in beaker to read $P_2$.
  - *Thư ký*: Records values of $P_1$, $P_2$, and displaced water volume $V$.
  - *Phát ngôn*: Prepares oral defense of group findings.
* **Safety Instruction**: Compulsory `SAFE-GLASSWARE-SPILL-01`: Keep glassware in the center of the table; sponge any spilled water immediately to prevent floor slip hazards.

### Activity 3: Giải thích (Explain — 9 min)
* **Mode**: Numbered Heads Together.
* **Scientific Formula Grounding**:
  $$F_A = P_1 - P_2 = 1.8\text{ N} - 1.0\text{ N} = 0.8\text{ N}$$
  Weight of displaced water:
  $$P_{\text{nước}} = d_{\text{nước}} \cdot V = 10,000\text{ N/m}^3 \times 0.00008\text{ m}^3 = 0.8\text{ N}$$
  Conclusion: $F_A = d \cdot V$ verified.

### Activity 4: Luyện tập & Vận dụng (Elaborate — 9 min, 3 Tiers)
The compiler builds **3-Tier Differentiation** on the exact same concept:
* **Tier 1 (Scaffolded Support)**:
  - *Task*: An aluminum cube ($V = 0.0002\text{ m}^3$) is submerged in water ($d = 10,000\text{ N/m}^3$).
  - *Scaffold*: Step-by-step table with hints: $F_A = d \times V = 10,000 \times [ \dots ]$.
* **Tier 2 (Core Standard)**:
  - *Task*: An iron ball of volume $V = 150\text{ cm}^3$ is submerged in water. Calculate $F_A$ in Newtons.
  - *Requirement*: Student must independently convert $150\text{ cm}^3 = 0.00015\text{ m}^3$ before calculating $F_A = 1.5\text{ N}$.
* **Tier 3 (Extension / Transfer Reasoning)**:
  - *Task*: The same iron ball is submerged in cooking oil ($d_{\text{dầu}} = 8,000\text{ N/m}^3$). Without doing long arithmetic, explain whether $F_A$ increases, decreases, or stays the same. Justify using the ratio of densities.

### Activity 5: Đánh giá (Evaluate — 7 min)
* **Format**: 3-question formative exit ticket. Student responses are tied to rubric criteria with Unicode span offsets.

---

## Step 5: The 6-Stage Validation Pipeline

Before returning the lesson plan, the validator pipeline inspects the generated output:

```
[ STAGE 1: SCHEMA VALIDATION ]
  • Pydantic model PlanContent: PASS (All fields valid, no NaN/Infinity).

[ STAGE 2: STRUCTURAL INVARIANTS ]
  • Time check: 5 + 15 + 9 + 9 + 7 == 45: PASS.
  • Seat check: 8 teams x 4 seats == 32 total seats: PASS.
  • Role assignment: 4 unique roles present in all 8 teams: PASS.

[ STAGE 3: SOURCE INTEGRITY ]
  • CLAIM-ARCH-01 sha256 matches official textbook database bytes: PASS.
  • CLAIM-ARCH-02 sha256 matches official textbook database bytes: PASS.

[ STAGE 4: SCIENTIFIC CONSISTENCY ]
  • Dimensional analysis: 10,000 N/m^3 * 0.00015 m^3 = 1.5 N: PASS.
  • Mandatory safety SAFE-GLASSWARE-SPILL-01 verified in Explore text: PASS.

[ STAGE 5: COGNITIVE DEMAND ]
  • Tier 1, 2, 3 all bind to CLAIM-ARCH-01: PASS.
  • Tier 1 contains scaffolding hints; Tier 3 demands conceptual transfer: PASS.

[ INDEPENDENT ACTIVITY VALIDATOR ]
  • Derives executed equipment from prose text: Scanned 8 spring balances, 8 overflow beakers.
  • Matches Spec metadata (8 kits for 8 teams): PASS.
```

---

## Step 6: Final Output & Export

The verified lesson plan is cryptographically stamped and committed to the database:

1. **Revision Hash**:
   $$\text{RevisionSHA256} = \text{SHA256}(\text{canonical\_json}(\text{PlanContent}))$$
2. **Reviewer Signatures**: Two independent teacher signatures attached (`PUBLISHED` state).
3. **Artifact Generation**: Exported to standard **Công văn 5512/BGDĐT** DOCX/PDF format, including:
   - Full 5-phase lesson plan.
   - 3-tier differentiated worksheets.
   - **Plan B Fallback Card**: Ready-to-use teacher demonstration guide in case lab equipment fails on the day of class.

