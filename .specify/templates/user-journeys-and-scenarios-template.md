# User Journeys and Scenarios: [FEATURE NAME] (Feature [NNN])

**Feature**: `[NNN-short-name]`
**Status**: Normative Specification Document
**Related Documents**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [contracts/interfaces.md](contracts/interfaces.md), [acceptance-contract.md](acceptance-contract.md), [enforcement-ledger.json](enforcement-ledger.json)

---

## 1. Executive Summary & Core Rules

[State 3-5 numbered invariants derived from `spec.md`. Each invariant must be
user-observable and must cite its requirement IDs. Do not introduce a rule that
is not in `spec.md`; if you find one, promote it to `spec.md` first.]

1. [Invariant 1 — requirement IDs]
2. [Invariant 2 — requirement IDs]
3. [Invariant 3 — requirement IDs]

---

## 2. Master Journey Map

[Group the scenarios (`S01`..) and any technical edge scenarios (`R1`..) into
3-6 primary user journeys. Include a mermaid flowchart and a summary table.]

```mermaid
flowchart LR
  J1[Journey 1: [theme]] --> S1[S01-S0N]
  J2[Journey 2: [theme]] --> S2[S0N-S0M]
```

| Journey | Theme | Scenarios | Primary Invariants |
|---|---|---|---|
| **Journey 1** | [theme] | `S01`, `S02` | [invariant] |
| **Journey 2** | [theme] | `S03`, `S04` | [invariant] |

[Record the canonical fixture (config values, IDs, cell coordinates) so every
scenario's numbers are reproducible.]

---

## 3. Detailed Journey & Scenario Breakdown

### Journey 1: [theme]

#### Scenario S01: [short title]
* **Actor & Context**: [who, where]
* **Target [Entity]**: [named entity + identifier]
* **Pre-conditions**: [exact state]
* **Action**: [the user action]
* **System Execution**:
  1. [ordered step]
  2. [ordered step]
* **Expected Outcome**: [exact observable values]
* **Negative Control**: [the nearest wrong behaviour that must fail]

[Repeat for every scenario. Fail-first scenarios must say so explicitly; a
preservation scenario must name the existing behaviour it guards.]

---

## 4. Requirement to Scenario & Consumer Traceability Matrix

| Scenario | Primary Requirement | Supporting Requirements | Consumers Covered | Negative Controls |
|---|---|---|---|---|
| **S01** | `FR-001` | `D-001` | `[consumer]` | [control] |

[Every requirement in `spec.md` must appear here or be recorded as a reviewed
exclusion.]

---

## 5. Verification & Acceptance Guidance

[Exact commands and evidence rules. Compare parsed values, never file existence;
record seed, config, input digest and output digest with every observation. A
pass on one consumer family does not close another.]

[State explicitly that no step has been executed and no result is claimed until
a receipt exists.]
