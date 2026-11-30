# Curriculum Generation: Validation, Safety & Release Gates

A lesson plan or curriculum unit that is grammatically fluent but scientifically inaccurate or physically impossible is hazardous in a real school. 

To ensure safety and pedagogical rigor, this architecture implements a **6-Stage Independent Validation Pipeline** and a **Cryptographic Promotion Gate**.

```
                               THE 6-STAGE VALIDATION PIPELINE
                               
                        ┌────────────────────────────────────────┐
                        │   Synthesized Lesson / Curriculum Draft │
                        └───────────────────┬────────────────────┘
                                            │
                                            ▼
                        ┌────────────────────────────────────────┐
                        │ STAGE 1: TRANSPORT SCHEMA VALIDATION   │
                        │ • Strict JSON/Pydantic schema          │
                        │ • Reject NaN, Infinity, unknown fields │
                        └───────────────────┬────────────────────┘
                                            │ Pass
                                            ▼
                        ┌────────────────────────────────────────┐
                        │ STAGE 2: STRUCTURAL & TIMING INVARIANTS│
                        │ • sum(durations) == 45 (or 90)         │
                        │ • Seat conservation: sum(seats) == N   │
                        │ • Role assignments and phase order     │
                        └───────────────────┬────────────────────┘
                                            │ Pass
                                            ▼
                        ┌────────────────────────────────────────┐
                        │ STAGE 3: SOURCE INTEGRITY & HASHES     │
                        │ • Passage SHA-256 match canonical DB   │
                        │ • Verifiable book/edition locators     │
                        └───────────────────┬────────────────────┘
                                            │ Pass
                                            ▼
                        ┌────────────────────────────────────────┐
                        │ STAGE 4: SCIENTIFIC & SAFETY PARSERS   │
                        │ • Dimensional SI unit consistency     │
                        │ • Balanced chemical / physical balance │
                        │ • Compulsory lab safety caveats        │
                        └───────────────────┬────────────────────┘
                                            │ Pass
                                            ▼
                        ┌────────────────────────────────────────┐
                        │ STAGE 5: COGNITIVE DEMAND & RUBRIC     │
                        │ • 3-Tier differentiation validation    │
                        │ • No fake taxonomy label inflation     │
                        └───────────────────┬────────────────────┘
                                            │ Pass
                                            ▼
                        ┌────────────────────────────────────────┐
                        │ STAGE 6: INDEPENDENT HUMAN SIGNATURES  │
                        │ • Multi-signature cryptographic auth   │
                        │ • Author cannot self-approve           │
                        └───────────────────┬────────────────────┘
                                            │ Pass
                                            ▼
                        ┌────────────────────────────────────────┐
                        │   APPROVED & PUBLISHED LESSON REVISION  │
                        └────────────────────────────────────────┘
```

---

## 1. The 6-Stage Validation Pipeline

Every synthesized curriculum unit or lesson plan must pass through six discrete validation gates. A failure at any gate halts the pipeline immediately.

### Stage 1: Transport Schema & Type Invariants
- Enforces closed, strict schemas using Pydantic models (`PlanContent`).
- Rejects unexpected top-level fields, missing required keys, or type coercions.
- **Floating-Point & Number Guards**: Rejects `NaN`, `Infinity`, and stringified numbers in duration or point fields. autoritative points must be exact decimals or integer ticks.

### Stage 2: Structural, Timing, and Seat Invariants
- **Minute Conservation**: 
  $$\sum_{i \in \text{InClass}} d_i = 45\text{ minutes (or } 90\text{ minutes)}$$
- **Seat Conservation**: For class size $N$ and generated groups $G$:
  $$\sum_{g \in G} |g.\text{seats}| = N$$
  Every student seat from $1$ to $N$ must be uniquely allocated to a group. No student is left unassigned, and no phantom seats are created.
- **Role Assignment**: Groups of 4 must have 4 distinct roles (`Nhóm trưởng`, `Thư ký`, `Kỹ thuật`, `Phát ngôn`). Groups of 2 must have 2 distinct roles (`Người thực hiện`, `Người ghi chép`).

### Stage 3: Source Integrity & Cryptographic Hashing
- Every cited scientific claim must carry its canonical 64-character hex SHA-256 digest:
  $$\text{claim}.\text{sha256} = \text{SHA256}(\text{canonical\_bytes}(\text{claim}.\text{text}))$$
- Citation references must resolve to active, non-expired `source_records` in the official curriculum database. If a textbook passage has been revoked or updated, dependent drafts are rejected.

### Stage 4: Scientific Consistency, Units, and Safety
- **Physical Law Verification**: Quantitative examples must pass independent mathematical oracles (e.g., verifying that $D = \frac{m}{V}$ calculations balance with correct significant figures).
- **Dimensional Unit Consistency**: Units must be dimensionally compatible ($200\text{ cm}$ matches $2\text{ m}$; $200\text{ s}$ is a fatal dimension mismatch).
- **Mandatory Safety Caveats**: If an activity involves thermal sources, glassware, or chemical reagents, compulsory safety instructions (e.g., protective eyewear, no chemical tasting, hot surface precautions) must be present.

### Stage 5: Cognitive Demand & Differentiation Alignment
- Asserts that Tier 1 (Support), Tier 2 (Core), and Tier 3 (Extension) are all bound to the **same underlying scientific claim**.
- Verifies that Tier 1 includes explicit hints/scaffolds, while Tier 3 presents genuine transfer challenges.
- Detects and rejects superficial taxonomy buzzword inflation where identical tasks are given different Bloom labels.

### Stage 6: Independent Reviewer Authorization
- A curriculum packet or lesson cannot be marked `PUBLISHED` by software alone.
- **Two Independent Signatures Required**: Requires cryptographic review signatures from at least two independent, qualified educators.
- **Anti-Self-Approval**: The author of a lesson cannot be one of the approving reviewers.
- **Hash Binding**: Reviewer signatures bind the exact canonical SHA-256 hash of the content. Any subsequent byte modification invalidates approval.

---

## 2. Independent Activity Validator: Beyond Metadata Matching

A common vulnerability in AI generation is **metadata deception**: an LLM outputs JSON metadata stating `"equipment": "1 teacher demo kit"`, but in the actual prose instructions writes: *"Now, each student group should grab their individual glassware kit and begin the experiment."*

The system deploys an **Independent Activity Validator** that parses the actual free-form activity text:
1. It scans the narrative text for apparatus names, quantities, and grouping instructions.
2. It extracts executed apparatus totals directly from the activity descriptions.
3. It independently compares the derived execution totals against the `SelectedExecutionSpec`.
4. If metadata claims 1 demo kit but the instructions describe 8 student lab teams, the validator triggers an immediate fatal failure (`INVARIANT_MISMATCH`).

---

## 3. Bounded Non-Destructive Repair Loops

When an LLM provider generates a draft that fails validation, the system does not simply give up, nor does it loop indefinitely:

```
[ Validation Failure Encountered ]
               │
               ▼
┌──────────────────────────────────────────────┐
│ 1. Extract Targeted Error Diagnostics        │
│    e.g., "Activity 3: duration 12m != 9m"    │
└──────────────────────┬───────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────┐
│ 2. Single Bounded Repair Attempt             │
│    • Injects ONLY the rejected field error   │
│    • Retains original immutable Spec & claims│
│    • Temperature = 0.0, strict token limit   │
└──────────────────────┬───────────────────────┘
                       │
         ┌─────────────┴─────────────┐
         │                           │
         ▼ Pass                      ▼ Fail
┌───────────────────┐       ┌───────────────────────────────────┐
│ Commit Revision   │       │ Return 422 / NEEDS_REVIEW         │
│ to Database       │       │ Retain Existing Approved Parent   │
└───────────────────┘       └───────────────────────────────────┘
```

### Strict Repair Invariants:
1. **At Most One Repair**: The engine allows exactly **one** repair cycle per request to prevent cascading hallucinations or high API costs.
2. **Immutable Boundary**: The repair prompt can only re-phrase textual descriptions. It **cannot** alter physical inventory, curriculum standards, or pedagogical framework choices.
3. **Parent Protection**: If the repair fails, times out, or violates schema, the draft is marked `REJECTED_DRAFT`. The existing, previously approved revision remains active.

---

## 4. Production Promotion Gates (Why Recent Models Were Held Back)

The machine learning models that support curriculum retrieval are subject to strict release gates. In our production audits (`docs/implementation/production-ml-readiness-20260906.md`), newly fine-tuned models were evaluated and given a decisive **`NO-GO`** release decision.

### 4.1 Required Statistical Release Gates
To be deployed into live classrooms, a model candidate must simultaneously satisfy all five criteria:

| Metric | Required Threshold | Observed on Stress Cohort | Decision Status |
|---|:---:|:---:|:---:|
| **Raw Top-3 Retrieval Accuracy** | $\ge 90.0\%$ | $67.5\%$ | **FAIL** |
| **Calibrated Selective Top-1** | $\ge 85.0\%$ | $55.0\%$ | **FAIL** |
| **In-Scope Topic Coverage** | $\ge 70.0\%$ | $62.5\%$ | **FAIL** |
| **Out-of-Scope (OOS) False Suggestions** | $\le 5.0\%$ | $0.0\%$ (Gate passed) | **PASS** |
| **Paired Bootstrap 95% CI vs. Baseline** | Strictly Positive Gain | Overlapped baseline CI | **FAIL** |

### 4.2 Why the System Issued a NO-GO
While the candidate models scored over $92\%$ on synthetic training data, testing on realistic Vietnamese diacritic-free text revealed a significant performance drop (down to $40\%$ top-1). 

Because the production factory enforces cryptographic gate verification rather than relying on human optimism:
- The release decision was an automated **`NO-GO`**.
- The production registry refused to load the checkpoint.
- The system gracefully fell back to the verified, frozen baseline model.

This demonstrates the core strength of the architecture: **educational correctness is guarded by mathematical proofs, physical invariants, and strict statistical gates.**

