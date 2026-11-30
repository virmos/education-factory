---
name: speckit-implement
description: "Execute tasks.md across isolated Agent Factory git worktrees with wave planning, self-linting, independent verification, merge-train drain, and escape ratcheting."
---

# Speckit Implement

Execute all implementation tasks from `tasks.md` using the local Agent Factory workflow (Constitution Laws 12–15). Run `.specify/scripts/bash/factory-gate.sh init` and `wave-plan` to validate disjoint file ownership across `[P]` tasks before dispatching isolated git worktrees (`worktree create --own ...`). Enforce fail-first TDD and author self-lint (`factory-gate.sh lint --diff-base ...`) without modifying protected governance paths. Never self-approve: hand off branches to `/speckit-verify` for SHA-bound receipts, integrate via `/speckit-merge` (`queue enqueue` / `queue drain`), clean up merged worktrees, mark tasks `[X]` only after verified merge, and promote recurring escapes via `/speckit-ratchet`. Checks `.specify/extensions.yml` for `before_implement` and `after_implement` hooks.
