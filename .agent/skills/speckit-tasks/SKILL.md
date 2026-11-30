---
name: "speckit-tasks"
description: "Generate an actionable, dependency-ordered tasks.md for the feature based on available design artifacts."
compatibility: "Requires spec-kit project structure with .specify/ directory"
metadata:
  author: "github-spec-kit"
  source: "templates/commands/tasks.md"
---


## Project pipeline gates (mandatory)

This project extends Spec Kit with `docs/standards/authoring-pipeline.md` (one home per pipeline stage). Apply these with the steps below:

- **Back-edge promotion (`G-BACKEDGE-01`)**: a task or test that reveals a behavioral rule not present in `spec.md` MUST promote it to a fact + FR (or a reviewed N/A) with its failure case before the implementation task is accepted; never leave a behavioral rule only downstream. Use stable, append-only IDs (add `FR-064`; never renumber) and record superseded decision IDs plus affected clause/scenario/fixture/consumer IDs.
- **Obligation co-location**: every obligation maps `requirement × consumer × failure case`, with the failure case on the same generation surface.
- **Loop detector**: include an analyze task that runs `/speckit.analyze` (read-only) after tasks and after implement.
- **Agent Factory Wave Safety (Constitution Laws 12 & 14)**: every `[P]` task MUST declare explicit, disjoint repository-relative file-ownership paths and pass `.specify/scripts/bash/factory-gate.sh wave-plan --tasks <FEATURE_DIR>/tasks.md` with zero `file_overlap_warnings`.

## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty).

## Pre-Execution Checks

**Check for extension hooks (before tasks generation)**:
- Check if `.specify/extensions.yml` exists in the project root.
- If it exists, read it and look for entries under the `hooks.before_tasks` key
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

1. **Setup**: Run `.specify/scripts/bash/check-prerequisites.sh --json` from repo root and parse FEATURE_DIR and AVAILABLE_DOCS list. All paths must be absolute. For single quotes in args like "I'm Groot", use escape syntax: e.g 'I'\''m Groot' (or double-quote if possible: "I'm Groot").

2. **Load design documents**: Read from FEATURE_DIR:
   - **Required**: plan.md (tech stack, libraries, structure), spec.md (user stories with priorities)
   - **Optional**: data-model.md (entities), contracts/ (interface contracts), research.md (decisions), quickstart.md (test scenarios), consumer-research.md (consumer surfaces & UI controls)
   - **Factory Context**: Read `.specify/factory/feature-map.json` (if present) so file-ownership paths match actual repository modules.
   - Note: Not all projects have all documents. Generate tasks based on what's available.

3. **Execute task generation workflow**:
   - Load plan.md and extract tech stack, libraries, project structure
   - Load spec.md and extract user stories with their priorities (P1, P2, P3, etc.)
   - If data-model.md exists: Extract entities and map to user stories
   - If contracts/ exists: Map interface contracts to user stories
   - If research.md exists: Extract decisions for setup tasks
   - Generate tasks organized by user story (see Task Generation Rules below)
   - Assign explicit repository-relative file-ownership paths to every task, especially `[P]` parallel tasks (zero overlapping files across consecutive `[P]` tasks)
   - Generate dependency graph (`depends on T###`) showing user story and intra-phase completion order
   - Create parallel execution examples per user story
   - Validate task completeness (each user story has all needed tasks, independently testable)

4. **Generate tasks.md**: Use `.specify/templates/tasks-template.md` as structure, fill with:
   - Correct feature name from plan.md
   - Phase 1: Setup tasks (project initialization)
   - Phase 2: Foundational tasks (blocking prerequisites for all user stories)
   - Phase 3+: One phase per user story (in priority order from spec.md)
   - Each phase includes: story goal, independent test criteria, tests (if requested / constitutionally required), implementation tasks
   - Final Phase: Polish, independent verification (`/speckit-verify`), merge-train integration (`/speckit-merge`), & cross-cutting concerns
   - All tasks must follow the strict checklist format (see Task Generation Rules below)
   - Explicit repo-relative file-ownership paths for every `[P]` task
   - Dependencies section showing story completion order
   - Parallel execution examples per story
   - Implementation strategy section (MVP first, incremental delivery)

5. **Run Deterministic Wave Plan Validation**:
   - Immediately after writing `tasks.md`, execute:
     ```bash
     .specify/scripts/bash/factory-gate.sh wave-plan --tasks "$FEATURE_DIR/tasks.md"
     ```
   - If `file_overlap_warnings` is non-empty, fix the conflicting `[P]` markers (remove `[P]` or add explicit `(depends on T###)` / split files) and re-run `wave-plan` until `overlap_warnings=0`.

6. **Report**: Output path to generated tasks.md and summary:
   - Total task count
   - Task count per user story
   - Planned execution waves (sequential vs parallel waves from `factory-gate.sh wave-plan`) and confirmation that `file_overlap_warnings` is 0
   - Independent test criteria for each story
   - Suggested MVP scope (typically just User Story 1)
   - Format validation: Confirm ALL tasks follow the checklist format (checkbox, ID, labels, explicit file paths)

7. **Check for extension hooks**: After tasks.md is generated, check if `.specify/extensions.yml` exists in the project root.
   - If it exists, read it and look for entries under the `hooks.after_tasks` key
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

Context for task generation: $ARGUMENTS

The tasks.md should be immediately executable - each task must be specific enough that an LLM can complete it without additional context.

## Task Generation Rules

**CRITICAL**: Tasks MUST be organized by user story to enable independent implementation and testing.

**Tests**: Checks required by the project constitution and selected obligations are mandatory; include fail-first evaluator tasks before their corresponding implementation tasks.

### Checklist Format (REQUIRED)

Every task MUST strictly follow this format:

```text
- [ ] [TaskID] [P?] [Story?] Description with exact repo-relative file path(s) [(depends on T###)]
```

**Format Components**:

1. **Checkbox**: ALWAYS start with `- [ ]` (markdown checkbox)
2. **Task ID**: Sequential number (T001, T002, T003...) in execution order
3. **[P] marker**: Include ONLY if task is parallelizable in an isolated worktree:
   - MUST name exact repository-relative file paths (`src/...`, `tests/...`, `web/...`, `scripts/...`, `tools/...`, `docs/...`, `ml/...`, `.specify/...`) that the task exclusively owns.
   - MUST NOT share any file path with an adjacent `[P]` task in the same wave.
   - MUST NOT depend on any incomplete task inside the same parallel wave.
4. **[Story] label**: REQUIRED for user story phase tasks only
   - Format: [US1], [US2], [US3], etc. (maps to user stories from spec.md)
   - Setup phase: NO story label
   - Foundational phase: NO story label  
   - User Story phases: MUST have story label
   - Polish phase: NO story label
5. **Description**: Clear action with exact file path(s) and explicit `(depends on T###)` when ordering is required

**Examples**:

- ✅ CORRECT: `- [ ] T001 Create project structure in src/khtn/domain/ and tests/unit/`
- ✅ CORRECT: `- [ ] T005 [P] Implement authentication middleware in src/khtn/api/auth.py`
- ✅ CORRECT: `- [ ] T012 [P] [US1] Create User model in src/khtn/domain/user.py`
- ✅ CORRECT: `- [ ] T014 [US1] Implement UserService in src/khtn/application/user_service.py (depends on T012, T013)`
- ❌ WRONG: `- [ ] Create User model` (missing ID and Story label)
- ❌ WRONG: `T001 [US1] Create model` (missing checkbox)
- ❌ WRONG: `- [ ] [US1] Create User model` (missing Task ID)
- ❌ WRONG: `- [ ] T001 [P] [US1] Create model` (missing explicit file-ownership path for `[P]` worktree lease)
- ❌ WRONG: Two consecutive `[P]` tasks both editing `src/khtn/domain/user.py` (violates disjoint file ownership)

### Task Organization

1. **From User Stories (spec.md)** - PRIMARY ORGANIZATION:
   - Each user story (P1, P2, P3...) gets its own phase
   - Map all related components to their story:
     - Models needed for that story
     - Services needed for that story
     - Interfaces/UI needed for that story
     - Tests specific to that story (fail-first evaluators before implementation)
   - Mark story dependencies (most stories should be independent)

2. **From Contracts**:
   - Map each interface contract → to the user story it serves
   - Map each interface contract → contract test task [P] before implementation in that story's phase

3. **From Data Model**:
   - Map each entity to the user story(ies) that need it
   - If entity serves multiple stories: Put in earliest story or Setup phase
   - Relationships → service layer tasks in appropriate story phase

4. **From Setup/Infrastructure**:
   - Shared infrastructure → Setup phase (Phase 1)
   - Foundational/blocking tasks → Foundational phase (Phase 2)
   - Story-specific setup → within that story's phase

### Phase Structure

- **Phase 1**: Setup (project initialization)
- **Phase 2**: Foundational (blocking prerequisites - MUST complete before user stories)
- **Phase 3+**: User Stories in priority order (P1, P2, P3...)
  - Within each story: Tests → Models → Services → Endpoints → Integration
  - Each phase should be a complete, independently testable increment
- **Final Phase**: Polish, Independent Verification (`/speckit-verify`), Merge Train (`/speckit-merge`), & Cross-Cutting Concerns
