# Employee API and artifact contracts

Observed current source, 2026-09-07; no live route proof. Sources:
`apps/api/urls.py`, `urls_v2.py`, `apps/branch_management/urls/employees.py`,
`urls_v2/employees.py` and matching views. V1 below means
`/api/v1/branch-management/employees`; V2 means `/api/v2/branch-management/employees`.

## Existing transports to preserve and test independently

| Action | Method/path | Current success | Required proof |
|---|---|---|---|
| List | GET `V1/` | 200 paginated result | Exact authorized group set; merged filters/count/order before pagination. |
| Detail | GET `V1/{id}/` | 200 wrapped result | Exact merged Audit/original HRE values, no nonmember fallback. |
| Edit form | POST `V1/{id}/update/` | 204 empty body | GET readback and immediate/fresh rendered values. |
| Detail edit | PATCH `V1/{id}/` | 200 wrapped employee | Exact result and committed fresh read. |
| Create | POST `V1/create/` | 201 wrapped ID/message | Returned ID identifies exact Audit-only person/member and visible row. |
| Create file | POST `V1/create-from-file/` | Async task | Pin response; GET same path plus `{task_id}/`, exact terminal rows. |
| Update file | POST `V1/update-from-file/` | Async task | Independent worker, same-task poll and readback. |
| Employee workbook | GET `V1/export/` | Synchronous XLSX | Browser download and parsed workbook; worker N/A. |
| V2 create | POST `V2/create/` | 201 wrapped task ID | Real worker; poll `V2/create/{task_id}/`. |
| V2 update | POST `V2/{id}/update/` | 200 wrapped task ID | Real worker; poll `V2/update/{task_id}/`. |
| V2 create file | POST `V2/create-from-file/` | 200 wrapped task ID | Independent worker/status path with captured Audit context. |

Do not invent PUT or create-at-list-root aliases. The special
`/api/v1/employees/{id}/features` is a separate sensitive direct-ID consumer,
requiring scope/denial for Audit-only identities. Inventory OpenAPI/partner
list/create/update, v1/v2 delete/delete-many/restore and camera roster readers;
a common helper does not establish equivalent protection.

## Planned Audit payload semantics

Supported update keys: email, government_id, name, phone_number, gender, birth_date, start_date,
rejoin_date, title, contract_type, status, using_insurance,
insurance_start_date, insurance_end_date, department_id, pregnancy.
`seniority` is read-only output (stored integer days, localized display); posted values are ignored and absent from `validated_data`.
`code` is accepted only at create or as the file-update lookup column. Any Audit profile-update code key returns 400 `read_only_field`.
Per D03, setting status to "Đã nghỉ việc" represents Audit deletion/resignation.
Preserve transport envelopes (`response_with(result=...)`) and statuses.
`is_audit_override` is a proposed indicator, not a current response field.
Assert exact values rather than an indicator alone.

Omission preserves an existing override. Explicit null resets a supported
scalar to HRE inheritance. False/zero/approved blanks remain values. Validate
against the effective merged profile, especially insurance dates. Reject
unsupported mutable keys atomically. Per D04/D08, photo upload is stored for display
with biometrics bypassed; pregnancy is supported in override without HRE recompute;
email and government ID are supported. Never trust client source, group or
is_audit_only flags as authority. Conflicting department/department_id aliases
must reject rather than silently choose a value.

Example planned partial PATCH:

```json
{"title":"Chuyên viên vận hành","department_id":502,"start_date":"2024-06-01"}
```

Result and GET readback resolve those values for An, department name
Phòng Vận hành/code OPS01. HRE retains Kỹ sư phần mềm, department 501/TECH01,
2024-01-15. A subsequent phone_number update preserves Audit title;
`{"title":null}` resets only title.

No active group: 400 actionable error and zero writes/jobs. HRE detail of
Audit-only employee: 404. Audit same-branch nonmember detail: 404, no base
fallback. Guard matrix (amended D09, AITIMELOG-1755 / AL-AUDIT-DUALROLE-01):
pure HRA without context -> `ValidationError({"audit_context": "X-Audit-Group-Id and X-Audit-Context-Revision are required."})`;
mixed HRA+HRE without context -> HRE path (guard returns `None`); valid
`X-Audit-Group-Id` + revision -> Audit override path; superuser -> exempt.
Invalid fields produce field-level 400 with no partial mutation.

## Independent reports and artifacts

Separate result obligations under the existing export journey:

- `/api/v1/audit/report-items/` and `.../subjects/`;
- `.../download/`, `.../config/download/`, `.../tabular-report/download/`;
- `/api/v1/audit/hra-entries/` and `.../filter-options/employees/`.

Pin each actual trigger method, polling/download schema and writer columns
before binding; GET reachability is not a trigger contract. Each worker-backed
writer needs its own real task, terminal poll, artifact and parsed values.

Employee workbook sheet is Danh sách CBNV, headers row 3, data from row 4:
B name, C code, D start date, E calendar tenure from effective start_date, F gender, G title,
H contract, I department CODE, J insurance, K maternity, L status,
M birth date, N government ID, O email, P phone. Per D08, columns M:P are
populated for both HRE and Audit exports. Expected I is OPS01 for Audit and
TECH01 for HRE, not department name. See acceptance-contract.md for exact
formats, fixture identities and failure recovery. Bind rows by scoped identity
rather than hardcoded row order.


## Answer-review refinements (2026-09-08)

[implementation-contract.md](../implementation-contract.md) defines the concrete typed transport, pregnancy collection, photo ownership, status lifecycle, ranged shift cascade, concurrent-write policy and durable worker recovery. The link is relative to the feature directory: [implementation contract](../implementation-contract.md). These refinements supersede older “pin/choose before implementation” wording. D01 keeps the unfiltered base code constraint and removes code from overrides. Accepted fields cannot be substituted with safe denial. Runtime bindings and exact consumer proof remain implementation deliverables.


## Planned durable job control surface

Existing create/update/file endpoints keep their existing task IDs and envelopes, backed by an Audit job UUID (the job ID is the stable submitted task identity; retries record child execution IDs separately). Existing status URLs resolve that durable record and retain their original envelope with additional counts, safe row errors, captured group and terminal state. `job_result` returns `{status, error, operation, file_name, progress{current,total}, summary{success,fail,unprocessed}, results, audit_context{branch_id,group_id,activation_revision}}`; each failed result item has `message`, `status=400`, `error_line` (= row_number), `error_field`, `error_code`, `code_value`.

New Audit-only endpoint, to be added explicitly: `POST /api/v1/audit/employee-jobs/{job_id}/cancel/`. An authorized owner gets 200 with the durable job state; repeated cancel is idempotent. It fences future rows, preserves committed receipts and settles CANCELLED after reconciliation. Missing/foreign job returns 404 without details; expired result returns 410. This is a planned URL, not a claim that current URLconf registers it. Task T24 owns URL/serializer/frontend wiring and terminal readback.

Profile/context precondition headers and retention: implementation-contract §12. Raw service-day seniority and calendar tenure are separate outputs; no unit conversion through the frontend formatted label is permitted.
