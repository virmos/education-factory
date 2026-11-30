---
name: "speckit-implement"
description: "Execute the implementation plan by processing and executing all tasks defined in tasks.md"
compatibility: "Requires spec-kit project structure with .specify/ directory"
metadata:
  author: "github-spec-kit"
  source: "templates/commands/implement.md"
---


## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty).

## Pre-Execution Checks

**Check for extension hooks (before implementation)**:
- Check if `.specify/extensions.yml` exists in the project root.
- If it exists, read it and look for entries under the `hooks.before_implement` key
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

1. Run `.specify/scripts/bash/check-prerequisites.sh --json --require-tasks --include-tasks` from repo root and parse FEATURE_DIR and AVAILABLE_DOCS list. All paths must be absolute. For single quotes in args like "I'm Groot", use escape syntax: e.g 'I'\''m Groot' (or double-quote if possible: "I'm Groot").

2. **Check checklists status** (if FEATURE_DIR/checklists/ exists):
   - Scan all checklist files in the checklists/ directory
   - For each checklist, count:
     - Total items: All lines matching `- [ ]` or `- [X]` or `- [x]`
     - Completed items: Lines matching `- [X]` or `- [x]`
     - Incomplete items: Lines matching `- [ ]`
   - Create a status table:

     ```text
     | Checklist | Total | Completed | Incomplete | Status |
     |-----------|-------|-----------|------------|--------|
     | ux.md     | 12    | 12        | 0          | ✓ PASS |
     | test.md   | 8     | 5         | 3          | ✗ FAIL |
     | security.md | 6   | 6         | 0          | ✓ PASS |
     ```

   - Calculate overall status:
     - **PASS**: All checklists have 0 incomplete items
     - **FAIL**: One or more checklists have incomplete items

   - **If any checklist is incomplete**:
     - Display the table with incomplete item counts
     - **STOP** and ask: "Some checklists are incomplete. Do you want to proceed with implementation anyway? (yes/no)"
     - Wait for user response before continuing
     - If user says "no" or "wait" or "stop", halt execution
     - If user says "yes" or "proceed" or "continue", proceed to step 3

   - **If all checklists are complete**:
     - Display the table showing all checklists passed
     - Automatically proceed to step 3

3. Load and analyze the implementation context:
   - **REQUIRED**: Read tasks.md for the complete task list and execution plan
   - **REQUIRED**: Read plan.md for tech stack, architecture, and file structure
   - **REQUIRED**: Read `.specify/factory/feature-map.json` and `.specify/factory/rules.json` (initialize/refresh via `.specify/scripts/bash/factory-gate.sh init` if missing or stale)
   - **IF EXISTS**: Read data-model.md for entities and relationships
   - **IF EXISTS**: Read contracts/ for API specifications and test requirements
   - **IF EXISTS**: Read research.md for technical decisions and constraints
   - **IF EXISTS**: Read quickstart.md for integration scenarios

4. **Project Setup Verification**:
   - **REQUIRED**: Create/verify ignore files based on actual project setup:

   **Detection & Creation Logic**:
   - Check if the following command succeeds to determine if the repository is a git repo (create/verify .gitignore if so):

     ```sh
     git rev-parse --git-dir 2>/dev/null
     ```

   - Check if Dockerfile* exists or Docker in plan.md → create/verify .dockerignore
   - Check if .eslintrc* exists → create/verify .eslintignore
   - Check if eslint.config.* exists → ensure the config's `ignores` entries cover required patterns
   - Check if .prettierrc* exists → create/verify .prettierignore
   - Check if .npmrc or package.json exists → create/verify .npmignore (if publishing)
   - Check if terraform files (*.tf) exist → create/verify .terraformignore
   - Check if .helmignore needed (helm charts present) → create/verify .helmignore

   **If ignore file already exists**: Verify it contains essential patterns, append missing critical patterns only
   **If ignore file missing**: Create with full pattern set for detected technology

   **Common Patterns by Technology** (from plan.md tech stack):
   - **Node.js/JavaScript/TypeScript**: `node_modules/`, `dist/`, `build/`, `*.log`, `.env*`
   - **Python**: `__pycache__/`, `*.pyc`, `.venv/`, `venv/`, `dist/`, `*.egg-info/`
   - **Java**: `target/`, `*.class`, `*.jar`, `.gradle/`, `build/`
   - **C#/.NET**: `bin/`, `obj/`, `*.user`, `*.suo`, `packages/`
   - **Go**: `*.exe`, `*.test`, `vendor/`, `*.out`
   - **Ruby**: `.bundle/`, `log/`, `tmp/`, `*.gem`, `vendor/bundle/`
   - **PHP**: `vendor/`, `*.log`, `*.cache`, `*.env`
   - **Rust**: `target/`, `debug/`, `release/`, `*.rs.bk`, `*.rlib`, `*.prof*`, `.idea/`, `*.log`, `.env*`
   - **Kotlin**: `build/`, `out/`, `.gradle/`, `.idea/`, `*.class`, `*.jar`, `*.iml`, `*.log`, `.env*`
   - **C++**: `build/`, `bin/`, `obj/`, `out/`, `*.o`, `*.so`, `*.a`, `*.exe`, `*.dll`, `.idea/`, `*.log`, `.env*`
   - **C**: `build/`, `bin/`, `obj/`, `out/`, `*.o`, `*.a`, `*.so`, `*.exe`, `*.dll`, `autom4te.cache/`, `config.status`, `config.log`, `.idea/`, `*.log`, `.env*`
   - **Swift**: `.build/`, `DerivedData/`, `*.swiftpm/`, `Packages/`
   - **R**: `.Rproj.user/`, `.Rhistory`, `.RData`, `.Ruserdata`, `*.Rproj`, `packrat/`, `renv/`
   - **Universal**: `.DS_Store`, `Thumbs.db`, `*.tmp`, `*.swp`, `.vscode/`, `.idea/`

   **Tool-Specific Patterns**:
   - **Docker**: `node_modules/`, `.git/`, `Dockerfile*`, `.dockerignore`, `*.log*`, `.env*`, `coverage/`
   - **ESLint**: `node_modules/`, `dist/`, `build/`, `coverage/`, `*.min.js`
   - **Prettier**: `node_modules/`, `dist/`, `build/`, `coverage/`, `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`
   - **Terraform**: `.terraform/`, `*.tfstate*`, `*.tfvars`, `.terraform.lock.hcl`
   - **Kubernetes/k8s**: `*.secret.yaml`, `secrets/`, `.kube/`, `kubeconfig*`, `*.key`, `*.crt`

5. **Compute Deterministic Wave Plan (Agent Factory Law 14)**:
   - Run the wave planner before writing code:
     ```bash
     .specify/scripts/bash/factory-gate.sh wave-plan --tasks "$FEATURE_DIR/tasks.md" --json
     ```
   - Inspect `waves` (`SEQUENTIAL` vs `PARALLEL`) and `file_overlap_warnings`:
     - If `file_overlap_warnings` is non-empty, note the automatically split sub-waves and flag the unsafe `[P]` markers for cleanup in `tasks.md` so parallel workers never collide on shared files.
     - Verify every task in a `PARALLEL` wave has explicit, disjoint `file_paths`.

6. **Execute Implementation Wave-by-Wave in Isolated Worktrees (Laws 13, 14 & 15)**:
   - **Phase & wave order**: Complete each wave before advancing to dependent waves. Follow fail-first TDD (evaluator tasks before implementation tasks).
   - **Worktree & File Lease Dispatch**:
     - For each task in the active wave, allocate an isolated git worktree with exclusive file leases:
       ```bash
       .specify/scripts/bash/factory-gate.sh worktree create \
         --task-id T### --agent-id author-<id> --base-ref HEAD --own <file_path_1> [<file_path_2> ...]
       ```
     - Parallel (`[P]`) tasks within a `PARALLEL` wave may run concurrently across separate worktrees/subagents because their leased paths are disjoint.
     - Inspect active leases at any time with `.specify/scripts/bash/factory-gate.sh worktree leases`.
   - **Governance Immutability (Law 15)**:
     - Authoring agents implementing product tasks MUST NOT edit protected governance paths (`.specify/factory/rules.json`, `.specify/memory/constitution.md`, `tools/agent_factory/linters.py`, `tools/agent_factory/verifier.py`, `tools/agent_factory/merge_queue.py`, `pyproject.toml`) or add unjustified suppression comments.

7. **Author Self-Lint & Pre-Handoff Gate (Law 12)**:
   - Inside each task worktree, after implementing the task and running its fail-first / targeted test command, run the deterministic lint suite against the branch diff:
     ```bash
     .specify/scripts/bash/factory-gate.sh lint --diff-base <base_ref>
     ```
   - Resolve every `ERROR` finding (Ruff, architectural layer boundaries, anti-slop hygiene, custom ratchet rules) and commit the clean change on the worktree branch before handoff.

8. **Independent Verification, Merge Train Integration, & Progress Tracking (Laws 13 & 14)**:
   - **Non-Self-Approval (Law 13)**: The authoring agent MUST NEVER verify or approve its own branch. Dispatch an independent verifier (`/speckit-verify`) with a distinct `--verifier` identity:
     ```bash
     .specify/scripts/bash/factory-gate.sh verify \
       --branch <worktree-branch> --author author-<id> --verifier verifier-<id> \
       --base-ref <base_ref> --task-id T### --test-cmd "<pytest-or-evaluator-cmd>"
     ```
   - **Autonomous Merge Queue Drain (Law 14)**:
     - Enqueue each `APPROVED` branch using its SHA-bound receipt:
       ```bash
       .specify/scripts/bash/factory-gate.sh queue enqueue \
         --branch <worktree-branch> --author author-<id> --receipt <receipt-path> --task-id T###
       ```
     - Drain the merge queue via `/speckit-merge` (batch validation with automatic binary-search bisection):
       ```bash
       .specify/scripts/bash/factory-gate.sh queue drain --target-branch <target-branch> --batch-size 4 --test-cmd "<suite-cmd>"
       ```
     - Clean up merged worktrees and release leases:
       ```bash
       .specify/scripts/bash/factory-gate.sh worktree cleanup --worktree-id <worktree-id> --delete-branch
       ```
   - **Progress & Error Handling**:
     - Report progress after each completed wave/task.
     - Halt execution if any sequential blocking task fails; for parallel waves, let verified sibling tasks merge while reporting failed/bisected tasks for remediation.
     - **IMPORTANT**: Only mark a task `[X]` in `tasks.md` after its independent verification receipt is `APPROVED` and its branch is `MERGED` (or cleanly integrated into the target branch).

9. **Mistake-to-Lint Ratchet & Completion Validation (Law 12)**:
   - **Ratchet Escapes**: Whenever an independent verifier rejection, merge-train bisection, or runtime test failure reveals a repeatable agent mistake class, invoke `/speckit-ratchet` (`.specify/scripts/bash/factory-gate.sh ratchet promote`) to convert that escape into a permanent deterministic rule in `.specify/factory/rules.json` with fail-first positive and negative samples.
   - **Completion Validation**:
     - Verify all required tasks are marked `[X]` in `tasks.md`.
     - Refresh or confirm Feature Map freshness: `.specify/scripts/bash/factory-gate.sh feature-map --check` (regenerate with `feature-map` if new modules were added).
     - Confirm tests pass, architectural boundaries hold, and implementation matches `spec.md` and `plan.md`.
     - Report final status summarizing waves executed, verification receipts, merge queue history, and any promoted ratchet rules.

Note: This command assumes a complete task breakdown exists in tasks.md. If tasks are incomplete or missing, suggest running `/speckit.tasks` first to regenerate the task list.

10. **Check for extension hooks**: After completion validation, check if `.specify/extensions.yml` exists in the project root.
    - If it exists, read it and look for entries under the `hooks.after_implement` key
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
