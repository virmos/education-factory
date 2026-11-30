# Spec Lint

Status: standards (2026-09-14). Owner: harness maintainer and documentation
maintainer. Authority: general document. Details and acceptance remain in the
referenced canonical sources.

## Purpose

Spec lint is the deterministic static check that tells an author which
specification obligations are missing, inconsistent, or unsupported by evidence.
It is one command with a machine-readable report and a fixed exit code. It is the
executable half of the [spec-tightness-parity.md](spec-tightness-parity.md)
gate; the rule-by-rule policy stays in the owning standards documents, linked
below.

Comprehensive engineering and algorithmic documentation lives in the dedicated guide hub:
- Master Index & Quickstart: [docs/spec-lint/README.md](../spec-lint/README.md)
- [01. High-Level Architecture & Design](../spec-lint/01-high-level-architecture.md) — boundaries, lifecycle stages, POSIX exit code protocol.
- [02. Engine Algorithms & Rules](../spec-lint/02-engine-algorithms-and-rules.md) — AST/table parsers, `SpecGraph`, 16 parity + 4 structural algorithms, 121 unit tests.
- [03. Policy, Schemas & Manifests](../spec-lint/03-policy-schemas-and-manifests.md) — rule catalog, JSON Schema draft 2020-12, lockfile, pilot manifests.
- [04. Workflow, CI & Repository Integration](../spec-lint/04-workflow-ci-and-integration.md) — Spec Kit prerequisites, CI pipeline, exit code preservation.
- [05. Enforcement Coverage Ledger](../spec-lint/05-enforcement-coverage-ledger.md) — escape corpus, boundary rules, evaluators and local controls.

## Static versus runtime boundary

A passing static run certifies **only the checks it declares**. It is not product
acceptance:

- A static pass is not a runtime pass. The existing same-consumer harness,
  independent challenge, and fresh evidence remain required for admission.
- A declared evaluator is not executed evidence. The linter distinguishes
  planned, written, bound and executed evidence; it never upgrades a written-only
  obligation to a pass.
- `authoring` and `pre-tasks` results must never be translated into readiness or
  acceptance. An absent later-stage artifact is neither an error nor an implied
  pass at an earlier stage.
- Machine checks cannot prove that an expected result is correct, that a prose
  question is thoughtful, or that every hidden code consumer was found. Those
  gaps are closed by independent review and runtime checks, recorded explicitly.

The engine is a thin launcher over an external bundle. This repository owns the
rule catalog, the schema, the per-spec manifests, the templates and the CI
workflow; the engine, parsers and fixtures live under the external harness
workspace (see [feature_list.json](../../feature_list.json)
`harnessDocs.harnessSourceRoot` and `harnessDocs.specLintEngineRoot`). Do not add
validation logic to this repository.

## Stages and exit codes

The four stages run in the order `authoring → pre-tasks → ready → admission` and
match the lifecycle gates in
[machine-spec-linters-implementation-plan.md](../architecture/machine-spec-linters-implementation-plan.md).

| Stage | Requires | Claims |
|---|---|---|
| `authoring` | available artifact schemas, source accounting, scoped placeholders | a draft report only; `ready_eligible: false` |
| `pre-tasks` | spec and plan consumers, fields, decisions, lenses and scenarios | enough to generate tasks; no task graph claim |
| `ready` | full parity and task graph, planned evaluator binding per obligation | no runtime acceptance claim |
| `admission` | ready checks plus a current evidence manifest and receipt validation | the current window only |

Exit codes are exact and must be propagated unchanged:

| Exit | Meaning | Required response |
|---|---|---|
| `0` | all applicable checks for the requested stage completed successfully | report stage and input digest; do not promote the stage |
| `1` | complete evaluation found violations | correct the named source or relationship and rerun the same stage |
| `2` | evaluation incomplete: missing mandatory input, unsupported schema, malformed engine input, timeout, or internal failure | restore the named dependency or fix the engine; keep the gate blocked |

Malformed existing content is a violation; a missing mandatory input is an
incomplete evaluation. If both occur, exit `2` is returned and every diagnostic
is retained. The following can never produce a successful required check: zero
selected specs, unknown rule IDs, invalid baselines, unknown stages, and a
nonzero exit mapped to success.

## Commands

Run from the repository root using Python 3.12 (with pinned dependencies from
`docs/standards/spec-lint-requirements.lock`). The command is identical locally and in CI:

```bash
python3.12 scripts/lint_spec.py --spec <dir> --stage <stage> --format json
```

Common forms:

```bash
# Validate specific spec at ready stage
python3.12 scripts/lint_spec.py --spec specs/005-audit-employee-update --stage ready --format json

# Validate with report output file
python3.12 scripts/lint_spec.py --spec specs/005-audit-employee-update --stage ready \
  --format json --report .assets/spec-lint/report.json

# Validate changed specs since base branch
python3.12 scripts/lint_spec.py --changed-since develop --stage ready --format json

# Validate all registered specs
python3.12 scripts/lint_spec.py --all --stage ready --format json

# Verify engine lock against pinned bundle digest
python3.12 scripts/lint_spec.py --verify-lock docs/standards/spec-lint-engine.lock.json

# Re-emit lockfile after reviewed engine/catalog update
python3.12 scripts/lint_spec.py --emit-lock docs/standards/spec-lint-engine.lock.json

# Spec Kit workflow action gate (thin wrapper, does not promote status)
.specify/scripts/bash/spec-lint-gate.sh tasks --spec specs/005-audit-employee-update
```

The launcher resolves the external bundle from `--harness-root`, then
`WEB_SERVER_HARNESS_ROOT` / `REASONIX_HARNESS_ROOT`, then
`feature_list.json.harnessDocs.harnessSourceRoot`, then
`<repo>/scripts/harness`. If the bundle is missing it exits `2`.

## Repair workflow

1. Read the JSON report; each diagnostic names `rule_id`, `stage`, `severity`,
   `spec_id`, the artifact path with a line or JSON pointer, the related
   requirement/obligation/consumer IDs, expected versus actual, the owning policy
   reference, and repair guidance.
2. Repair the owning artifact or the declaration in `lint-manifest.json`. Keep
   ledgers authoritative; do not copy ledger contents into the manifest.
3. Rerun the exact same stage and command. Do not downgrade the stage to pass.
4. Repairs to source clauses, consumers, fields or evaluators invalidate any prior
   acceptance evidence; re-run the affected gate.

## Rule catalog ownership

`docs/standards/spec-lint-rules.json` is the versioned catalog. It maps every rule
ID to its owning policy section, applicability, stage, severity, blocking flag,
owner and named evaluator. It is the single source of rule intent; the engine
implements it and refuses unknown blocking rules. Change the catalog only with a
matching engine update and a fresh negative control.

## Schemas and supported versions

- Manifest schema: [`docs/standards/spec-lint.schema.json`](spec-lint.schema.json)
  (JSON Schema draft 2020-12). The manifest `schema` value **must** be
  `spec-lint-manifest/v1`. Unknown top-level properties are rejected. An
  unsupported version is an incomplete evaluation (exit `2`), not a pass.
- Rule catalog schema: `spec-lint-rules/v1`, owned by
  `docs/standards/spec-lint-rules.json`.
- Supported manifest schema versions: `spec-lint-manifest/v1` only. A new
  version requires a schema file, an engine compatibility declaration and a
  migration note here in the same change.

## Engine lock and pinned bundle

The engine is externally owned, so CI must prove it ran the reviewed bundle:

- `docs/standards/spec-lint-engine.lock.json` pins the engine bundle digest, the
  engine version/minimum and the rule-catalog digest. Regenerate it only in the
  same change that reviews an engine or catalog update:
  `python3 scripts/lint_spec.py --emit-lock docs/standards/spec-lint-engine.lock.json`.
- CI verifies it before linting:
  `python3 scripts/lint_spec.py --verify-lock docs/standards/spec-lint-engine.lock.json`.
  A missing bundle, missing lock or digest mismatch is an incomplete evaluation
  (exit `2`) that stays blocked; it is never mapped to success.
- Rollback pins the last compatible engine and rule schema. If no compatible
  engine is available, CI reports a blocked evaluation and no run is claimed.

## Manifest declaration semantics

- `changedRequirementIds` scopes requirement-coverage checking to the listed IDs
  **only before the `ready` stage**. At `ready` and `admission` the linter ignores
  it and evaluates full parity, so a diff-scoped list can never hide an
  uncovered requirement. An empty or absent list means "all requirements".
- `consumers.required` is a non-empty list of the independent consumer families
  the change must reach; `consumers.instances` gives each family its own
  entrypoint, writer and artifact. A family that reuses another's artifact is a
  collapse unless a `reviewedExclusion` is recorded.
- `fields` carries one contract tuple per representation (`stored`, `displayed`,
  `imported`); `units` must be explicit even when dimensionless, and a
  `read-only-display` representation must not set `postBack: true`.
- `authority.decisions` lists the `AL-*` rows the spec relies on; the linter
  resolves each to the authority ledger, checks its expiry/supersession at the
  run clock and requires an evaluator link.
- `sourceConservation` may pin clause IDs and per-file sha256 digests so a
  refreshed clause ledger cannot silently drop source text.

## Baseline and exception expiry

A legacy exception is a recorded, narrow baseline entry, never a blanket ignore:

- Each baseline entry names the exact rule, entity and source digest, plus an
  owner and an expiry date.
- New or worsened findings always block; a touched obligation must satisfy the
  full rule even if a baseline exists for an untouched row.
- A baseline is never refreshed automatically in CI and never hides missing
  runtime evidence at admission. An expired baseline blocks.
- `lint-manifest.json` reviewed exclusions (`reviewedExclusion`) are the
  per-consumer equivalent: they are explicit, reviewer-owned and must be
  re-justified, not silently inherited.

## Enforcement Amendment & Escape Repairs (2026-09-15)

The `specs/006-spec-lint-enforcement` work package adds deterministic escape repairs
to the validator system, expanding the unit test suite to **121 tests** (run with
`PYTHONPATH=<bundle>/validators python3.12 -m pytest <bundle>/tests`).

Key enhancements:
- **Boundary & Input Rules**: `SL-INPUT-SCHEMA` (rejects unknown properties or invalid manifest shapes),
  `SL-INPUT-VERSION` (rejects unsupported manifest schema versions), `SL-INPUT-PATH`
  (path traversal and symlink guards), `SL-INPUT-MISSING` (unresolvable canonical pointers).
- **Admission Trust & Windows**: `SL-RECEIPT-UNTRUSTED` (fixture receipts cannot claim
  trusted admission), `SL-RECEIPT-STALE` (window ordering and expiry), `SL-RECEIPT-SCOPE`
  (foreign subject/project/environment rejection), `SL-RECEIPT-DIGEST` (input hash binding).
- **Source Conservation**: `SL-SOURCE-CONSERVATION` (coordinated clause deletion detection),
  `SL-SOURCE-STALE` (comment body edits / digest mismatches).
- **Tightened Parity Rules**: `SL-P3-002` (evaluator must reference the obligation's
  specific requirement), `SL-P4-001` (required consumer families require concrete instances),
  `SL-P6-001` (declared data surfaces require explicit field contracts), `SL-S1-001` (failure lenses
  require concrete scenario links), `SL-S4-001` (strict placeholder rejection: `TBD`/`T.B.D.`).
- **Reporting & Workflow**: Separation of `accounting_complete` from `transition_eligible`,
  `claimScope` tracking, `--subject kind:id` and `--scope-only` flags, and the thin gate wrapper
  `.specify/scripts/bash/spec-lint-gate.sh`.
- **Status & Trust Boundary**: Engine enforcement is implemented and locally verified;
  OP-01 (read-only trusted admission receipt provider) remains an external dependency, so
  real admission returns exit 2 until the provider is provisioned.

## Detail references

- [docs/spec-lint/README.md](../spec-lint/README.md) — comprehensive spec-lint documentation hub.
- [docs/spec-lint/01-high-level-architecture.md](../spec-lint/01-high-level-architecture.md) — architecture, stages, and POSIX protocol.
- [docs/spec-lint/02-engine-algorithms-and-rules.md](../spec-lint/02-engine-algorithms-and-rules.md) — engine internals, AST parsing, and rule algorithms.
- [docs/spec-lint/03-policy-schemas-and-manifests.md](../spec-lint/03-policy-schemas-and-manifests.md) — schemas, catalogs, and manifests.
- [docs/spec-lint/04-workflow-ci-and-integration.md](../spec-lint/04-workflow-ci-and-integration.md) — Spec Kit, CI pipeline, and templates.
- [docs/spec-lint/05-enforcement-coverage-ledger.md](../spec-lint/05-enforcement-coverage-ledger.md) — escape corpus and control ledger.
- [specs/006-spec-lint-enforcement/README.md](../../specs/006-spec-lint-enforcement/README.md) — escape repair and enforcement planning package.
- [spec-tightness-parity.md](spec-tightness-parity.md) — the eight parities.
- [measurement-rubrics.md](measurement-rubrics.md) — acceptance scales and the
  definition of green.
- [consumer-matrix.md](consumer-matrix.md) — consumer families, per-mutated-field
  closure contract.
- [requirements-taxonomy.md](requirements-taxonomy.md) — requirement and
  field-contract minimums.
- [scenario-generation.md](scenario-generation.md) — the five failure lenses.
- [authority-ledger.md](authority-ledger.md) — authority decisions, supersession
  and expiry.
- [checklist-index.md](checklist-index.md) — applicable checklists and gates.
- [machine-spec-linters-implementation-plan.md](../architecture/machine-spec-linters-implementation-plan.md)
  — architecture, ownership and rollout.
- [spec-lint-rules.json](spec-lint-rules.json) — rule catalog.
- [spec-lint.schema.json](spec-lint.schema.json) — manifest schema.
- [spec-lint-engine.lock.json](spec-lint-engine.lock.json) — engine bundle cryptographic lock.
- [spec-lint-requirements.lock](spec-lint-requirements.lock) — pinned engine runtime dependencies.
- `.specify/templates/spec-template.md`, `plan-template.md`, `tasks-template.md` —
  readable tables that mirror the machine declarations.
- `.specify/scripts/bash/check-prerequisites.sh` — spec workflow prerequisite
  discovery.
- `.specify/scripts/bash/spec-lint-gate.sh` — Spec Kit stage-transition gate wrapper.
- `.github/workflows/spec-lint.yml` — reproducible CI gate.
