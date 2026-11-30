# Reasonix Feature-Pack Authoring Research: Audit Employee Update

**Feature ID**: `audit-employee-update` · **Shape**: `browser-mutation` · **Date**: 2026-09-07

## 1. Native Draft Creation Findings

The Reasonix native draft was created using the public CLI command:

```sh
/home/ubuntu/.config/reasonix/bin/reasonix feature new \
  --workspace /home/ubuntu/web-server \
  --id audit-employee-update \
  --name 'Cập nhật nhân viên Audit' \
  --owner implementation-owner-unassigned \
  --shape browser-mutation
```

Output:
- Created files under `/mnt/data/.config/reasonix/workspaces/web-server/.reasonix/source/features/audit-employee-update/`:
  - `feature.yaml`
  - `consumers/audit-employee-update-primary-consumer.yaml`
  - `journeys/audit-employee-update-primary.yaml`
  - `scenarios/audit-employee-update-primary.yaml`
- Status: `created`, readiness: `review-required`.
- Digest: `sha256:53ab08a2d60e5109fba5b4ab58e62afe12fff1d5c263e31bc83f27a1c365075a`.

## 2. Public-Path Validation & Audit Checks

1. `reasonix feature validate --workspace /home/ubuntu/web-server --feature audit-employee-update`
   - Exit code: 2 (expected for initial draft).
   - Error: `REQUIREMENT_UNCOVERED` (audit-employee-update-requirement has not yet been linked to an active scenario).
2. `reasonix feature audit --workspace /home/ubuntu/web-server --feature audit-employee-update`
   - Exit code: 2.
   - Identified blockers: `KNOWLEDGE_INCOMPLETE`, `ACTIVE_SCENARIOS_EMPTY`, `COMPILED_CONTRACTS_EMPTY`, `LEGACY_FEATURE_PACK_INVALID`, `CURRENT_PLAN_REQUIRED`, `CURRENT_RECEIPT_REQUIRED`.
   - This matches the standard Reasonix lifecycle: draft features remain unregistered in `features.json` until full contract compilation and admission.

## 3. Admission Blockers & Resolution Plan

- To transition this draft into an admitted, compilable Reasonix pack:
  1. Define concrete human consumers: `audit-employee-management-ui`, `employee-update-api`, `employee-create-api`, `audit-report-export`, `kafka-camera-isolation`.
  2. Define journeys: `audit-employee-update-isolation`, `audit-employee-create-isolation`.
  3. Define scenarios with exact assertions and negative controls:
     - `update-audit-employee-hre-unchanged`
     - `create-audit-employee-hre-hidden`
     - `camera-kafka-event-suppression`
     - `audit-export-reflects-overrides`
  4. Fill the knowledge section in `feature.yaml` referencing `specs/005-audit-employee-update/sources/manifest.json`.
  5. Keep detailed candidate semantics in `specs/005-audit-employee-update/pack-proposal/` until public atomic draft tooling supports whole-operation compilation.


## Fresh review 2026-09-07 — supersedes historical counts and examples

Canonical validate currently returns blocked, REQUIREMENT_UNCOVERED for all 15
FRs (zero active scenarios). Candidate directory validation using the same
installed source validator returns only REQUIREMENT_UNCOVERED for 15 FRs and
8 ERs; all remain draft. Exact structural checks reconcile 12 consumers,
8 journeys, 17 scenarios and 42 unique assertion IDs with the ledger.

Public feature edit rejected the entire transaction with
FEATURE_VALIDATION_FAILED:REQUIREMENT_UNCOVERED; canonical bytes/semantics remain
unchanged. A scenario edit preview referring to ERs rejected REQUIREMENT_MISSING.
This is a platform authoring blocker, not a reason to activate unimplemented
scenarios. Candidate-only changes are in pack-proposal. No receipt was admitted.

The standalone JSON schemas and actual public parser differ: the installed
journey JSON schema disallows consumers/prose steps, while public source parser
and current canonical journeys support them; no standalone consumer schema
exists. Preserve the public semantic format and report schema/tool drift. Added
scenario given.facts satisfies both formats. Do not claim standalone schema
parity for journeys/consumers from this check.
