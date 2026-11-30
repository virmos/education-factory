# Audit employee isolation: acceptance contract

Status: confirmed draft, 2026-09-07. Product decisions D01–D10 in `decisions.md`
have been confirmed and accepted by user. This document, `contracts/interfaces.md`
and `enforcement-ledger.json` define the normative acceptance criteria.
Eight journeys and seventeen scenarios are retained. An obligation is an
independently evaluated assertion within a scenario, not another browser run.

## 1. Meaning of a pack pass

A pass applies only to the recorded source, schema, frontend, worker,
configuration and environment digests. It requires every selected obligation,
including each parameter variant and independent consumer, to be collected,
executed, evidenced and cleaned. Unknown decisions, unbound evaluators,
skips, zero collection, missing child results and unexplained retry-assisted
passes block acceptance. Schema validity and a scenario count are not runtime
evidence. No finite suite guarantees absence of unknown future bugs.

The harness owner must bind every ledger row to a real reusable evaluator,
record its version, and demonstrate that the named wrong behavior fails the
primary assertion. `written-only` and `planned` are not enforced. Contract
checks must reject an omitted observation, unchanged Audit value after a
successful save, wrong employee/group identity, and missing downstream result.
An unrelated setup/import failure does not kill the modeled defect.

## 2. Stable fixture and exact values

Use synthetic run-owned identities; numeric IDs below are logical aliases,
resolved to actual created IDs in the fixture manifest. Do not overwrite live
rows with these IDs. Client 901 owns branches 9101 and 9102; client 902 is the
foreign tenant. Groups 101 and 102 belong to branch 9101. An (91001/NV001)
belongs to both groups. Bình (91002/NV002) is the unchanged nearest control;
add a same-branch nonmember and foreign-branch/tenant employees with colliding
codes. Cường/NV003 does not exist until the create action.

An's HRE title is `Kỹ sư phần mềm`, department 501/code `TECH01`, start date
2024-01-15. Group 101 changes title to `Chuyên viên vận hành`, department
502/code `OPS01`, start date to 2024-06-01. Group 102 has a distinct title
`Kiểm soát viên`; Bình exercises fallback with no override. Compare by actual
employee ID and scope, never code alone. Capture all base employee columns,
pregnancies, assignments, attendance/projections, embeddings and membership
before mutation; only run-owned Audit changes may differ afterward.

## 3. Value and mutation semantics (FR-004/005, ER-02/04)

| Input on an existing override | Required meaning |
|---|---|
| Key omitted | Preserve its existing override. Inherit HRE only if no override exists. |
| Explicit JSON null | Reset that supported scalar override to HRE inheritance. It is not an explicit blank value. |
| `false` / `0` | Store the typed value when valid; never use truthiness fallback. |
| Empty string | Preserve as a value only for a field whose approved validation allows blank; otherwise field-level 400 and no mutation. Never silently reset. |
| Empty object / no-op submission | Preserve every field and membership; no operational side effects. |
| Unknown or unsupported mutable field | Field-level 400, no partial write. Never silently drop it or pass it to HRE. |

For each supported field, test nondefault value → unrelated field update →
omission → explicit reset. Include insurance `true → false`, valid/invalid dates and enum values. Change an inherited HRE value
between reads: Audit inherits the new value while retaining its explicit
overrides. Null reset must become visible immediately and after fresh navigation.
The phone API/model name is `phone_number`, not `phone`. `seniority` is
read-only: post both a localized display value (`"1 tháng 10 ngày"`) and an
integer (`40`) through the Audit REST payload and assert both are ignored, the
stored integer is unchanged, and the key is absent from `validated_data`.
Rejoin date write support is a proposed extension: the current v1 serializer
exposes it; implement, bind and test before claiming FR-004.

Insurance start/end validation must use the effective merged profile, not an
empty serializer instance or HRE values alone. The start date is an explicit
field obligation alongside the end date. Validate end > start and the
disabled-insurance representation. The existing detail serializer omits date
keys when insurance is disabled: pin that representation rather than comparing
raw model dictionaries to public JSON. Per D04/D08, photo upload is stored for
display with biometrics bypassed; pregnancy override is stored in Audit; email,
government ID, and rejoin_date are supported; `seniority` is read-only/computed output.

## 4. Scope, lifecycle and concurrency

Resolve canonical authorization and execution context separately. Per amended D09
(AITIMELOG-1755 / AL-AUDIT-DUALROLE-01), mixed-role accounts
(`GROUP_HRA` + `GROUP_HRE`/`GROUP_HRM`) may perform an HRE update without audit context;
only pure HRA actors without context are rejected, and superusers are exempt. A granted branch differing from the actor's default branch must work where
policy grants it. Payload branch/group/employee/department/source/flag values cannot broaden
authority. Exact statuses must be pinned per route by the binding before
activation; a runtime oracle may not accept arbitrary 403-or-404 alternatives.

Authorized Audit detail/update targets must be active-group members. A
same-branch nonmember is not a fallback-to-HRE case. No active group rejects
create, update and upload without creating rows, jobs or files; multiple active
groups must fail closed rather than selecting an arbitrary group. Test direct
IDs, foreign departments, forged group IDs, task polling and downloads.

One transaction owns employee/override/membership changes. Serialize absent
override creation using a stable parent/membership lock or equivalent database
reservation: locking a nonexistent override is insufficient. Two disjoint
partial updates must preserve both changes; a same-field conflict must follow
implementation-contract.md §7 and never merge fields from different groups.
Duplicate effective codes are structurally prevented: per D01, `code` is strictly
immutable for shared employees in Audit (Invariant 1), and audit-only employees reserve their
`code` in the base `Employee` table under the UNFILTERED `unique_client_employee` constraint
on `(code, branch)` (Invariant 2 Base Reservation). HRE cannot assign or rename to a code held
by an Audit-only employee, and Audit cannot override a shared employee's code, guaranteeing 0% collision risk.

Run A → B → A with distinct values and member sets, including delayed A
responses after B selection. List, detail, form, query cache and exported rows
must show the selected context. In-flight mutations/jobs bind an authorized
context before execution and never silently retarget to the new active group;
per D07/D10, in-flight background jobs complete in captured group context, while
synchronous mutations fail with 409 Conflict if active group switched mid-flight.
Cancellation before submission performs no write; lost responses require readback/reconciliation before retry.

For HRE soft deletion/history, retain the existing exclusive employment cutoff and
no-data roster rules from `docs/harness/audit-report-group.md`. Exercise just
before/at/after cutoff, current list exclusion and historical report eligibility. Audit status-only resignation is distinct: active-status filters exclude it, unfiltered group membership retains it, and status alone invents no employment cutoff.
Per D03, "Xóa nhân viên" in Audit marks `status = "Đã nghỉ việc"` in `HraEmployeeOverride`,
keeping the member in the audit group for historical tracking; HRE `Employee` is never deleted,
soft-deleted, or altered. Resetting an override must not delete shared Employee, another group's overrides or history.

## 5. Independent consumers, shared journey setup

| Existing scenario | Additional obligations using its current journey |
|---|---|
| FR001, E01, E02 | Context/role matrix; no/multiple groups; member, branch, tenant and FK scope; forged fields; authorized nearest control. |
| FR002/003/004 | Actual save, exact changed values and unchanged HRE/control; both v1 write routes and v2 worker variant; full field and transaction/race matrix. |
| FR005 | Omitted/null/false/zero/blank, HRE subsequent update, reset and cancellation; no source object mutation. |
| FR006/007 | Actual create form; exact returned identity/membership; failure rollback; HRE list/detail/search/filter/export/pickers/dashboard/report/recompute/device/partner exclusion. |
| FR008/009 | Immediate and fresh detail/list values; rendered labels and errors; merged search/filter/order/count before pagination, empty set and page-size + 1. |
| FR010 | Synchronous employee workbook plus separate legacy/config/tabular Audit report downloads, report-items, subjects, HRA history and employee filter options. Every writer/read family has its own row in the evaluator result. |
| FR011/012/013 | Observe dispatch and terminal quarantine during already-required create/update/upload actions; qualified HRE positive controls prove probes are live. HRA downstream correctness remains separate from HRE suppression. |
| FR014 | A→B→A and delayed response; membership, list, detail and artifact context; historical cutoff variants. |
| FR015 | Both create-file and update-file, v2 create-file, captured job context, real worker terminal success/failure/retry, partial-file policy, row counts, readback and repeat export. |

V1, v2, partner/OpenAPI, direct-ID features, delete/delete-many/restore and
background readers must be inventoried as support or explicit safe denial.
No new top-level journey is needed for those variants. An unimplemented or
unreviewed variant remains blocked; an aggregate scenario pass cannot hide it.

## 6. Browser, worker, artifact and side-effect proof

Browser mutation evidence is visible action → frontend-built request → response
→ committed read → immediate rendered change → fresh navigation. Include
cancel/reopen, validation error/correction and context departure/return in the
same sessions. API setup followed by opening a page cannot substitute. Assert
exact values, labels, field errors and unchanged sibling; attach console/network
and screenshot evidence. Readonly/disabled controls must not submit stale data.

Employee list export is synchronous. Click the real export control, capture
the response and parse sheet `Danh sách CBNV`: row 3 headers; B name, C code,
D start date `dd/mm/yyyy`, E calendar tenure from effective start_date, F localized gender, G title,
H contract label, I department **code**, J insurance (`Có`/`Không`/blank),
K maternity, L status, M birth date, N government ID, O email, P phone.
Join rows by scoped fixture identity, not a fixed row number after sorting.
The current writer advertises M:P but populates A:L only: per D08,
Audit and HRE export populate all promised columns M:P (birth date, government ID,
email, phone). Expected values come from fixture facts and explicit format rules,
independently of the resolver under test.

Audit report download paths use their actual workers: browser trigger → task
identity/queue/build → bounded polling → same-task download → parsed cells,
row sets, grouping and unchanged attendance totals for metadata-only changes.
Employee list success never closes these separate writers or history/pickers.

For uploads, per D10, file processing is row-by-row with structured error reporting,
blank cells preserve existing values, duplicate codes within the file are rejected,
maximum 10MB file size, 1,000 rows, and 300s timeout. Each failed row carries
`error_line` (= row_number), `error_field`, `error_code`, `code_value` and a
localized message `Cột '<column>' ... ở dòng <n>`; codes are `employee_code_blank`,
`employee_code_duplicate`, `employee_row_invalid`; the envelope exposes
`summary{success,fail,unprocessed}`. Inject failure
before write, after commit/before acknowledgement and during retry. Reconcile
unknown outcome; never report total success for partial/unexecuted work.
Every nonterminal state needs an admitted deadline, bounded retries, visible
terminal state and cleanup. Missing deadline/configuration blocks binding.

Count run-correlated Kafka publication and queued operational work across all
dispatch forms, signals, v2 workers and retries; a `.delay` spy alone is not
enough. Prove zero operational changes after the bounded observation window
and worker drain/barrier, with a known HRE action proving observation is live.
Use an isolated test sink; never send test events to physical cameras. Do not
assume every HRE update emits exactly one event. Pin the qualified payload and
expected event type/count. Per D04, `Employee.embedding` is nullable; photo is
stored for display and Triton face embedding extraction is bypassed in Audit mode.

## 7. Runtime budget and execution strategy

Retain 8 journeys/17 scenarios. Batch fixture creation and login once per
isolated lane; collect independent assertion IDs for every consumer. Share
quarantine observers with create/update/bulk actions rather than replaying all
actions just to count side effects. Reset state between variants and prove
cleanup so order does not affect results.

Target assertion mix: 55% unit/component/property, 25% API/database integration,
15% browser and 5% worker/artifact. These are planning targets, not measured
coverage or caps that excuse a missing boundary. Put field permutations, role
negatives, race schedules and format rules below the browser; retain actual
browser paths and each independent worker/writer before release.

Initial CI targets: focused pre-merge p95 <5 minutes, full pre-merge <10 minutes.
Measure wall time including setup/cleanup from at least 20 comparable CI runs;
current baseline is unknown. Record per-layer and per-journey durations. If
over budget, profile, reuse setup and move pure permutations down a layer;
do not drop mandatory obligations. Set the release worker/artifact budget from
the first measured runs before enabling its gate, keeping timeout failures visible.

Require 100% named critical obligation/variant coverage and 100% kills of the
declared mutant catalog; changed-line coverage (target 90% for policy/oracles)
is supporting evidence only. Track rerun/flake rate; >1% triggers owner repair
within 48 hours, with dated quarantine. A quarantined mandatory row keeps this
pack non-verified. No-new-critical-gap ratchet applies to reused child packs.

Pre-release also checks migration/backfill, old-reader isolation, mixed worker
versions, rollback safety and coherent builds. Existing binaries that do not
filter audit-only rows cannot remain serving after those rows are created.
Use the repository's static/security/dependency checks selected by changed
files; no blanket full-suite runs for a spec edit. Cleanup removes generated
jobs/files/projections before owning fixture rows and proves no run residue.


Answer-review refinement: [implementation-contract.md](implementation-contract.md) and [consumer-inventory-review.md](consumer-inventory-review.md) are required implementation inputs. Pregnancy is a nullable collection (null inherits, [] explicitly clears), photos are group-owned, dirty-field transport preserves inheritance, and periodic camera/partner/cache paths require independent isolation. No product/runtime verification is claimed by this specification review.

## 8. Audit report-download consumer contract (FR-016, ER-09, NFR-01..06, added 2026-09-14)

The HRA report downloads are independent consumers of the effective audit
profile and are not covered by the CBNV-list export or an HRE workbook.

- **Entrypoints**: `POST /api/v1/audit/report-items/download/` (generic),
  `POST .../config/download/` (config), `POST .../tabular-report/download/`
  (tabular) then GET `.../{task_id}/`.
- **Effective values**: `name`, `code`, `title`, `gender`, `department`,
  `start_date`, `status` resolved from the active group's override/base.
- **Derived column**: each artifact renders `Chuyên cần Tháng X`; the audit tier
  resolves Saturday/Sunday from `ReportRuleGroup.is_saturday_leave`/
  `is_sunday_leave` per employee/date (`AL-ATT-BONUS-03`), not
  `Branch.dayoffs_of_week`. HRE keeps `Branch.dayoffs_of_week`.
- **Oracle**: parse each workbook independently; assert the effective metadata and
  the `Chuyên cần` cell plus an HRE/other-group control. Shared
  `_build_audit_rule_truth_report_data` does not promote coverage between
  generic/config/tabular.
- **Evaluator**: `apps/audit/tests/unit/test_audit_report_bonus_consumer.py`
  (resolver wiring + Saturday/Sunday mapping).
- **Status**: post-receipt delta — the 2026-09-14 controller certification
  (`run-1789353862728-485455dc152b`, 17/17) does not cover it; P2/P3/P7 must close
  before it inherits the certification.

Final source corrections and exact raw-seniority, route, interval and email-recipient controls: implementation-contract §11 and consumer-trace-completion.md. All are required implementation oracles.
