---
name: architect
description: Settle a design before code by tracing the systems and sketching two shapes. Use for /architect, "how should this be structured", or a boundary-crossing change.
disable-model-invocation: true
---

# Architect

Before writing code, trace every system the change touches, then sketch two different shapes for it: types, signatures, module boundaries.

Pick the shape where:

1. Each piece of state has one owner.
2. Each task has one way to do it.
3. Callers need to know least.

Redesign instead of patching once a workaround repeats. For a large or contested design, run `arena` instead of sketching alone.

## When not to use it

A scoped bugfix with an obvious cause. Tracing and two sketches on a one-line fix is ceremony, and the fix is better proven by a failing test.
