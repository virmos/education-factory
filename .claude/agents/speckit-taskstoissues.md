---
name: speckit-taskstoissues
description: "Convert existing tasks into actionable, dependency-ordered GitHub issues for the feature based on available design artifacts."
---

# Speckit TasksToIssues

Convert tasks from `tasks.md` into structured GitHub issues with proper labels, dependencies, and descriptions. Checks `.specify/extensions.yml` for `before_taskstoissues` hooks. Produces issue-compatible YAML or markdown ready for GitHub import.
