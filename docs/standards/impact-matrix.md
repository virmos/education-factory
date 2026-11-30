# Impact Matrix

Status: standards (2026-09-12). Owner: product/domain maintainer and harness maintainer.
Authority: general document. Details and acceptance remain in the referenced
canonical sources.

This document answers one question before any edit: **what does this change
touch, and what must be rerun?** Every blast radius is computed from the change
surface, the feature routing registry and the consumer matrix, then escalated
through GitNexus impact before code is written.

## Change surface -> impact matrix

| Change surface | Affected layers | Affected domains | Affected packs/docs | Required proof / `runWhenChanged` | Escalation |
|---|---|---|---|---|---|
| Django model/field | model -> migration -> serializer -> service -> API -> tasks -> read models | attendance, employee lifecycle, leave, shift | every pack whose `runWhenChanged` matches the app/model | migration test + model/service tests + owning pack harness + verify non-obvious frontend consumers (dashboard overview, rollup/shift counts, pickers) through `consumer-matrix.md`, because such a consumer can exist without any frontend file change | GitNexus upstream; warn HIGH/CRITICAL before edit |
| Service/use-case | domain -> application -> ports | calculation, precedence, ownership | recompute, leave, overtime, HRA, report | service tests + scenario YAML + consumer rows | callers list; shared helper does not close siblings |
| Serializer | payload shape -> frontend types -> API consumers | API payload conventions | `api-payload-conventions` + all request-building packs | omitted/null/blank/zero/empty + 4xx field tests | impact on every frontend store/transformer |
| View/endpoint | URLconf -> permission -> view -> service -> response | routing, scope, auth | pack owning the `backendUrls` entry | API contract + browser-captured request | scope/IDOR + forbidden endpoint assertion |
| Celery/async task | task registration -> worker -> artifact/status | async, export, email, projection | `report-export`, `entry-ingestion-pipeline`, `attendance-recompute-pipeline` | live trigger -> task id -> poll -> parsed artifact + worker provenance | queue/worker image provenance |
| Signal/`on_commit` | save/delete hook -> derived writes -> cache | derived state, materialization | recompute, HRA projection, dashboard | signal/on_commit + backfill + repeated-read test | bulk/import paths bypass signals |
| Frontend component/store/transformer | control -> store -> request builder -> render | UI contract, filters, pickers | `frontendUrls` + UI contract families | browser action + network + rendered/readback | route-specific shared component modes |
| Config/feature flag | settings -> runtime branch -> code path | artifact mode, email delivery, ingestion | packs gated by the flag | both flag states + negative control | deployment contract and rollout check |
| DB migration/backfill | schema -> data -> read models -> reports | historical windows, deleted lifecycle | recompute, HRA, report export | migration + backfill + historical vs current reads | large-table lock/backfill risk |
| Permission/group rule | auth policy -> scoped queryset -> endpoint | authorization, tenant scope | `factory-scoped-authorization` + all route packs | positive + foreign-role/branch negative controls | scope resolved before feature filters |

Escalation rule: run GitNexus `impact({target, direction:"upstream"})` before
editing any symbol and report the blast radius; warn on HIGH/CRITICAL. Run
`detect_changes()` before committing. Cross-repo behavior needs the paired
frontend check at `/home/ubuntu/aitimelog-front-end`.

## Pack routing table (from `feature_list.json`)

`runWhenChanged` shows the count plus representative globs; the authoritative
full list is in `feature_list.json`.

| Pack id | Harness doc | FE | BE | `runWhenChanged` | Automated tests | Status |
|---|---|---|---|---|---|---|
| `group-rule-isolation` | `docs/harness/audit-report-group.md` | 2 | 6 | 7 (`audit/models.py`, `audit/services.py`) | 2 | pass |
| `maternity-projection` | `docs/harness/audit-report-group.md` | 5 | 5 | 17 (`audit/hra_read_model.py`, `audit/services.py`) | 7 | pass |
| `upload-override-precedence` | `docs/harness/audit-report-group.md` | 3 | 6 | 8 (`audit/tasks.py`, `audit/views/report_items.py`) | 3 | pass |
| `overtime-registration-window` | `docs/harness/overtime-registration-window.md` | 2 | 14 | 25 (`branch_management/overtime_utils.py`, `migrations/`) | 9 | active |
| `attendance-recompute-pipeline` | `docs/harness/attendance-recompute-pipeline.md` | 2 | 2 | 39 (`entries/services.py`, `entries/agents.py`) | 20 | review-required |
| `shift-and-assignment-model` | `docs/harness/shift-and-assignment-model.md` | 2 | 4 | 7 (`branch_management/services/shifts.py`, `audit/services.py`) | 3 | pass |
| `short-leave-calculation` | `docs/harness/paid-leave-time-range.md` | 3 | 12 | 14 (`short_leave/models.py`, `short_leave/service.py`) | 5 | active |
| `early-checkout-guard` | `docs/harness/early-checkout-guard.md` | 0 | 0 | 4 (`entries/services.py`, `entries/domain/attendance_day.py`) | 2 | review-required |
| `api-payload-conventions` | `docs/harness/api-payload-conventions.md` | 3 | 9 | 15 (`api/authentication.py`, `branch_management/views/`) | 4 | active |
| `dashboard-rollcall` | `docs/harness/dashboard-rollcall.md` | 0 | 6 | 11 (`dashboard/services.py`, `dashboard/views.py`) | 3 | review-required |
| `hra-audit-group` | `docs/harness/audit-report-group.md` | 8 | 17 | 33 (`audit/models.py`, `audit/scope.py`) | 20 | runtime-certified |
| `report-export` | `docs/harness/report-export.md` | 3 | 6 | 24 (`reports/export_artifacts.py`, `reports/services.py`) | 9 | review-required |
| `shift-default-overtime-direction` | `docs/harness/shift-default-overtime-review.md` | 4 | 0 | 15 (`branch_management/models.py`, `entries/services.py`) | 4 | review-required |
| `aitimelog-1542-1577` | `missing` (external `.reasonix` human-e2e doc) | 5 | 0 | 19 (`branch_management/services/employees.py`, `entries/services.py`) | 4 | active |
| `aitimelog-1578-1586` | `docs/harness/aitimelog-1578-1586-regressions.md` | 1 | 2 | 6 (`reports/`, `entries/domain/attendance_policy_math.py`) | 1 | review-required |
| `entry-ingestion-pipeline` | `docs/harness/entry-ingestion-pipeline.md` | 4 | 7 | 15 (`entries/agents.py`, `entries/punch_acceptance.py`) | 12 | review-required |
| `factory-scoped-authorization` | `docs/harness/factory-scoped-authorization.md` | 14 | 39 | 39 (`accounts/`, `api/`) | 6 | active |
| `partner-sync` | `missing` (`doc: null`) | 0 | 0 | 0 | 1 | review-required |
| `attendance-bonus` | `docs/harness/attendance-bonus.md` | 2 | 3 | 5 (`reports/bonus_snapshots.py`, `entries/domain/attendance_bonus.py`) | 3 | review-required |
| `audit-employee-update` | `docs/harness/audit-employee-update.md` | 1 | 3 | 7 (`audit/bulk*.py`, `audit/employee_profiles.py`) | 4 | blocked |

FE/BE = `harness.frontendUrls` / `harness.backendUrls` counts.

### Count/ID divergence (report, do not silently reconcile)

- The canonical source is `feature_list.json`; the external canonical
  `.reasonix/source/features/*/feature.yaml` mirrors it. Any count/ID divergence
  is a routing gap to report, not to silently reconcile. Do not hardcode the
  count in the global router (`AGENTS.md`); read it from the registry.
- `docs/feature-packs/README.md` now lists **19 pack documents + 1 proposed**
  (`factory-scoped-authorization`) = **20 entries**, including the formerly
  undocumented `attendance-bonus` and `audit-employee-update` (both `blocked`;
  their pack docs now exist under `docs/feature-packs/`).
- `feature_list.json` currently contains **21 features**; the external canonical
  `.reasonix/source/features/` contains **20 `feature.yaml`** directories.
- Outstanding delta: none. Every `feature_list.json` feature now maps to a pack
  doc or a documented alias. `audit-report-group` is a harness-doc alias, not a
  pack id.
- Resolution must update the canonical source, `feature_list.json`,
  `docs/feature-packs/README.md`, this table, each pack's consumers/journeys and
  the harness docs in the same change. Do not choose one count silently.
- Previously-absent repo `docs/harness/*.md` referenced by `feature_list.json`
  are now present in the active tree: `early-checkout-guard`, `dashboard-rollcall`,
  `aitimelog-1578-1586-regressions`, `entry-ingestion-pipeline`,
  `attendance-bonus`, `audit-employee-update`.

## Cross-domain dependency edges

```text
raw entry -> ingestion -> persisted attendance (HRE)
          -> attendance derived -> HRE projection -> HRA projection
          -> reports / dashboard / history / exports (read-only consumers)

audit group scope -> HRA read model + HRA export + dashboard roll-call + history
upload override precedence -> API/list/dashboard/download label + workbook cells
```

Rule: **HRE may feed HRA; HRA must not write HRE state**, and HRA consumers must
not swap `/api/v1/reports/*` for `/api/v1/audit/*` (or reverse). Commit writes
before recompute/publication (`transaction.on_commit()` or outbox); use primary
reads for critical read-after-write/report/HRA/dashboard paths; make retries
generation-safe and idempotent. Keep raw facts, derived attendance and HRE/HRA
projections separate.

## Blast-radius procedure

1. Name the exact symbol/field/route/task and its owning app.
2. Run GitNexus `impact({target, direction:"upstream"})`; list callers and
   downstream writers; warn HIGH/CRITICAL.
3. Select every pack whose `runWhenChanged` glob, `frontendUrls`, `backendUrls`,
   `automatedTests` or `integrationScenarioSources` overlaps the change.
4. For each selected pack read its harness doc and `feature.yaml`; record status,
   consumers, journeys and known gaps before editing.
5. Expand through `consumer-matrix.md`: enumerate every consumer family that
   consumes the value and mark must-update/must-verify.
6. Walk every `frontendUrls` entry: URL, console, request method/path/query/body,
   response, rendered state, re-read after mutation.
7. Close every consumer/journey, including async trigger -> task id -> poll ->
   download -> parsed artifact plus a control row and worker provenance.
8. Run mapped checks and `detect_changes()`; keep exact failures. A dependency
   that blocks exact verification stops the run with the precise blocker and
   rerun command.

## Detail references

- Harness policy (routing algorithm, risk classification, mutation closure,
  validation domains): `docs/general_harness/harness.md`.
- Consumer families and trace proof: `docs/standards/consumer-matrix.md`.
- Source-family matrix: `docs/harness/source-family-matrix.md`.
- UI contract families and open mapping gaps: `docs/harness/ui-interaction-matrix.md`.
- Report/export consumers: `docs/harness/report-export.md`.
- Authoring Laws 2, 6, 9, 10: `.specify/memory/constitution.md`.
- Knowledge hierarchy: `docs/agent-memory/feature-knowledge-index.md`.
- Routing contract: `AGENTS.md`; architecture boundaries: `docs/standards/domains.md`;
  completion checklist: `docs/general_harness/harness.md`.
- Feature routing registry: `feature_list.json`.
- Feature-pack index: `docs/feature-packs/README.md`.
