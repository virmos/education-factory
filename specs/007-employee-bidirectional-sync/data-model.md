# Data model and field contract

Status: proposed additive schema; no migrations executed. Requirements: FR-001–FR-012, ER-001–ER-004.

## Entities and keys

| Entity | Existing / proposed storage | Invariant and purpose |
|---|---|---|
| Employee | Existing `branch_management_employee`; add `mutation_revision` and `shared_revision` bigints | Stable employee PK; branch-scoped code reservation remains unfiltered. HRE start_date remains its own non-null date. Mutation revision increments once per accepted state-changing command, including group-local date edit, for conservative conflict detection. Shared revision increments only when shared fields/lifecycle change. No-op increments neither. |
| HraEmployeeProfile | Proposed `audit_hraemployeeprofile` | Unique `(branch_id, group_id, employee_id)`; full materialized employee profile, code snapshot, local non-null start_date, `shared_revision`, `profile_revision`, schema version, source mutation. Every membership has one row after cutover. |
| HraEmployeeOverride | Existing, retained read-only for migrated branches | Archive of 005 sparse values; no active fallback for migrated branches. Retain source-to-target migration mapping.                                    |
| EmployeeMutationReceipt | Proposed durable operation result | Unique `(branch_id, actor_id, operation_key)`; digest includes operation/target/source/group/expected revision/patch. Stores stable target, redacted result reference and committed revision. No success receipt without profile commit. |
| EmployeeMutationIntent | Proposed outbox or extension of existing compatible durable intent model | Unique `(mutation_id, effect_kind, target_scope)`; frozen IDs/effective date and per-effect/per-target-scope generation; pending/leased/succeeded/failed/cancelled; attempts/deadline/fencing token. |
| Migration manifest/archive | Proposed durable migration artifact | Legacy row identity/digest/values, resolved field decisions, reviewer, source and destination generation, applied receipt. Never discard divergent source data. |

Foreign keys continue to use Employee.id, not mutable code. HRA profile branch must equal both employee.branch and group.branch. Enforce with schema-supported composite relations or a constraint trigger plus service validation; ordinary independent FKs alone do not enforce tenant equality. Validate migration before enabling writers. Soft deletion retains profile/membership/history/code reservation; normal actions cannot cascade-hard-delete employee history.

## Field direction and representations

| Fields | Stored type / units | Mutability / direction | UI/import post-back and error oracle |
|---|---|---|---|
| code | String, existing BaseModelMixin limits; characters | Shared bidirectional; unique per branch; stable ID unchanged; CREATE/UPDATE Kafka events use `type_message`, `employee_id`, `employee_name`, and `embedding`; UPDATE also uses `old_code` and `new_code` on `location_{branch_id}` | Dirty editable value; duplicate shows `Mã nhân viên đã tồn tại trong hệ thống`; blank → employee_code_blank. Import target ID and new_code separate. |
| name, title, phone_number, email, government_id, gender, contract_type | Existing field types/lengths/enums; characters | Shared bidirectional, explicit validated null only for nullable fields; update dispatches `type_message` with `employee_id`, `employee_name`, `embedding`, `old_code`, and `new_code` | Dirty supplied keys only; localized field error; preserve existing validation boundaries from model/serializer. |
| birth_date, rejoin_date, insurance_start_date/end_date | Date; calendar date | Shared bidirectional; temporal validation and authorized effective windows | ISO date transport, localized display, typed file date; malformed → invalid_date. |
| using_insurance | Nullable boolean; dimensionless | Shared bidirectional; false distinct from null/omitted | Boolean; cross-field insurance validation after patch application. |
| department_id | Nullable stable ID; identity | Shared FK; same branch only; null clears; cascades to HRE shift default and HRA `HraDepartmentShiftDefault` | Picker ID, never label/code identity; foreign relation → 400 invalid_department; triggers domain-local shift default updates. |
| pregnancy | Validated collection; dates/IDs | Shared source facts, [] clears; null normalizes to explicit clear under 007 compatibility adapter | Structured validated rows; max/range rules inherited from pregnancy domain; no sparse inheritance. |
| photo | Media reference; bytes in owned object | Shared profile media; provider-derived vectors excluded; triggers Kafka UPDATE with `type_message`, `employee_id`, `employee_name`, `embedding`, `old_code`, and `new_code` to Camera AI edge devices | Upload/clear with owned-file validation; reference counts prevent premature file deletion. |
| start_date | Non-null date; calendar date | HRE local or selected HRA-group local, never synchronized after initialization | Required typed date; null/reset/blank rejected with 400 invalid_start_date; localized UI remains “Ngày gia nhập công ty”. |
| lifecycle status, deletion boundary | Domain enum plus effective timestamp/date | Shared lifecycle command; HRA Xóa button disabled; HRA "Nghỉ việc" maps to operational resignation (Kafka DELETE uses `type_message`, `employee_id`, `employee_name`, and `embedding`); HRA "Loại khỏi nhóm" removes group membership only | Authorized action with effective date and current revision; unsupported transition → 409 invalid_transition. |
| seniority | Read-only computed/accumulated integer days; display localized | Derived in each domain from its own approved dates/history (HRA reports derive seniority and annual leave from HRA group's start_date; HRE derives from HRE start_date); never blindly copied as an editable field | No post-back; preserve read-only compatibility. Prior service days vs calendar label remain distinct. |
| employee/group/branch IDs, is_audit_only, revisions, embedding/sum/mean vectors | Internal identity/boolean/counter/vector | Server owned; biometrics derived operationally | Never writable through profile payload; unknown protected keys → 400 protected_field. |

Each representation has the same semantic type: stored date → ISO API date → localized display → typed imported date. Code remains a string at every boundary (leading zeroes preserved). Displayed seniority is never an integer-input source. Shared-field equality excludes internal metadata, revisions and derived values; they are not user employee fields.

## State and query contracts

A command validates a complete candidate profile before any writes. Shared nullable fields no longer use null-as-inherit. HRA profile lookup missing after cutover yields `profile_not_initialized` and blocks mutation/read success until reconciliation; a nonmember remains 404 and cannot trigger profile creation on read.

Indexes: retain Employee unique `(code, branch)`; profile unique `(branch, group, employee)` ensures one row and point lookup. Add profile `(branch, group, code, name, employee_id)` for scoped stable ordering and `(branch, group, department_id, code, employee_id)` for department picker/list. Validate actual SQL plans, collation and substring-search support before admission; an ordered B-tree is not proof substring search is indexed. Scope and predicates precede count/order/pagination. Receipt unique index arbitrates duplicate operation keys; intent index `(state, next_attempt_at, id)` supports due scans. Never match an import/retry on a mutable code after submission.

Concurrency uses fine-grained row-level locking: lock `Employee` by ascending `id`, then `HraEmployeeProfile` by `(group_id, employee_id)`. Whole-branch locking is rejected. Bulk imports are row-atomic (~15ms per row transaction).

Future department/lifecycle changes retain event-time history; current profile equality is not permission to rewrite past assignments. When department changes, HRE updates to HRE department default shift, and HRA updates to `HraDepartmentShiftDefault`. New group membership initializes its profile from current shared facts and a supplied HRA date, or the HRE date once when not supplied. Newly created HRE employees are not auto-enrolled in HRA groups; newly created HRA employees are created in HRE and enrolled into the creating HRA group.

## Revision advancement

For a shared-field mutation, increment Employee.mutation_revision and Employee.shared_revision; persist that shared revision on all affected HRA profiles and increment each changed profile_revision once. For HRE date-only mutation, increment Employee.mutation_revision only; HRA dates and profile/shared revisions stay unchanged. For group A date-only mutation, increment Employee.mutation_revision and A.profile_revision only; shared revision and other profiles stay unchanged. A command changing both shared fields and A's date increments each applicable counter only once. Creation initializes counters at1; no-op keeps all counters and creates only the replay receipt. Downstream desired/applied generation is separately keyed by `(employee_id, effect_kind, target_scope)`; it must never use the broad mutation counter to discard required unrelated work.
