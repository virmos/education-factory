# Audit employee data model — reviewed draft

Status: confirmed architecture; D01/D02/D03/D04/D08 confirmed and accepted by user on 2026-09-07.
The normalized override + audit-only partition approach is adopted.

## Existing source constraints & resolutions

`apps/branch_management/models.py::Employee` uses phone_number (max 16,
phone validators), gender M/F/O (max 1), contract choices (max 20), nonnegative
seniority, insurance_start_date and insurance_end_date. `is_deleted` is derived
from deleted_at, not a stored Boolean.
- **D04 Resolution**: `embedding` VectorField is altered to `null=True, blank=True`,
  allowing audit-only employee creation without fake biometric vectors.
- **D01 Resolution (Base Reservation & Immutability)**: Base uniqueness `unique_client_employee` on `(code, branch)` is **KEPT UNFILTERED** (no migration to partial constraint). Audit-only rows (`is_audit_only=True`) reserve their code directly in `Employee`, preventing HRE from ever claiming that code. Shared employees cannot override `code` in Audit (read-only identity anchor). Collision probability is 0%.

## Confirmed entities and invariants

| Entity | Ownership / persistence contract |
|---|---|
| Employee | Operational fields unchanged for existing HRE people. Audit-only rows have `is_audit_only=True`, `embedding=None`, isolated branch scope, and reserve `code` under the unfiltered `unique_client_employee` constraint. |
| HraEmployeeOverride | Belongs to branch, group and employee. At most one per triple; `UniqueConstraint(branch, group, employee)`. `code` is not overridable for shared employees. |
| AuditEmployeeGroupMember | Created atomically with audit-only identity/override. Shared employees belong to group; reset/status change preserves other groups. |
| HRA dependent rows | Assignment/projection/pregnancy/photo state follows D02/D03/D04/D08. Never store it in HRE Pregnancy, Assignment, embeddings or operational Attendance. |

Scalar override fields: name, phone_number, gender, birth_date,
start_date, rejoin_date, title, contract_type, status, using_insurance,
insurance_start_date, insurance_end_date, email, government_id, and department FK. `seniority` is read-only in the REST/effective contract (stored integer days; posted values ignored). Photo is a nullable group-owned media reference; pregnancy is a nullable validated collection. Preserve existing
domain types/limits/validators rather than declaring all strings max 255.
Source is server-owned (`hra_override`); `status` supports `"Đã nghỉ việc"` (D03).

Stored None means inheritance; request omission preserves previous state.
False/zero/approved blank are explicit values. Field mapping covers:
request key → override field → effective value → public representation →
consumer/export column. Extended fields (photo, pregnancy, email, government ID,
rejoin_date) are explicitly supported per D04/D08; `seniority` is output-only.

## Constraints and query plan

The branch/group/employee unique constraint protects duplicate override rows.
Per D01, `code` is immutable for shared employees in Audit (no `code` override stored in `HraEmployeeOverride`).
Audit-only employee codes are reserved directly in the base `Employee` table under the UNFILTERED
`UniqueConstraint(fields=["code", "branch"], name="unique_client_employee")`. This guarantees that
every code in the branch is unique in the base table, physically eliminating collision risks with HRE.
Validate FK scope in write boundary. Department changes cascade to default shifts per D02.
Deletions in Audit mark `status = "Đã nghỉ việc"` in `HraEmployeeOverride` per D03, preserving base rows and historical reports.

Scope first, resolve effective columns, then filter/search/order/count/page.
A resolver applied after slicing produces wrong matches and missing rows.
Use a left join/subquery or bounded prefetch; test query counts for page size
and page-size-plus-one, not an N+1 query per person. Lookup composite index
(branch, group, employee) may duplicate the unique index; retain it only with
query-plan evidence. Department lookup index must match actual query needs.
Sorting is effective code, name, id; inherited values still participate.

Pure resolver specification for every supported field f:

```text
result[f] = override[f] if override exists and override[f] is not None
            else base[f]
```

Do not mutate the loaded base ORM object to attach Audit values. Preserve
serializer-specific labels/envelopes/disabled insurance fields, and derive
expected test values independently of this resolver.

## Transaction, lifecycle and migration

Serialize first override creation on an existing membership/parent lock or
other durable reservation. A lock on a nonexistent override cannot protect
concurrent first writers. One transaction owns accepted row changes; disjoint
partial edits preserve both fields when based on the current revision; stale revisions return 409. Profile/context metadata and durable replay are fixed in implementation-contract §§7–8/12. Publication follows commit; Audit operational
publication remains forbidden.

Generate migration names from current dependency graph. Test existing-row
backfill false, existing constraints, Audit create without operational biometric
work, same-code namespace, rollback and retained history. No claim of fast,
non-locking or zero-downtime DDL without measurement. Old workers/readers lacking
audit-only filters cannot continue serving those rows. Deploy/read isolation
before enabling creation; rollback must retain partition protection. Cleanup
and deletion must preserve shared HRE and other-group references per D03.


## Answer-review refinements (2026-09-08)

[implementation-contract.md](implementation-contract.md) defines the concrete typed transport, pregnancy collection, photo ownership, status lifecycle, ranged shift cascade, concurrent-write policy and durable worker recovery. These refinements supersede older “pin/choose before implementation” wording. D01 keeps the unfiltered base code constraint and removes code from overrides. Accepted fields cannot be substituted with safe denial. Runtime bindings and exact consumer proof remain implementation deliverables.


## Durable control records required by the reviewed design

- Branch activation revision: bigint default 0; increment atomically with group activation under branch lock. No counter in Redis can replace this record.
- Override revision: bigint default 1 on first stored override; increment under lock. Response revision 0 represents no override. Unique branch/group/employee remains the ownership key.
- Audit employee job: UUID identity, owner/branch/group FKs, operation, payload digest, idempotency key, accepted/deadline timestamps, captured activation revision, state, counts, worker lease/generation and safe error. Unique owner/branch/group/operation/idempotency key; indexes on state/deadline for reconciliation and owner/branch/group/accepted_at/id for status listing.
- Job row receipt: job FK + row_number unique, captured employee ID, terminal outcome, safe error (`error_line` = row_number, `error_field`, `error_code`, `code_value`, localized `Cột '<column>' ... ở dòng <n>` message), committed profile revision; commit with its mutation. No stored medical/photo payload in diagnostics.
- HRA refresh intent: employee/group/affected date range/profile generation/state; reserve in the profile transaction, dispatch after commit and fence stale completions. Reuse an existing durable outbox only when these fields/invariants are present.
- Media cleanup intent: owned object key, group/employee, eligibility time, state and bounded attempt count; retain pending work on storage outage. Never reference an inherited file as deletion-owned.

These are planned schema additions, not existing models. Implementation migration names follow the current graph. FK deletion is protective for active jobs; terminal retention cleanup must be explicit rather than cascading from shared Employee deletion. Full reset never deletes the override/revision row.
