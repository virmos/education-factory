# Working Pedagogical Calculation & Recommendation Trace ($N = 28$)

**Document Identifier**: `TRACE-PRE-CALCULATION-28-STUDENTS-V1`  
**Companion Documents**:
- [`docs/pedagogical-relations-and-calibration.md`](file:///home/ubuntu/Documents/education/docs/pedagogical-relations-and-calibration.md)
- [`docs/pedagogical-recommendation-algorithm.md`](file:///home/ubuntu/Documents/education/docs/pedagogical-recommendation-algorithm.md)
- [`docs/pedagogical-optimization-walkthrough.md`](file:///home/ubuntu/Documents/education/docs/pedagogical-optimization-walkthrough.md)
- [`docs/evaluation-6-groups.md`](file:///home/ubuntu/Documents/education/docs/evaluation-6-groups.md)
**System**: Autonomous Pedagogical & Grouping Recommendation Engine (PRE)  
**Target Curriculum**: Lower Secondary Natural Sciences (KHTN 8, CT GDPT 2018)  
**Target Configuration**: 28 Students (4 Groups of 4 and 2 Groups of 6) on Solution Concentration Math

---

## 1. Resolved Input Vectors ($\vec{X}$)

The engine ingests the classroom context into an immutable input tuple $\vec{X} = (\mathcal{K}, \mathcal{C}, \mathcal{E})$:

```json
{
  "curriculum_concept": {
    "concept_id": "khtn8-solution-concentration",
    "topic": "Pha chế dung dịch & Tính nồng độ C%",
    "knowledge_domain": "PROCEDURAL",
    "empirical_misconception": true,
    "misconception_severity": "HIGH",
    "cognitive_load_index": 4
  },
  "classroom_profile": {
    "class_id": "8A1",
    "class_size": 28,
    "duration_minutes": 45,
    "room_layout": "MOVABLE_DESKS",
    "seat_blocks": [4, 4, 4, 4, 6, 6],
    "pace": "NEEDS_SUPPORT",
    "learner_variance": "HIGH_VARIANCE_WIDE_GAP",
    "noise": "STANDARD"
  },
  "inventory": {
    "equipment_tier": "FULL_LAB_KITS",
    "available_kits": 8,
    "projector": 1,
    "chalkboard": 1,
    "printed_handouts": 1
  }
}
```

---

## 2. Stage 1: Boolean CSP Pruning Gate

The engine filters all 6 catalog candidates against hard physical and temporal constraints:

$$\text{Feasible}(m) = \text{TimeFit}(m) \land \text{RoomFit}(m) \land \text{EquipFit}(m) \land \text{NoiseFit}(m)$$

### Candidate Evaluations:
* **Candidate F (`JIGSAW_TRANSFER`)**:
  * Assertion: $T \ge T_{\min}(F) \implies 45\text{m} \ge 60\text{m} \implies \mathbf{FALSE}$.
  * **Result**: **PRUNED IMMEDIATELY** (`TIME_MINIMUM_EXCEEDED: required 60m, available 45m`).
* **Candidate A (`FIVE_E_LAB_POE`)**:
  * $T_{\min} = 35\text{m} \le 45\text{m}$ (Pass).
  * Movable desks allowed (Pass).
  * Apparatus inventory check: 8 kits available $\ge 6$ active tables (Pass).
  * **Result**: **VIABLE**.
* **Candidates B, C, D, E**:
  * All $T_{\min} \le 30\text{m}$, required display media available, zero inventory deficits.
  * **Result**: **VIABLE**.

**Surviving Candidate Pool**:
$$\mathcal{M}_{\text{viable}} = \{A, B, C, D, E\}$$

---

## 3. Stage 2: Dynamic Factor Evaluation & Gap-Bridged Friction

Scoring is computed using the **Coupled Multi-Criteria Scoring Function**:

$$\mathbf{Score}_{\text{bridged}}(m) = \Big( 35 \cdot M_{\text{eff}}(m) + 30 \cdot C(m) + 20 \cdot T(m) + 15 \cdot E(m) \Big) - \mathbf{\Omega}_{\text{friction}}(m, \vec{X})$$

### Classroom Crowding & Dilution Profile:
* Total students: $N = 28$.
* Students in oversized groups ($s = 6$): $N_{\text{oversized}} = 12\text{ students}$ ($G_5, G_6$).
* Excess student count: $\sum (s_i - 4) = (6 - 4) + (6 - 4) = 4\text{ excess students}$.
* Excess ratio: $\frac{4}{28} = \mathbf{0.143}$ ($14.3\%$).
* Oversized cohort fraction: $\frac{12}{28} = \mathbf{0.4286}$ ($42.9\%$).

---

### Step-by-Step Scoring for Candidate D: `GUIDED_WORKED_DUAL` (Gagné)

1. **Misconception Factor ($M$ — Weight 35)**:
   * Theoretical base: $M_{\text{base}} = 3.0$ (Addresses misconceptions via contrastive non-examples).
   * Apparatus dependency: $\theta_D = 0.1$ (Pencil and paper; no beaker/scale bottleneck).
   * Group dissonance dilution: $\eta_{\text{group}} = 1.0 - 0.1(0.143) = 0.986$.
   * Pacing adequacy: $\text{Slack} = 45 - 25 = 20\text{m} \ge 10\text{m} \implies \tau_{\text{speed}} = 1.0$.
   * Effective score: $M_{\text{eff}}(D) = 3.0 \times 0.986 \times 1.0 = \mathbf{2.96}$.
   * **Points Earned**: $35 \times 2.96 = \mathbf{103.6\text{ points}}$.

2. **Cognitive Scaffolding Factor ($C$ — Weight 30)**:
   * $\text{support\_need} = (ICL \ge 4) \lor (\text{pace} == \text{NEEDS\_SUPPORT}) = \mathbf{TRUE}$.
   * Knowledge domain is `PROCEDURAL` with struggling learners $\implies C(D) = \mathbf{4.0}$.
   * **Points Earned**: $30 \times 4.0 = \mathbf{120.0\text{ points}}$.

3. **Temporal Slack Buffer ($T$ — Weight 20)**:
   * Base minimum: $T_{\min} = 25\text{m}$. Zero crowding friction inflation $\implies \text{Slack} = 45 - 25 = 20\text{m} \ge 10\text{m}$.
   * Buffer score: $T(D) = \mathbf{4.0}$.
   * **Points Earned**: $20 \times 4.0 = \mathbf{80.0\text{ points}}$.

4. **Cooperative Engagement Factor ($E$ — Weight 15)**:
   * Cooperative structure: Think-Pair-Share. Tables of 6 divide cleanly into 3 pairs with zero idle members $\implies E(D) = \mathbf{3.0}$.
   * **Points Earned**: $15 \times 3.0 = \mathbf{45.0\text{ points}}$.

5. **Coupling Friction Penalty ($\mathbf{\Omega}_{\text{friction}}$)**:
   * Apparatus dependency: $\Psi_{\text{apparatus}} = 0.0$ (No lab kits required).
   * $\mathbf{\Omega}_{\text{friction}}(D) = 80 \times 0.0 \times \frac{12}{28} = \mathbf{0.0\text{ points}}$.

$$\mathbf{Total \ Score}(D) = 103.6 + 120.0 + 80.0 + 45.0 - 0.0 = \mathbf{348.6\text{ points}} \quad (\mathbf{87.15\%})$$

---

### Step-by-Step Scoring for Candidate A: `FIVE_E_LAB_POE` (5E)

1. **Misconception Factor ($M$ — Weight 35)**:
   * Theoretical base: $M_{\text{base}} = 4.0$ (Inquiry POE directly confronts dissolving misconceptions).
   * Apparatus dependency: $\theta_A = 1.0$ (Strict 1-kit-per-table physical constraint).
   * Group dissonance dilution: $\eta_{\text{group}} = 1.0 - 1.0(0.143) = \mathbf{0.857}$ (Bystanders in groups of 6 fail to experience hands-on dissonance).
   * Pacing adequacy: $\text{Slack} = 45 - 35 = 10\text{m} \implies \tau_{\text{speed}} = 1.0$.
   * Effective score: $M_{\text{eff}}(A) = 4.0 \times 0.857 \times 1.0 = \mathbf{3.43}$.
   * **Points Earned**: $35 \times 3.43 = \mathbf{120.1\text{ points}}$.

2. **Cognitive Scaffolding Factor ($C$ — Weight 30)**:
   * $\text{support\_need} = 1$ and domain is `PROCEDURAL`.
   * Unguided discovery during multi-step math overloads working memory for the 2 struggling groups $\implies C(A) = \mathbf{2.0}$.
   * **Points Earned**: $30 \times 2.0 = \mathbf{60.0\text{ points}}$.

3. **Temporal Slack Buffer ($T$ — Weight 20)**:
   * Crowding friction expands lab handling and cleanup: $T_{\min}^{\text{eff}} = 35\text{m} + 5\text{m} = \mathbf{40\text{m}}$.
   * Dynamic Slack: $45\text{m} - 40\text{m} = 5\text{m}$ (Down from $10\text{m}$).
   * Since $5\text{m} \le \text{Slack} < 10\text{m}$, score drops from $4 \to 3$: $T(A) = \mathbf{3.0}$.
   * **Points Earned**: $20 \times 3.0 = \mathbf{60.0\text{ points}}$.

4. **Cooperative Engagement Factor ($E$ — Weight 15)**:
   * Base Numbered Heads Together $= 4.0$.
   * Crowding penalty: Passive bystanders in the two 6-person tables reduce active engagement to $E(A) = \mathbf{3.0}$.
   * **Points Earned**: $15 \times 3.0 = \mathbf{45.0\text{ points}}$.

5. **Coupling Friction Penalty ($\mathbf{\Omega}_{\text{friction}}$)**:
   * Apparatus dependency: $\Psi_{\text{apparatus}} = 1.0$ (Full physical apparatus bottleneck).
   * $\mathbf{\Omega}_{\text{friction}}(A) = 80 \times 1.0 \times \left( \frac{12}{28} \right) = \mathbf{34.3\text{ points}}$.

$$\mathbf{Total \ Score}(A) = 120.1 + 60.0 + 60.0 + 45.0 - 34.3 = \mathbf{250.8\text{ points}} \quad (\mathbf{62.70\%})$$

---

## 4. Final Leaderboard & Recommendation

| Rank | ID | Strategy Name | Framework | Misconception ($M$) | Scaffolding ($C$) | Time ($T$) | Engagement ($E$) | Friction ($\mathbf{\Omega}$) | Total Score ($/400$) | Utility ($/100$) | Role in Lesson |
|:---:|:---:|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|---|
| **🥇 1st** | **D** | **`GUIDED_WORKED_DUAL`** | **Gagné** | 103.6 | 120.0 | 80.0 | 45.0 | **$0.0$** | **348.6** | **87.2%** | **WINNER (Plan A Recommended)** |
| **🥈 2nd** | **B** | `FIVE_E_DEMO_POE` | 5E | 115.0 | 60.0 | 80.0 | 30.0 | **$-6.9$** | **278.1** | **69.5%** | **Plan B Fallback (If displays fail)** |
| **🥉 3rd** | **C** | `FIVE_E_SIM_POE` | 5E | 115.0 | 60.0 | 80.0 | 30.0 | **$-6.9$** | **278.1** | **69.5%** | Digital Alternate |
| **4th** | **A** | `FIVE_E_LAB_POE` | 5E | 120.1 | 60.0 | 60.0 | 45.0 | **$-34.3$** | **250.8** | **62.7%** | Demoted by Crowding Friction |
| **5th** | **E** | `EXPLICIT_RETRIEVAL` | Gagné | 70.0 | 90.0 | 80.0 | 45.0 | **$0.0$** | **285.0** | **71.3%** | Review Only |

### Why Strategy D Won Decisively:
* **Scaffolding Protection**: For procedural math ($C\%$), Strategy D earns **$120\text{ points}$ on scaffolding ($C=4$)**, while Strategy A earns only **$60\text{ points}$ ($C=2$)**.
* **Zero Crowding Friction**: Because Strategy D uses paper worksheets and dual coding diagrams, students in the 6-person tables work in seamless neighbor pairs ($3 \times 2 = 6$) with **$0\text{ points}$ lost to apparatus bottlenecks**, while Strategy A loses **$-34.3\text{ points}$** to equipment crowding and disengagement.

---

## 5. Discrete Student Partitioning for Winner (Strategy D)

Because **Strategy D** uses **Think-Pair-Share with Dual Coding**, the discrete solver partitions the 28 students into **14 neighbor pairs** across the desks:

* **Tables 1 to 4** (4 students each): Divided into $2\text{ pairs}$ per table ($2 \times 4 = 8\text{ pairs}$).
* **Tables 5 and 6** (6 students each): Divided into $3\text{ pairs}$ per table ($2 \times 3 = 6\text{ pairs}$).
* **Total**: Exactly **14 pairs**, zero isolated students, zero apparatus deficits.

### Exact 45-Minute Time Schedule (Hamilton Rebalanced):
1. **Engage (5m)**: Show real saline solution bottle; prompt prediction on solute mass.
2. **Guidance / Dual Coding (12m)**: Teacher models step-by-step $C\%$ formula with visual balance bar diagrams.
3. **Paired Practice (10m)**: 14 pairs solve faded worked examples (Tier 1 Support given to Tables 5 & 6).
4. **Independent Retrieval Check (10m)**: Individual exit calculation slip.
5. **Debrief & Feedback (8m)**: Resolve the misconception that adding water increases solute mass.

---

## 6. Generated JSON Recommendation Receipt (Committed to PostgreSQL)

```json
{
  "recommendation_id": "rec_20260910_8a1_dilution",
  "concept_id": "khtn8-solution-concentration",
  "class_id": "8A1",
  "primary_winner": {
    "strategy_id": "GUIDED_WORKED_DUAL",
    "framework": "GAGNE",
    "final_score": 348.6,
    "utility_percentage": 87.2,
    "why_it_won": "Procedural calculation with 2 struggling groups of 6 creates high cognitive load. Guided worked examples provide maximum scaffolding (C=4.0) with zero desk-crowding friction.",
    "grouping": {
      "mode": "THINK_PAIR_SHARE",
      "pair_count": 14,
      "roles": ["Calculator", "Checker"]
    }
  },
  "plan_b_fallback": {
    "strategy_id": "FIVE_E_DEMO_POE",
    "trigger": "BOARD_OR_PRINTED_HANDOUTS_UNAVAILABLE",
    "utility_percentage": 69.5,
    "grouping": "FRONT_DEMO_DESK_PAIRS"
  },
  "pruned_candidates": [
    {
      "strategy_id": "JIGSAW_TRANSFER",
      "reason": "TIME_MINIMUM_EXCEEDED (Period is 45m; Jigsaw requires 60m minimum)"
    }
  ]
}
```

