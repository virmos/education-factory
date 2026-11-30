# Consumer research

**Date**: 2026-09-16. **Status**: source inspection and inherited 005 trace inventory; runtime unverified. Observed sources and recommended target bindings are distinguished. Exact full call-chain binding remains T001/T007 work, not asserted complete.

## 1. Attributes and source boundary

Shared fields and independent dates are enumerated in data-model.md. Existing storage: Employee plus sparse HraEmployeeOverride. Proposed storage: Employee plus complete per-group HraEmployeeProfile. Inputs → scoped serializer/command → transactional identities/profiles/receipt → frozen intent → worker generation → API/UI/artifact/delivery. Query predicates must read the same materialized representation that rendering uses.

## 2. Independent consumers and controls

Frontend paths below are relative to `/home/ubuntu/aitimelog-front-end/src`; backend paths are relative to this repo. Every row is independent, planned/unverified. A shared helper never closes another row.

| ID / family | Entrypoint and UI controls | Observed source / worker / writer | Required assertion |
|---|---|---|---|
| C01 / list | `/employees`, search name/code, department/status filter, sort, pagination | `components/employees/list`, `store/employee/index.ts`; `views/employees.py` list → `services/employees.py`, audit profile resolver | S15 exact sets/count/order before page; 7002/B2 controls. |
| C02 / detail-mutation | `/employees`, create/edit/code/date/photo/pregnancy/save/delete/restore | `components/employees/{create,edit,detail,delete,restore,form}` → v1/v2 services, audit adapter | S01–S10 captured action/body/status, refreshed HRE/A/B dates and stable identity. |
| C03 / pickers | `/employee-group`, `/reports`, leave/overtime employee selectors | group components/store, report components; employee/member query services | Membership and exact renamed option set; selected ID stable; nonmember absent. |
| C04 / bulk | Employee upload controls and progress/result toast | `bulk_employee_profiles.py` → `bulk_jobs.py`; `branch_management/tasks.py`, `tasks_v2.py` independent imports | S07/S13, real queued rows, partial errors, no duplicated replay or ambiguous rename. |
| C05 / CBNV export | GET `/api/v1/branch-management/employees/export/` | `EmployeeListExportView` → `employee_list_export`, synchronous XLSX | S16 code/title/start-date plus email/phone/ID cells; no worker substitution. |
| C06 / HRE normal workbook | `/reports` normal Export → `/api/v1/reports/employee-aggregation/template-download/` | `apps/reports` service/task → selected optimized/Cython writer | Independently parse identity/date, valid lifecycle period and bonus; HRA-specific dates do not leak. |
| C07 / HRE tabular workbook | `/reports` tabular export → `/api/v1/reports/employee-tabular-report/` family | `apps/reports` tabular task/writer, exact registered child route to bind T001 | Separate worker/artifact and writer variant proof. |
| C08 / HRA generic workbook | POST `/api/v1/audit/report-items/download/` | `views/report_items.py` → `tasks.py` → audit aggregation writer | Exact group-local date, new code/title and independent `Chuyên cần` cells. |
| C09 / HRA config workbook | `/system` labor report Export → POST `.../report-items/config/download/` | config task/writer via `_build_audit_rule_truth_report_data` | Independent artifact; preserve uploaded blank/zero and audit rule source. |
| C10 / HRA tabular workbook | POST `.../report-items/tabular-report/download/` | audit tabular task/writer; deployed Python/Cython variant | Separate artifact/version/control, no inference from C08/C09. |
| C11 / history-dashboard-preview | `/history`, `/dashboard`, report previews and filters | `hra_entries.py`, `hra_read_model.py`, `apps/dashboard`, report views | Stable ID after rename; lifecycle/date windows; visible pending generation until refresh. |
| C12 / processing | Employee department/pregnancy/lifecycle action | HRE assignment services, Employee signals, HRA assignment/projection builder | S17 date-scoped effects; no raw punch or shift-rule copying; reset dependencies. |
| C13 / external | Camera roster/enrollment, Kafka employee events, partner API/webhook and periodic delivery | employee tasks, `apps/api` partner paths, embedding aggregation | Stable-ID rename and one logical lifecycle effect; old generation cannot replace new; provider failure repair. |
| C14 / async ownership | Poll/download/retry/cancel controls for each job family | v1/v2 task views, audit bulk jobs and report artifact ownership | Foreign actor404 for every child endpoint; owner exact result; timeout/expiry cleanup. |
| C15 / audit/email | Mutation history, emailed normal/tabular/HRA report artifact | Audit change log + report email delivery, exact selected delivery path to bind T001 | Initiating actor/mode and version recorded; emailed attachment independently parsed from frozen generation. |

All six template categories apply: discovery/query, selection/pickers, mutation/readback, calculation, reports/artifacts and audit/supervision. Exact email delivery/partner/mobile adapters and legacy unreachable endpoints need reachability disposition before ready; absence of an inventory is not N/A. Compiled writer variants from 005 must be independently bound if supported by the deployed manifest.

## 3. Source/state/action matrix

Cross each applicable consumer row with HRE and HRA source, new/existing/deleted/restored identity, no membership/one group/multiple groups, same/foreign branch, null/explicit/omitted fields, current/future effective date, rename/no-op/conflict and failure/replay. Avoid an unbounded Cartesian test list: separate every independently implemented route/writer/type boundary and document redundant cells explicitly. Record exact fixture IDs/date values from spec.md, not convenient production rows.

## 4. Scope, resets and temporal controls

Tenant/branch/action scope precedes lookup/filter. Group membership governs HRA visibility, not whether a shared-field command updates linked storage. Preserve pure/mixed role context rules. Foreign employee and foreign job control404; lawful owner succeeds. Start-date protection includes legacy null fallback and profile creation race. Clearing department/pregnancy has dependent assignment/recompute assertions. Future lifecycle changes cannot alter preceding history; artifact generation is frozen and group activation never rebinds queued job identity.

## 5. Overlapping packs and planned synchronization

Primary existing `audit-employee-update` owns this extension; 007 is a Spec Kit change number, not a duplicate canonical pack. Overlaps: `hra-audit-group`, `group-rule-isolation`, `maternity-projection`, `report-export`, `attendance-recompute-pipeline`, `factory-scoped-authorization`, `partner-sync`, `dashboard-rollcall`, `entry-ingestion-pipeline`, `shift-and-assignment-model`, `attendance-bonus`, `api-payload-conventions`. Actual registry routing/test inventory is captured in routing-inventory.json. Preserve all unaffected rules and identify superseded employee-isolation assertions individually during T001. Existing isolation receipts never certify 007.
