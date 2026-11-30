# Spec Tightness & Admission Parity

Status: standards (2026-09-14). Owner: documentation maintainer and product/domain
maintainer. Authority: general document. Details and acceptance remain in the
referenced canonical sources.

## Purpose

Authoring completeness (FR/NFR/ER/scenarios, consumer research, failure
timelines) is not the same as **artifact parity**. A pack can pass every
authored scenario and still be wrong because its registry, harness, pack doc,
spec README, requirement ledger and external canonical source disagree, or
because an obligation has no evaluator. Specs must be tight **from the start**:
run this gate before declaring a spec `Implementation-Ready`,
`Implemented-Unverified` or green, and again in the same change that flips a
status or adds/removes a requirement, consumer or evaluator.

This document is the general rule. The owning Tier 2 artifacts carry the detail;
do not restate them here.

## The eight parities

| # | Parity | Rule | Failure mode observed |
|---|---|---|---|
| P1 | **Status** | One status vocabulary across `feature_list.json`, the harness doc, the pack doc, `docs/feature-packs/README.md`, `open-blockers.md` and `implementation-status.md`; a receipt date/id is cited wherever a pass is claimed. | 005 registry `runtime-certified` while five docs still said `blocked` / "not passed". |
| P2 | **Requirement IDs** | Every new/changed `FR-*`, `NFR-*`, `ER-*`, `D-*` and decision ID exists in the spec, source-clause ledger, acceptance contract, tasks, enforcement ledger and the external canonical source, or the divergence is recorded as an explicit blocker. | 005 `FR-016`/`ER-09`/`NFR-01..06` existed only in `spec.md` + checklist; absent from `feature.yaml`, source-clause ledger, acceptance contract and enforcement ledger. |
| P3 | **Obligation ↔ evaluator** | Every obligation row has a non-null evaluator (file/test id) **or** an explicit `written-only`/`blocked` disposition with owner and exact rerun command. `"evaluator": null` with no disposition blocks admission. | 005 enforcement ledger: 59/59 obligations marked `written-only` with no executable evaluator binding, despite a controller receipt. |
| P4 | **Consumer families** | Every consumer family is enumerated with its own entrypoint, worker/task, writer and artifact parse; independent artifacts are not collapsed into a shared helper. Includes every HRA/audit download workbook and derived column. | 004/005 matrix named "generic/config/tabular writers" without enumerating the HRA workbooks or the `Chuyên cần` column. |
| P5 | **Derived-value authority** | A derived value with an ambiguous unit or source interval has an authority-ledger row (owner, environment, effective date, expiry, falsification) before code, and the evaluator asserts unit + boundary + control. | 004 leave-clip and audit day-off semantics had code before the `AL-ATT-BONUS-02/03` rows were linked to evaluators. |
| P6 | **Field contract** | Every new/changed field declares type, units, mutability and UI post-back, one tuple per representation (stored, displayed, imported), with the rendered error oracle. | 005 `seniority` (AITIMELOG-1754) had no tuple until after the escape. |
| P7 | **Receipt ↔ docs** | When a controller/worker receipt exists, the harness records run id, date, scenario count, `product_verdict`, `closure_eligible` and the exact surface; no doc may still say "not passed". Absent evidence is marked `blocked` with rerun. | 005 harness "Open environmental blocker — not passed" after the 17/17 receipt. |
| P8 | **Index freshness** | Counts, ID ranges, links and statuses in READMEs and indexes are regenerated after any add/remove; no stale range or orphan link survives the change. | 005 README directory line still said `FR-001–FR-015 … ER-01–ER-08` after addition; pack index row stale. |

## Pre-admission parity gate (copy into the spec checklist)

- [ ] **P1 Status**: all six status surfaces read the same value; any pass cites its receipt id/date; vocabulary distinctions are stated.
- [ ] **P2 Requirement IDs**: grepped every new/changed ID across `spec.md`, `source-clause-ledger.json`, `acceptance-contract.md`, `tasks.md`, `enforcement-ledger.json` and the external `feature.yaml`; either present everywhere or recorded as a blocker.
- [ ] **P3 Obligations**: `enforcement-ledger.json` has no undispositioned `evaluator: null`; every obligation names an executable evaluator or an explicit `written-only`/`blocked` state with owner + rerun.
- [ ] **P4 Consumers**: consumer matrix (P4) enumerates every family with concrete entrypoint/worker/writer/artifact; HRA/audit workbooks and derived columns are separate rows.
- [ ] **P5 Authority**: every ambiguous derived value links an authority-ledger row and a boundary+control evaluator.
- [ ] **P6 Field contract**: every new/changed field has the four declarations per representation.
- [ ] **P7 Receipt**: the harness records the controller receipt or a `blocked` rerun command; no stale "not passed".
- [ ] **P8 Index**: re-ran the range/link/count check; no stale README/index.

## Commands (repo-local, run before admission)

The primary deterministic check for all eight parities (P1–P8) is the machine specification linter:

```bash
# Full deterministic parity verification
python3.12 scripts/lint_spec.py --spec specs/<pack> --stage ready --format json
```

Targeted manual inspection commands:

```bash
# P1: status across surfaces (expect one value per pack)
grep -nE '"(id|status)"' feature_list.json
grep -nE '`blocked`|`runtime-certified`|`pass`|`active`|`review-required`' \
  docs/harness/<pack>.md docs/feature-packs/<pack>.md docs/feature-packs/README.md

# P2: a new requirement ID must appear in every ledger and the external source
ID=FR-016; PACK=<id>
grep -rn "$ID" specs/*/<pack>*/ 2>/dev/null
grep -n "$ID" /home/ubuntu/.config/reasonix/workspaces/web-server/.reasonix/source/features/$PACK/feature.yaml

# P3: obligations without an executable evaluator or a written-only/blocked disposition
python - <<'PY'
import json
rows=json.load(open('specs/<dir>/enforcement-ledger.json'))
bad=[r.get('obligation_id') for r in rows
     if r.get('evaluator') in (None,'')
     and r.get('enforcement_state') not in ('written-only','blocked','not-applicable')]
print("undispositioned:", bad)
PY

# P8: stale ranges/links in spec READMEs (adjust the old range)
grep -rn "FR-001–FR-0" specs/*/README.md
```

Record the command output in the `.assets/` run evidence; a passing document
validator or `test -e` is not parity evidence.

## Worked example (packs 004 / 005, 2026-09-14)

The 2026-09-14 audit of `004-attendance-bonus` and `005-audit-employee-update`
found P1 (status divergence), P2 (new IDs unsynced), P3 (59 written-only evaluator
bindings),
P4 (HRA workbooks omitted), P5 (authority not linked), P7 (stale "not passed")
and P8 (stale README range). Every class maps to a row above; run the gate in
the same change that introduces the requirement or flips the status.

## Detail references

- [spec-lint.md](spec-lint.md) — deterministic machine specification linter.
- [docs/spec-lint/README.md](../spec-lint/README.md) — comprehensive spec-lint engineering and algorithmic documentation hub.
- [checklist-index.md](checklist-index.md) — gate inventory and symptom routing.
- [requirements-taxonomy.md](requirements-taxonomy.md) — FR/NFR categories, field
  contract and the requirements-minimum checklist.
- [consumer-matrix.md](consumer-matrix.md) — consumer-family trace guard.
- [measurement-rubrics.md](measurement-rubrics.md) — closure conjunction and
  status scales.
- `.specify/memory/constitution.md` — Authoring Laws and the admission parity
  gate.
- `docs/agent-memory/document-writing-checklist.md` — design/spec writing gate.
- `docs/feature-packs/README.md` — pack index status reconciliation.
- Harness policy: `docs/general_harness/harness.md`.
