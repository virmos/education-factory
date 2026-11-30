# Classroom Evaluation: 4 Groups of 4 and 2 Groups of 6 ($N = 28$)

**Document Identifier**: `EVAL-PRE-4x4-2x6-V2`  
**Reference Specification**: [`docs/pedagogical-recommendation-algorithm.md`](file:///home/ubuntu/Documents/education/docs/pedagogical-recommendation-algorithm.md)  
**Configuration**: Total $N = 28$ students partitioned into:
* **4 Groups of 4 students** ($G_1, G_2, G_3, G_4 = 16\text{ students}$) — **High-Scoring Groups**
* **2 Groups of 6 students** ($G_5, G_6 = 12\text{ students}$) — **Low-Scoring Groups**

---

## 1. Class Composition & Structural Calculations

### 1.1 Headcount Totals
* Students in 4-person groups: $4 \times 4 = 16\text{ students}$
* Students in 6-person groups: $2 \times 6 = 12\text{ students}$
* **Total Headcount ($N$)**: $16 + 12 = \mathbf{28\text{ students}}$
* **Total Groups ($k$)**: $4 + 2 = \mathbf{6\text{ groups}}$

### 1.2 Role Allocation Matrix: Size 4 vs. Size 6

The engine defines 4 standard functional roles. In this 6-group setup, roles must be adapted so students in the 6-person groups do not become disengaged spectators:

| Role Category | 4-Student Groups ($G_1$ to $G_4$) | 6-Student Groups ($G_5, G_6$) — Subdivided Roles |
|---|---|---|
| **Leadership** | 1 Leader (Coordination & Timekeeper) | 1 Team Leader (Overall Coordinator & Timekeeper) |
| **Documentation** | 1 Scribe (Data recorder) | **2 Scribes**: Scribe A (Raw measurements) + Scribe B (Calculation & grapher) |
| **Apparatus / Tech** | 1 Technician (Safe equipment operation) | **2 Technicians**: Technician A (Primary operator) + Technician B (Safety & materials manager) |
| **Communication** | 1 Speaker (Presents group findings) | 1 Speaker (Presents group findings & defends conclusions) |
| **Total Active Roles** | **4 / 4 students active** | **6 / 6 students active (Zero idle students)** |

---

## 2. Macro PRE Strategy Utility Scoring ($\mathbf{Score} = 35M + 30C + 20T + 15E$)

Because 4 groups are scoring high and 2 groups of 6 are scoring low, the classroom context is registered as:
* `learner_variance` = `HIGH_VARIANCE_WIDE_GAP`
* `support_need` = $1$

### 2.1 Variable Values for $N = 28$ High-Variance Classroom

1. **Misconception Factor ($M$, Weight = 35)**:
   For an empirical natural science topic (e.g. Chemical Solutions):
   * $M(A) = 4, \ M(B) = 4, \ M(C) = 4$ (Predict-Observe-Explain cycle)
   * $M(D) = 3$ (Worked Example contrastive analysis)
   * $M(E) = 2, \ M(F) = 2$ (Retrieval / Jigsaw)

2. **Cognitive Scaffolding Factor ($C$, Weight = 30)**:
   Because $\text{support\_need} = 1$ (due to the 2 low-performing groups of 6):
   * $C(D) = 4$ (Guided worked examples provide heavy scaffolding)
   * $C(E) = 3$ (Direct instruction + retrieval checks)
   * $C(A) = 2, \ C(B) = 2, \ C(C) = 2$ (Open inquiry drops because struggling groups lack structure)
   * $C(F) = 1$ (Jigsaw penalized)

3. **Time Buffer Slack Factor ($T$, Weight = 20)**:
   For a standard 45-minute lesson ($T_{\text{period}} = 45$):
   * Strategy D ($T_{\min} = 25\text{m}$, Slack = $20\text{m} \ge 10\text{m}$): $T = 4$
   * Strategy A ($T_{\min} = 35\text{m}$, Slack = $10\text{m} \ge 10\text{m}$): $T = 4$
   * Strategy B ($T_{\min} = 30\text{m}$, Slack = $15\text{m} \ge 10\text{m}$): $T = 4$
   * Strategy E ($T_{\min} = 24\text{m}$, Slack = $21\text{m} \ge 10\text{m}$): $T = 4$
   * Strategy F ($T_{\min} = 60\text{m} > 45\text{m}$): Pruned

4. **Cooperative Engagement Factor ($E$, Weight = 15)**:
   * Strategy A (Numbered Heads Together): $E = 4$
   * Strategy D (Think-Pair-Share with dual coding): $E = 3$
   * Strategy E (Solo retrieval $\to$ neighbor TPS): $E = 3$
   * Strategy B, C (Front demo / simulation TPS): $E = 2$

### 2.2 Exact Integer Score Calculations

#### Candidate D (`GUIDED_WORKED_DUAL`):
$$\mathbf{Score}(D) = 35(3) + 30(4) + 20(4) + 15(3) = 105 + 120 + 80 + 45 = \mathbf{350} \implies \mathbf{87.5\%}$$

#### Candidate A (`FIVE_E_LAB_POE`):
$$\mathbf{Score}(A) = 35(4) + 30(2) + 20(4) + 15(4) = 140 + 60 + 80 + 60 = \mathbf{340} \implies \mathbf{85.0\%}$$

#### Candidate B (`FIVE_E_DEMO_POE`):
$$\mathbf{Score}(B) = 35(4) + 30(2) + 20(4) + 15(2) = 140 + 60 + 80 + 30 = \mathbf{310} \implies \mathbf{77.5\%}$$

#### Candidate E (`EXPLICIT_RETRIEVAL`):
$$\mathbf{Score}(E) = 35(2) + 30(3) + 20(4) + 15(3) = 70 + 90 + 80 + 45 = \mathbf{285} \implies \mathbf{71.25\%}$$

**Strategy Outcome:** Strategy D ranks #1 ($350/400$) because its scaffolding protects the 2 low-performing groups of 6, while Strategy A ranks #2 ($340/400$) as the inquiry alternative.

---

## 3. Micro Student Evaluation: Concrete Calculations for the 6 Groups

How do you calculate grades when Groups 1–4 are scoring high and Groups 5–6 are scoring low?

### Model 1: Composite Individual-Accountability Scoring (50 / 30 / 20)

To prevent students in Groups 1–4 from getting a free ride and prevent capable students in Groups 5–6 from being dragged down:

$$\text{Final Score} = 0.50 \times \text{Individual Exit Slip} + 0.30 \times \text{Group Product} + 0.20 \times \text{Role Performance}$$

#### Concrete Numeric Calculation Example:

| Group ID | Size | Student | Ind. Quiz ($/10$) | Group Product ($/10$) | Role Score ($/10$) | Weighted Final Score ($/10$) |
|:---:|:---:|---|:---:|:---:|:---:|:---:|
| **$G_1$ (High)** | 4 | Student 1 (Leader) | $10.0$ | $9.0$ | $10.0$ | $5.0 + 2.7 + 2.0 = \mathbf{9.7}$ |
| **$G_1$ (High)** | 4 | Student 2 (Scribe) | $9.0$ | $9.0$ | $10.0$ | $4.5 + 2.7 + 2.0 = \mathbf{9.2}$ |
| **$G_1$ (High)** | 4 | Student 3 (Tech) | $9.0$ | $9.0$ | $10.0$ | $4.5 + 2.7 + 2.0 = \mathbf{9.2}$ |
| **$G_1$ (High)** | 4 | Student 4 (Speaker - passive) | $6.0$ | $9.0$ | $7.0$ | $3.0 + 2.7 + 1.4 = \mathbf{7.1}$ |
| **$G_5$ (Low)** | 6 | Student 17 (Leader - hard worker) | $8.0$ | $5.5$ | $10.0$ | $4.0 + 1.65 + 2.0 = \mathbf{7.65}$ |
| **$G_5$ (Low)** | 6 | Student 18 (Scribe A) | $5.0$ | $5.5$ | $8.0$ | $2.5 + 1.65 + 1.6 = \mathbf{5.75}$ |
| **$G_5$ (Low)** | 6 | Student 19 (Scribe B - off-task) | $3.0$ | $5.5$ | $5.0$ | $1.5 + 1.65 + 1.0 = \mathbf{4.15}$ |
| **$G_5$ (Low)** | 6 | Student 20 (Tech A) | $5.0$ | $5.5$ | $8.0$ | $2.5 + 1.65 + 1.6 = \mathbf{5.75}$ |
| **$G_5$ (Low)** | 6 | Student 21 (Tech B - off-task) | $4.0$ | $5.5$ | $6.0$ | $2.0 + 1.65 + 1.2 = \mathbf{4.85}$ |
| **$G_5$ (Low)** | 6 | Student 22 (Speaker) | $6.0$ | $5.5$ | $8.0$ | $3.0 + 1.65 + 1.6 = \mathbf{6.25}$ |

**Key Demonstration:**
* In Group 1 (high), Student 4 didn't understand the material and gets a fair $7.1$, rather than an undeserved $9.0$.
* In Group 5 (low), Student 17 worked hard, achieved an $8.0$ on their quiz, and earns a respectable $7.65$, rather than being pulled down to a failing grade by the group average.

---

### Model 2: Kagan STAD Growth Point Calculations

If the lower scores of Groups 5 and 6 reflect lower prior academic baselines, use **Student Teams-Achievement Divisions (STAD)** growth scoring:

$$\text{Team Score} = \frac{1}{|G|} \sum_{s \in G} \text{GrowthPoints}(s)$$

#### Scoring Table:
* Quiz $\ge$ Baseline $+ 2$ points (or perfect score $10/10$): **10 pts**
* Quiz $\ge$ Baseline: **8 pts**
* Quiz in $[\text{Baseline} - 1, \text{Baseline})$: **5 pts**
* Quiz $<$ Baseline $- 1$: **2 pts**

#### Calculation Comparison Between High Group ($G_1$) and Low Group ($G_5$):

**Group 1 ($G_1$, 4 Students — High Baseline):**
* Student 1: Baseline = $9.0$, Current Quiz = $10.0$ ($+1.0$) $\implies$ **8 pts**
* Student 2: Baseline = $8.5$, Current Quiz = $9.0$ ($+0.5$) $\implies$ **8 pts**
* Student 3: Baseline = $8.5$, Current Quiz = $9.0$ ($+0.5$) $\implies$ **8 pts**
* Student 4: Baseline = $8.0$, Current Quiz = $6.0$ ($-2.0$) $\implies$ **2 pts**
* **Group 1 Team Score**: $\frac{8 + 8 + 8 + 2}{4} = \frac{26}{4} = \mathbf{6.5\text{ Growth Points}}$

**Group 5 ($G_5$, 6 Students — Low Baseline):**
* Student 17: Baseline = $5.0$, Current Quiz = $8.0$ ($+3.0$) $\implies$ **10 pts**
* Student 18: Baseline = $3.5$, Current Quiz = $5.0$ ($+1.5$) $\implies$ **8 pts**
* Student 19: Baseline = $3.0$, Current Quiz = $3.0$ ($0.0$) $\implies$ **8 pts**
* Student 20: Baseline = $3.5$, Current Quiz = $5.0$ ($+1.5$) $\implies$ **8 pts**
* Student 21: Baseline = $3.0$, Current Quiz = $4.0$ ($+1.0$) $\implies$ **8 pts**
* Student 22: Baseline = $4.0$, Current Quiz = $6.0$ ($+2.0$) $\implies$ **10 pts**
* **Group 5 Team Score**: $\frac{10 + 8 + 8 + 8 + 8 + 10}{6} = \frac{52}{6} = \mathbf{8.67\text{ Growth Points}}$

**Outcome:** Group 5 wins the class growth award ($8.67$ vs $6.5$) because their members demonstrated greater individual progress relative to their starting point, keeping struggling students motivated.

---

### Model 3: 3-Tier Differentiated Rubric Scoring (CV 5512)

Give different task tiers tailored to the readiness of the groups:

* **Groups 1–4 (4-Student Groups): Tier 2 Core + Tier 3 Extension**
  * Objective: Multi-step calculation, error analysis, edge cases.
  * Task: Solve standard problem ($6\text{ pts}$) + extension challenge ($4\text{ pts}$).
  * High-scoring groups earn their $9–10$ by solving advanced extension items.
* **Groups 5–6 (6-Student Groups): Tier 1 Support + Tier 2 Core**
  * Objective: Foundational understanding, guided calculation, formula matching.
  * Task: Guided scaffolded questions ($6\text{ pts}$) + standard core check ($4\text{ pts}$).
  * When struggling groups successfully master the guided tier, they can earn full credit ($10/10$) on their assigned rubric.

---

## 4. Equipment & Lab Kit Calculation for $N = 28$

If running a hands-on lab (`FIVE_E_LAB_POE`):

* **Standard Requirement**: 1 complete kit per table.
  * Groups 1 to 4: $4 \times 1\text{ kit} = 4\text{ kits}$ (4 students share 1 kit — ideal).
  * Groups 5 and 6: $2 \times 1\text{ kit} = 2\text{ kits}$ (6 students crowding around 1 kit).
* **Equipment Problem**: 6 students cannot physically use 1 lab kit simultaneously. 2 students handle apparatus; the other 4 disengage.
* **Calculation Fix**:
  * If the lab has **8 kits available**, supply **2 kits** to each 6-person group:
    * Group 5: 2 kits (split into Sub-team 5A with 3 students, Sub-team 5B with 3 students).
    * Group 6: 2 kits (split into Sub-team 6A with 3 students, Sub-team 6B with 3 students).
  * Total kits consumed = $4 + 2 + 2 = \mathbf{8\text{ kits}}$.
  * This completely resolves the crowding and inactivity that caused the low scores.

---

## 5. Summary Recommendation for the Teacher

1. **For Today's Grading**: Use the **50 / 30 / 20 Composite Model** so diligent students in the 6-person groups are not unfairly punished and free-riders in the 4-person groups are held accountable.
2. **For Motivation**: Use **STAD Growth Scoring** to reward the 2 lower groups for individual improvement.
3. **For Strategy Choice**: Let the system select **Strategy D (`GUIDED_WORKED_DUAL`)** at $350/400$, because guided problem solving with explicit scaffolding prevents the 2 large groups from failing.
4. **For Next Lesson**: Partition the 28 students into **7 groups of 4** ($7 \times 4 = 28$). This permanently eliminates the 6-student tables that produced the low scores in the first place.
