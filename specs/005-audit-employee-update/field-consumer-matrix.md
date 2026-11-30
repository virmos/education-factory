# Field-to-consumer implementation matrix

Scope: planned feature 005 behavior, based on current source review. `implementation-contract.md` owns types, validation and transport. Every row requires exact field values, an unchanged HRE/sibling-group control, no-op preservation and null reset. Run the typed invalid boundary beside a valid field. A field absent from an existing workbook schema does not authorize inventing a column.

"Three writers" below means the HRE aggregation, HRE tabular and CBNV-list writers **and** their HRA (audit) counterparts: the audit report download consumers are enumerated in the [Audit (HRA) report download consumers](#audit-hra-report-download-consumers) section and are not optional parity.

| Fields | Form/API/store | Employee workbook | Other independent consumers / owning tasks |
|---|---|---|---|
| code | Create-only; readonly on Audit edits; file update uses it solely for identity lookup | C base reserved code | Every list, picker, report and partner control; HRE and HRA writers; T29 |
| name | Effective value before search/order/page; fresh detail and inline form | B | History, filter options, report list/subjects, HRE and HRA generic/config/tabular writers; T09/T11/T25 |
| department_id | Branch-scoped catalog, saved ID and label/code, null inheritance | I department code | Department selectors, dated HRA shift defaults, dashboard counts and all reports; T09/T30 |
| title, contract_type, status | Typed choices/text; status-only resignation retains membership | G/H/L | Existing report metadata and active/resigned selection; HRE and HRA writers; T10/T25/T30 |
| start_date | ISO input; effective eligibility and calendar tenure | D; feeds E calendar tenure | History/dashboard/report eligibility and generation invalidation; HRE and HRA writers; T10/T11/T30 |
| seniority, rejoin_date | seniority: raw nonnegative accumulated days, read-only/output-only (posted values ignored); rejoin_date: ISO rejoin date; explicit zero | No new raw-days/rejoin columns; E stays calendar tenure | Effective profile snapshot; no new service-total formula; T06/T27 |
| gender, birth_date | Effective profile, merged pregnancy validation | F/M | HRA age/pregnancy/nursing classification and all writers; T11/T28 |
| pregnancy | Nullable collection; [] preserved through normalize/edit/save; nested IDs/dates | K existing formatter from effective collection | HRA projection/maternity/report rules and all writers; no HRE Pregnancy write; T28 |
| using_insurance, insurance_start_date, insurance_end_date | false distinct from null; validate merged dates; disabled representation retained | J existing label | Effective profile snapshots and existing enabled report fields; no invented columns; T06/T27 |
| government_id, email, phone_number | Exact typed/blank/null values, leading zeros retained | N/O/P in both HRE and Audit | Employee email never replaces report recipient; HRE and HRA writers; T10/T25 |
| photo | Group-owned upload/reference, reset/replacement/failure cleanup; no recognition | No invented CBNV image column | Existing Audit photo/card consumers use authorized effective media; file ownership/control and no vector/checkpoint/event side effects; T28/T29 |
| Chuyên cần tier (`attendance_bonus`) | Derived server-side at export from the reward month (no form/store backing; posted value ignored) | No CBNV-list column | HRE writers use `Branch.dayoffs_of_week`; HRA writers use the audit report-rule Saturday/Sunday day-offs (`AL-ATT-BONUS-03`). Both render `Chuyên cần Tháng X`; HRA is an independent consumer, not a representative of HRE. T25/T29 |

## Audit (HRA) report download consumers

The audit employee-edit consumer story ends at the audit download artifacts. These
are independent consumers (different entrypoint, scope, worker and artifact from
the HRE report and from the CBNV-list export) and must each be traced and parsed;
sharing `_build_audit_rule_truth_report_data` does not promote one to cover the
others, and the CBNV-list workbook is not a substitute for the audit workbooks.

| Consumer family | Entrypoint | Effective values consumed | Artifact oracle |
|---|---|---|---|
| HRA generic aggregation workbook | POST `/api/v1/audit/report-items/download/` -> `audit_download_by_filters_task` -> `_build_audit_rule_truth_report_data` -> `_write_audit_aggregation_excel` | effective `name`/`code`/`title`/`gender`/`department`/`start_date`/`status`, HRA rule day-offs | parsed workbook identity/metadata/totals for the fixture employee plus the `Chuyên cần Tháng X` cell, with an HRE control row |
| HRA config workbook | POST `/api/v1/audit/report-items/config/download/` -> aggregation service/task -> scoped employee map + rule application -> aggregation writer | same effective profile plus pregnancy/gender/birth classification from the active group | separate parsed artifact; explicit uploaded blank/zero metrics survive; `Chuyên cần Tháng X` cell matches the audit day-offs |
| HRA tabular workbook | POST `/api/v1/audit/report-items/tabular-report/download/` -> tabular service/task -> tabular writer, then GET `.../{task_id}/` | same effective profile and rules | independently parsed artifact; deployed writer variant bound; `Chuyên cần Tháng X` cell present |

Cross-field tests: title-only edit then HRE phone/birth/pregnancy update must still inherit untouched fields; gender plus pregnancy clear validates atomically; insurance date update validates against inherited other endpoint; start-date and department in one request use the resulting explicit start date. Export snapshots use one consistent profile revision and derived generation.

All routes and worker variants are enumerated in contracts/interfaces.md and consumer-trace-completion.md. Frontend refers to `/home/ubuntu/aitimelog-front-end/src/`; browser tests must use active inline components on `/employees/`.
