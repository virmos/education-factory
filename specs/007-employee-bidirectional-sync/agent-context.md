# Feature-local agent handoff

Active Spec Kit feature: 007-employee-bidirectional-sync; working branch develop; user work elsewhere must remain untouched. Read spec.md, decisions.md, plan.md and implementation-status.md first. Scope delivered: design only. User confirmed independent HRE/HRA start dates, bidirectional creation/lifecycle and separate audit-group profiles.

Critical implementation facts: null HRA start_date currently inherits HRE; HRE Employee-first writes can invert HRA Branch-first locks; code rename must use stable Employee.id; unsorted bulk locks and adjacent overtime/shift writers need review. No reciprocal sync signals. No local runtime startup without user request. Product acceptance requires fresh browser, worker, parsed-artifact and multi-session lock evidence.

The installed minimal Spec Kit lacks update-agent-context.sh. This explicit local handoff is a documented fallback, not generated global agent context. No AGENTS.md/CLAUDE.md rules were rewritten by a generator.
