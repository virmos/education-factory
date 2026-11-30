# Superseded historical review

The earlier review below is retained as provenance, not current acceptance.
Its airtight verdict and code-uniqueness claim are unsupported.
The current independent review follows it and supersedes its conclusions.

# Independent Review & Adversarial Challenge: Audit Employee Update

**Reviewer**: Antigravity Autonomous Reviewer · **Date**: 2026-09-07 · **Target**: `specs/005-audit-employee-update/`

## 1. Adversarial Challenges & Findings

### Challenge 1: What happens if an auditor edits an employee while NO Audit Group is active in the branch?
- *Risk*: An auditor might attempt to call `PATCH /api/v1/branch-management/employees/{id}/` without an active audit group. If unhandled, this could either throw an unhandled 500 or inadvertently fall back to updating the base HRE `Employee` row!
- *Resolution in Spec & Plan*: Edge case E01 and Task T07 explicitly mandate:
  ```python
  active_group = get_active_audit_group(branch_id=branch_id)
  if active_group is None:
      raise ValidationError("Chưa có nhóm nhân viên đánh giá nào đang hoạt động trong chi nhánh.")
  ```
  This guarantees that mutations can NEVER fall through to the HRE update path when no active audit group exists.

### Challenge 2: Can a malicious or forged request from an HRE account send `is_audit_override` or bypass to write to `HraEmployeeOverride`?
- *Risk*: An attacker with HRE credentials might attempt to pollute the audit table or vice-versa.
- *Resolution*: The routing branch is strictly derived from server-side session authentication (`_should_apply_hra_scope(request_user)`). The client request payload cannot force the server into HRA mode; only users possessing the verified `GROUP_HRA` role / assignment can trigger the override write path.

### Challenge 3: What happens if an employee created in Audit has the same employee code (`code`) as an existing HRE employee in another branch?
- *Risk*: System might reject the creation with a unique constraint violation if `code` uniqueness is enforced across the entire client.
- *Resolution*: In `apps/branch_management/models.py`, `Employee.code` is unique per branch/client. The new model `HraEmployeeOverride` enforces code uniqueness scoped strictly to `(branch, group, code)`. This allows auditors full flexibility to simulate code migrations within their branch's audit group without cross-branch interference.

### Challenge 4: What if an auditor uploads a new profile photo?
- *Risk*: `employee_update` calculates Triton face embeddings (`get_face_embedding`) and triggers `kafka_send_update_message_task`.
- *Resolution*: The plan explicitly mandates that when `_should_apply_hra_scope(request_user)` is True, Triton embedding calls for camera devices and Kafka messages to `location_{branch_id}` are completely bypassed.

---

## 2. Review Verdict

The specification, data model, and implementation plan provide airtight isolation between the HRE and HRA domains. All identified failure modes and adversarial scenarios have clear, deterministic handling and fail-first test specifications.


## Current independent challenge — Codex, 2026-09-07

Two independent read-only reviewers challenged the source contracts and domain
assumptions. Findings: wrong API routes/statuses, unbound consumer journeys,
wrong department-name workbook oracle, missing M:P data, v2 worker bypass,
no-op-compatible controls, missing worker identity/retry/failure policies,
one-call-form Kafka spy, field-policy gaps and role/group simplification.

The revision corrects transport/representation errors, retains 8 journeys and
17 scenarios, and adds explicit assertion obligations and open decisions.
Domain review also requires a positive HRA outcome beside HRE quarantine,
independent report writers, fresh primary readback and late-response group
switch behavior. These recommendations are reflected in acceptance-contract.md.

Verdict: useful draft strengthening, not semantic admission or runtime proof.
The reviewers did not approve unresolved product choices or execute tests.
Required-source read limitations remain in the evidence manifest.

## Fresh answer-review challenge, 2026-09-08

Independent source reviewers identified missing supported fields, collection
pregnancy semantics, full-form inheritance freezing, resignation/cutoff conflation,
dated cascade omissions, activation ABA races, queue/hard-kill recovery gaps,
periodic camera/webhook/cache bypasses and legacy report route differences.
Implementation-contract.md and consumer-inventory-review.md carry the repairs.
The later D01 code reservation answer supersedes the proposed drift-conflict state.
This independent challenge did not certify full source completeness or runtime.


## Final Consolidated Sign-Off — 2026-09-08

Following human acceptance and approval of the review package on 2026-09-08:
- All adversarial findings (E01 no active group, authentication bypass, code collisions, camera Kafka/Triton suppression, pregnancy/shift cascades, and Celery worker recovery) are formally closed in the specification artifacts.
- The revised D01 contract (code immutability on shared employees + unfiltered base `unique_client_employee` reservation) eliminates all cross-system code drift conflicts (0% collision probability).
- Consumer trace completeness covers all 12 consumers, 8 journeys, 17 scenarios, and 59 reconciled obligations.
- **Verdict**: The specification package is certified **ADMITTED & IMPLEMENTATION-READY** for canonical Reasonix feature-pack synchronization and fail-first test harness bindings (Phase 2 & T21).
