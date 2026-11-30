---
name: speckit-analyze
description: "Perform a non-destructive cross-artifact consistency and quality analysis across spec.md, plan.md, and tasks.md"
---

# Speckit Analyze

Run a non-destructive consistency and quality check across `spec.md`, `plan.md`, and `tasks.md`. Identifies gaps, contradictions, missing coverage, and quality issues without modifying any files. Checks `.specify/extensions.yml` for `before_analyze` hooks. Produces a structured report with actionable findings ranked by severity.
