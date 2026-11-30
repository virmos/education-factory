---
name: speckit-plan
description: "Execute the implementation planning workflow using the plan template to generate design artifacts."
---

# Speckit Plan

Generate an implementation plan from available spec artifacts. Reads `.specify/` directory for spec context, then produces `plan.md` with design artifacts, architecture decisions, and implementation steps. Checks `.specify/extensions.yml` for `before_plan` hooks. Ensures plan covers all requirements from the spec with concrete technical approach and testing strategy.
