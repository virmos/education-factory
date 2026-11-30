# Deterministic Pedagogical Optimization Walkthrough

**Document Identifier**: `WALKTHROUGH-PRE-INPUT-EVAL-V1`  
**Reference Specification**: [`docs/pedagogical-recommendation-algorithm.md`](file:///home/ubuntu/Documents/education/docs/pedagogical-recommendation-algorithm.md)  
**System**: Autonomous Pedagogical & Grouping Recommendation Engine (PRE)  
**Target Curriculum**: Lower Secondary Natural Sciences (KHTN 8, CT GDPT 2018)  

---

## Step 1: Declare the Complete Input Vector ($\vec{X}$)

The engine takes three vectors of conditions: $\vec{X} = (\mathcal{K}, \mathcal{C}, \mathcal{E})$.

### 1. Content Conditions ($\mathcal{K}$ — *"What We Are Teaching"*)
* **Lesson Topic:** *Pha chế dung dịch & Tính nồng độ phần trăm (KHTN 8, Chapter 2)*
* **Knowledge Domain:** `PROCEDURAL` (Calculating $C\% = \frac{m_{\text{ct}}}{m_{\text{dd}}} \times 100\%$ and lab dilution steps)
* **Empirical Status:** $\text{empirical} = 1$ (Physical salt dissolving and solution dilution)
* **Misconception Severity:** $M_{\text{sev}} = \text{HIGH}$ (Common belief: adding water increases solute mass; confusing solvent mass with solution mass)
* **Intrinsic Cognitive Load:** $ICL = 4$ (High element interactivity: 4 simultaneous variables to track)

### 2. Classroom Conditions ($\mathcal{C}$ — *"How the Class is Built"*)
* **Headcount:** $N = 28\text{ students}$
* **Grouping Layout:** $4\text{ groups of 4}$ and $2\text{ groups of 6}$ ($k = 6\text{ groups}$)
* **Readiness Gap:** $4\text{ groups}$ are advanced/fast; $2\text{ groups of 6}$ are struggling
* **Learner Variance:** `HIGH_VARIANCE_WIDE_GAP`
* **Declared Class Pace:** `NEEDS_SUPPORT`
* **Period Duration:** $T = 45\text{ minutes}$

### 3. Environmental & Equipment Conditions ($\mathcal{E}$ — *"Logistics"*)
* **Equipment Tier:** `FULL_LAB_KITS` ($8\text{ complete beakers/scales available}$)
* **Presentation Media:** Projector = $1$, Chalkboard = $1$, Internet = $1$, Printed Handouts = $1$
* **Furniture:** Movable desks

---

## Step 2: Algorithm 1 — Hard Pruning Gate (Eliminate Impossible Options)

Before calculating any scores, the system filters out strategies that physically cannot work:

* **Strategy F (`JIGSAW_TRANSFER`):**  
  Requires minimum time $T_{\min} = 60\text{m}$. Since the period is $T = 45\text{m}$, $60 > 45 \implies$ **PRUNED IMMEDIATELY** (Eliminated).
* **Strategies A, B, C, D, E:**  
  All have $T_{\min} \le 35\text{m}$ and have their required equipment available $\implies$ **SURVIVE TO SCORING**.

**Viable candidates pool:** $\mathcal{M}_{\text{viable}} = \{A, B, C, D, E\}$.

---

## Step 3: Algorithm 2 — Utility Scoring Execution

**Formula:**
$$\mathbf{Score}(m) = 35 \cdot M(m) + 30 \cdot C(m) + 20 \cdot T(m) + 15 \cdot E(m)$$

### Factor Evaluation Based on Our Inputs:

* **Misconception Factor ($M$, Weight = 35):**  
  Since $\text{empirical} = 1$ and $M_{\text{sev}} = \text{HIGH}$:
  * Strategies A, B, C (POE Cycle): $M = 4$
  * Strategy D (Worked Example Non-Examples): $M = 3$
  * Strategy E (Explicit Recall): $M = 2$

* **Cognitive Scaffolding Factor ($C$, Weight = 30):**  
  Check support trigger:
  $$\text{support\_need} = (ICL \ge 4) \lor (\text{pace} == \text{NEEDS\_SUPPORT}) \lor (\text{variance} == \text{HIGH\_VARIANCE}) = 1$$
  Because $\text{support\_need} = 1$ and the domain is `PROCEDURAL`:
  * **Strategy D (`GUIDED_WORKED_DUAL`):** $C = 4$ *(Essential step-by-step models)*
  * **Strategy E (`EXPLICIT_RETRIEVAL`):** $C = 3$ *(Direct instruction check)*
  * **Strategies A, B, C (5E Inquiry):** $C = 2$ *(Penalized because open inquiry leaves the 2 struggling groups lost)*

* **Time Buffer Slack Factor ($T$, Weight = 20):**  
  $$\text{Slack}(m) = 45\text{m} - T_{\min}(m)$$
  * Strategy D ($45 - 25 = 20\text{m} \ge 10\text{m}$): $T = 4$
  * Strategy A ($45 - 35 = 10\text{m} \ge 10\text{m}$): $T = 4$
  * Strategy B ($45 - 30 = 15\text{m} \ge 10\text{m}$): $T = 4$
  * Strategy C ($45 - 30 = 15\text{m} \ge 10\text{m}$): $T = 4$
  * Strategy E ($45 - 24 = 21\text{m} \ge 10\text{m}$): $T = 4$

* **Cooperative Engagement Factor ($E$, Weight = 15):**
  * Strategy A (Numbered Heads Together in teams): $E = 4$
  * Strategy D (Think-Pair-Share with dual coding): $E = 3$
  * Strategy E (Solo $\to$ Neighbor TPS): $E = 3$
  * Strategies B, C (Demo / Sim TPS): $E = 2$

---

## Step 4: Calculate the Exact Integer Scores

### 1. Candidate D (`GUIDED_WORKED_DUAL`):
$$\mathbf{Score}(D) = 35(3) + 30(4) + 20(4) + 15(3)$$
$$\mathbf{Score}(D) = 105 + 120 + 80 + 45 = \mathbf{350\text{ points}} \quad (\mathbf{87.5\%})$$

### 2. Candidate A (`FIVE_E_LAB_POE`):
$$\mathbf{Score}(A) = 35(4) + 30(2) + 20(4) + 15(4)$$
$$\mathbf{Score}(A) = 140 + 60 + 80 + 60 = \mathbf{340\text{ points}} \quad (\mathbf{85.0\%})$$

### 3. Candidate B (`FIVE_E_DEMO_POE`):
$$\mathbf{Score}(B) = 35(4) + 30(2) + 20(4) + 15(2)$$
$$\mathbf{Score}(B) = 140 + 60 + 80 + 30 = \mathbf{310\text{ points}} \quad (\mathbf{77.5\%})$$

### 4. Candidate C (`FIVE_E_SIM_POE`):
$$\mathbf{Score}(C) = 35(4) + 30(2) + 20(4) + 15(2)$$
$$\mathbf{Score}(C) = 140 + 60 + 80 + 30 = \mathbf{310\text{ points}} \quad (\mathbf{77.5\%})$$

### 5. Candidate E (`EXPLICIT_RETRIEVAL`):
$$\mathbf{Score}(E) = 35(2) + 30(3) + 20(4) + 15(3)$$
$$\mathbf{Score}(E) = 70 + 90 + 80 + 45 = \mathbf{285\text{ points}} \quad (\mathbf{71.25\%})$$

---

## Step 5: Final Leaderboard & Recommendation

| Rank | Candidate ID | Strategy Name | Framework | Total Score ($/400$) | Utility ($/100$) | Role in Lesson |
|:---:|:---:|---|---|:---:|:---:|---|
| **🥇 1st** | **D** | **`GUIDED_WORKED_DUAL`** | **Gagné** | **350** | **87.5%** | **WINNER (Plan A Recommended)** |
| **🥈 2nd** | **A** | `FIVE_E_LAB_POE` | 5E | 340 | 85.0% | Close Alternate (If extra TA available) |
| **🥉 3rd** | **B** | `FIVE_E_DEMO_POE` | 5E | 310 | 77.5% | Plan B Fallback (If student kits break) |
| **4th** | **C** | `FIVE_E_SIM_POE` | 5E | 310 | 77.5% | Digital Alternative |
| **5th** | **E** | `EXPLICIT_RETRIEVAL` | Gagné | 285 | 71.25% | Review Only |

### Why Strategy D Won:
Even though Strategy A (Lab) is better at confronting misconceptions ($140$ vs $105$), **Strategy D wins by $+10\text{ points}$ overall** because of your classroom reality:
* The procedural nature of the content ($ICL = 4$) and the **2 low-performing groups of 6** create an urgent need for scaffolding.
* Strategy D earns **$120\text{ points}$ on scaffolding ($C = 4$)**, compared to only **$60\text{ points}$ for Strategy A ($C = 2$)**.
* The **$+60\text{ point}$ scaffolding advantage** completely overcomes the $-35\text{ point}$ misconception difference.

---

## Proof: What If the Content & Class Conditions Changed?

To prove that the algorithm truly responds to what we are teaching:

1. Suppose we change the topic from **Calculations (Procedural)** to **Chemical Reactions (Conceptual)**, and the class is **Homogeneous** ($\text{support\_need} = 0$).
2. Then Strategy A's scaffolding score jumps to $C = 4$ ($120\text{ points}$).
3. **Strategy A's New Score:**
   $$\mathbf{Score}(A) = 35(4) + 30(4) + 20(4) + 15(4) = 140 + 120 + 80 + 60 = \mathbf{400\text{ pts}} \implies \mathbf{100\%}$$

In that scenario, **Strategy A (5E Lab) wins decisively with a perfect 100% score**.

The engine dynamically balances **Content ($\mathcal{K}$)**, **Classroom Gaps ($\mathcal{C}$)**, and **Logistics ($\mathcal{E}$)** to pick the exact right pedagogical strategy every time.
