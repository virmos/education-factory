---
name: show-me-your-work
description: Keep an append-only decision log so a long or unattended run can be audited in minutes. Use for /show-me-your-work or any multi-hour agent run.
disable-model-invocation: true
---

# Show me your work

Keep an append-only trail of decisions, not actions. A reader should be able to audit an overnight run without replaying it.

## The log

Write `decisions.tsv` in the working directory, or `.audit/<task-slug>.tsv` when several runs overlap. Leave it out of git unless the work is ambitious enough that a reviewer needs the trail to trust the result.

Header row: `ts	phase	decision	why	evidence	result`

| Column | Content |
|---|---|
| `ts` | ISO8601 UTC timestamp. |
| `phase` | The phase or workstream. |
| `decision` | What was chosen, one line. |
| `why` | The reason in plain words. If a principle drove it, say the principle, not a jargon tag. |
| `evidence` | A pointer, never prose: commit SHA, PR number, `file:line`, artifact path, trace path. |
| `result` | The outcome: `tests green`, `reverted`, `INCONCLUSIVE`, `open`. |

## Rules

1. Append only. A wrong call gets a new row that supersedes it. Never edit or delete history.
2. Log decision points and checkpoints, not every action. For loops, one row per iteration.
3. A cell is single-line. Strip tabs and newlines before writing.
4. Prefix any cell starting with `=`, `+`, `-`, or `@` with a quote, so a spreadsheet cannot evaluate it.
5. When a run appends to an existing log, its first row uses phase `start` and names the timestamp range of the rows it did not write, plus its own identifier as evidence.

## Audit before handoff

Read your own transcript and check three things:

1. Every row maps to a real decision that appears in the transcript.
2. Every row's evidence resolves and shows what the row claims.
3. Every fork or pivot you took has a row. A missing one is a gap: add it.

Correct the log, not the story. The audit never edits or removes a row, even an invented one.

## Cross-review

Have a different vendor review the trail. It flags weak evidence, skipped verification, risky choices, and gaps. End a run's reply with an `Attention` section naming the reviewer and its flags, or `No flags`.

## Composition

Other skills route their audit trail here instead of inventing one. Do not restate these columns.
