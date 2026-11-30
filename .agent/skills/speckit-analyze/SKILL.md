---
name: "speckit-analyze"
description: "Perform a non-destructive cross-artifact consistency and quality analysis across spec.md, plan.md, and tasks.md after task generation."
compatibility: "Requires spec-kit project structure with .specify/ directory"
metadata:
  author: "github-spec-kit"
  source: "templates/commands/analyze.md"
---


## Project pipeline gates (mandatory)

This project extends Spec Kit with `docs/standards/authoring-pipeline.md` (one home per pipeline stage). In addition to the checks below, explicitly report each of these and rank them by severity:

- **Input contract (`G-INPUT-01`)**: `spec.md` has an "Input Contract" section with population/required-parent facts, units, temporal window, and a cause-based state dictionary; every state has a rendering + operator action and maps to an FR (or a reviewed N/A).
- **State mis-categorization**: any state (including `*_PENDING`/`*_MISSING`) that can be entered by both an applicable and a not-applicable member, or named after a user-visible effect rather than a cause.
- **Downstream-only behavioral rules (`G-BACKEDGE-01`)**: a behavioral rule present in `plan.md`/`data-model.md`/`contracts/`/`tasks.md` but absent from `spec.md`.
- **Stage-owner conflicts**: stage rules that do not match the single rule owner in `docs/standards/authoring-pipeline.md`.

## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty).

## Pre-Execution Checks

**Check for extension hooks (before analysis)**:
- Check if `.specify/extensions.yml` exists in the project root.
- If it exists, read it and look for entries under the `hooks.before_analyze` key
- If the YAML cannot be parsed or is invalid, skip hook checking silently and continue normally
- Filter out hooks where `enabled` is explicitly `false`. Treat hooks without an `enabled` field as enabled by default.
- For each remaining hook, do **not** attempt to interpret or evaluate hook `condition` expressions:
  - If the hook has no `condition` field, or it is null/empty, treat the hook as executable
  - If the hook defines a non-empty `condition`, skip the hook and leave condition evaluation to the HookExecutor implementation
- For each executable hook, output the following based on its `optional` flag:
  - **Optional hook** (`optional: true`):
    ```
    ## Extension Hooks

    **Optional Pre-Hook**: {extension}
    Command: `/{command}`
    Description: {description}

    Prompt: {prompt}
    To execute: `/{command}`
    ```
  - **Mandatory hook** (`optional: false`):
    ```
    ## Extension Hooks

    **Automatic Pre-Hook**: {extension}
    Executing: `/{command}`
    EXECUTE_COMMAND: {command}

    Wait for the result of the hook command before proceeding to the Goal.
    ```
- If no hooks are registered or `.specify/extensions.yml` does not exist, skip silently

## Goal

Identify inconsistencies, duplications, ambiguities, underspecified items, and Agent Factory multi-agent safety gaps across the three core artifacts (`spec.md`, `plan.md`, `tasks.md`) before implementation. This command MUST run only after `/speckit.tasks` has successfully produced a complete `tasks.md`.

## Operating Constraints

**STRICTLY READ-ONLY**: Do **not** modify any files. Output a structured analysis report. Offer an optional remediation plan (user must explicitly approve before any follow-up editing commands would be invoked manually).

**Constitution Authority**: The project constitution (`.specify/memory/constitution.md`) is **non-negotiable** within this analysis scope. Constitution conflicts are automatically CRITICAL and require adjustment of the spec, plan, or tasks—not dilution, reinterpretation, or silent ignoring of the principle. If a principle itself needs to change, that must occur in a separate, explicit constitution update outside `/speckit.analyze`.

## Execution Steps

### 1. Initialize Analysis Context

Run `.specify/scripts/bash/check-prerequisites.sh --json --require-tasks --include-tasks` once from repo root and parse JSON for FEATURE_DIR and AVAILABLE_DOCS. Derive absolute paths:

- SPEC = FEATURE_DIR/spec.md
- PLAN = FEATURE_DIR/plan.md
- TASKS = FEATURE_DIR/tasks.md

Abort with an error message if any required file is missing (instruct the user to run missing prerequisite command).
For single quotes in args like "I'm Groot", use escape syntax: e.g 'I'\''m Groot' (or double-quote if possible: "I'm Groot").

### 2. Load Artifacts (Progressive Disclosure)

Load only the minimal necessary context from each artifact:

**From spec.md:**
- Overview/Context
- Readiness State (`Draft` | `Implementation-Ready` | `Implemented-Unverified` | `Accepted`)
- Functional Requirements (`FR-###`)
- Edge & Reliability Requirements (`ER-###`, including frozen inputs, idempotent retries, durable receipts)
- Architectural & Domain Decisions (`D-###`)
- Failure Timelines Matrix (`TL-01` to `TL-06` or justified exclusion)
- Exact Constants & Response Contracts Inventory
- Success Criteria (`SC-###`)
- User Stories & Acceptance Scenarios
- Edge Cases (`EC-###`)

**From consumer-research.md (if present):**
- Mutated database fields
- Backend query paths and adapters
- Frontend interactive UI controls (search inputs, filter dropdowns, pickers)

**From plan.md:**
- Readiness State
- Architecture/stack choices
- Data Model references
- Phases, technical constraints, and Inverse Pyramid constraint placement
- Obligation Ledger (mandatory mapping of all clauses to task tuples)

**From contracts/ (if present):**
- Exact status codes (e.g. 400, 409, 410)
- Retention windows, headers, and schemas

**From tasks.md:**
- Readiness State
- Task IDs, descriptions, phase groupings, parallel markers [P], explicit file-ownership paths
- Disaggregated task definitions (job identity, receipts, outbox, watchdog, authorization, retention)
- Hard dependency declarations
- Obligation Traceability Ledger

**From constitution & Agent Factory state:**
- Load `.specify/memory/constitution.md` for principle validation (Principles 1–5 and Laws 1–15)
- Load `.specify/factory/rules.json` to inspect existing deterministic boundaries and custom ratchet rules

### 3. Build Semantic Models

Create internal representations (do not include raw artifacts in output):

- **Complete Clause Inventory**:
  For each clause, record a unique stable key:
  - Functional Requirements: `FR-###`
  - Edge & Reliability Requirements: `ER-###` (frozen inputs, idempotent retries, durable receipts, outbox dispatch)
  - Architectural & Domain Decisions: `D-###`
  - Implementation Contract Sections: e.g. `Contract-§12` (retention, transport metadata, race schedules)
  - Interactive UI Controls & Query Paths: from `consumer-research.md`
  - Failure Timelines: `TL-01` through `TL-06` (or documented justified exclusion)
  - Exact Constants: named constants, TTLs, status codes (410, 409, etc.), headers, error envelope schema
- **Strict Obligation Ledger Mapping (PROHIBIT KEYWORD ASSOCIATION)**:
  - Do NOT allow keyword association (e.g. a task description containing "recovery" or "export") to count as coverage.
  - Every obligation MUST map to an explicit 3-task chain in the Obligation Ledger:
    `Source Clause → Exact Scenario → Implementation Task ID → Evaluator Task ID (Fail-First Test) → Verification Task ID (Real Boundary Proof)`
  - Check that no obligation has `evaluator: null` or missing task IDs.
- **Readiness State & Dependency Model**:
  - Current declared state (`Draft`, `Implementation-Ready`, `Implemented-Unverified`, `Accepted`).
  - Task dependency graph: verify acceptance task depends on all child obligation tasks.
- **Constitution Rule Set**:
  - Extract Principles 1–5 and Laws 1–15 (including Multi-Agent Factory Governance Laws 12–15).

### 4. Detection Passes (Token-Efficient Analysis)

Focus on high-signal findings. Limit to 50 findings total; aggregate remainder in overflow summary.

#### A. Duplication Detection
- Identify near-duplicate requirements
- Mark lower-quality phrasing for consolidation

#### B. Ambiguity Detection
- Flag vague adjectives (fast, scalable, secure, intuitive, robust) lacking measurable criteria
- Flag unresolved placeholders (TODO, TKTK, ???, `<placeholder>`, etc.)

#### C. Underspecification
- Requirements with verbs but missing object or measurable outcome
- User stories missing acceptance criteria alignment
- Tasks referencing files or components not defined in spec/plan

#### D. Constitution Alignment
- Any requirement or plan element conflicting with a MUST principle or Laws 1–15
- Missing mandated sections (e.g. `consumer-research.md`, failure timelines, exact constants inventory)

#### E. Obligation Ledger & Task Coverage Gaps (NO KEYWORD ASSOCIATION)
- Any source clause (FR, ER, D, Contract §, Consumer) missing from the Obligation Ledger (CRITICAL)
- Tasks with no mapped requirement/story in the ledger
- Obligations with `evaluator: null` or lacking a fail-first test task (CRITICAL)
- Keyword-only task mapping without explicit task IDs in the ledger (HIGH)
- Interactive UI controls in `consumer-research.md` lacking explicit user story scenarios or tests (HIGH)

#### F. Task Disaggregation Failures
- Broad/monolithic tasks that hide failure boundaries (e.g., "Implement durable recovery" or "Build export pipeline") (HIGH)
- Asynchronous recovery mechanisms NOT disaggregated into discrete tasks:
  (1) Job identity & idempotency, (2) Atomic row receipts, (3) Transactional outbox intent, (4) Outbox dispatcher, (5) Watchdog / reconciler, (6) In-flight authorization re-check, (7) Status polling / readback, (8) Retention TTL & 410 expiry handling, (9) Distinct fail-first test tasks for each boundary.

#### G. Failure Timelines & Exact Constants Integrity
- Missing Failure Timelines matrix for asynchronous / distributed workflows (CRITICAL)
- Incomplete timeline row: missing observable outcome, retained state, recovery owner, deadline, or control (HIGH)
- Unresolved constants or missing Exact Constants inventory (HIGH)
- Constant or status code contradictions across `spec.md`, `contracts/`, `plan.md`, and code (e.g., 24h vs 72h retention, 200 with error vs 410 Gone, missing status envelopes) (CRITICAL)

#### H. Readiness State & Dependency Integrity
- Feature declared `Implementation-Ready` while unmapped obligations, null evaluators, or unresolved constants exist (CRITICAL)
- Acceptance task lacks explicit dependency on child obligation tasks (HIGH)
- Stale evidence: document edits performed after acceptance without evidence invalidation (HIGH)

#### I. Inconsistency
- Terminology drift (same concept named differently across files)
- Data entities referenced in plan but absent in spec (or vice versa)
- Task ordering contradictions (e.g., implementation before fail-first test task, integration before foundational setup)
- Conflicting requirements across artifacts

#### J. Parallel File-Ownership Conflict, Verifier Binding, and Prose-to-Lint Promotion Audit (Laws 12–15)
Run these strictly read-only Agent Factory diagnostics:
```bash
.specify/scripts/bash/factory-gate.sh wave-plan --tasks "$TASKS" --json
.specify/scripts/bash/factory-gate.sh feature-map --check --json
.specify/scripts/bash/factory-gate.sh ratchet test --json
```
Evaluate and report:
- **Parallel File-Ownership Conflicts (Law 14)**:
  - Any entry in `file_overlap_warnings` from `wave-plan` (two consecutive `[P]` tasks claiming the same file path) → **HIGH**
  - Any `[P]` task lacking explicit repository-relative `file_paths` (cannot acquire a valid worktree lease) → **HIGH**
- **Verifier Binding & Non-Self-Approval (Law 13)**:
  - Any workflow or acceptance task that allows an authoring agent to self-approve or bypass SHA-bound verification receipts (`factory-gate.sh verify`) → **CRITICAL**
  - Critical obligation verification tasks lacking an explicit independent verifier / `/speckit-verify` binding → **HIGH**
- **Prose-to-Lint Promotion Audit (Law 12)**:
  - Mechanical constraints stated only in prose across `spec.md`, `plan.md`, or `tasks.md` (e.g. forbidden cross-layer imports, banned API calls, hardcoded determinism literals such as `temperature=0.0`, banned debug helpers) that are NOT yet encoded in `.specify/factory/rules.json` → **MEDIUM** (escalate to **HIGH** if linked to a prior escape; recommend `/speckit-ratchet`)
- **Governance & Factory Hygiene (Laws 12 & 15)**:
  - Tasks targeting protected governance paths (`.specify/factory/rules.json`, `.specify/memory/constitution.md`, `tools/agent_factory/linters.py`, `verifier.py`, `merge_queue.py`, `pyproject.toml`) without an explicit governance/ratchet workflow → **HIGH**
  - Stale `.specify/factory/feature-map.json` or failing `ratchet test` self-checks → **HIGH**

### 5. Severity Assignment

Use this heuristic to prioritize findings:

- **CRITICAL**:
  - Violates constitution MUST or Laws 1–15
  - Missing source clause in Obligation Ledger (unmapped FR, ER, D, Contract §, or Consumer)
  - Missing fail-first evaluator task or `evaluator: null`
  - Missing failure timelines without justified exclusion
  - Exact constant / status code contradiction (e.g. 24h vs 72h retention, 200 vs 410 Gone)
  - Feature marked `Implementation-Ready` or `Accepted` while gates fail
  - Self-approval or bypass of SHA-bound independent verification receipts (Law 13)
- **HIGH**:
  - Broad/monolithic task not disaggregated into discrete obligations
  - Keyword-based task association used instead of explicit ledger binding
  - Unresolved constants or placeholders (TODO, TBD, ???)
  - Interactive UI control from `consumer-research.md` missing scenario or test
  - Acceptance task lacking hard dependency on child obligation tasks
  - Parallel `[P]` file-ownership overlap warning or missing file paths on `[P]` tasks (Pass J)
  - Unauthorized product task editing protected governance paths, stale Feature Map, or failing ratchet self-test (Pass J)
- **MEDIUM**:
  - Terminology drift across artifacts
  - Missing non-functional task coverage for secondary metrics
  - Underspecified edge case scenario
  - Mechanically checkable prose constraint ready for promotion to `.specify/factory/rules.json` via `/speckit-ratchet` (Pass J)
- **LOW**:
  - Style/wording improvements, minor formatting redundancy not affecting execution order

### 6. Produce Compact Analysis Report

Output a Markdown report (no file writes) with the following structure:

## Specification Analysis Report

| ID | Category | Severity | Location(s) | Summary | Recommendation |
|----|----------|----------|-------------|---------|----------------|
| A1 | Duplication | HIGH | spec.md:L120-134 | Two similar requirements ... | Merge phrasing; keep clearer version |

(Add one row per finding; generate stable IDs prefixed by category initial, e.g., `J1` for Pass J.)

**Obligation Ledger Traceability Table:**

| Obligation ID | Source Clause | Implementation Task ID | Evaluator Task ID (Test) | Verification Task ID (Proof) | Status |
|---|---|---|---|---|---|

**Constants & Response Contracts Integrity:**

| Parameter / Constant | Spec Value | Contract Value | Plan / Code Value | Status |
|---|---|---|---|---|

**Agent Factory Pass J Summary (Waves, Verifier Binding, Prose-to-Lint):**
- Planned waves count (`SEQUENTIAL` / `PARALLEL`) & `file_overlap_warnings` count
- Independent verifier binding status
- Feature Map freshness & ratchet self-test status
- Prose-to-lint promotion candidates

**Constitution & Authoring Laws Alignment:** (if any issues)

**Metrics:**

- Total Source Clauses (FR + ER + D + Contract § + Consumers)
- Total Obligations in Ledger
- Obligation Coverage % (clauses with complete 3-task chain)
- Disaggregated Tasks Count
- Unresolved Constants Count
- Wave File-Overlap Warnings Count
- Critical Issues Count

### 7. Provide Next Actions

At end of report, output a concise Next Actions block:
- If CRITICAL issues exist: Recommend resolving before `/speckit.implement`
- If only LOW/MEDIUM: User may proceed, but provide improvement suggestions
- Provide explicit command suggestions: e.g., "Run /speckit.specify with refinement", "Run /speckit.plan to update Obligation Ledger", "Run /speckit-ratchet to promote prose constraints into .specify/factory/rules.json", "Manually edit tasks.md to resolve `[P]` file-ownership overlaps"

### 8. Offer Remediation

Ask the user: "Would you like me to suggest concrete remediation edits for the top N issues?" (Do NOT apply them automatically.)

### 9. Check for extension hooks

After reporting, check if `.specify/extensions.yml` exists in the project root.
- If it exists, read it and look for entries under the `hooks.after_analyze` key
- If the YAML cannot be parsed or is invalid, skip hook checking silently and continue normally
- Filter out hooks where `enabled` is explicitly `false`. Treat hooks without an `enabled` field as enabled by default.
- For each remaining hook, do **not** attempt to interpret or evaluate hook `condition` expressions:
  - If the hook has no `condition` field, or it is null/empty, treat the hook as executable
  - If the hook defines a non-empty `condition`, skip the hook and leave condition evaluation to the HookExecutor implementation
- For each executable hook, output the following based on its `optional` flag:
  - **Optional hook** (`optional: true`):
    ```
    ## Extension Hooks

    **Optional Hook**: {extension}
    Command: `/{command}`
    Description: {description}

    Prompt: {prompt}
    To execute: `/{command}`
    ```
  - **Mandatory hook** (`optional: false`):
    ```
    ## Extension Hooks

    **Automatic Hook**: {extension}
    Executing: `/{command}`
    EXECUTE_COMMAND: {command}
    ```
- If no hooks are registered or `.specify/extensions.yml` does not exist, skip silently

## Operating Principles

### Context Efficiency

- **Minimal high-signal tokens**: Focus on actionable findings, not exhaustive documentation
- **Progressive disclosure**: Load artifacts incrementally; don't dump all content into analysis
- **Token-efficient output**: Limit findings table to 50 rows; summarize overflow
- **Deterministic results**: Rerunning without changes should produce consistent IDs and counts

### Analysis Guidelines

- **NEVER modify files** (this is read-only analysis)
- **NEVER hallucinate missing sections** (if absent, report them accurately)
- **Prioritize constitution violations** (these are always CRITICAL)
- **Use examples over exhaustive rules** (cite specific instances, not generic patterns)
- **Report zero issues gracefully** (emit success report with coverage statistics)

## Context

$ARGUMENTS
