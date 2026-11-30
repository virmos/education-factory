# Security control matrix for the MVC release

**Status:** local engineering evidence only, 5 September 2026. This matrix is
not an independent assessment and does not authorize a shared deployment or
real learner processing. The release owner must copy the exact build/config,
host/region, identity provider and reviewer references into the deployment
intake before any live gate is considered.

| Control | Local implementation and verification | Status | Required external A4 evidence |
| --- | --- | --- | --- |
| Tenant and class isolation | PostgreSQL row security plus class membership checks; `tests/integration/test_scope_foundation.py`, `tests/integration/test_application_boundary.py` | Local verified | Release-build isolation exercise and independent retest |
| Real session boundary | Opaque sessions, CSRF/origin checks, revocation and server-resolved principals; `tests/integration/test_scope_foundation.py`, `tests/integration/test_application_boundary.py` | Local verified | OIDC provider configuration, privileged MFA proof and session incident exercise |
| Request/browser boundary | Trusted host, bounded bodies, CSP, no static path escape and content-free audit fields; `tests/integration/test_application_boundary.py` | Local verified | TLS termination/config review and assessor report for the deployed edge |
| Database privilege separation | `khtn_runtime` and `khtn_identity` are separate from the migration owner; runtime checks reject superuser/BYPASSRLS; `tests/integration/test_scope_foundation.py` | Local verified | Managed database role/config evidence on intended host |
| Authorization gate | Exact deployment/build/config/schema/model/content/region/purpose/recipient/date matching; `tests/integration/test_authorization_gate.py`, `src/khtn/governance/authorization.py` | Local verified | Counsel/school/security approval bound to the actual release scope |
| Upload/model input boundary | Structured schemas, size limits, formula-like value rejection, sensitive-content rejection and bounded experimental inference; import and inference tests | Local verified | Production storage ACL/key evidence and dependency/model threat review |
| Durable work and replay | Transactional outbox, leases/fencing, bounded retries, receipt hash/readback and blocked stale publication; export/vendor integration tests | Local verified | Vendor credential rotation, outage/timeout-after-commit exercise and assessor review |
| Backup/restore | Disposable custom-format PostgreSQL restore, 13 migration checksum replay, count comparison, corrupt dump rejection and source preservation; `scripts/rehearse_recovery.py` | Local rehearsal verified | Encrypted scheduled backup/PITR, RPO/RTO, deletion/revocation restore test on release deployment |
| Deletion and incident operations | Domain revisions/revocation and audit records preserve history; operational runbook documents the required deletion and incident procedures | Prepared | Executed deletion/offboarding and incident-response exercise with owner and timestamps |
| Observability and secrets | Content-free telemetry/audit; local credentials and inference token are mode 0600 and outside static assets | Local boundary verified | Managed secret/key ownership, rotation/recovery and log-access review |

Local evidence is current only for the recorded harness run
`codex-mvc-20260905-implementation-01`; it must be refreshed after any material
identity, hosting, data-flow, vendor or model change. A4 remains **UNMET** until
an independent assessor reviews the intended deployment and closes all required
critical/high findings.

The fill-only inputs for that review are
[`deployment-security-intake.json`](deployment-security-intake.json) and the
[`school-partner-brief.md`](school-partner-brief.md). Do not place credentials,
learner data, or confidential assessment reports in the repository.
