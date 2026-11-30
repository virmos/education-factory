---
name: "orchestrator"
description: "Generate or refresh orchestration-mode agent files and compact session bootstrap for this repository."
compatibility: "Project with AGENTS.md, CLAUDE.md, docs/memory, docs/agent-memory, and .reasonix/features.json"
---

## User Input

```text
$ARGUMENTS
```

Interpret `$ARGUMENTS` as optional mode:
- `init` (default): create files if missing, keep existing content when possible
- `refresh`: overwrite orchestrator files with current standard templates

## Goal

When the user invokes `/orchestrator`, produce a working orchestration baseline with:

1. `init/orchestration-agents.yaml`
2. `init/session-handling.md`
3. a pointer line in `session-handoff.md` to `init/session-handling.md`

The generated setup must use one main orchestrator and six worker agents with strict internal handoff contracts.

## Required Workflow

0. Consult the general documentation standards before routing any work:
   - `docs/standards/README.md` — routing hub for every change class.
   - `docs/standards/change-taxonomy.md` — classify the change and resolve the
     applicable gate.
   - `docs/standards/escape-register.md` — review when the work is an escaped bug
     or regression; feed the control that should now catch it into routing.
     Delivered and verified `test -e` on 2026-09-12; report only genuinely
     missing referenced paths as `planned`/`missing` rather than inventing their
     contents.
1. Read these files first (if present):
   - `AGENTS.md`
   - `CLAUDE.md`
   - `docs/memory/feature-requirements.md`
   - `docs/agent-memory/memory.md`
   - `.reasonix/features.json`
2. If `init/orchestration-agents.yaml` or `init/session-handling.md` already exists:
   - `init` mode: preserve user customization where possible and patch only missing sections.
   - `refresh` mode: rewrite to the latest standard.
3. Ensure `init/` exists.
4. Write/update `init/orchestration-agents.yaml` with:
   - `A0` main orchestrator
   - `A1..A6` worker roles
   - report schema per worker
   - handoff flow and gating rules
5. Write/update `init/session-handling.md` with:
   - startup read order
   - compact handoff packet format
   - role distribution
   - closeout checklist
6. Ensure `session-handoff.md` includes a compact-bootstrap pointer.
7. Output a concise summary:
   - files created/updated
   - chosen mode
   - any environment blockers (for example `init.sh` failures)

## Default Agent Topology

- `A0`: Orchestrator (decision owner, merges reports, resolves conflicts)
- `A1`: Repo Mapper (impact paths + harness routing)
- `A2`: Domain Rules Analyst (business invariants + requirement risk)
- `A3`: Backend Change Agent (implementation)
- `A4`: API Contract Agent (compatibility checks)
- `A5`: Harness and E2E Agent (verification evidence)
- `A6`: Release and Handoff Agent (compact final handoff)

## Internal Handoff Packet (strict)

```text
[AgentID]
Task:
Inputs:
Findings:
Risks:
Decision/Recommendation:
Evidence:
Next Needed:
```

Keep worker reports compact and structured so A0 can aggregate without re-parsing raw logs.

## Guardrails

- Do not delete historical detail from `session-handoff.md`.
- Keep `init/session-handling.md` short and operational.
- Prefer additive updates over destructive rewrites in `init` mode.
- When a deploy worker reports a disposable CMC `test-pull*` pod failing with `ImagePullBackOff`, do not let A0 collapse that into "box13 push failed" without checking the exact generated image tag and the live deployment image on the CMC deployment object.
