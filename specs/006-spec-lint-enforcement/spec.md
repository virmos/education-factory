# Feature Specification: Enforce source-complete specification and feature-pack generation

**Created**: 2026-09-15
**Status**: Draft
**Feature identifier**: `006-spec-lint-enforcement`
**Working Git branch**: `develop` (no branch change requested).
**Input**: “use speckit write a detail plan to implement this” — the preceding review identified false readiness/admission and incomplete workflow enforcement.

This is the specification baseline for the requested plan. Planned requirements and examples are not claims of implemented enforcement. See [plan.md](plan.md).

## Four-axis contract

| Axis | Scope and owning authority |
|---|---|
| Domain | Cross-cutting spec/harness governance. All registered packs are routing consumers; 004 attendance-bonus and 005 audit-employee-update are migration pilots, not product changes. |
| When to use which | CT-10 for this planning delivery; intended CT-11 engine/workflow changes with CT-04 escape regression treatment. No new HR feature pack is implied by a tooling specification. |
| Checklist | Knowledge-first baseline, source conservation and scenario handoff; constitution's 11 laws; spec-tightness P1–P8; document-writing checklist; external ownership and applicable authoring adapters. |
| Measurement | Static CLI behavior proved with persisted source fixtures, exact JSON/exit/eligibility assertions and controls. Full product admission additionally needs its own live runtime evidence and independent review. |

## Outcome and scope

A spec author receives a precise rejection when generated documents omit an applicable source/harness obligation, even when the remaining documents agree. A maintainer can distinguish a valid draft, a complete task handoff, and a genuinely evidenced admission. A CI reviewer sees which policy was enforced and which blocker remains.

In scope: existing static engine repair, source intake and policy coverage, explicit graph bindings, all-pack selection, workflow/CI enforcement, receipt trust, migration and truthful documentation. Out of scope: changing HR business rules, deploying application services, building a new UI, executing arbitrary commands from documents, and replacing domain judgment with an LLM score.

## User Scenarios & Testing

### User Story 1 — Reject misleading readiness (P1)

Given a previously valid source inventory, when an author removes a consumer or clause from every generated artifact, the ready check identifies the missing source/consumer and refuses advancement. A valid scoped exclusion preserves the original source and its review record. Independent test: SCN-004 and SCN-008.

### User Story 2 — Preserve a usable drafting workflow (P1)

Given complete source, consumer and scenario planning, when tasks have not yet been generated, pre-tasks validation may authorize task generation without claiming ready or admission. Once tasks exist, every planned binding must resolve to the correct obligation variant. Independent test: SCN-013 and SCN-026.

### User Story 3 — Admit only supported evidence (P1)

Given an evidence file with a failing verdict or no scenarios, when a maintainer requests admission, admission stays false even if every input digest matches. A separately trusted current receipt must prove the expected subject, exact execution sets, cleanup and review. Independent test: SCN-018 through SCN-022 and SCN-034.

### User Story 4 — Cover standalone packs and clean CI (P1)

Given a registered pack without a spec directory and a change to shared harness policy, when CI selects affected subjects, the pack appears in the evaluated or explicitly blocked set. A fresh runner installs the pinned bundle and cannot silently skip missing dependencies. Independent test: SCN-024, SCN-025 and SCN-029.

## Functional Requirements

- **FR-001**: Reject schema-invalid manifests before graph evaluation, including unknown properties, wrong nested types and unsupported versions.

- **FR-002**: Validate clause, obligation, scenario, task-binding and exclusion sidecars with explicit supported schemas; reject ambiguous keys and unresolved references.

- **FR-003**: Conserve independently captured source clauses and comment-body revisions across refresh; coordinated removal from generated documents requires reviewed supersession.

- **FR-004**: Derive a required context and risk-profile inventory from protected policy routing and selected source scope; missing applicable harness rules block dependent stage advancement.

- **FR-005**: Require every independently scoped consumer instance from the inventory to have its own entrypoint and applicable writer/parser and observation; a family label is insufficient.

- **FR-006**: Require all inventoried changed fields and applicable representations to carry type, units, mutability, post-back and surface-appropriate error contracts.

- **FR-007**: Resolve clause-to-fact-to-requirement-to-obligation-to-scenario-to-consumer-to-task edges, including matching implementation, evaluator and verification coverage per variant.

- **FR-008**: Require structured applicability for all five failure lenses and conditional profiles; applicable rows link concrete scenarios and controls, and exclusions carry independent review.

- **FR-009**: Block stage-required missing canonical/artifact inputs and missing mandatory requirement parity; unresolved mandatory placeholders cannot be downgraded to warnings.

- **FR-010**: Admit only independently trusted controller evidence for the requested subject, environment and manifest; editable local evidence manifests cannot establish authority.

- **FR-011**: Require exact selected, collected, completed, evidenced and receipted scenario/obligation/assertion sets, passing verdicts, executable binding provenance and cleanup.

- **FR-012**: Require an independently reviewed source/scope/oracle manifest for readiness and a current semantic/adversarial challenge for admission; changed inputs invalidate review.

- **FR-013**: Select all affected specs and registered feature packs through explicit registry links and reverse dependencies, including standalone packs, renames and deletions.

- **FR-014**: Require stage-specific validation before downstream generation or promotion; stale reports or an earlier-stage pass cannot authorize a later transition.

- **FR-015**: Run applicable authoring and receipt adapters as mandatory checks through trusted registrations; no optional flag may disable an applicable gate.

- **FR-016**: Provision an immutable engine, schemas, policy and canonical bundle in clean CI, preserve failure exits and verify the required merge check before claiming enforcement.

- **FR-017**: Migrate existing artifacts with reviewable dry-run changes and narrow expiring debt; new/touched obligations and promotions must satisfy their complete gate.

- **FR-018**: Report the actual policy coverage, stage eligibility, blockers and source digests, and keep README/template/coverage documentation aligned with executed checks.

## Edge & Reliability Requirements

- **ER-001**: Invalidate results if any input, source, trust configuration or policy changes during evaluation or between validation and transition; interrupted publication leaves no eligible partial report.

- **ER-002**: Enforce receipt/review expiry, future-clock bounds, adapter timeouts and terminal failure; retries do not convert missing required evidence into acceptance.

- **ER-003**: Reject revoked, foreign-project, foreign-environment or self-signed evidence/reviews and expired/superseded exclusions; identity strings alone do not establish authority.

- **ER-004**: Reject unsafe paths, symlink escapes, oversized inputs, duplicate JSON/YAML keys and unexpected remote schema references without executing document content.

## Non-Functional Requirements

- **NFR-001**: Produce identical semantic diagnostics and selection for identical inputs independent of ordering and local absolute checkout paths.

- **NFR-002**: Measure static p95 under 5 seconds per representative spec and under 60 seconds for the full registered corpus, excluding external execution; report limits and timeouts.

- **NFR-003**: Keep validators, fixtures and adapters in the external harness workspace; repo code remains thin launchers and product policy/schema/templates.

- **NFR-004**: Reproduce schema/graph/CLI and workflow controls from a clean checkout with pinned dependencies, no user-local skills and no application runtime startup.

## Edge Cases & Failure Scenarios

| Lens | Concrete scenario and boundary |
|---|---|
| Transport | Malformed/omitted/null/blank/string/zero declarations, duplicate keys and unsafe paths yield exact CLI diagnostics, never false eligibility or unhandled traceback (SCN-001–003, SCN-037). |
| Temporal | Historical/stale receipt, exact expiry and future clock skew; a future or stale review cannot authorize the current source snapshot (SCN-023, SCN-034). |
| Cascade | Source/field/profile removal invalidates dependent obligations, tasks, reviews and receipts; reset does not restore a weaker default inventory (SCN-004–007, SCN-032). |
| Query | Subject selection unions shared-policy dependencies, both sides of renames and standalone packs; no suffix-only registry lookup or zero-result lint pass (SCN-024–025). |
| Async | External provider timeout, cancellation and process cleanup; receipt ownership binds project/environment/subject, not merely an opaque run ID (SCN-035–036). Product worker execution is validated through its trusted evidence, not started by static lint. |

## Success Criteria

- SC-01: Every named prior escaping mutation is rejected at its intended rule, with nearest valid controls preserved; setup errors do not count as a kill.
- SC-02: Every mandatory source/profile/consumer obligation has a resolvable graph path and a planned task at the appropriate stage; omission cannot be hidden by editing generated projections together.
- SC-03: A failed, stale, unsigned/untrusted, skipped, zero-scenario or scope-mismatched receipt never grants admission.
- SC-04: Required workflow/CI gates reproduce from clean checkout and cover the complete selected registry scope; direct status edits cannot bypass required checks.
- SC-05: Valid drafts remain usable, legacy debt remains visible and no static report makes a product acceptance claim without the independent runtime gate.

## Assumptions, authority and exclusions

The user authorized planning, not implementation or live rollout. This package extends the prior architecture proposal and records the fresh review as input. New schema names, rule IDs and interfaces below are design proposals until shipped. No blanket domain-law exemption is introduced: this tool's raw sources are filesystem/CLI inputs rather than HR database records; its visible result is a CLI report rather than a browser page. Product UI/export evidence remains mandatory in the product packs that require it.

Operational blockers and conservative design defaults are in research.md. No product/business clarification is needed to draft this plan. Full readiness still requires generated tasks, source-review completion and the post-task independent analysis.

## Pre-admission parity and lint declarations

P1–P8 remain required by the owning standard. Current state is Draft; no registry status is changed. The v1 lint-manifest validates current planning declarations only. Proposed v2 contracts are explicitly segregated under contracts/. Source clause mappings are in source-clause-ledger.json, interpreted facts in knowledge-manifest.json, independent scenarios in scenario-catalog.json and planned handoff in handoff-matrix.md. A pre-tasks lint success cannot certify the new rules proposed here.
