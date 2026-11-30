---
name: speckit-tasks
description: "Generate an actionable, dependency-ordered tasks.md for the feature based on available design artifacts."
---

# Speckit Tasks

Generate a dependency-ordered `tasks.md` from `spec.md` and `plan.md` artifacts. Each task is actionable, scoped, and ordered by dependency. Checks `.specify/extensions.yml` for `before_tasks` hooks. Tasks cover backend, frontend, tests, migrations, and documentation as needed.
