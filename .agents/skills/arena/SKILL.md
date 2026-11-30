---
name: arena
description: Run competing designs in parallel and graft the best parts. Use for /arena, "I can't decide between these shapes", or a large contested design.
disable-model-invocation: true
---

# Arena

Run N candidates on an identical brief, cross-judge them, pick one base, and graft the losers' best ideas by hand.

## Frame

Every candidate gets the same prompt, so the prompt is the contract.

1. State the artifact precisely: what file or module, what behaviour, what must not change.
2. Derive a rubric of 3 to 6 concrete gradeable criteria. The rubric is the picker's tool; candidates never see it.
3. Give each candidate its own worktree or its own directory. Never let two candidates write the same path.
4. Keep at least two candidates. If a runner produces nothing, proceed with what you have and say so.

## Fan out

Spawn every candidate in one message, in the background. Ask each for the artifact plus a short rationale naming the alternatives it considered and rejected. The rationale is what makes grafting possible.

## Cross-judge

The judge must not be the vendor that wrote the base. Hand it the rubric and the candidate paths only. It scores each candidate on each criterion and recommends a base. It does not edit.

## Pick

Read every candidate end to end before deciding. Score criterion by criterion, not on overall feel. If the judge agrees, that confirms the pick. If it disagrees, one of you is biased or the rubric was ambiguous: read both rationales before deciding.

Tie-break: pick the base a future maintainer can extend most easily without breaking invariants. Prefer the cleaner boundary or the smaller API.

## Graft

Walk each losing candidate once for what is worth porting, usually one or two things. Fold each in by hand. Do not paste mechanically, and do not merge two diffs.

## Convergence

If the candidates converge on one shape, that is strong agreement: ship it and skip the graft. If they diverge wildly, the brief was under-specified. Reframe and rerun rather than averaging the divergence.

## Verify

Run the same gate a normal change gets. If verification finds a problem the arena missed, either the brief was wrong (reframe and rerun) or a candidate caught it and the graft was missed.

## Report

The base and why, the judge verdict or that judging was skipped, each graft with its source, what was rejected and why, any convergence, and the verification result.
