---
name: speckit-clarify
description: "Identify underspecified areas in the current feature spec by asking targeted clarification questions and encoding answers back into the spec."
---

# Speckit Clarify

Analyze the current `spec.md` for underspecified areas and ask up to 5 targeted clarification questions. Encodes answers back into the spec to resolve ambiguity. Checks `.specify/extensions.yml` for `before_clarify` hooks. Focuses on quantifiable thresholds, edge cases, failure modes, and audit trail requirements per the Documentation Depth Standard.
