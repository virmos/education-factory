# 07. Adaptive Remediation & Learning Paths

## 1. Purpose and the closed loop

A diagnosis without a next action is a diagnosis that gets ignored. The remediation engine
converts a diagnostic hypothesis (`04 §7`) into the smallest intervention likely to repair
the gap, then measures whether it worked and adapts.

```
diagnosed gap → micro-lesson (explain) → adaptive drills (practice) → mastery re-check
      ▲                                                                        │
      └────────────────────── if still deficient, re-plan ─────────────────────┘
```

Two consumers share the engine:

- **Students** receive 5-minute targeted sprints and adaptive practice.
- **Teachers** receive a cohort intervention plan: how to spend the next 10 minutes of
  class, and how to group students.

The engine is **teacher-in-the-loop**: an intervention plan is a draft until a teacher
accepts or edits it (`07 §6.3`).

---

## 2. Micro-remediation content model

A remediation resource is a typed artifact bound to one knowledge component:

| Kind | Purpose | Content contract |
|---|---|---|
| `MICRO_LESSON` | Repair the concept | Contrast, worked example, one check |
| `DRILL` | Practice the procedure | Items with IRT parameters (`07 §3`) |
| `WORKED_EXAMPLE` | Model the reasoning | Faded scaffolding steps |

### 2.1 The 5-minute sprint structure

A sprint is assembled from the concept's resources under a time budget:

| Phase | Budget | Content |
|---|---:|---|
| Contrast | 1 min | The correct form versus the diagnosed misconception form |
| Worked example | 2 min | Scaffolding that fades with each step |
| Check drill | 2 min | 2–4 items selected by ZPD (`07 §4`) |

Structure is fixed; content is per concept. This makes the assembly deterministic and
auditable, while the items inside remain adaptive.

### 2.2 Generation and repair

Where no authored resource exists, a draft is synthesized by the LLM under constraints
$\mathcal{R}$:

| ID | Constraint |
|---|---|
| R1 | Address exactly one knowledge component |
| R2 | Explicitly name and confront the diagnosed misconception |
| R3 | Contain no medical, psychological, family, or motivational claim (`00 §1.3`) |
| R4 | All math compiles and all units are dimensionally consistent |
| R5 | The check drill's target answer is derivable from the worked example |
| R6 | Reading level appropriate to the grade band |

Synthesis uses the same generate–validate–repair loop as rubric synthesis (`01 §5.3`).
Resources are cached by `(knowledge_code, misconception_code, content_hash)`; identical
gaps reuse identical content, which both saves cost and makes efficacy measurement
comparable across students.

---

## 3. Ability estimation

IRT provides a continuous ability scale $\theta$ that the selection policy needs. BKT's
mastery probability is a per-component Bernoulli state; the engine maps and maintains both.

### 3.1 Item response models

The 3-parameter logistic (3PL) model for item $j$:

$$P_j(\theta) = c_j + \frac{1 - c_j}{1 + e^{-a_j(\theta - b_j)}}$$

where $a_j$ is discrimination, $b_j$ difficulty, and $c_j$ the guessing floor. The 2PL is
the special case $c_j = 0$ and is the default for constructed-response practice.

**Item information:**

$$I_j(\theta) = (1-c_j)\,a_j^2\,\frac{(P_j^*)^2\,(1-P_j^*)}{c_j + (1-c_j)P_j^*}, \qquad P_j^* = \frac{1}{1+e^{-a_j(\theta-b_j)}}$$

For the 2PL this reduces to the familiar $I_j(\theta) = a_j^2 P_j(\theta)(1-P_j(\theta))$.

### 3.2 Mapping BKT mastery to $\theta$

The engine calibrates a monotone mapping on the tenant's data by logistic regression of
observed response accuracy on BKT mastery, then reports $\theta$ in logits:

$$\theta \approx \beta_0 + \beta_1\,\operatorname{logit}(m)$$

The mapping is refit with the nightly batch (`04 §6.2`). Until it is fit, the engine uses
$\theta = \operatorname{logit}(m)$ directly and labels ability estimates `UNCALIBRATED`.

### 3.3 Estimating $\theta$ from responses

For a sequence of drill responses, with a standard normal prior, the **EAP** estimate is

$$\hat{\theta}_{\text{EAP}} = \frac{\int \theta\, \mathcal{L}(\theta)\,\phi(\theta)\,d\theta}{\int \mathcal{L}(\theta)\,\phi(\theta)\,d\theta}, \qquad \mathcal{L}(\theta) = \prod_j P_j(\theta)^{y_j}\big(1-P_j(\theta)\big)^{1-y_j}$$

computed by quadrature over $\theta \in [-4, 4]$ at $0.1$ spacing. The posterior standard
deviation gives the standard error, which is what the selection policy uses to know when
to stop asking questions:

$$\text{SE}(\hat\theta) \approx \frac{1}{\sqrt{\sum_j I_j(\hat\theta)}}$$

A helpful detail for a small system: EAP is chosen over MLE because it is finite for
all-correct or all-incorrect sequences, which are common with few items. MLE is not used
where it can diverge to $\pm\infty$.

---

## 4. ZPD item selection

### 4.1 Objective

The Zone of Proximal Development is operationalized as the success-probability band where
learning is fastest. Selection targets

$$p^* \in [0.60, 0.75], \qquad \text{default } p^* = 0.68$$

Two policies are supported, and the engine logs which was used:

**Policy A—closest-to-target (simple, robust):**

$$j^* = \arg\min_{j \in \mathcal{B}} \big|\hat{P}_j(\theta) - p^*\big|$$

**Policy B—information with a target penalty (preferred with calibrated items):**

$$j^* = \arg\max_{j \in \mathcal{B}} \Big[ I_j(\theta) - \lambda\,\big|\hat{P}_j(\theta) - p^*\big| \Big]$$

Policy B asks the item that most reduces uncertainty *and* stays in the productive band.
$\lambda$ is tuned so that difficulty fit dominates when the ability estimate is
uncertain, and information dominates when it is precise.

### 4.2 Constraints on $\mathcal{B}$

The candidate pool is filtered before either policy runs:

| Constraint | Rule |
|---|---|
| Concept relevance | Item maps to the deficient component ($q_{jk} > 0$) |
| No repetition | Item not seen by this student in the last $N=30$ days |
| Exposure cap | Item's administration count within the window $< \text{cap}$ (Sympson–Hetter style: administer with probability decreasing in exposure) |
| Content balance | At most 2 consecutive items of the same format |
| Difficulty guard | If $\text{SE}(\hat\theta) > 0.8$, restrict to $|b_j - \hat\theta| \le 1.0$ to avoid wild swings |
| Safety | Foreign-key-validated, active, published resources only |

If the pool is empty, the engine relaxes constraints in a fixed order (repetition, format
balance, difficulty guard) and records `RELAXED_POOL`, rather than dead-ending a student.

### 4.3 Cold start

With no responses, $\theta$ is the prior mean mapped from prerequisite mastery
(`04 §5.4`), and the first item is chosen to maximize information at the prior with a
difficulty floor, so a struggling student is not immediately discouraged. The engine
starts at $p^* \approx 0.75$ and narrows toward $0.68$ as the ability estimate stabilizes.

---

## 5. Spaced repetition and retention

Beyond a single sprint, mastery decays if not revisited (`04 §5.2`). The scheduler uses a
forgetting-curve model to choose review times.

### 5.1 Retrievability

With stability $S$ (days) and elapsed time $t$ (days), the FSRS-style retrievability is

$$R(t) = \left(1 + \frac{t}{9S}\right)^{-1}$$

An item is due when predicted retrievability at review falls to the desired retention
$R_d$ (default $0.90$). Solving for the interval:

$$t_{\text{next}} = 9S\left(\frac{1}{R_d} - 1\right) = 9S \cdot \frac{1 - R_d}{R_d}$$

At $R_d=0.90$, $t_{\text{next}} = S$; at $R_d=0.85$, $t_{\text{next}} \approx 1.6S$. Lower
desired retention lengthens intervals and trades recall for time.

### 5.2 Stability update

Stability grows with successful, effortful recall and shrinks for lapses. The update uses
the observed review outcome and the predicted retrievability at review:

$$S' = S \cdot \Big(1 + \alpha\,(1 - R(t_{\text{review}}))\Big) \ \text{on success}, \qquad
S' = \max\!\left(S_{\min},\ \beta\,S\right) \ \text{on lapse}$$

with $\alpha, \beta$ fit per component from the tenant's review history once enough data
exists. Until fit, the engine uses SM-2-style defaults and flags the schedule
`UNCALIBRATED`.

### 5.3 Scheduling policy

Review is **overdue-tolerant**: if a student misses a scheduled review, the interval is not
reset; the overdue amount is applied to the next interval. This matters in a school, where
a student may not touch the platform for a week.

---

## 6. Mastery stopping rules and intervention planning

### 6.1 When to stop drilling

A sprint ends when one of these is true:

1. **Mastered:** the posterior probability that mastery exceeds the threshold is high:
   $$\Pr\!\left[\,P(L) \ge \tau_m \mid Y_{1..n}\,\right] \ge \gamma = 0.95$$
2. **Evidence sufficient but not mastered:** $\text{SE}(\hat\theta) \le 0.4$ and $n \ge
   k_{\min} = 4$; the engine recommends a different approach rather than more of the same.
3. **Budget exhausted:** $n = k_{\max} = 12$; report a partial result and hand back to the
   teacher, never loop forever.

A sequential probability ratio test can substitute for rule 1 when only correct/incorrect
data exists. For hypotheses $p_0$ (not mastered) and $p_1$ (mastered):

$$\Lambda_n = \sum_{i=1}^n \log \frac{p_1^{y_i}(1-p_1)^{1-y_i}}{p_0^{y_i}(1-p_0)^{1-y_i}}$$

stop as mastered if $\Lambda_n \ge \log\frac{1-\beta}{\alpha}$, not mastered if
$\Lambda_n \le \log\frac{\beta}{1-\alpha}$. With $\alpha = \beta = 0.05$, $p_0 = 0.4$,
$p_1 = 0.85$, the test typically decides within 5–8 items.

### 6.2 Mastery resolution

When mastery is reached, the gap is marked `REPAIRED` for that component and the student is
invited back to the original item. The repaired state is **provisional** for a retention
interval; if the spaced-review step later fails, the gap reopens and the diagnosis is
recomputed. A single good drill session is not treated as durable mastery.

### 6.3 Cohort clustering

For a teacher with 30–45 students, the engine groups by gap profile. Let each student have
a deficit vector over the concepts relevant to a target:

$$\mathbf{d}_i = \big(\max(0, \tau_m - \hat{m}_{ik})\big)_{k \in K_{\text{relevant}}} \in [0,\tau_m]^{K}$$

The engine clusters with $k$-means on $\mathbf{d}_i$ (Euclidean), choosing $k$ in
$[2,4]$ by maximizing the silhouette score, and then labels each cluster by its dominant
deficient concept. Cluster labels are descriptive, not evaluative.

**Privacy and dignity guardrails:**

- No cluster is shown to the teacher if it contains fewer than 5 students (k-anonymity);
  small clusters are merged or suppressed.
- Clusters are named by the instructional need ("needs fraction review"), never by an
  ability label ("low group").
- A student's cluster membership is educational data and is subject to the same access and
  retention rules as the underlying mastery (`08 §5`).

### 6.4 Intervention plan generation

The teacher-facing plan is assembled from a template with fixed slots and only the
evidence-backed content is filled by generation:

```
Core diagnosis: {n} of {N} students failed {target} with the shared prerequisite
{root_concept}. {blocked} students share this blocker.
Warm-up (5 min): {contrast_activity}
Guided practice (5 min): {scaffolded_worksheet}
Grouping: {cluster_actions}
```

Generation constraints mirror `07 §2.2` R3: no ability labels, no medical or motivational
claims, and every quantitative claim MUST trace to a query over the diagnostic tables. The
plan is a draft the teacher edits or accepts; acceptance is logged and feeds efficacy
measurement.

---

## 7. Efficacy measurement

The engine is only useful if it improves outcomes. Measurement is designed in, not added
later.

### 7.1 Design

- **Stepped-wedge or cluster-randomized** assignment where a school permits it: classes
  roll into remediation over successive weeks, so every class eventually receives it while
  comparison windows exist. This avoids withholding remediation from students.
- **Within-subject** pre/post: mastery before the sprint versus at the retention check,
  with the understanding that time alone can move mastery (a confound that the stepped
  wedge controls).

### 7.2 Metrics

| Metric | Definition | Target |
|---|---|---|
| Mastery gain | $\Delta = \hat{m}_{\text{post}} - \hat{m}_{\text{pre}}$ | $> 0$ and greater than comparison |
| Effect size | Cohen's $d = (\bar{\Delta}_t - \bar{\Delta}_c)/s_p$ | $\ge 0.3$ small, $\ge 0.6$ promising |
| Retention | Mastery at scheduled review | $\ge 0.75$ of repaired gaps hold |
| Time-to-repair | Median sprint minutes to mastery | $\le 8$ min median |
| Frustration guardrail | Rapid wrong submissions per sprint | no increase vs baseline |
| Teacher acceptance | Draft plans accepted with no edit | $\ge 0.5$ (calibration input) |

A model or content change is promoted only if the guardrails do not regress, even when the
headline metric improves.

### 7.3 Attribution caution

Gains are reported with confidence intervals and the assignment design. The UI MUST NOT
attribute a gain to a specific model without a controlled comparison; doing so is the
remediation analog of the causal overreach prohibited in `04 §1`.

---

## 8. Failure modes and degradation

| Failure | Behavior |
|---|---|
| Item pool empty | Relax constraints in fixed order; if still empty, assign the concept's micro-lesson and stop |
| Ability estimate unstable | Restrict difficulty band; prefer worked examples over new drills |
| LLM synthesis unavailable | Serve cached or authored resources; never block a student on generation |
| Spaced-review data missing | Fall back to SM-2 defaults, flagged `UNCALIBRATED` |
| Cluster too small | Suppress and merge, preserving k-anonymity |
| Plan generation fails constraints | Escalate to the teacher with the raw diagnostic, no plan |

---

## 9. Observability

| Metric | Purpose |
|---|---|
| `remediation_sprint_started_total` | Adoption |
| `sprint_items_to_mastery` | Efficiency of selection |
| `mastery_gain_histogram` | Efficacy |
| `retention_pass_rate` | Durability of repaired gaps |
| `zpd_target_miss_ratio` | Selection policy calibration |
| `pool_relaxation_total` | Content coverage gaps |
| `cluster_suppression_total` | Privacy guardrail activity |
| `plan_accept_without_edit_ratio` | Generation quality |

---

## 10. Verification

| Claim | Method | Target |
|---|---|---|
| Ability recovery | Simulated responses with known $\theta$ | EAP error $\le 0.1$ logits at 10 items |
| ZPD selection | Simulation of item response | $\ge 80\%$ administered items fall in $[0.60,0.75]$ success band |
| Cold-start safety | New-student simulation | No first item with $P(\text{correct}) < 0.5$ |
| Stopping rules | Sequence simulation | Stop within $[k_{\min}, k_{\max}]$; false-mastery $\le 5\%$ |
| Spaced repetition | Historical review replay | Predicted vs observed retention calibration ECE $\le 0.05$ |
| Cohort clustering | Planted cluster structure | Silhouette-optimal $k$ recovers planted groups |
| k-anonymity | Small synthetic cluster | Suppressed, never shown |
| Efficacy | Stepped-wedge pilot | Effect size CI excludes zero before scale-up |
| Plan constraints | Adversarial generation prompts | 0 plans with prohibited claims; all numbers traceable to a query |
