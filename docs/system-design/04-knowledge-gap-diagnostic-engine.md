# 04. Knowledge Gap Diagnostic Engine & Prerequisite Backtracking

## 1. Mission and epistemic stance

The engine answers two questions:

1. **What is the student's mastery state** over the curriculum's knowledge components?
2. **Which unmastered foundational prerequisite** best explains a failure on a target
   component?

It does **not** assert causality. A prerequisite edge in the curriculum graph encodes a
pedagogical dependency: "to learn $v$ one is expected to have learned $u$." Observing
that a student is deficient on both $u$ and $v$ is consistent with $u$ blocking $v$, but
also with a third cause (absence, reading difficulty, a bad item, a bad day). The engine
therefore emits a **hypothesis with a confidence and a backward chain of evidence**, and
an explicit `INSUFFICIENT_EVIDENCE` state when the data cannot separate candidates
(`04 §7`, `08 §6`).

---

## 2. The Curriculum Knowledge Graph

### 2.1 Structure

$$\mathcal{G} = (\mathcal{V}, \mathcal{E}, w)$$

- $\mathcal{V} = \{k_1, \dots, k_K\}$: knowledge components. Each node $k$ carries
  `code`, `domain`, `grade_level`, `cognitive_type` $\in$ {factual, conceptual,
  procedural, metacognitive}, and a content-version tag.
- $\mathcal{E} \subseteq \mathcal{V} \times \mathcal{V}$: directed prerequisite edges.
  $(u,v) \in \mathcal{E}$ means "$u$ is a prerequisite of $v$."
- $w: \mathcal{E} \to (0, 1]$: edge strength (how hard the dependency is), defaulting
  to 1.0.

The graph is a **DAG**: no directed cycle exists.

### 2.2 Invariants

| ID | Invariant | Enforcement |
|---|---|---|
| I1 | Acyclic | Reject an insert $(u,v)$ if $v \rightsquigarrow u$ already exists (reachability check in the same transaction) |
| I2 | No self-loop | `CHECK (parent <> child)` |
| I3 | Grade monotonicity (soft) | A prerequisite's grade SHOULD be $\le$ the dependent's; violations are flagged in review, not blocked (cross-grade prerequisites are legitimate) |
| I4 | Path length bounded | Longest path $< 32$; alert if exceeded (likely a modeling error) |
| I5 | Every referenced node is active | FK + status check |

I3 is deliberately soft: a Grade 6 concept can be a prerequisite for a Grade 8 concept
(that is the whole point of backtracking), but a Grade 8 concept should not be authored as
a prerequisite for a Grade 6 one except in remedial sequences.

### 2.3 Curriculum versioning

Curriculum content changes between school years. A prerequisite graph is therefore
**versioned**; a diagnostic report records the graph version it was computed against, so
an old report remains explainable after the graph is revised. Revisions that delete an
edge do not delete historical reports.

### 2.4 Example subgraph

```mermaid
flowchart BT
    M_FRAC["MATH6.ARITH.FRACTIONS<br/>fraction mul/div"] --> M_RATIO["MATH7.ALG.PROPORTION<br/>ratios"]
    M_UNIT["MATH6.MEASURE.UNITS<br/>unit conversion"] --> C_CONC["KHTN8.CHEM.SOLUTION_CONC<br/>molarity"]
    M_RATIO --> C_MOL["KHTN8.CHEM.MOLE<br/>the mole"]
    C_ATOM["KHTN8.CHEM.ATOMS<br/>atomic mass"] --> C_MOL
    C_MOL --> C_STOICH["KHTN8.CHEM.STOICHIOMETRY<br/>mass relations"]
    C_EQ["KHTN8.CHEM.EQUATION_BALANCING<br/>conservation of mass"] --> C_STOICH
    C_MOL --> C_CONC
```

---

## 3. The Q-matrix

The Q-matrix links items to the knowledge components they require.

$$\mathbf{Q} = [q_{jk}] \in [0,1]^{J \times K}$$

In this design $q_{jk}$ is a **weight** rather than a strict 0/1 indicator, because items
often require a primary component plus supporting ones. It is populated from
`question_knowledge_mappings.q_weight` (`05 §5`) and is treated as fixed during mastery
estimation.

$$q_{jk} = 0 \Rightarrow \text{item } j \text{ does not require } k$$

### 3.1 Identifiability conditions

Cognitive diagnostic models are not identifiable from arbitrary data. The engine requires:

1. **Completeness:** every component is measured by at least $n_{\min} = 3$ items in the
   current assessment or its lifetime history.
2. **Q-matrix distinctness:** no two components have identical column patterns across the
   item pool (otherwise their mastery states are exchangeable).
3. **Sample size:** per-assessment DINA fitting requires $N \ge 200$ attempts; below that,
   the engine falls back to BKT per component (`04 §5`) with a prior.
4. **Monotonicity:** item response probability is non-decreasing in mastery of required
   components.

When conditions 1–2 fail, the diagnostic falls back to a **graph-only** analysis
(deficiency propagation) and labels the report `LOW_POWER`.

---

## 4. Cognitive diagnostic modeling

Let $\alpha_i \in [0,1]^K$ be student $i$'s mastery vector, where $\alpha_{ik}$ is the
probability of mastery of component $k$. Two conjunctive/compensatory models are used;
selection is per item type.

### 4.1 DINA (conjunctive)

A correct response requires mastery of **all** required components. The ideal response is

$$\eta_{ij} = \prod_{k=1}^{K} \alpha_{ik}^{\,q_{jk}}$$

With slip $s_j = P(Y_{ij}=0 \mid \eta_{ij}=1)$ and guess $g_j = P(Y_{ij}=1 \mid \eta_{ij}=0)$:

$$P(Y_{ij}=1 \mid \alpha_i) = g_j^{\,1-\eta_{ij}}\,(1-s_j)^{\,\eta_{ij}}$$

### 4.2 DINO (compensatory)

Mastery of **any** required component suffices:

$$\nu_{ij} = 1 - \prod_{k=1}^{K} (1-\alpha_{ik})^{\,q_{jk}}, \qquad P(Y_{ij}=1\mid\alpha_i) = g_j^{\,1-\nu_{ij}}(1-s_j)^{\,\nu_{ij}}$$

DINA is used for multi-step problems (where every step's concept is required); DINO for
recognition or single-cue items.

### 4.3 Parameter fitting by EM

Attributes are latent; fitting marginalizes over them. For a dichotomized response matrix
$Y$:

**E-step:** compute the posterior over attribute profiles
$\pi_{i a} = P(\alpha_i = a \mid Y_i)$, where $a \in \{0,1\}^K$ (or a reduced set of
reachable profiles implied by $\mathbf{Q}$). With a prior $\kappa_a$:

$$\pi_{i a} \propto \kappa_a \prod_j P(Y_{ij} \mid a)^{Y_{ij}}\big(1-P(Y_{ij}\mid a)\big)^{1-Y_{ij}}$$

**M-step:** with expected counts,

$$s_j = \frac{\sum_i \sum_a \pi_{i a}\,\eta_{ja}\,(1-Y_{ij})}{\sum_i \sum_a \pi_{i a}\,\eta_{ja}}, \qquad g_j = \frac{\sum_i \sum_a \pi_{i a}\,(1-\eta_{ja})\,Y_{ij}}{\sum_i \sum_a \pi_{i a}\,(1-\eta_{ja})}$$

**Regularization.** With small samples $s_j,g_j$ are weakly identified, so they are shrunk
toward priors:

$$\tilde{s}_j = \frac{n_j s_j + \lambda_s s_0}{n_j + \lambda_s}, \qquad \tilde{g}_j = \frac{n_j g_j + \lambda_g g_0}{n_j + \lambda_g}$$

with $s_0 = g_0 = 0.1$, $\lambda_s = \lambda_g = 5$, and hard caps
$s_j,g_j \in [0.02, 0.30]$. A slip or guess above 0.30 usually means the item or the
Q-mapping is wrong, which is surfaced as a content-quality alert, not absorbed silently.

**Convergence:** iterate until $\lvert \mathcal{L}^{(t+1)} - \mathcal{L}^{(t)}\rvert < 10^{-6}$
or 500 iterations. Multiple restarts guard against local optima; the best log-likelihood
wins.

**Mastery estimate:** $\hat{\alpha}_{ik} = \sum_{a: a_k=1} \pi_{i a}$.

---

## 5. Bayesian Knowledge Tracing

BKT tracks mastery over time per component, and is the fallback when DINA is not
identifiable.

### 5.1 Model

Each component $k$ has four parameters: prior mastery $P(L_0)$, transition (learning)
$P(T)$, slip $P(S)$, guess $P(G)$. The hidden state $L_t \in \{0,1\}$ evolves:

$$P(L_t = 1) = P(L_{t-1} = 1) + \big(1 - P(L_{t-1}=1)\big) P(T)$$

**Observation update** (posterior after observing $Y_t$). If correct:

$$P(L_t \mid Y_t=1) = \frac{P(L_t)\,(1-P(S))}{P(L_t)\,(1-P(S)) + (1-P(L_t))\,P(G)}$$

If incorrect:

$$P(L_t \mid Y_t=0) = \frac{P(L_t)\,P(S)}{P(L_t)\,P(S) + (1-P(L_t))\,(1-P(G))}$$

The order is: observe, update, then apply the transition for the next opportunity.

### 5.2 Forgetting

Mastery can decay. An optional forgetting parameter $P(F)$ applies after an idle interval
$\Delta t$:

$$P(L \leftarrow 0) = \big(1 - P(L)\big) + P(L)\cdot\big(1 - e^{-\Delta t / \tau_f}\big)$$

with time constant $\tau_f$ per component class (procedural skills decay faster than
factual ones). Forgetting is enabled only for components with enough longitudinal data to
estimate $P(F)$; otherwise it is off.

### 5.3 Parameter estimation

Parameters are fit by Baum–Welch (EM for HMMs) over each student-component response
sequence, with a hierarchical prior: a component's parameters are shrunk toward the
domain/grade mean, which stabilizes estimates for students with few observations.
Constraints:

$$P(T) \in [0.01, 0.5],\quad P(S) \in [0.02, 0.30],\quad P(G) \in [0.02, 0.30],\quad P(L_0) \in [0.05, 0.95]$$

### 5.4 Priors and cold start

For a student with no history on component $k$, the prior is

$$P(L_0) = \sigma\!\left(c_0 + c_1\,\overline{\text{mastery of prerequisites}} + c_2\,\text{grade\_offset}\right)$$

so prerequisites inform the prior even before the student is assessed. $c_0$ encodes a
conservative default (e.g. $P(L_0) \approx 0.35$), because assuming mastery without
evidence is the more costly error for remediation.

---

## 6. Mastery state and updates

### 6.1 Aggregation across models

When both DINA and BKT estimates exist, the reported mastery is a precision-weighted
average:

$$\hat{m}_k = \frac{\tau_{\text{DINA}}\hat{\alpha}_k + \tau_{\text{BKT}}\hat{m}^{BKT}_k}{\tau_{\text{DINA}} + \tau_{\text{BKT}}}$$

where precision $\tau$ is inverse posterior variance. The report records both components,
so disagreement between models is visible rather than hidden.

### 6.2 Incremental vs batch

- **Incremental:** each confirmed evaluation updates all affected components' BKT state
  ($O(K)$ for the item's mapped components), then recomputes the affected student's
  diagnostic report.
- **Batch:** a nightly job refits DINA parameters (slip/guess) and hierarchical priors,
  then recomputes mastery for students with new data. Batch never overwrites historical
  reports; it produces new ones with `recompute_reason`.

Both paths MUST be idempotent with respect to $(attempt, item, rubric\_version)$ so a
redelivered job cannot double-count an observation.

### 6.3 Observation weighting

An unconfirmed AI evaluation contributes at most $\rho = 0.5$ of a confirmed observation
in the likelihood; a teacher-confirmed evaluation contributes 1.0. This prevents a
miscalibrated model from steering remediation while still extracting signal.

---

## 7. Root-cause prerequisite backtracking

### 7.1 Problem statement

Given a failed target component $C_\text{target}$, find the set of deficient ancestors
that best explains the failure. Formally, let

$$D = \{\,u : \hat{m}_u < \tau_m\,\}, \qquad \tau_m = 0.70$$

be the deficient set. The **candidate root causes** are the *frontier* of $D$ with respect
to deficiency:

$$\text{Roots} = \{\,u \in D : \nexists\, p \in D \text{ with } p \rightsquigarrow u\,\}$$

That is, a deficient component whose own prerequisites are (as far as observed) mastered.
This is the minimal-explanation principle: stop descending when nothing below is broken.

### 7.2 Algorithm

```text
backtrack(target, mastery, DAG, thresholds):
    deficient = {}
    frontier  = []
    queue = [(target, 0)]
    visited = {}

    while queue not empty:
        (v, depth) = dequeue(queue)
        if v in visited: continue
        visited.add(v)
        if mastery(v) >= threshold: continue          # nothing to explain below
        deficient[v] = (mastery(v), depth)
        parents = DAG.predecessors(v)
        deficient_parents = [p for p in parents if mastery(p) < threshold]
        if deficient_parents is empty and depth > 0:
            frontier.append(v)
        for p in parents:
            enqueue(queue, (p, depth+1))

    return rank(frontier, deficient, DAG)
```

Complexity: $\Theta(V' + E')$ where $V', E'$ are the reachable deficient subgraph. With
$|\mathcal{V}|$ in the low thousands and bounded path length (I4), this is
microseconds-scale and runs inline.

### 7.3 Ranking

A frontier node is not equally strong as a cause. Rank by **blocking impact**:

$$\text{impact}(u) = \underbrace{\big(\tau_m - \hat{m}_u\big)}_{\text{deficit}} \cdot \underbrace{\sum_{c \in \text{desc}(u) \cap D} \frac{1}{1 + d(u,c)}}_{\text{weighted descendants}} \cdot \underbrace{\prod_{e \in \text{path}(u \to C_\text{target})} w_e}_{\text{dependency strength}}$$

where $d(u,c)$ is the shortest path length. This rewards nodes that are deeply deficient,
block many downstream components, and are strongly coupled to the failure. Ties are broken
by grade (prefer lower) and then by code, for reproducibility.

### 7.4 Search over explanations

Because a failure can have multiple independent causes, the algorithm also enumerates the
top-$k$ candidates ($k=3$ by default) and reports them as a ranked list, never as a single
certain cause. If two candidates are within a margin

$$\lvert \text{impact}(u_1) - \text{impact}(u_2) \rvert < 0.10 \cdot \text{impact}(u_1)$$

the report presents both and marks the diagnosis `AMBIGUOUS`.

### 7.5 Insufficient evidence

The report returns `INSUFFICIENT_EVIDENCE` when any of the following holds:

- the target component has fewer than $n_{\min}$ observations for the student;
- the posterior credible interval for every deficient node overlaps $\tau_m$ (i.e. we
  cannot even say the node is deficient);
- no frontier is found but the student still failed (suggesting a bad item or an
  unmodeled cause).

The engine MUST prefer this state over a confident-sounding but unsupported root cause.
Vague advice is a defect; false precision is a worse one.

---

## 8. Uncertainty and cohort aggregation

### 8.1 Reporting uncertainty

Each mastery estimate is reported as a posterior with a credible interval. With BKT
forward-backward, the variance of the Bernoulli state posterior is $p(1-p)$; the reported
interval is $\text{mean} \pm z_{0.9}\sqrt{p(1-p)/n_{\text{eff}}}$, where $n_{\text{eff}}$
counts effective observations (weighted by `04 §6.3`). An interval wider than 0.30 marks
the component `LOW_CONFIDENCE`.

### 8.2 Class gap matrix

For a cohort $\mathcal{C}$ the engine computes:

- cohort mastery $\bar{m}_k = \frac{1}{\lvert\mathcal{C}\rvert}\sum_i \hat{m}_{ik}$;
- at-risk count $\#\{i : \hat{m}_{ik} < \tau_m\}$;
- **blocking analysis**: for each deficient prerequisite $u$, the number of students for
  whom $u$ appears in the frontier of a failed target. This distinguishes a
  *class-wide foundational gap* from scattered individual slips.

The distinguishing signal for a teacher is not "48% failed stoichiometry" but "12 of the
16 failures share the same deficient prerequisite `MATH6.ARITH.FRACTIONS`." That is the
frontier count, and it is the primary column of the teacher dashboard.

### 8.3 Statistical guardrails

- A component with fewer than 10 students assessed is shown as `LOW_POWER` and excluded
  from class-level recommendations.
- Cohort averages MUST NOT be used to make claims about individuals (ecological fallacy);
  the UI presents them only as class-level instructional signals.

---

## 9. Operational concerns

| Concern | Handling |
|---|---|
| Model/parameter drift | Nightly refit; monitor slip/guess distributions per item; alert on out-of-range |
| Graph edits | Versioned; reports pin the graph version (`04 §2.3`) |
| Item retirement | Historical responses remain, so mastery history is unaffected |
| Q-matrix corrections | Trigger targeted recompute; outstanding reports marked `RECOMPUTED` |
| Compute budget | Incremental path is $O(K)$ per answer; batch is $O(NJ2^K)$ worst case, bounded by reachable profiles |
| Cold start | Prior from prerequisites (`04 §5.4`); abstain from strong claims until $n_{\min}$ |

The DINA E-step is exponential in $K$ if computed over all $2^K$ profiles. In practice the
**reachable profile set** implied by the Q-matrix is far smaller, and components are
estimated in blocks of $\le 12$ coupled components to bound cost.

---

## 10. Verification

| Claim | Method | Target |
|---|---|---|
| DAG invariants (I1–I5) | Property tests + adversarial inserts | 0 cycles; all violations rejected |
| DINA recovery | Simulated data with known $\alpha$, $s$, $g$ | Parameter RMSE $\le 0.05$; mastery AUC $\ge 0.85$ |
| BKT recovery | Simulated sequences | Parameter error within 10% |
| Top-1 root cause (QA-6) | Adjudicated real cases $(N \ge 200)$ | $\ge 0.75$ |
| Misconception precision/recall (QA-5) | Adjudicated answers with misconception labels $(N \ge 200)$ | precision $\ge 0.90$, recall $\ge 0.80$ |
| Ambiguity detection | Cases with two plausible roots | Both surfaced; not collapsed to one |
| Insufficient-evidence discipline | Sparse histories | 100% of under-powered cases flagged |
| Idempotency | Replay diagnostic jobs | No double counting in mastery |
| Cohort blocking analysis | Planted class-wide gap | Correct prerequisite identified as top blocker |
