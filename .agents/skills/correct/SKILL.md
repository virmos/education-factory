---
name: correct
description: Turn a repeated agent mistake into structural impossibility, and keep AGENTS.md as a rule-to-enforcer table. Use for /correct, "these agents keep doing X", or after a review catches the same slip twice.
disable-model-invocation: true
---

# Correct

Assume every contributor is an agent that sees only the files it opened, copies the nearest example, and takes the shortest path that compiles.

## Detect a class, not an instance

Read recent commits, reverts, review comments, agent instruction files, and comments that explain workarounds. Group the mistakes into classes. A class counts once it has happened twice.

## Escalate to the highest level that works

1. **Eliminate it with architecture.** Give each piece of state one owner and each task one supported way. Hide internals so the wrong import fails. Replace hand-synced lists with one source of truth. Delete the old way an agent would copy.
2. **Enforce it with types, then a lint or CI check.** If bad code still compiles, add a check whose error names the file, type, or function to use instead. If the pattern is already common, fail only when a change adds more.
3. **Test the behaviour.** Fix or delete any test that still passes when the behaviour it claims to check breaks, or that fails when only internals change.
4. **Write docs or agent rules last, only for judgment calls.** Nothing fails when an agent skips them.

## Proof obligation

Fix the most frequent classes now, one commit each. Prove each new check fails on a real past mistake. Run the same command locally and in CI.

An exception lives on the offending line with a reason, an expiry, and a human's approval.

## The rule table

Keep a table in `AGENTS.md` pairing each rule with what enforces it. When the operator corrects you, fix the mistake and add the rule. If the rule was already there and nothing enforces it, that is a repeat: fix it at the highest level in the same change. Drop a rule once its mistake can no longer happen.

Two columns: rule, and enforcer. A rule whose enforcer column reads "prose only" is a known gap, not an exemption.

## Reply shape

Each class with its evidence, the level you picked, and why a higher level did not work.
