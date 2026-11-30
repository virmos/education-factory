---
name: deslop
description: Remove AI-generated code slop from a diff before verification. Use for /deslop, "clean this diff", "remove the padding", or when a change feels larger than the problem.
disable-model-invocation: true
---

# Deslop

Check the diff against the merge base and remove slop introduced on this branch. Behaviour changes only when it fixes a clear bug.

## What counts as slop

1. Extra comments that are unnecessary or inconsistent with local style. A comment earns its place only if it explains a non-obvious constraint; anything else is narration.
2. Defensive checks or `try`/`except` blocks that are abnormal for a trusted code path. Internal callers are trusted; only validate at a boundary that receives outside input.
3. Casts or suppressions used only to bypass a type complaint. Fix the type or state the reason; see `no-comments`.
4. Deeply nested code that early returns flatten.
5. Dead compatibility shims: a re-export, alias, or `_unused` parameter kept for a caller that no longer exists.
6. Unrelated diff noise: reformatting, import reordering, or renames outside the change's purpose.

## Procedure

1. Read `git diff <base>...HEAD` and list every hunk that is not required by the stated change.
2. For each, decide: required, or slop. When unsure, open the caller and check whether anything reads it.
3. Delete slop in the same branch. Prefer a small, focused edit over a rewrite.
4. Re-run the gate's `check` command so a deletion cannot silently break a caller.
5. Report the deletion count and anything you deliberately kept.

## What it does not fix

Design mistakes (that is `architect`), comment quality beyond deletion (that is `no-comments`), or prose (that is `unslop`).
