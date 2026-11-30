# Consumer Matrix

Status: standards (2026-09-12). Owner: product/domain maintainer and harness maintainer.
Authority: general document. Details and acceptance remain in the referenced
canonical sources.

This document answers one question before closure: **which user-visible paths
consume the value being changed?** Source-family coverage answers which input
facts can produce a value; consumer-family coverage answers which outputs consume
it. Both are required for transformed-output changes.

## Consumer family

A **consumer family** is a distinct user-visible or machine-visible path that
independently shapes, renders, exports, transports or persists the same value.
Two paths are different families when they can fail independently, even if they
share a page, serializer, helper or fixture. Picker setup, aggregation export,
tabular export, audit download, dashboard total and history row are separate
closure targets.

| Code | Consumer family | Typical entrypoint |
|---|---|---|
| L | list/table | list view/serializer, table render |
| D | detail | detail/retrieve view, modal reopen |
| P | picker/search | picker/filter endpoint, options payload |
| Pr | preview | on-screen preview before export |
| NR | normal report | `/api/v1/reports/employee-aggregation/*` |
| TE | tabular export | tabular/statistical report path |
| WX | workbook/async export | worker-backed download, parsed artifact |
| EM | email/notification delivery | delivery task, email worker, progress status |
| DB | dashboard | dashboard overview/roll-call reads, cards |
| HA | history/audit | history rows, HRA entries, audit trail |
| HRA | HRA projection | HRA read model/projection builder |
| HRE | HRE projection | HRE persisted attendance/derived rows |
| API | API contract | request/response shape, validation, status |
| WT | worker/task | Celery/Faust task, async side effect |
| PW | partner webhook/sync | outbound/inbound partner payload |
| CI | cache/derived index | cached summary, derived index, read model |
| KPI | KPI aggregate | employee-level totals, roll-ups |

## Change -> affected consumers matrix

Cell grammar: `U <reason>` = must-update; `V <reason>` = must-verify;
`- <reason>` = not-applicable. Reason codes below the table. Blank is a failure.

Reason codes: `id` identity/ownership; `null` omitted/null/blank/zero/empty-list;
`scope` tenant/branch/group scope; `order` `code ASC, name ASC, id ASC`;
`range` half-open timezone-aware range; `hist` historical window; `del`
`deleted_at`/`is_deleted` lifecycle; `calc` computed/derived value; `shape`
serializer/payload shape; `auth` permission/role; `art` artifact/workbook cell;
`async` async/worker path; `label` source precedence/labels; `cache` cache
invalidation; `tz` timezone.

| Data category \ Consumer | L | D | P | Pr | NR | TE | WX | EM | DB | HA | HRA | HRE | API | WT | PW | CI | KPI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Employee identity fields (id/code/name/CCCD) | U id | U id | U id | V id | V id | V id | V id | V id | V id | U id | V id | V id | U shape | V id | U shape | U cache | V id |
| Employment/join/rejoin/deletion dates | U del | U del | U hist | V hist | U range | U range | U hist | V null | U hist | U hist | U hist | U hist | U shape | U hist | V shape | U cache | U hist |
| Seniority/computed read-only fields | V calc | U calc | - calc | V calc | U calc | V calc | V calc | - calc | V calc | V calc | V calc | V calc | V shape | V calc | - calc | U cache | V calc |
| Department/branch | U order | U scope | U scope | V scope | U scope | U scope | U scope | V scope | U scope | U scope | U scope | U scope | U shape | U scope | V shape | U cache | U scope |
| Shift/assignment | U range | U range | V range | V range | U range | U range | U range | - range | U range | V range | U scope | U range | U shape | U async | - range | U cache | V range |
| Raw punch | V id | V id | - id | V null | V null | V null | V art | - id | V null | U id | U async | V id | V shape | U async | U shape | U cache | V calc |
| Attendance derived | U calc | U calc | - calc | U calc | U calc | U calc | U art | V calc | U calc | U calc | U calc | U calc | V shape | U async | U shape | U cache | U calc |
| Leave: short/paid/holiday/maternity | U calc | U calc | V range | U calc | U calc | U calc | U art | V calc | U calc | U calc | U calc | U calc | U shape | U async | U shape | U cache | U calc |
| Overtime | U calc | U calc | V range | U calc | U calc | U calc | U art | V calc | U calc | U calc | U calc | U calc | U shape | U async | U shape | U cache | U calc |
| Audit group | U scope | U scope | U scope | V scope | V scope | V scope | V scope | - scope | U scope | U scope | U scope | V scope | U shape | U scope | V shape | U cache | V scope |
| Report rule | U shape | U shape | - shape | U shape | U shape | U shape | U art | - shape | V shape | V shape | U shape | V shape | U shape | V shape | - shape | U cache | V calc |
| Classification/boolean/scope flag (e.g. `is_audit_only`, role/group flag) | U scope | U scope | U scope | V scope | U scope | U scope | U scope | V scope | U scope | U scope | U scope | U scope | U shape | U scope | V shape | U cache | U scope |
| Upload override | U label | U label | - label | U label | U label | U label | U art | V label | U label | U label | U label | V label | U shape | U async | V shape | U cache | U label |
| Partner payload | V shape | V shape | - shape | - shape | V shape | V shape | V shape | V shape | V shape | V shape | V shape | V shape | U shape | U async | U shape | V cache | V shape |
| Permissions/roles | U auth | U auth | U auth | U auth | U auth | U auth | U auth | V auth | U auth | U auth | U auth | U auth | U auth | U auth | U auth | U auth | U auth |

## Mandatory normalization and boundary rules

| Rule | Required consumer treatment |
|---|---|
| Omitted vs null vs blank vs zero vs empty-list | Preserve the distinction end to end. `PATCH`/`PUT` must keep omitted fields, mutate explicit `null`/empty only when the contract says so, and render 4xx at the owning field. Never collapse `[]` into `null`, `0` into blank, or blank into omitted. |
| `is_deleted` derived from `deleted_at` | `Employee.is_deleted` is derived, never a second source of truth. Current lists/selectors/reports exclude deleted employees; historical window contracts may include one while employment overlaps. Verify each consumer independently. |
| Scope before feature filters | Every query is scoped by tenant/client and authorized branch/group **before** feature filters. A filter must never widen scope or leak a foreign group. |
| Ordering | `code ASC, name ASC, id ASC` (an explicit status partition may precede; chronological reports may use code/name/id ties). No unstable pagination across pickers, lists, exports, history and audit. |
| Half-open timezone-aware ranges | Ranges are `[start, end)` and timezone-aware. Overnight ownership and business dates resolve at event time; a range boundary must not double-count or drop an edge day. |
| Historical window vs current list | A current list excludes deleted employees; a historical window/report may include a deleted employee whose employment overlaps. Both are separate consumers and both need proof. |
| Source precedence | Raw facts, adjusted facts, upload override and projections keep explicit precedence. HRE may feed HRA; HRA must not write HRE state. Verify the precedence label on the same surface that renders the value. |
| Async consistency | After a mutation, derived consumers must settle without manual refresh. Repeat the same read; alternating values are a read-source failure, not flakiness. |

## Consumer-family trace table

Before closure, record this table in the `.assets/` run evidence. Prose analysis
and listing consumers only create the worklist; they are not closure.

| Consumer family | Entrypoint | Call chain traced? | Same-consumer verification | Evidence | Status |
|---|---|---|---|---|---|
| `<page/list/export/dashboard>` | `<route/view/task>` | `<files/functions or codegraph_trace result>` | `<browser/workbook/API assertion>` | `<output path>` | `covered/blocked/not-applicable` |

Proof rules:

- Same-consumer verification: the proof that closes a row must exercise the row's
  own path. A page row needs the live page and browser-captured request; a
  workbook row needs the live trigger, poll and parsed artifact; a dashboard row
  needs rendered totals and repeated stable reads.
- Do not promote a row because it shares a helper, serializer, task utility,
  query builder, cache or fixture. Shared code does not prove every consumer uses
  it. Trace each runtime call chain from its own entrypoint to the fixed helper
  and to the final output; record an explicit gap such as "calls merge but not
  overlay".
- `pending` is allowed during work but **no `pending` row may remain at closure**.
  Allowed terminal statuses are `covered`, `blocked`, `not-applicable`.
- Worker-backed downloads need the live async trigger -> one task id -> poll ->
  parsed artifact, plus a control row. Direct ORM/service/synchronous-task output
  is control evidence only.
- If a row cannot be exercised, mark it `blocked` with the missing account,
  fixture, route, task or artifact and the next repair step. A blocked required
  consumer is not a pass.

## Deterministic consumer-enumeration rule (all new/changed entities and fields)

The `is_audit_only` worked example below is one instance of a rule that applies to
**every** new or changed entity or field, and especially to a boolean,
classification or scope flag: before closure, enumerate **all** consumer families
in the table above with a concrete entrypoint each. A flag added to one model
without this enumeration is the AITIMELOG-1753 root cause (Dashboard overview and
Shift Management omitted from `specs/005-audit-employee-update/consumer-research.md`).
"List a few pages" is not enumeration. At minimum the enumeration must name, with
the exact route/view/task or file that owns it:

| Required coverage | Concrete entrypoint example |
|---|---|
| Dashboard overview | `/api/v1/dashboard/charts/overview/` (and `.../rollcall/`, `.../rollcall/branches/`) |
| Rollup / shift department counts | Shift Management `/work-schedule/shifts/`; assignment-count query in `apps/branch_management/services/shifts.py` |
| Pickers / search | picker/filter endpoint and options payload |
| Normal report | `/api/v1/reports/employee-aggregation/*` |
| Tabular export | tabular/statistical report path |
| HRA / audit projection | HRA read model/projection builder and `/api/v1/audit/*` |
| Worker / artifact path | Celery/Faust task plus parsed workbook/artifact |

This is the consumer half of the Mutation Closure Rule
(`docs/general_harness/harness.md`); the source half is the Source-Family Escape
Guard. A classification/boolean/scope flag is never allowed to update only the
model and the list page it was introduced on.

## Per-mutated-field closure contract

For **every** new or changed field, the change artifact must contain all three of
the following. A partial contract is a blocker, not a documentation gap. This is a
mandatory artifact for CT-03 (domain change) and CT-05 (API/contract/field change)
in [change-taxonomy.md](change-taxonomy.md).

1. **Four field declarations** from
   [requirements-taxonomy.md](requirements-taxonomy.md) — type, units, mutability,
   UI post-back — one tuple per representation (stored, displayed, imported).
2. **One consumer-closure row across all consumer families** in the matrix above,
   each with a concrete entrypoint (`route/view/task`), the call chain traced and a
   same-consumer verification. A blank cell, or promotion because a helper is
   shared, is a failure.
3. **An error-envelope mapping** for both paths:
   - 4xx field validation -> owning field, stable error code, localized message;
   - HTTP `200` carrying a per-row error list (batch/partial-failure) -> row/line
     identity + column/field name, stable code, localized message, and the
     frontend-renderable key that makes the rendered toast non-empty.

The envelope shape (top-level fields vs a nested `results`/`summary`) and the
frontend unpacker must agree; see the "Error envelope / frontend coherence" NFR in
[requirements-taxonomy.md](requirements-taxonomy.md) and AITIMELOG-1756.

## Worked example — `Employee.is_audit_only`

Context: an audit-only employee record is created in the Audit domain. HRE
consumers must not treat it as an ordinary HRE employee, while the Dashboard
overview and scoped Shift Management department counts must still include it
where the product requires it. This document states consumers to check, not the
implementation fix.

| Consumer family | Required check |
|---|---|
| HRE list/table and detail | Audit-only employee must not appear as an ordinary HRE employee. |
| HRE normal report and tabular/workbook export | Aggregation SQL and workbook rows must not include audit-only employees (`report_roll_call`, `report_employee_aggregation` filter on `is_audit_only`). |
| HRE picker/search | Picker options must not offer audit-only employees to HRE flows. |
| HRA projection and HRA export | Audit-only membership must resolve under HRA scope, not HRE scope. |
| HRA report download workbooks (generic/config/tabular) | Each is an independent artifact consumer: parse effective profile metadata and the `Chuyên cần Tháng X` cell; the audit lane resolves Saturday/Sunday from `ReportRuleGroup`, not `Branch.dayoffs_of_week` (`AL-ATT-BONUS-03`). The CBNV-list export or HRE workbook does not cover it. |
| Dashboard overview | Overview cards/totals must count audit-only employees where the product requires; verify each overview read independently. |
| Dashboard roll-call | Roll-call totals and department breakdown must agree with the overview for the same scope. |
| Shift Management scoped department counts | Department counts must remain scoped to the authorized branch/group and must not silently drop audit-only members. |
| Leave/short-leave/paid-leave services | Services filter `employee__is_audit_only=False`; verify HRE leave flows exclude audit-only and no HRE write mutates audit-only state. |
| API contract | Serializers/serializers-v2 must expose the flag consistently and preserve 4xx/scope semantics. |
| Cache/derived index | Any cached department/headcount summary must be invalidated and re-read after the flag changes. |

## Detail references

- Harness policy (Consumer-Family Trace Guard, Source-Family Escape Guard,
  Risk Classification, Mutation Closure Rule, Validation Domains):
  `docs/general_harness/harness.md`.
- Source-family matrix generator: `docs/harness/source-family-matrix.md`.
- UI contract families and consumer-family split:
  `docs/harness/ui-interaction-matrix.md`.
- Report/export consumers: `docs/harness/report-export.md`.
- Authoring Laws 2, 6, 9, 10: `.specify/memory/constitution.md`.
- Knowledge hierarchy and fact-to-consumer trace:
  `docs/agent-memory/feature-knowledge-index.md`.
- Routing contract: `AGENTS.md`; architecture boundaries and domain routing: `docs/standards/domains.md`.
- Feature routing registry: `feature_list.json`.
- Feature-pack index: `docs/feature-packs/README.md`.
