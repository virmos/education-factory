# Escape Register

Status: standards (2026-09-12). Owner: harness maintainer and feature/domain
owner.
Authority: general document. Details and acceptance remain in the referenced
canonical sources.

This register implements Authoring Law 10 (Escape Replay Defense):
`.specify/memory/constitution.md` Law 10, checklist `KFP1100`-`KFP1103` ("Learn
from operation and escapes") and `harness.md` Hard Rule / Bug Escape Contract.
Each row records a production escape, its code cause, the missing spec and
harness control, and the standard that now requires the replay. A row is not
closed by prose; it is closed when its fail-first evaluator is checked in and
executes in a fresh manifest window. Status here is the register status, not the
owning pack status (given in parentheses).

## Escape register

| Jira | Observed behavior | Underlying code cause (file:line) | Spec gap | Harness gap | Missing control | Standards control that now closes it | Status |
|---|---|---|---|---|---|---|---|
| AITIMELOG-1753 | Audit Dashboard showed 2 employees (expected 3); Shift Management showed 79 departments (expected 2). | `apps/dashboard/services.py:519` `dashboard_overview` hardcodes `is_audit_only=False`; `apps/branch_management/services/shifts.py:231` assignment-count query scopes by branch + first template group, not the active audit group. | `specs/005-audit-employee-update/consumer-research.md` omitted Dashboard (`/dashboard/`) and Shift Management (`/work-schedule/shifts/`) consumers when introducing `is_audit_only=True`. | `docs/feature-packs/dashboard-rollcall.md:46` admits no dashboard-content yaml; tests checked employee list total==3, not `/api/v1/dashboard/charts/overview/` `total_employees`. | Dashboard-total and scoped department-count oracle with an audit-only positive fixture and a non-member control. | [measurement-rubrics.md](measurement-rubrics.md) §4 L3, §8 consumer parity; [consumer-matrix.md](consumer-matrix.md) worked example `is_audit_only`; checklist `KFP023`, `KFP024`, `KFP025`. | `open` (`dashboard-rollcall` review-required) |
| AITIMELOG-1754 | HRE employee update fails on "Thâm niên": UI posts formatted `"1 tháng 10 ngày"`; DRF returns "A valid integer is required." | `apps/audit/employee_profiles.py:56` declares `seniority = serializers.IntegerField(required=False, min_value=0, allow_null=True)`. | `specs/005-audit-employee-update/decisions.md` D08 listed `seniority` as supported but never specified type, units or mutability. | Tests posted integer payloads `{"seniority": 30}` or omitted it; no UI interaction contract opening an existing employee form. | Read-only/computed field contract (type, units, mutability, UI post-back) plus a rendered field-error assertion on the real form. | [requirements-taxonomy.md](requirements-taxonomy.md) "Field contract — every new/changed field"; [measurement-rubrics.md](measurement-rubrics.md) §4 L3, §8; checklist `KFP511`, `KFP515`, `KFP609`; authority [authority-ledger.md](authority-ledger.md) AL-AUDIT-SENIORITY-01. | `closed` (`audit-employee-update` runtime-certified; controller receipt `run-1789353170160-0bcbd00a70e2`, 2026-09-14) |
| AITIMELOG-1755 | HRE update rejected for an admin holding HRA permissions with audit headers absent; UI shows generic toast "Đã có lỗi xảy ra!". | `apps/branch_management/views/employees.py:748` calls `require_explicit_audit_context_for_hra_actor` (`apps/audit/employee_profiles.py:200`), which raises when context is None for an HRA-authorized non-superuser. | `specs/005-audit-employee-update/decisions.md` D09 declared dual-role strictly DISALLOWED, but real admin/superuser accounts hold mixed roles. | Unit tests used isolated `UserFactory(groups=[hre_group])`; the frontend collapsed 4xx/5xx into one generic toast. | Identity-shape/mixed-role fixture matrix (dual role, branchless, superuser) plus exact localized/rendered error assertion. | [requirements-taxonomy.md](requirements-taxonomy.md) Authorization / ownership mixed-role fixture matrix and error-envelope/frontend coherence; [consumer-matrix.md](consumer-matrix.md) consumer parity; [measurement-rubrics.md](measurement-rubrics.md) §6 L3, §8; checklist `KFP029`, `KFP030`, `KFP609`; authority [authority-ledger.md](authority-ledger.md) AL-AUDIT-DUALROLE-01. | `closed` (`audit-employee-update` runtime-certified; controller receipt `run-1789353170160-0bcbd00a70e2`, 2026-09-14) |
| AITIMELOG-1756 | Bulk employee update: HRE toast blank; HRA toast "Giá trị không hợp lệ ở dòng 4." with no column. | `apps/audit/bulk_employee_profiles.py:124-149` validation exceptions omit the column name; `apps/branch_management/tasks.py:749` serializes the per-row error (`serialize_exception_data`), while the nested `TaskResult(results=..., summary=...)` built at lines 756-762 is not unpacked by the frontend. | `specs/005-audit-employee-update/decisions.md` D10 required structured error reporting but never prescribed the error message format. | Tests only asserted `status_code == 200` and `summary.fail > 0`; no oracle for line+column or rendered toast text. | Exact localized field-level message carrying line and column, asserted in the rendered toast; batch error identity and frontend error-envelope coherence. | [requirements-taxonomy.md](requirements-taxonomy.md) batch error identity and error-envelope/frontend coherence (Validation, i18n); [consumer-matrix.md](consumer-matrix.md) consumer parity; [measurement-rubrics.md](measurement-rubrics.md) §8; checklist `KFP022`, `KFP026`, `KFP515`, `KFP609`; authority [authority-ledger.md](authority-ledger.md) AL-AUDIT-BULKERR-01. | `closed` (`audit-employee-update` runtime-certified; controller receipt `run-1789353170160-0bcbd00a70e2`, 2026-09-14) |
| AITIMELOG-1757 | Attendance bonus (`Chuyên cần`): a 2h leave 10:00-12:00 against a shift with an 11:30-12:30 break rendered a blank report cell; the product owner confirmed the deductible leave is reduced by the shift break (1.5h) and the intended tier is T1. | `apps/reports/tasks.py:285` `_attendance_bonus_clip_interval_to_schedule` clips the 2h leave against a shift with lunch 11:30-12:30, reducing it to 1.5h (<1.99) -> T1. The cell was then blank because `_attendance_bonus_results_for_report` disqualified the whole month (`unexcused_absence`) using scheduled days after the report end that had no punch facts yet. | `feature_list.json` feature `attendance-bonus` ("Chuyên cần") was `blocked` at escape time (now `runtime-certified`; receipt `run-1789361804399-6a766ec1b13c`); at escape time `specs/004-attendance-bonus/` and `docs/harness/attendance-bonus.md` did not exist (both have since been materialized — `specs/004-attendance-bonus/README.md` and `docs/harness/attendance-bonus.md`, verified `test -e` 2026-09-12; see the line-drift note below); the leave-deduction rule is ambiguous (nominal 2h vs clipped 1.5h) and the report showed công days (0.191) while thresholds were hours. | `apps/reports/tests/test_attendance_bonus_export.py:95` asserts the fixed literal `"TIER-A"`; no end-to-end recompute oracle asserts the clipped tier in the parsed .xlsx and no oracle asserted that an eligible employee's cell is non-blank. | Unit-normalized calculation oracle plus a parsed-workbook tier assertion with the 1.99h boundary and a control row; an authority-ledger decision resolving nominal-vs-clipped leave and hours-vs-công units before code (now `AL-ATT-BONUS-02`: reduce by the shift break); and a parsed-workbook assertion that an eligible employee always renders the tier. | [requirements-taxonomy.md](requirements-taxonomy.md) Calculation and Authority/conflict fields; [measurement-rubrics.md](measurement-rubrics.md) §4 L3, §8; [scenario-generation.md](scenario-generation.md) boundary family; [checklist-index.md](checklist-index.md) SRS/authority-ledger row; checklist `KFP504`, `KFP014`, `KFP1100`; authority [authority-ledger.md](authority-ledger.md) AL-ATT-BONUS-02. | `closed` (`attendance-bonus` runtime-certified; controller receipt `run-1789361804399-6a766ec1b13c`, 2026-09-14) |

| AITIMELOG-1759 | Attendance bonus (`Chuyên cần`): employee with a registered morning leave (07:30-12:00, deductible) and a 12:00 check-in / 17:30 check-out renders a blank `Chuyên cần Tháng 9` cell although 4h of deductible leave classifies T1. | `apps/reports/tasks.py` `_attendance_bonus_results_for_report` disqualifies the month `unapproved_late_or_early` from the stored `is_late=True`; the projection (`apps/entries/domain/attendance_day_policy.py` `resolve_presentation`) only clears flags for a `full_day_paid_leave`, so an approved hourly leave still marks the raw punch late (measured from the shift start 07:30). | `specs/004-attendance-bonus/README.md` certified the clipped-leave and day-off rules but never defined whether an approved partial-day leave excuses the boundary disqualifier; FR-038/FR-039 say "unapproved" without a per-day leave-coverage rule. | The 63-scenario set had no case combining a registered hourly leave with a punch that trips `is_late`, and no oracle asserted a non-blank cell for that combination. | A fail-first evaluator with a morning registered leave + late-flag punch asserting `ELIGIBLE_MATCHED`/T1, plus a control where the check-in is after the leave end and still disqualifies. | [requirements-taxonomy.md](requirements-taxonomy.md) "Derived-value units and source interval" and Authorization/absence interaction; [measurement-rubrics.md](measurement-rubrics.md) §4 L3, §8; [scenario-generation.md](scenario-generation.md) boundary/interaction family; checklist `KFP504`, `KFP014`, `KFP1100`; authority [authority-ledger.md](authority-ledger.md) AL-ATT-BONUS-04. | `open` (`attendance-bonus` evaluator added; fresh controller window pending) |
| AITIMELOG-1752 | Chuyên cần settings (`Thiết lập chung > Chuyên cần > Chỉnh sửa`): entering an out-of-range/invalid hour saves and shows the generic `"Không lưu được cấu hình chuyên cần. Vui lòng tải lại."` instead of the field message; the invalid text box is not highlighted. | `aitimelog-front-end/src/components/organization-settings/attendance-bonus/index.tsx` `validateTiers` only rejected `> 250` and `from >= to`; empty/negative/>2-decimal bounds passed, the backend rejected them, and the `{code, detail}` envelope is not unpacked by `Requests.getErrorMessage` (which reads `extra.fields`), so `savePolicy` fell back to the generic string. | The feature contract listed FR-019 (numeric only), FR-020 (max 2 decimals), FR-021 (bound to 250, lower bound 0) but the settings screen contract never defined the client-side rendered error surface or per-field highlight. | No browser oracle asserted the rendered field-level message or the invalid-input highlight on this screen; the save-failure path was untested. | A rendered-toast/field-error assertion for an invalid bound plus a red-highlight assertion on the specific text box, bound to the backend validation error envelope. | [requirements-taxonomy.md](requirements-taxonomy.md) Validation and error-envelope/frontend coherence; [measurement-rubrics.md](measurement-rubrics.md) §8; checklist `KFP022`, `KFP026`, `KFP515`, `KFP609`. | `open` (frontend guard added; browser oracle pending) |

| AITIMELOG-1755 (residual) | HRE update of an employee that has a face embedding returns 500 and the UI shows the generic "Đã có lỗi xảy ra". | `apps/api/services.py:52` `instance.full_clean()` iterates all fields; `apps/branch_management/models.py` `embedding = VectorField(..., blank=True)` is returned as a numpy array by pgvector, so Django's `clean_fields` (`db/models/base.py:1578`) `raw_value in f.empty_values` raises `ValueError: truth value of an array ... ambiguous`. The earlier `AL-AUDIT-DUALROLE-01` fix addressed a different cause. | `specs/005-audit-employee-update` required the HRE update to succeed but never treated persisted vector fields as programmatic-only, and the certified scenarios used audit-only/embedding-free identities. | The evaluator used isolated employees without a persisted embedding, so `full_clean` never met an array value. | Fail-first evaluator that updates a loaded employee with a persisted embedding through `employee_update` and asserts success, plus a model-level `full_clean` control. | [requirements-taxonomy.md](requirements-taxonomy.md) Field contract (programmatic vs form field); [measurement-rubrics.md](measurement-rubrics.md) §8; checklist `KFP511`, `KFP515`, `KFP609`; authority [authority-ledger.md](authority-ledger.md) AL-EMPLOYEE-VECTOR-01. | `open` (evaluator added; fresh controller window pending) |

| AITIMELOG-1725 | Audit (HRA) `Quản lý vào ra` kept a lone `Lịch sử vào ra` tab that duplicates the page heading (plus earlier menu/permission/dashboard items). | `aitimelog-front-end/src/pages/history/index.tsx` always rendered the tab row even though the second `Bổ sung vào ra` tab is hidden for the audit lane, so the single tab stayed. | The audit-lane surface contract never described the single-tab header; UI is still specified per-role instead of per-permission. | No browser oracle asserted the audit history header state. | Rendered assertion that the audit `Quản lý vào ra` page shows the heading and no tab row; HRE keeps both tabs. | [requirements-taxonomy.md](requirements-taxonomy.md) Consumer/lane surface parity; [measurement-rubrics.md](measurement-rubrics.md) §8; checklist `KFP023`, `KFP024`, `KFP609`; RBAC review [rbac-escape-knowledge.md](../agent-memory/rbac-escape-knowledge.md). | `open` (frontend guard + live Box13 replay; browser spec pending) |
| AITIMELOG-1756 (residual) | HRE bulk employee update toast named the column but omitted the failing row; HRA nested errors carried row+column. | `apps/branch_management/tasks.py` returns per-row `error_line`, but the frontend `formatFailureErrors` (`aitimelog-front-end/src/utils/common.ts`) rendered only `message`/`extra.fields` and ignored `error_line`. | The per-row error contract required line AND column, but the frontend renderer was never bound to the structured `error_line`/`error_field` fields. | No oracle asserted the rendered toast for a message-only per-row error. | Assert the rendered toast contains the row for a message-only per-row error and does not duplicate an already-localized row. | [requirements-taxonomy.md](requirements-taxonomy.md) Batch/partial-failure identity; [measurement-rubrics.md](measurement-rubrics.md) §8; checklist `KFP022`, `KFP026`, `KFP515`, `KFP609`. | `open` (formatter evaluator added; browser upload oracle pending) |
| AITIMELOG-1760 | Chuyên cần: `Xóa cấu hình` left the settings screen with no editor, so the manager could not reconfigure. | `aitimelog-front-end/src/components/organization-settings/attendance-bonus/index.tsx` `resetPolicy` called `setIsEditing(false)`. | The settings interaction contract did not state the post-delete mode. | No oracle asserted the mode after delete. | Assert delete keeps the editor open with an empty tier set. | [requirements-taxonomy.md](requirements-taxonomy.md) Validation/consumer surface; [measurement-rubrics.md](measurement-rubrics.md) §8; checklist `KFP022`, `KFP515`. | `open` (spec added; fresh window pending) |
| AITIMELOG-1761 | Chuyên cần: `Hủy thay đổi` did nothing when no policy was saved, leaving the user stuck in edit mode. | `cancelChanges` set `setIsEditing(savedPolicy.tiers.length === 0)`, so an empty saved policy re-entered edit. | The cancel contract was not specified for an unsaved/empty policy. | No oracle asserted cancel for an empty policy. | Assert cancel returns to the read-only screen for an unsaved empty policy. | [requirements-taxonomy.md](requirements-taxonomy.md) Validation/consumer surface; [measurement-rubrics.md](measurement-rubrics.md) §8; checklist `KFP022`, `KFP515`. | `open` (spec added; fresh window pending) |
| (unfiled, user report 2026-09-16) | Attendance bonus (`Chuyên cần`): an employee who belongs to no department and resolves no shift renders the lowest bậc (T1) although the Chuyên cần should not display. | `apps/reports/tasks.py:598` `source_complete = bool(attendance_days or projection_days or source_generation)` ignores schedule/assignment presence; with no shift the deductible hours are `0` and `classify_hours` (`apps/entries/domain/attendance_bonus.py:113-116`) returns the lowest bậc, state `ELIGIBLE_MATCHED`, rendered at `apps/reports/tasks.py:859-863` and `apps/reports/excel_optimized.py:1129-1135`. | The 63-scenario set had no requirement for an employee with no effective schedule; eligibility was modelled only over deductible source rows, and D10's narrower `SOURCE_PENDING` left D06's "missing assignment/schedule is `SOURCE_PENDING`" clause unrepresented, so `0` hours fell through to the lowest bậc. | No oracle asserted an out-of-scope (required-parent-absent) member, so the default `0` path was only ever exercised as a success. | Fail-first evaluator with an unscheduled employee (blank, `OUT_OF_SCOPE`) plus a department-shift control that still receives the lowest bậc and an assigned employee without a department as a second control. | [requirements-taxonomy.md](requirements-taxonomy.md) "Applicability scope & missing-parent fallthrough" (design pattern 2.4) and FR category "Scope / applicable population"; [scenario-generation.md](scenario-generation.md) Empty family (required-parent absence); [checklist-index.md](checklist-index.md) gate `G-SCOPE-01`; [measurement-rubrics.md](measurement-rubrics.md) §4 L3, §8; authority [authority-ledger.md](authority-ledger.md) AL-ATT-BONUS-06. | `open` (spec + scenario + gate + evaluator applied 2026-09-16; fresh controller window pending) |

## Line-drift corrections (verified 2026-09-12)

- `apps/dashboard/services.py:519` verified: `is_audit_only=False`.
- `apps/branch_management/services/shifts.py:231` verified: `assignment_counts = dict(...)` (the assignment-count query; group comes from `templates[0]`).
- `apps/audit/employee_profiles.py:56` verified: `seniority = serializers.IntegerField(...)`. The guard is defined at `apps/audit/employee_profiles.py:200`.
- `apps/branch_management/views/employees.py:748` verified: call site of `require_explicit_audit_context_for_hra_actor`.
- `apps/audit/bulk_employee_profiles.py:124` and `:149` verified: validation messages omitting the column. Range is accurate.
- `apps/branch_management/tasks.py` drift: `:749` is the per-row `serialize_exception_data(exc)`, not the nested schema; the nested `TaskResult(results=..., summary=...)` is built at `:756-762`.
- `apps/reports/tasks.py:285` verified: call of `_attendance_bonus_clip_interval_to_schedule`.
- `apps/reports/tests/test_attendance_bonus_export.py` drift: `:95` asserts a fixed `"TIER-A"` value rather than only a header; it still lacks the business T2 recompute oracle.
- `specs/004-attendance-bonus/` and `docs/harness/attendance-bonus.md` were
  confirmed `missing` at the 2026-09-12 sweep; they have since been materialized
  (`specs/004-attendance-bonus/README.md`, `docs/harness/attendance-bonus.md`
  verified `test -e` 2026-09-12). The row was `open` pending evaluator execution,
  not a missing-path claim; it is now `closed` by the `attendance-bonus` controller
  run `run-1789361804399-6a766ec1b13c` (63/63, 2026-09-14).
  `docs/feature-packs/dashboard-rollcall.md`
  exists at the cited line 46.

## Fix status (2026-09-14)

All five rows have implemented fixes checked into branch
`fix/jira-1753-1757-box13` (commit `e0fa1fcb`) and deployed to Box13 as
`aitimelog-web-server:box13-fix-jira-1753-1757-box13-e0fa1fcb`. The named
fail-first evaluators were executed inside that deployed container against the
Box13 Postgres test database (18 passed, including the 1753/1757 evaluators).

Rows `AITIMELOG-1754`, `AITIMELOG-1755`, `AITIMELOG-1756` and `AITIMELOG-1757`
are now `closed`. `AITIMELOG-1754`–`1756`: the `audit-employee-update` Reasonix
controller run passed on Box13 in a fresh manifest window on 2026-09-14 (run
`run-1789353170160-0bcbd00a70e2`; 17/17 scenarios executed/satisfied/receipted;
signed feature receipt `product_verdict: PASS`, `closure_eligible: true`).
`AITIMELOG-1757`: the `attendance-bonus` Reasonix controller run passed on Box13
on 2026-09-14 (run `run-1789361804399-6a766ec1b13c`; 63/63 scenarios satisfied;
`product_verdict: PASS`, `closure_eligible: true`; `feature admit` approved).
Row `AITIMELOG-1753` remains `open` because its owning pack
(`dashboard-rollcall`) has not yet had a controller run of its own; its evaluators
executed in the deployed-image regression runner but the owning pack receipt is
the closure artifact.

The authoring-gap lessons are recorded as gates
`G-1753`–`G-1757` in [checklist-index.md](checklist-index.md), with the underlying
categories in [requirements-taxonomy.md](requirements-taxonomy.md)
("Cross-cutting attribute parity", "Derived-value units and source interval",
"Field contract", "Authorization / ownership", "Batch / partial-failure error
identity").

## Replay obligation

For each row the evaluator is the fail-first assertion plus its nearest
negative control; the row stays `open` until both execute in a fresh window.

| Jira | Fail-first assertion (must fail before fix) | Negative control (must stay absent/unchanged) |
|---|---|---|
| AITIMELOG-1753 | Audit mode: `/api/v1/dashboard/charts/overview/` returns `total_employees == 3`; scoped department count `== 2`. | Another group's employees/departments unchanged; ordinary HRE non-members excluded. |
| AITIMELOG-1754 | Open an existing employee form and submit the displayed `"1 tháng 10 ngày"`: the update must succeed with no DRF English type error, the stored integer must survive a fresh readback, and any validation message must be Vietnamese. | A valid integer payload still saves; an unrelated field is unchanged. |
| AITIMELOG-1755 | Mix-role/superuser actor without audit headers: the HRE update **succeeds** (no generic toast `"Đã có lỗi xảy ra!"`), while the HRA write path still requires explicit audit context (`AL-AUDIT-DUALROLE-01`). Replays the general mixed-role fixture matrix and error-envelope/frontend-coherence control in [requirements-taxonomy.md](requirements-taxonomy.md) Authorization / ownership and Validation rows, and the consumer parity in [consumer-matrix.md](consumer-matrix.md), in addition to the canonical KFP ids. | A single-purpose HRE actor still updates; a foreign-scope actor is rejected; an HRE-only write with no Audit context is not denied. |
| AITIMELOG-1756 | Bulk import row with a bad column returns the exact localized line+column and the UI toast shows it. Replays the general batch error identity and error-envelope/frontend-coherence controls in [requirements-taxonomy.md](requirements-taxonomy.md) Validation and i18n rows, and the consumer parity in [consumer-matrix.md](consumer-matrix.md), in addition to the canonical KFP ids. | A valid row succeeds; `summary.fail` counts only the bad row. |
| AITIMELOG-1757 | 10:00-12:00 leave with an 11:30-12:30 break is reduced to 1.5h and parses to tier T1 in the downloaded .xlsx, rendered (never blank) for an eligible employee; the authority ledger records the clipped and hours-vs-công decision (`AL-ATT-BONUS-02`). | A 1.0h leave stays T1; a 4.0h leave stays T3; an ineligible employee's cell stays blank. |

Rule: a new escape updates **both** this register and the evaluator that should
have caught it. Adding a scenario count, editing prose, or marking a pack green
without the executable fail-first assertion does not close a row (`KFP014`,
`KFP1100`-`KFP1103`; `harness.md` "Hard Rule", "Bug Escape Contract").
Referencing the general controls in [requirements-taxonomy.md](requirements-taxonomy.md)
(batch error identity; error-envelope/frontend coherence; mixed-role fixture
matrix) or [consumer-matrix.md](consumer-matrix.md) is a routing/obligation link,
not execution; those rows stay `open` until their fail-first evaluator runs in a
fresh window.

### Evaluator definitions (fail-first, checked in)

Named fail-first evaluator artifacts below (paths verified `test -e`
2026-09-12). An `exists` module is where the fail-first assertion and its
nearest negative control are added or tightened; existence is not proof the
business assertion already passes. Negative controls run in the same module
unless stated. AITIMELOG-1754 to 1757 also link their authority decision in
[authority-ledger.md](authority-ledger.md).

| Jira | Fail-first evaluator artifact | Negative control |
|---|---|---|
| AITIMELOG-1753 | `apps/dashboard/tests/services/test_dashboard.py` (overview `total_employees`) and `apps/audit/tests/integration/test_audit_dashboard.py`; `apps/branch_management/tests/services/test_shifts.py` (scoped department count). | Ordinary non-audit HRE member excluded and another group's employees/departments unchanged, in the same modules. |
| AITIMELOG-1754 | `apps/audit/tests/services/test_audit_employee_profiles.py` (serializer/field contract) and `apps/branch_management/tests/services/test_employee_updates.py` (rendered field error); decision [authority-ledger.md](authority-ledger.md) AL-AUDIT-SENIORITY-01. | A valid integer payload still saves; an unrelated field is unchanged (`apps/audit/tests/unit/test_bulk_employee_profiles.py` covers the bulk `seniority` integer mapping). |
| AITIMELOG-1755 | `apps/audit/tests/integration/test_hra_authorization_regressions.py` (mixed-role/superuser identity matrix) and `apps/branch_management/tests/services/test_employee_updates.py`; decision [authority-ledger.md](authority-ledger.md) AL-AUDIT-DUALROLE-01. | A single-purpose HRE actor still updates; a foreign-scope actor is rejected. |
| AITIMELOG-1756 | `apps/audit/tests/unit/test_bulk_employee_profiles.py` (per-row line+column stable-code message) and `apps/audit/tests/services/test_durable_employee_jobs.py` (nested `TaskResult(results=..., summary=...)` envelope); decision [authority-ledger.md](authority-ledger.md) AL-AUDIT-BULKERR-01. | A valid row succeeds; `summary.fail` counts only the bad row. |
| AITIMELOG-1757 | `apps/reports/tests/test_attendance_bonus_registered_leave.py` (clipped 1.5h), `apps/reports/tests/test_attendance_bonus_source_gate.py` (facts-available cutoff; parsed `.xlsx` tier T1) and `apps/reports/tests/test_attendance_bonus_audit_dayoff.py` (audit day-off resolver); decision [authority-ledger.md](authority-ledger.md) AL-ATT-BONUS-02. | A 1.0h leave stays T1 and a 4.0h leave stays unmatched in `apps/entries/tests/unit/test_attendance_bonus.py`. |

Runtime execution of these evaluators in a fresh manifest window was the **open
environmental blocker** for `audit-employee-update` and `attendance-bonus`; both
owning packs have since been certified (`AITIMELOG-1754`–`1756` by
`run-1789353170160-0bcbd00a70e2`, 17/17; `AITIMELOG-1757` by
`run-1789361804399-6a766ec1b13c`, 63/63). Rerun command:

```
/home/ubuntu/.config/reasonix/bin/reasonix run --workspace /home/ubuntu/web-server --feature <id> --environment <env>
```

with `<id>` in `{attendance-bonus, audit-employee-update, dashboard-rollcall}` and
`<env>` set to the CMC staging environment. `AITIMELOG-1753` (`dashboard-rollcall`)
stays `open` until that run (or the equivalent manifest-bound runner) produces
current evidence; the residual runtime blocker is recorded in
[open-blockers.md](open-blockers.md), not left implicit.

## How to add a new escape

1. Capture the Jira key, description and latest 2 comments (`harness.md`
   Read-Latest-Comments Rule); each material comment is its own obligation.
2. Reproduce on the reported surface; record the exact preconditions, action,
   request/event, response and rendered/parsed artifact.
3. Name the exact code cause as `file:line` and verify the line still holds;
   correct and report drift.
4. Name the spec gap (missing field/unit/boundary/role/format decision) and the
   harness gap (which green proof passed while the user failed).
5. Name the missing control and the standards doc/gate that now requires it.
6. Add the fail-first assertion and the nearest negative control to the owning
   evaluator; select the affected risk profiles and overlapping packs.
7. Add the row to the register table and the replay-obligation table; mark
   `open` until executed.
8. Run the replay and the affected/global escape registry; promote only on
   current manifest-bound evidence (`KFP1000`, `KFP1004`, `KFP1103`).

## Detail references

- `.specify/memory/constitution.md` — Authoring Law 10 (Escape Replay Defense).
- `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` — "Bug
  Escape Contract", "Global compiler/admission failures" (`KFP014`), Gate 10
  (`KFP1000`-`KFP1009`), Gate 11 (`KFP1100`-`KFP1111`), "Verification predicate".
- `docs/general_harness/harness.md` — Hard Rule, Bug Escape Contract, Escape
  Prevention Notes, Non-Negotiable Rules.
- `AGENTS.md` — "Non-negotiable process", GitNexus escalation; `docs/standards/checklist-index.md` for gates.
- Siblings: [measurement-rubrics.md](measurement-rubrics.md),
  [change-taxonomy.md](change-taxonomy.md) (CT-04),
  [requirements-taxonomy.md](requirements-taxonomy.md),
  [scenario-generation.md](scenario-generation.md),
  [consumer-matrix.md](consumer-matrix.md), [impact-matrix.md](impact-matrix.md),
  [checklist-index.md](checklist-index.md), [glossary.md](glossary.md).
