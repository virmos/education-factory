---
name: no-comments
description: Hand a diff's comments and suppressions to a fresh read-only reviewer, then fix accepted findings at root cause. Use for /no-comments, "is this comment necessary", or before requesting review.
disable-model-invocation: true
---

# No comments

The author of a comment always defends it, so the review runs in a separate context that did not write the code. The reviewer reports; it never edits.

## Step 1: spawn the reviewer

Spawn the `comment-sicko` agent with the diff or the scoped files. Do not restate its rules in the prompt; it carries them.

## Step 2: audit the report

Reject a finding when it edits application code, escapes the scope, deletes something an exception protects, misstates a `MUST KILL` reason, or treats intentionally kept code as guilty. Reshape those flags, then accept them.

Audit for missed suppressions on your own: `# noqa`, `# type: ignore`, `# pragma: no cover`, `eslint-disable`, `//nolint`, `//lint:ignore`. A suppression of a correctness or safety rule is a `MUST KILL`. A suppression of a style or formatting rule may survive.

If a kill is ambiguous, do not restore the comment. If a keep is refuted or still ambiguous, delete it.

Revert and rerun one rejected report with the failure named. Reject a second and report it open rather than looping.

## Step 3: fix at root cause

For each accepted flag, implement the smallest fix that removes the need for the comment or suppression. Delete the dead branch, drop the unused parameter, use the real API.

If a fix needs shape rather than a local edit, run `architect` on the accepted set and stop at the sketch. Never bolt on a symptom guard to make a suppression look justified. If the root cause is out of scope, land the smallest in-scope fix and report the rest open.

## Step 4: convert constraints into enforcement

A comment that says "do not remove", "do not change the wording", or "talk to X before changing" is a constraint nothing enforces. Offer the cheapest in-scope enforcement: a type, a runtime check, a test, or a lint rule. If enforcement is approved, add it and delete the comment. If it is not, delete the comment anyway and report the constraint as unenforced.

Either way the comment comes out.

## Step 5: report

Deletion count, restored comments, reruns, the architect sketch if any, fixes applied, enforcement offered and applied, and constraints left unenforced.

## Deterministic backstop

`tests/architecture/test_invariants.py` enforces the mechanical half: `SLOP-003` (a substantive suppression must state a reason) and `SLOP-007` (no "fine for now" / "do not remove" rationalisation). This skill covers the judgment half that a regex cannot.
