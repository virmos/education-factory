# Quickstart: Audit Employee Update HRE Isolation

**Current status:** draft; commands below are future runtime steps after decisions and implementation, not checks executed by this review. Planned test files may not exist yet.

This quickstart guides developers and QA engineers through inspecting, testing, and verifying the Audit Employee Update isolation feature.

## 1. Prerequisites & Environment Setup

Ensure Django virtualenv and PostgreSQL database are initialized:

```bash
# Verify Python & Django environment
python manage.py check

# Run migrations once implemented
python manage.py migrate
```

---

## 2. Seed Test Fixtures

Use the following fixture profile:
- **Client**: `Client 901`
- **Branch**: `Branch 9101` (Chi nhánh Hà Nội)
- **Active Audit Group**: `Group 101` (Nhóm đánh giá Q3-2026)
- **HRE Employee**: `NV001 - Nguyễn Văn An` (ID: 91001, Dept: 501, Title: "Kỹ sư phần mềm")
- **Control Sibling Branch**: `Branch 9102` (Chi nhánh Đà Nẵng)

---

## 3. Running Verification Tests

Once implementation is complete, run the targeted isolation test suites:

```bash
# 1. Test audit employee update does not mutate HRE Employee table
pytest -v apps/audit/tests/integration/test_audit_employee_isolation.py

# 2. Test camera Kafka message suppression
pytest -v apps/branch_management/tests/services/test_employee_camera_quarantine.py

# 3. Test Excel export differentiation (Audit vs HRE)
pytest -v apps/branch_management/tests/services/test_employee_export_audit_isolation.py
```

---

## 4. Reasonix Feature Pack Audit Commands

Verify the feature pack contract and audit status:

```bash
# Validate human source contracts
/home/ubuntu/.config/reasonix/bin/reasonix feature validate \
  --workspace /home/ubuntu/web-server \
  --feature audit-employee-update

# Run comprehensive feature audit
/home/ubuntu/.config/reasonix/bin/reasonix feature audit \
  --workspace /home/ubuntu/web-server \
  --feature audit-employee-update
```


## Draft gate versus runtime gate

For this review run only public feature validate/audit and structural checks.
Expected draft result is blocked (zero active scenarios, incomplete knowledge
and missing compiled bindings), never an automatic pass. Do not start local
runtime with init.sh unless explicitly requested.

Before runtime execution: resolve decisions; bind every ledger oracle and its
parameter/consumer variants to reusable capabilities under the external
Reasonix workspace; replace all planned evaluator pointers with actual
commands/versions. Use acceptance-contract.md for budgets and exact proof.
Capture browser edit/create/upload/group-switch/export, worker poll/download,
parsed artifacts, positive controls, mutation rejection and cleanup. Then
reconcile exact IDs and manifest digests through the public admission workflow.


## Recorded publishing blocker

`reasonix feature edit --workspace /home/ubuntu/web-server --feature
audit-employee-update --from
/home/ubuntu/web-server/specs/005-audit-employee-update/pack-proposal/feature.yaml`
returns FEATURE_VALIDATION_FAILED:REQUIREMENT_UNCOVERED. Canonical source remains
unchanged; the revised candidate is not published. Scenario-first publication
cannot resolve new ERs absent from canonical feature.yaml. Resolve public
atomic draft authoring with the platform maintainer; do not mark drafts active
or edit canonical source behind the gate. This blocks publication, not continued
spec review. Historical plans/receipts cannot certify this candidate.
