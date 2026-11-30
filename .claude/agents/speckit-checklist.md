---
name: speckit-checklist
description: "Generate a custom requirements-quality checklist for the current feature based on user requirements."
---

# Speckit Checklist

Generate a checklist that validates requirements quality — acting as "unit tests for requirements writing". Checks completeness, clarity, consistency, coverage, and edge cases in `spec.md`. NOT for verifying implementation. Checks `.specify/extensions.yml` for `before_checklist` hooks. Produces actionable checklist items grouped by quality dimension.
