# Feature 010 — Web Science Practice Platform

**Status**: Draft design package; gauntlet complete (conditional pass); no implementation, no pilot, no acceptance
**Date**: 2026-11-21
**Branch**: `010-science-practice-web`
**Design suite**: `docs/science-web/`

## What this is

A Spec Kit feature for one web product with two entry modes over one content graph:

- **Class Path**: teacher-led, book/syllabus-aligned practice.
- **Open Path**: self-serve practice by domain and grade, no classroom required.
- **Shared**: items, phenomena, scoring, formative evidence, advice, and a
  rights-gated publication pipeline.

It resolves the source brief's questions about the dual audience, the question
bank, LO/SE and situational matrices, personalisation (re-read, extend, ask a
photo), phenomenon-based pedagogy, media structure, and safety.

## Read in this order

1. [Specification](spec.md) — outcomes, requirements, states, failure contracts.
2. [Plan](plan.md) — technical context, constitution check, phases, rollout.
3. [Research](research.md) — what exists, alternatives, decisions, assumptions.
4. [Data model](data-model.md) — entities, invariants, lifecycles, migration.
5. [Contracts](contracts/interfaces.md) — API and event schemas.
6. [Tasks](tasks.md) — dependency-ordered implementation, materials first.
7. [Checklist](checklists/requirements.md) — requirement-to-evaluator traceability.

The architecture rationale is in `docs/science-web/HLD.md`,
`docs/science-web/ARCHITECTURE.md`, `docs/science-web/LLD.md`,
`docs/science-web/ALGORITHMS.md`, and `docs/science-web/DATA-MODEL.md`.

## What is verified

- The current system's runtime, schema, admission gate, and two evidence spines
  were inspected at commit `af455084`.
- The brief's links were downloaded on 2026-11-21: 341 unique files, 1.8 GB.
- The extraction produced 1,640 item stems with **0 answer keys** and 546 outcome
  rows with **1 success criterion**; both are blockers, not a bank.
- The ten-round gauntlet ran: 89 findings, design-side P0 closed, conditional pass.
- The `.edu.vn` premise was corrected against Circular 48/2025 and registrar
  practice, with a counsel caveat.

## What is not verified

- No rights clearance for any downloaded book.
- No teacher-reviewed item bank, answer-key set, phenomenon set, or pilot pack.
- No accessibility audit of new surfaces.
- No load test, pilot, or learning-efficacy study.
- No provider contract, DPIA, school DPA, or cross-border filing.

## Status discipline

`Draft` means the design is coherent enough for review, not that it is ready to
build. Moving to `Implementation-Ready` requires the materials gate (T002a,
T007–T010), the spec-lint/parity gate, and the go/no-go table in `plan.md`. Moving
to `Implemented-Unverified` requires code and synthetic E3 evidence. `Accepted`
requires a school pilot, the legal gate, and the evidence defined in the design
suite.
