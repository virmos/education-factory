---
name: speckit-specify
description: "Create or update the feature specification from a natural language feature description using the spec-kit template."
---

# Speckit Specify

Create a feature specification from a natural language description. Reads `.specify/templates/spec-template.md`, creates the spec directory with timestamp/sequential numbering, generates `spec.md`, and persists the feature directory path to `.specify/feature.json`. Checks `.specify/extensions.yml` for `before_specify` hooks before starting. Produces a complete spec document following the project's Documentation Depth Standard.
