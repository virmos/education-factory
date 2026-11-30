# Glossary

Status: standards (2026-09-12). Owner: product/domain maintainer and harness
maintainer. Authority: general document. Details and acceptance remain in the
referenced canonical sources.

Alphabetic project vocabulary. Each entry gives a 1-3 line meaning and points to
the document that owns the exact behavior; meanings are derived from the sources,
not restated in full. `missing` marks a referenced path absent in this checkout.
Vietnamese labels are shown where the source uses one.

| Term | Meaning | Detail reference |
|---|---|---|
| Attendance (Chấm công) | The `entries_attendance` row for one employee-day: raw punch endpoints, display endpoints, computed metrics and anomaly flags, unique per `(employee, date)`. | `docs/memory/feature-requirements.md` §Attendance Model |
| Attendance adjustment (Bù công / Bù giờ) | Manual compensation on a day: `Bù công` sets the rate directly; `Bù giờ` supplies substitute checkin/checkout times. At most one of each per employee/day; rate adjustment takes precedence. | `docs/memory/feature-requirements.md` §Attendance Adjustment |
| Attendance bonus (Chuyên cần) | Feature `attendance-bonus`, status `review-required`; an attendance-bonus policy/snapshot exported through reports. | `feature_list.json`; `docs/harness/attendance-bonus.md`; `specs/004-attendance-bonus/` |
| Assignment (phân công) | Binding of an employee to a shift over an effective date/window. It is resolved at event time, and the resolved shift is frozen into an attendance snapshot. | `docs/memory/shift-and-assignment-model.md`, `docs/memory/feature-requirements.md` |
| Audit group | Per-branch HRA evaluation subset (`AuditEmployeeGroup`); exactly one active group per branch. It scopes HRA shifts, projections and report rules. | `docs/memory/feature-requirements.md` §Audit Domain (HRA), `docs/harness/audit-report-group.md` |
| Authority ledger | The per-clause record of each requirement's authority state (confirmed/assumed/conflicted/superseded), environment, owner and decision, keeping confirmed facts separate from assumptions before authoring. | `docs/agent-memory/srs-design-to-feature-pack.md` (Authority field); `docs/standards/requirements-taxonomy.md` §Requirements-minimum checklist Authority row |
| Business date | The shift-anchored date that owns a punch/attendance row, not the calendar date; a morning checkout of an overnight shift belongs to the previous business date. Queries use explicit timezone-aware half-open ranges, never `__date`. | `docs/agent-memory/document-writing-checklist.md` §3, `docs/standards/consumer-matrix.md` |
| Consumer family | The set of user-visible paths (page/list/export/dashboard/history) that consume a value. Each row needs same-consumer proof; a shared helper is not transferable proof. | `docs/general_harness/harness.md` Consumer-Family Trace Guard |
| Consumer closure contract | No consumer-family row may remain `pending` at closure, and same-consumer proof (not a shared helper) closes a row; allowed terminal states are `covered`, `blocked`, `not-applicable`. | `docs/standards/consumer-matrix.md` §Per-mutated-field closure contract; `docs/standards/change-taxonomy.md` §When to generate which artifact |
| DEDUP_WINDOW | 15-second duplicate-punch window applied at ingestion only; a correctness boundary, not a performance knob. Equal/same-direction punches beyond it can corrupt direction state. | `docs/harness/gate-access.md`, `docs/agent-memory/document-writing-checklist.md` |
| Degraded mode | Fallback behavior when an external dependency or ground-truth source is unavailable (e.g. no independent attendance source for direction). It must be observable via health/metric/log. | `docs/agent-memory/document-writing-checklist.md` §1, §11; forcing function F2/F5 |
| Defense 3 | Direction reset rule: discard an OUT when attendance activity occurred inside the interval. It depends on the attendance cross-reference and degrades when the gate camera is the attendance camera (F2). | `docs/harness/gate-access.md`, `docs/agent-memory/document-writing-checklist.md` |
| Derived attendance | Metrics/state computed from raw facts and persisted onto `Attendance` and the report projection (rate, hours, overtime, flags, display times, shift snapshot). Raw punch fields stay immutable. | `docs/ddd/05-recompute-orchestration.md`, `docs/general_harness/harness.md` §Attendance Calculation |
| Error envelope | The exact response error shape (top-level fields vs a nested `results`/`summary` structure) the frontend must unpack and render, with a non-empty specific message (row+column / field+code); HTTP 200, a task id or a bare toast is not a coherent result. | `docs/standards/requirements-taxonomy.md` "Error envelope / frontend coherence" row; `docs/standards/consumer-matrix.md` §Per-mutated-field closure contract |
| Escape replay | Re-running a known production escape as a fail-first check to prove the current harness catches it; old green proof is demoted until the replay fails then passes. | `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` "Run-derived escape replay" |
| Fact ID | Stable identifier for one confirmed knowledge fact in the manifest (e.g. `fact.department-owned-by-branch`), with source IDs, status and confidence. | `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` "Knowledge manifest schema", `docs/agent-memory/feature-knowledge-index.md` |
| Field contract | The four declarations every new/changed serializer/API field must carry before acceptance: wire type, stored/displayed units, mutability and whether the UI posts the field back. | `docs/standards/requirements-taxonomy.md` §Field contract — every new/changed field; `docs/standards/consumer-matrix.md` §Per-mutated-field closure contract |
| FLAGGED | Anomalous record/leave state produced when a threshold is crossed (wide gap or stale open beyond `MAX_OPEN_DURATION`), requiring manager confirm/correct/delete. | `docs/agent-memory/document-writing-checklist.md`, forcing function F5 |
| Forcing function (F1-F8) | A gate-access special case where one user journey cascades complexity into unrelated components; trace F1 -> direction -> attendance cross-reference -> Defense 3 -> degraded mode before touching direction code. The eight known functions are below. | `docs/harness/gate-access.md`; `/home/ubuntu/.config/reasonix/docs/legacy/gate_access_forcing_functions.md` |
| Harness risk classification | Required evidence class for a change: `browser-required`, `api-contract-required`, `backend-gate-ok`, or `manual/blocked`. Classify `browser-required` when visible controls, frontend-built params, async polling or rendered/transformed output decide correctness. | `docs/general_harness/harness.md` Risk Classification |
| HRA | Human Resource Audit: per-group evaluation subset (audit domain) with group-isolated shifts/projections/report rules. HRA never writes HRE state. | `docs/memory/feature-requirements.md` §Audit Domain (HRA), `docs/standards/domains.md` |
| HRE | Human Resource Engine: primary data for all employees. HRE may feed HRA at initialization; HRA must not write HRE or swap `/api/v1/reports/*` for `/api/v1/audit/*`. | `docs/memory/feature-requirements.md` §HRE vs HRA Isolation, `docs/standards/domains.md` |
| Identity-shape matrix | The actor fixtures a rule must be exercised against (dual/mixed role, branchless, superuser, single-purpose vs foreign-scope), so a rule that only holds for an isolated role does not pass. | `docs/standards/requirements-taxonomy.md` Authorization / ownership and Validation rows; `docs/standards/escape-register.md` AITIMELOG-1755 |
| Knowledge manifest | Reviewed, versioned record of product facts, terminology, examples, conflicts, unknowns and sources written before authoring a pack; incomplete manifest means `knowledge-incomplete`. | `docs/harness/knowledge-first-feature-pack-authoring-checklist.md`, `docs/agent-memory/feature-knowledge-index.md` |
| Maternity (Thai sản) | Pregnancy classification into nursing / late pregnancy / early pregnancy with priority and a per-shift `MaternityShiftSetting` (`target_hours`, `allow_overtime`); max 5 pregnancies. | `docs/memory/feature-requirements.md` §Maternity & Pregnancy, `docs/harness/audit-report-group.md` |
| MAX_LEAVE_DURATION | 2-hour cap for a leave; a wider or stale leave is `FLAGGED`. Serves a different purpose from `MAX_OPEN_DURATION` even though both are 2h. | `docs/harness/gate-access.md`, `docs/agent-memory/document-writing-checklist.md` §6 |
| MAX_OPEN_DURATION | 2-hour cap for an unresolved open leave; beyond it (or near shift end with no attendance activity) the leave is auto-closed or `FLAGGED`. | `docs/harness/gate-access.md`, forcing function F5 |
| Negative control | Nearest valid case that must remain unchanged/absent after a fix, proving the rule discriminates and did not globally suppress valid output. | `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` KFP606/KFP704, `docs/general_harness/harness.md` |
| Oracle | Exact executable assertion representing one business obligation (value, set, label, request field, task state or artifact coordinate). HTTP 200, a toast, a task id or file existence alone is not an oracle. | `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` Gate 6, `docs/standards/requirements-taxonomy.md` |
| Pack status values | `feature_list.json` status values seen: `pass`, `active`, `review-required`, `runtime-certified`, `blocked`; `docs/feature-packs/README.md` also uses `closure-ready`, `contract-review`. A directory, runner or HTTP 200 is not green without source-to-consumer evidence. | `feature_list.json`, `docs/feature-packs/README.md`, `docs/standards/measurement-rubrics.md` |
| Projection | Persisted derived read model consumed by reports/HRA (`AttendanceReportProjection`, `HraEntryProjection`, `HraAttendanceDaySnapshot`). It is refreshed by recompute, not recomputed live at export time. | `docs/ddd/06-reporting-and-export.md`, `docs/ddd/05-recompute-orchestration.md` |
| Raw facts | Immutable source punches (`Entry`/`EntryV2`) and raw `Attendance` endpoints, kept separate from derived attendance and HRE/HRA projections. Recompute must not rewrite them. | `docs/standards/domains.md`, `docs/ddd/02-entry-ingestion.md`, `docs/general_harness/harness.md` |
| Read consistency | Deterministic report/audit/roll-call/HRA/dashboard reads pin `.using("default")` because the DB router can route reads to a replica; repeated identical reads returning alternating values are a failure, not flake. | `docs/agent-memory/memory.md` Read-Consistency Guardrail |
| Recompute admission | The `AttendanceRecomputeAdmission` claim that makes recompute race-safe: 1h lease, max 5 attempts, generation counter, coalescing and fencing; a stale optimistic CAS raises `RecomputeAdmissionLost`. | `docs/ddd/05-recompute-orchestration.md` |
| Seniority (Thâm niên) | `Employee.seniority` / `HraEmployeeOverride.seniority` stored as integer days, displayed localized (`X năm Y tháng Z ngày`). Posting the display string back destroys the integer; field-level Vietnamese validation is required. | `docs/standards/requirements-taxonomy.md` (AITIMELOG-1754), `docs/memory/feature-requirements.md` §Employee Model |
| Shift | Work-schedule window. `Shift` is the HRE-shared model; `HraShiftTemplate` is HRA group-isolated. Overnight shifts require business-date/ownership handling. | `docs/memory/shift-and-assignment-model.md`, `docs/memory/feature-requirements.md` |
| SHIFT_BOUNDARY | Forcing function F1: first IN after shift start with no attendance check-in produces a synthetic leave from shift start to the punch, with nullable `start_record`. It is the canonical driver of the direction-inference architecture. | `docs/harness/gate-access.md`, `docs/agent-memory/document-writing-checklist.md` |
| Source family | The set of input tables/states that can create the same visible output; the matrix requires a valid fixture, an invalid fixture, a fail-first assertion and a control assertion. | `docs/harness/source-family-matrix.md`, `docs/general_harness/harness.md` Source-Family Escape Guard |
| Source precedence | Rule for which source owns a value when raw/persisted/adjustment/upload disagree. For HRA, uploaded `AuditReportItem` is applied last as the authoritative override; blank/zero clearing semantics must be explicit. | `docs/harness/audit-report-group.md`, `docs/feature-packs/upload-override-precedence.md` |
| Measurement scale | The project's acceptance scale for requirement strength/coverage and obligation evidence; a requirement count is not a scale. | `docs/standards/requirements-taxonomy.md`, `docs/standards/measurement-rubrics.md`, `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` KFP905 |

## Forcing functions F1-F8

| ID | Name | One-line meaning |
|---|---|---|
| F1 | `SHIFT_BOUNDARY` | Late arrival: first punch is IN, not OUT; produces the synthetic shift-start leave (see `SHIFT_BOUNDARY`). |
| F2 | `SINGLE_CAMERA` | Gate camera is also the attendance camera, so there is no independent ground truth and Defense 3 degrades. |
| F3 | `MID_DAY_REASSIGNMENT` | Same-day shift change; leaves must be checked against every effective shift range, not one shift per day. |
| F4 | `BREAK_POLICY` | Leaving during a scheduled break is policy, not physics; identical punches yield different correct output per config. |
| F5 | `NEVER_RETURN` | An open leave with no IN may never close; `MAX_OPEN_DURATION`/shift-end rules flag or auto-close it. |
| F6 | `DEDUP_BOUNDARY` | A gap just past `DEDUP_WINDOW` leaves two same-direction records and corrupts alternation. |
| F7 | `CROSS_GATE_CLOCK_DRIFT` | Pairing across independently-clocked gates silently distorts duration; drift tolerance/monitoring is required. |
| F8 | `JOURNEY_CROSSES_MIDNIGHT` | Direction state must carry across the calendar boundary or the next day's first pass is inverted. |

Detail: `/home/ubuntu/.config/reasonix/docs/legacy/gate_access_forcing_functions.md`,
`docs/harness/gate-access.md`.

## Detail references

- Gate-access invariants and forcing functions: `docs/harness/gate-access.md`;
  `/home/ubuntu/.config/reasonix/docs/legacy/gate_access_forcing_functions.md`;
  `docs/agent-memory/document-writing-checklist.md` (Cascading Complexity &
  Forcing Functions).
- Runtime and direction mechanics: `docs/ddd/02-entry-ingestion.md`,
  `docs/ddd/05-recompute-orchestration.md`.
- Business vocabulary: `docs/memory/feature-requirements.md`, `docs/memory/audit.md`,
  `docs/memory/shift-and-assignment-model.md`.
- Harness vocabulary (risk classes, guards, evidence): `docs/general_harness/harness.md`.
- Knowledge vocabulary (manifest, fact ID, oracle, control, escape replay):
  `docs/harness/knowledge-first-feature-pack-authoring-checklist.md`,
  `docs/agent-memory/feature-knowledge-index.md`,
  `docs/standards/requirements-taxonomy.md`.
- Pack status sources: `feature_list.json`, `docs/feature-packs/README.md`,
  `docs/standards/measurement-rubrics.md`.
