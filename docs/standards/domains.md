# Domain Decomposition

Status: standards (2026-09-12). Owner: product/domain maintainer and harness
maintainer. Authority: general document. Details and acceptance remain in the
referenced canonical sources.

This hub answers "which domain am I touching, and what else must be reviewed?" It
decomposes the product into domains, names the code areas, the canonical feature
pack(s) from `feature_list.json`, the mapped harness doc, the primary
business/architecture doc and the key consumers/invariants. It routes; it does not
replace any canonical pack, harness doc or source. `missing` means the path is
referenced by the routing sources but absent in this checkout; it is not linked as
detail.

## Domain decomposition

| Domain | Code areas (`apps/*`) | Primary canonical pack id(s) | Mapped harness doc | Primary business/architecture doc | UI surfaces | Key consumers | Key invariants |
|---|---|---|---|---|---|---|---|
| Entry ingestion | `apps/entries/agents.py`, `apps/entries/sharded_worker.py`, `apps/entries/punch_acceptance.py`, `apps/entries/services.py` (v1/v2 create), `apps/streams/faust.py`, `apps/kafka/` | `entry-ingestion-pipeline` | `docs/harness/entry-ingestion-pipeline.md`, `docs/harness/gate-access.md`; pack doc `docs/feature-packs/entry-ingestion-pipeline.md` | `docs/ddd/02-entry-ingestion.md` | `/devices/`, `/employees/`, `/history/`, `/attendance-adjustments/` (attribution observations) | raw `Entry`/`EntryV2`, `Attendance` raw endpoints, HRA live-punch projection, `entry.created`/`attendance.changed` webhooks, embeddings | single camera / no ENTRY-EXIT split; direction inferred, not stored; v2 `source_event_id` idempotency; ingestion-only `DEDUP_WINDOW`; no direct HTTP create |
| Attendance recompute | `apps/entries/domain/`, `apps/entries/application/`, `apps/entries/infrastructure/`, `apps/entries/recompute.py`, `apps/entries/tasks.py`, `apps/entries/source_change_workflow.py`, `apps/entries/projection_invalidation.py`, `apps/entries/workload_admission.py` | `attendance-recompute-pipeline`, `early-checkout-guard` | `docs/harness/attendance-recompute-pipeline.md`; `docs/harness/early-checkout-guard.md` | `docs/ddd/05-recompute-orchestration.md`, `docs/ddd/01-architecture-overview.md`; pipeline `docs/ddd/03-attendance-create-pipeline.md` (`missing`) | `/history/`, `/attendance-adjustments/` | `entries_attendance_report_projection`, HRA projection refresh, exports, dashboard, history, partner outbox | immutable raw punches; optimistic locking only; admission claim/lease/fencing; commit before recompute/publication; primary reads; HRE may feed HRA, HRA must not write HRE |
| Shift & assignment model | `apps/work_schedule/`, `apps/branch_management/services/shifts.py`, `apps/entries/infrastructure/attendance_source_adapters.py` | `shift-and-assignment-model`, `shift-default-overtime-direction` | `docs/harness/shift-and-assignment-model.md`, `docs/harness/shift-default-overtime-review.md` | `docs/memory/shift-and-assignment-model.md`, `docs/memory/feature-requirements.md` | `/organization-settings/` (shift tab), `/reports/`, `/overtime/`, `/leave-management/` | attendance calculation window, report/workbook columns, HRA shift defaults | assignment resolved at event time; tz-aware half-open ranges; overnight ownership; frozen shift snapshot; HRA shift edits must not mutate HRE shifts |
| Leave (short/paid) & overtime | `apps/short_leave/`, `apps/branch_management/services/overtime_employees.py`, `apps/entries/infrastructure/attendance_day_support.py` | `short-leave-calculation`, `overtime-registration-window` (+ `shift-default-overtime-direction` for OT direction) | `docs/harness/paid-leave-time-range.md`, `docs/harness/overtime-registration-window.md`; `docs/memory/attendance-short-leave-calculation.md` | `docs/memory/feature-requirements.md` §Leave System, §Overtime Architecture | `/leave-management/`, `/overtime/`, `/overtime/employees/`, `/reports/` | attendance rate/hours, workbook leave columns and totals | `ShortLeave` same-day/no-overlap; `PaidLeave` pads rate; OT rounding/bonus/exceed; registration window and 60-day picker bound; `MAX_LEAVE_DURATION`; exact OT bucket ownership |
| Reports & export | `apps/reports/` | `report-export`, `aitimelog-1542-1577`, `aitimelog-1578-1586` | `docs/harness/report-export.md`; `docs/harness/aitimelog-1578-1586-regressions.md`; `aitimelog-1542-1577` doc is external | `docs/ddd/06-reporting-and-export.md` | `/reports/` (`Báo cáo thống kê`, `Xuất`) | rollcall/aggregation/tabular xlsx workbooks, email delivery | read side consumes persisted projections only, never live policy; saved-column-config override; primary reads; stable ordering; half-up display |
| Dashboard / rollcall | `apps/dashboard/` | `dashboard-rollcall` | `docs/harness/dashboard-rollcall.md` | `docs/memory/feature-requirements.md`, `docs/agent-memory/memory.md` (read-consistency) | `/dashboard/` | overview/roll-call/branches cards, department breakdowns | active-scope isolation; source precedence; repeated-read consistency (pin `default`) |
| HRA / audit group | `apps/audit/` | `hra-audit-group`, `group-rule-isolation`, `maternity-projection`, `upload-override-precedence`, `employee-bidirectional-sync` | `docs/harness/audit-report-group.md`, `docs/harness/employee-bidirectional-sync.md` | `docs/memory/audit.md`, `docs/memory/feature-requirements.md` §Audit Domain (HRA), `specs/007-employee-bidirectional-sync/` | `/employee-group/`, `/organization-settings/` (HRA shifts), `/history/`, `/system/`, `/reports/` audit | `HraEntryProjection`, `HraAttendanceDaySnapshot`, `AuditReportItem`, `/api/v1/audit/*` | one active group per branch; group-isolated shifts/projections; shared employee facts synchronize through the 007 coordinator while group-local start dates, shifts and report adjustments remain isolated; uploaded row applied last as authoritative override; deleted-member date windows |
| Maternity | `apps/branch_management` (Pregnancy), `apps/audit` (`MaternityShiftSetting`), `apps/entries` (calc) | `maternity-projection` (also `hra-audit-group` scope) | `docs/harness/audit-report-group.md` | `docs/memory/feature-requirements.md` §Maternity & Pregnancy | `/employees/` (`Thai sản`), `/organization-settings/` (HRA shift maternity settings), `/reports/`, `/history/` | `overtime_maternity`, rate/hours, HRA projection, exports | 3 groups priority nursing > late pregnancy > early pregnancy; max 5 pregnancies; `target_hours`; `allow_overtime` |
| Upload / override precedence | `apps/audit/` (report-item upload/overlays), `apps/reports/` | `upload-override-precedence` | `docs/harness/audit-report-group.md` | `docs/feature-packs/upload-override-precedence.md` | `/system/` -> `Quy định lao động` -> `Báo cáo` -> `Tải lên dữ liệu` / `Xuất`, `/reports/`, `/history/`, `/dashboard/` | report-items list, history, dashboard, parsed audit workbook | uploaded `AuditReportItem` applied last/authoritative; field-level precedence; no download path bypasses overlays |
| Authorization / RBAC | `apps/authentication/`, `apps/accounts/`, `apps/api/`, `apps/branch_management/` | `factory-scoped-authorization` | `docs/harness/factory-scoped-authorization.md`, `docs/harness/rbac-jira-review-20260905.md`, `docs/harness/rbac-srs-jira-review-20260907.md` | `docs/agent-memory/rbac-escape-knowledge.md` | all authenticated routes; `/`, `/dashboard/`, `/users/`, `/employees/`, `/reports/` | every list/detail/poll/download; ownership and IDOR guards | scope by tenant/client and authorized branch/group before feature filters; poll/download ownership; stable ordering; exact 4xx/403 controls |
| Partner sync | `apps/integrations/`, `apps/api/` (outbox/webhooks) | `partner-sync` | none declared in `feature_list.json` (`harness.doc` is null); pack doc `docs/feature-packs/partner-sync.md` | `docs/ddd/05-recompute-orchestration.md` (partner outbox) | none (api + middleware) | partner event consumers, recompute outbox | commit/outbox before publish; retries generation-safe and idempotent |
| Employee lifecycle (incl. bulk) | `apps/branch_management/views/employees*.py`, `apps/branch_management/services/employee_mutations.py`, `apps/audit/bulk_employee_profiles.py`, `apps/audit/refresh*.py`, `apps/api/` | `audit-employee-update` (`runtime-certified`), `employee-bidirectional-sync` (`review-required`), `api-payload-conventions` | `docs/harness/audit-employee-update.md`, `docs/harness/employee-bidirectional-sync.md`, `docs/harness/api-payload-conventions.md`; specs `specs/005-audit-employee-update/`, `specs/007-employee-bidirectional-sync/` | `docs/memory/feature-requirements.md` §Employee Model | `/employees/`, `/employee-group/`, `/system/`, `/profile/` | employee lists/pickers, every report/selector, historical windows | `Employee.is_deleted` derives from `deleted_at`; current lists exclude deleted; historical window may include while employment overlaps; shared employee facts fan out to materialized HRA profiles, while start date remains local; ordering `code ASC, name ASC, id ASC`; `Thâm niên` stored integer vs displayed localized string |
| Attendance bonus | `apps/reports/bonus_snapshots.py`, `apps/entries/domain/attendance_bonus.py`, `apps/reports/models.py` | `attendance-bonus` (`review-required`; Vietnamese `Chuyên cần`) | `docs/harness/attendance-bonus.md` | `feature_list.json` feature entry; `specs/004-attendance-bonus/` | `/leave-management/`, `/reports/` | `attendance-bonus-policy`, report aggregation/tabular exports | policy-driven bonus snapshot; review-required pack — no unmapped substitute |

No pack exists for the repository-wide docs/harness/system policy itself; that is
governed by `docs/general_harness/harness.md`, not a feature pack. Feature
`partner-sync` has no mapped harness doc.

## Architecture boundaries

Relocated here from the global router (`AGENTS.md`) so the domain layer owns
them. `apps/` is the implementation source of truth; `release_v*/` are snapshots.

- Django boundary `models` -> services/use-cases -> API/views/serializers -> tasks.
  Entries/audit keep functional-core/imperative-shell: pure `domain/`, port-based
  `application/`, ORM/external `infrastructure/`.
- Keep raw facts, derived attendance and HRE/HRA projections separate. Feature
  007 is the narrow exception for the shared employee profile coordinator; it
  may synchronize approved employee facts in either direction but must not
  swap `/api/v1/reports/*` for `/api/v1/audit/*` (or reverse). Commit writes before recompute/publication
  (`transaction.on_commit()` or outbox); use primary reads for critical
  read-after-write/report/HRA/dashboard paths; make retries generation-safe and
  idempotent.

## Which affects which (cross-domain dependency edges)

```
raw punches (Entry/EntryV2)
  -> derived Attendance (raw endpoints + computed metrics)
     -> AttendanceReportProjection
        -> HRE reports / dashboard / export / history / abnormal
     -> HraEntryProjection / HraAttendanceDaySnapshot (HRA)
        -> audit report-items / HRA history / HRA export / HRA rollcall

shift & assignment ------> attendance calculation window
leave / overtime --------> attendance calculation -> all downstream consumers
maternity ---------------> attendance calculation + HRA shift settings
upload / override -------> HRA projection source precedence -> HRA report
authorization scope -----> gates every read/write/poll/download above
employee lifecycle ------> employee validity windows in every consumer
recompute outbox --------> partner sync consumers
```

Cross-cutting rule: **HRE and HRA synchronize only approved employee profile
fields through feature 007; neither may write the other domain's raw attendance,
shift definitions, uploads or report rules, or swap `/api/v1/reports/*` for
`/api/v1/audit/*` (or reverse).** Keep raw facts, derived
attendance and HRE/HRA projections separate, and commit writes before
recompute/publication. Detail: the domain table above and `docs/standards/consumer-matrix.md`,
`docs/memory/feature-requirements.md` §HRE vs HRA Isolation.

## Routing: change touches X -> review these domains and packs

| Change touches | Review domains | Canonical packs to review |
|---|---|---|
| `Entry` / `EntryV2` / Kafka/Faust / camera or direction semantics | entry ingestion -> recompute -> HRA/report/dashboard | `entry-ingestion-pipeline`, `attendance-recompute-pipeline`; domain rules in `docs/harness/gate-access.md` |
| `Attendance` model, display fields, recompute service/tasks, admission | recompute -> reports/HRA/dashboard | `attendance-recompute-pipeline`, `early-checkout-guard`, `dashboard-rollcall`, `report-export` |
| `Shift` / `Assignment` / effective shift window | shift model -> recompute -> leave/OT -> reports | `shift-and-assignment-model`, `shift-default-overtime-direction`, `attendance-recompute-pipeline` |
| Overtime model, rounding, registration window | leave/OT -> recompute -> reports/HRA | `overtime-registration-window`, `shift-default-overtime-direction` |
| `ShortLeave` / `PaidLeave` / leave types | leave -> recompute -> reports/export | `short-leave-calculation`, `shift-default-overtime-direction` |
| `Pregnancy` / `MaternityShiftSetting` / maternity fields | maternity -> recompute + HRA | `maternity-projection`, `hra-audit-group` |
| `AuditEmployeeGroup` / `HraShiftTemplate` / report rules / HRA projection | HRA/audit group -> reports/dashboard | `hra-audit-group`, `group-rule-isolation`, `maternity-projection`, `shift-and-assignment-model` |
| `AuditReportItem` upload / overlays / source precedence | upload precedence -> HRA -> reports/dashboard | `upload-override-precedence`, `hra-audit-group` |
| Report templates/columns/writers/artifacts | reports -> entries calc | `report-export`, `aitimelog-1542-1577`, `aitimelog-1578-1586` |
| Dashboard endpoints/services/cache | dashboard -> HRA + recompute | `dashboard-rollcall`, `hra-audit-group` |
| Roles, permissions, branch/group scope, account lifecycle | authorization -> every scoped domain | `factory-scoped-authorization`, `api-payload-conventions` |
| Employee create/update/delete/start date/bulk import | employee lifecycle -> every consumer | `employee-bidirectional-sync`, `audit-employee-update`, `api-payload-conventions` |
| Request/response shape, validation, pagination, omitted/null | owner domain + authorization | `api-payload-conventions` + the owner pack above |
| Partner event/outbox/webhook | partner sync -> recompute | `partner-sync`, `attendance-recompute-pipeline` |
| Attendance-bonus policy/snapshot | attendance bonus -> reports | `attendance-bonus` |
| Route/control/browser-visible behavior | the owning domain | owning pack + the mapped UI contract under `docs/harness/contracts/` |

A change that spans two rows must update every listed pack in the same change
(`docs/standards/change-taxonomy.md` CT-03). If an external stage is unavailable, mark the pack
`blocked` with the exact rerun command.

A **new field or entity** introduced in a domain is a domain change: before
closure it must enumerate consumers via
[consumer-matrix.md](consumer-matrix.md) (concrete entrypoints across all
consumer families) and supply the per-field contract in
[requirements-taxonomy.md](requirements-taxonomy.md), then update every affected
pack, harness doc and routing entry in the same change. A model or serializer
edit alone is not a domain change.

## Known routing conflicts and missing paths

- **Pack count.** `feature_list.json` holds **21** features and the external
  canonical `/home/ubuntu/.config/reasonix/workspaces/web-server/.reasonix/source/features/`
  also holds **21**. `docs/feature-packs/README.md`
  documents **20** pack docs plus **1** proposed plan (20 + 1 = 21 entries),
  including the formerly undocumented `attendance-bonus` (`Chuyên cần`) and
  `audit-employee-update`, both `blocked`, with pack docs now at
  `docs/feature-packs/attendance-bonus.md` and
  `docs/feature-packs/audit-employee-update.md`. `feature_list.json` and the
  external source are the routing source of truth. **Report any count/ID divergence; do not
  silently reconcile it** — repair it in the same change that touches a pack
  (README maintenance rule) and keep `feature_list.json` + the canonical source
  authoritative.
- **Mapped harness docs.** Every registered feature's `feature_list.json`
  `harness.doc` now resolves in this checkout. Docs added or repaired on
  2026-09-12: `docs/harness/entry-ingestion-pipeline.md`,
  `docs/harness/dashboard-rollcall.md`, `docs/harness/early-checkout-guard.md`,
  `docs/harness/aitimelog-1578-1586-regressions.md`,
  `docs/harness/attendance-bonus.md`, `docs/harness/audit-employee-update.md`,
  `docs/harness/partner-sync.md` and `docs/harness/aitimelog-1542-1577.md` (the
  latter two replaced a null doc and an absent external human-e2e doc).
- **DDD set restored.** `docs/ddd/` now holds `01`–`08` plus `README.md`. The
  `03-attendance-create-pipeline`, `04-domain-value-objects-and-pure-functions`,
  `07-audit-hra-projection` and `08-legacy-boundaries-and-migration` documents
  were restored 2026-09-16: the 2026-09-09 cleanup archived them while `01`,
  `02` and `05` still linked them, leaving dead links.
- **Gate-access checklist relocated out of the general layer.** The gate-access
  invariants and the F1-F8 forcing-function checks are domain detail, not a
  general standard, so they live in `docs/harness/gate-access.md` and are routed
  from the entry-ingestion row above. The forcing-function vocabulary originated
  in `/home/ubuntu/.config/reasonix/docs/legacy/gate_access_forcing_functions.md`.

## Detail references

- Pack list, status and surfaces: `docs/feature-packs/README.md`,
  `feature_list.json` (`harness`, `harnessDocs`).
- Routing and startup contract: `AGENTS.md` (startup sources of truth),
  `docs/standards/change-taxonomy.md`, `docs/standards/domains.md`.
- Layer model and general-vs-detail contract: `docs/standards/README.md`;
  change classification: `docs/standards/change-taxonomy.md`.
- Architecture: `docs/ddd/01-architecture-overview.md` through
  `docs/ddd/08-legacy-boundaries-and-migration.md`, plus `docs/ddd/README.md`.
- Business rules: `docs/memory/feature-requirements.md`, `docs/memory/audit.md`,
  `docs/memory/shift-and-assignment-model.md`,
  `docs/memory/attendance-short-leave-calculation.md`,
  `docs/memory/attendance-recompute-pipeline.md`,
  `docs/memory/api-payload-conventions.md`.
- Harness policy and guards: `docs/general_harness/harness.md` (Risk
  Classification, Validation Domains, Source-Family Escape Guard,
  Consumer-Family Trace Guard), `docs/harness/*.md`,
  `docs/harness/source-family-matrix.md`, `docs/harness/ui-interaction-matrix.md`.
- Invariant vocabulary: `feature_list.json` `harnessInvariantCatalog`,
  `featureInvariantRouting`; term meanings in
  [glossary.md](glossary.md).
