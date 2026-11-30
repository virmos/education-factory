---
name: "speckit-plan"
description: "Execute the implementation planning workflow using the plan template to generate design artifacts."
compatibility: "Requires spec-kit project structure with .specify/ directory"
metadata:
  author: "github-spec-kit"
  source: "templates/commands/plan.md"
---


## Project pipeline gates (mandatory)

This project extends Spec Kit with `docs/standards/authoring-pipeline.md` (one home per pipeline stage). Apply these with the steps below:

- **Data model elaborates, never originates.** `data-model.md` and `contracts/` refine the `spec.md` "Input Contract"; they must not originate a rule. If Phase 1 surfaces a **behavioral** rule that is not in `spec.md` (e.g. a missing required parent, an out-of-scope/not-applicable state, a boundary), **STOP and promote it to a fact + FR (or a reviewed N/A) with its failure case before generating tasks** (`G-BACKEDGE-01`).
- **Input contract completeness (`G-INPUT-01`)**: if `spec.md` lacks the Input Contract section or a cause-based state dictionary, report it as a blocking gap rather than inventing the rule downstream.
- **Stable, append-only IDs**: add `FR-064`; never renumber an existing FR/fact/OB/CV. Record superseded decision IDs plus affected clause/scenario/fixture/consumer IDs.
- **Loop detector**: after planning, run `/speckit.analyze` (read-only) to detect spec↔plan inconsistencies.
- **Agent Factory Feature Map & Inverse Pyramid Placement (Constitution Law 12)**: consult `.specify/factory/feature-map.json` and `.specify/factory/rules.json` during planning so every architectural constraint is placed at the lowest deterministic enforcement tier (linter/AST rule > executable test > prose).

## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty).

## Pre-Execution Checks

**Check for extension hooks (before planning)**:
- Check if `.specify/extensions.yml` exists in the project root.
- If it exists, read it and look for entries under the `hooks.before_plan` key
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

    Wait for the result of the hook command before proceeding to the Outline.
    ```
- If no hooks are registered or `.specify/extensions.yml` does not exist, skip silently

## Outline

1. **Setup**: Run `.specify/scripts/bash/setup-plan.sh --json` from repo root and parse JSON for FEATURE_SPEC, IMPL_PLAN, SPECS_DIR, BRANCH. For single quotes in args like "I'm Groot", use escape syntax: e.g 'I'\''m Groot' (or double-quote if possible: "I'm Groot").

2. **Load context & Agent Factory Feature Map**:
   - Read FEATURE_SPEC and `.specify/memory/constitution.md` (including Principles 1–5 and Laws 1–15).
   - Verify or refresh the repository Feature Map before designing module boundaries:
     ```bash
     .specify/scripts/bash/factory-gate.sh feature-map --check || .specify/scripts/bash/factory-gate.sh feature-map
     ```
   - Read `.specify/factory/feature-map.json` to ground planned file paths, existing packages, and consumer modules in live repository layout.
   - Read `.specify/factory/rules.json` (`layer_boundaries`, `protected_governance_paths`, `anti_slop`, `custom_ratchet_rules`) so the design obeys all deterministic boundaries (`ARCH-001`..`ARCH-007`) and identifies constraints that belong in deterministic linters rather than prose.
   - Load IMPL_PLAN template (already copied).

3. **Execute plan workflow**: Follow the structure in IMPL_PLAN template to:
   - Fill Technical Context (mark unknowns as "NEEDS CLARIFICATION")
   - Fill Constitution Check section from constitution (evaluate against Laws 1–15, including Inverse Pyramid constraint placement, non-self-approval verification, isolated worktree file ownership, and anti-tamper governance paths)
   - Evaluate gates (ERROR if violations unjustified)
   - **Inverse Pyramid Constraint Placement (Law 12)**: For every architectural invariant, boundary rule, or recurring failure defense introduced by the feature, declare its enforcement tier in `plan.md`:
     1. **Tier 1 (Deterministic Lint / AST / Import Rule)**: Rules enforceable statically in `.specify/factory/rules.json` (layer import bans, banned calls/patterns, fixed determinism constants).
     2. **Tier 2 (Executable Fail-First Evaluator)**: Behavioral/runtime invariants verified by pytest, API, worker, DB, or browser tests.
     3. **Tier 3 (Prompt / Doc Prose — Last Resort)**: Only non-mechanical design guidance that cannot be encoded in Tier 1 or Tier 2.
   - Phase 0: Generate `consumer-research.md` (consumer surfaces & UI controls inventory, cross-referenced against `.specify/factory/feature-map.json`) and `research.md` (resolve all NEEDS CLARIFICATION)
   - Phase 1: Generate data-model.md, contracts/, quickstart.md
   - Phase 1: Update agent context by running the agent script
   - Re-evaluate Constitution Check post-design and verify planned module imports do not violate `.specify/factory/rules.json`

4. **Stop and report**: Command ends after Phase 2 planning. Report branch, IMPL_PLAN path, Feature Map freshness status, Inverse Pyramid constraint placement summary, and generated artifacts.

5. **Check for extension hooks**: After reporting, check if `.specify/extensions.yml` exists in the project root.
   - If it exists, read it and look for entries under the `hooks.after_plan` key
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

## Phases

### Phase 0: Outline & Research

1. **Inventory Consumers & Interactive User Controls (Law 2)** → `consumer-research.md`:
   - Copy `.specify/templates/consumer-research-template.md` to `SPECS_DIR/consumer-research.md`
   - Cross-check `.specify/factory/feature-map.json` to ensure no existing module or sibling consumer is overlooked
   - Inventory all mutated, created, or overridden entity attributes
   - Search the codebase (frontend routes/components AND backend views/services) for all surfaces that consume the entity
   - Explicitly list all interactive user controls bound to the entity: search inputs, filter dropdowns, sort headers, pickers, form buttons
   - Trace data transformations across boundaries and identify query/DB filtering gaps (e.g. SQL filter on overridden fields)
   - Identify negative control invariants (anti-IDOR task ownership, temporal isolation, cascade reset on null)

2. **Extract unknowns from Technical Context** above:
   - For each NEEDS CLARIFICATION → research task
   - For each dependency → best practices task
   - For each integration → patterns task

3. **Generate and dispatch research agents**:

   ```text
   For each unknown in Technical Context:
     Task: "Research {unknown} for {feature context}"
   For each technology choice:
     Task: "Find best practices for {tech} in {domain}"
   ```

4. **Consolidate findings** in `research.md` using format:
   - Decision: [what was chosen]
   - Rationale: [why chosen]
   - Alternatives considered: [what else evaluated]
   - Inverse Pyramid tier: [Tier 1 lint rule | Tier 2 fail-first test | Tier 3 prose]

**Output**: `consumer-research.md` (complete consumer & control inventory) and `research.md` with all NEEDS CLARIFICATION resolved

### Phase 1: Design & Contracts

**Prerequisites:** `consumer-research.md` and `research.md` complete

1. **Extract entities from feature spec** → `data-model.md`:
   - Entity name, fields, relationships
   - Validation rules from requirements
   - State transitions if applicable

2. **Define interface contracts** (if project has external interfaces) → `/contracts/`:
   - Identify what interfaces the project exposes to users or other systems
   - Document the contract format appropriate for the project type
   - Examples: public APIs for libraries, command schemas for CLI tools, endpoints for web services, grammars for parsers, UI contracts for applications
   - Skip if project is purely internal (build scripts, one-off tools, etc.)

3. **Agent context update**:
   - Run `.specify/scripts/bash/update-agent-context.sh agy`
   - These scripts detect which AI agent is in use
   - Update the appropriate agent-specific context file
   - Add only new technology from current plan
   - Preserve manual additions between markers

**Output**: data-model.md, /contracts/*, quickstart.md, agent-specific file

## Key rules

- Use absolute paths
- ERROR on gate failures, unresolved clarifications, or planned architectural layer violations against `.specify/factory/rules.json`
