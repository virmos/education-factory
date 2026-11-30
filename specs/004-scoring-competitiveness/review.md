# Cross-artifact authoring review

Date: 2026-09-12. Scope: specification/plan/contracts/tasks consistency and schema structure. No scoring inference, browser, deployment or product gate executed in this authoring turn.

Bounded independent research reviewed current application consumers, then the feature pack. Six material findings were corrected before delivery:

| Finding | Resolution |
|---|---|
| Absolute floors accidentally applied to ablations | O08/FR008/tasks now state hybrid-only floors, all-path relative/slice checks |
| Multiple claim choices but mandatory partial-credit gate | Only partial-credit is confirmatory; other claim policies are explicitly future |
| Export proof conflicted with disconnected consumer exclusion | O29 requires full inventory, linked parsed artifacts or owner/digest-bound traced exclusion |
| Retraction not independently mapped | Four O26 child cases cover correction, retraction, stale revision and projection crash |
| Monitoring promises exceeded mapped oracle | Seven O35 child cases include authority, error/latency, adjudicated false-award, drift, insufficient samples and rollback |
| Total points versus ticks ambiguous | Explicit tick_scale and Decimal conversion plus three O30 custom-scale/divergence cases |

Independent follow-up found none of these six materially unresolved. This is a bounded planning review, not a claim that all future implementation defects are eliminated.

Authoring validator reconciles 36 obligations, 114 task IDs, 108 FR/CT/consumer references, 28 additional ER/D/SC/EC/TL references, seven gates and 14 independent child cases. Three schema examples validate. Eight authoring/schema mutations reject. Ruff checks the authoring validator. Evidence: `evidence/codex-speckit-scoring-20260912/authoring-validation.json`.

Limitations retained: future selectors and runtime adapters are not implemented; baseline/real scoring failures are not closed; authentic corpus/review and serving authorization remain prerequisites. Structural checks cannot determine whether a future assertion is semantically adequate. Pack status stays Draft, with all product tasks planned.

Spec Kit compatibility: .specify constitution/templates exist; check-prerequisites, setup-plan and update-agent-context scripts do not. The manual equivalents created this new feature, updated .specify/feature.json and synchronized .agent/rules/specify-rules.md. No script success is asserted. Parent003 is preserved.
