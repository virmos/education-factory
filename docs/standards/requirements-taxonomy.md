# Requirements Taxonomy & Specification Design Patterns

Status: standards (2026-09-12). Owner: product/domain maintainer and harness
maintainer. Authority: general document. Details and acceptance remain in the
referenced canonical sources.

## Purpose

This document classifies every requirement into **FR (functional)** and **NFR
(non-functional)** categories, establishes **specification design patterns** for
data and scope contracts, and states the minimum a requirement row must carry
before admission. It does not replace the canonical checklists; it routes
requirement authoring to them. Every row below names its authoritative source
by ID or section.

---

## Part 1 — Requirement Classification Categories

### 1.1 Functional Requirement (FR) Categories

Every functional requirement is one discriminating actor x source x state x
action x consumer obligation (`KFP600`, Authoring Law 1). "Category" chooses the
oracle shape; it never lowers the oracle to a status code.

| Category | Definition | Required oracle | Example escape | Source ref |
|---|---|---|---|---|
| Visibility / rendering | Actor sees the exact reviewed elements, labels, empty/sample states and role composition on the named surface. | Rendered content, label/message fidelity, empty-state fidelity and absent controls, on the same surface as the control (`KFP607`, `KFP610`). | Route/permission projection passes while the page renders the wrong group's rows. | Constitution Law 1, Law 9; `KFP521`; `DS066` |
| Action / control | The visible action exists, is enabled/disabled correctly, and builds the exact request for the actor. | Exact control, request method/path/query/body, response, terminal state, user-facing message and unchanged control (`KFP514`, `KFP526`). | Direct API/ORM mutation certifies behavior a browser-required control never exercised. | Constitution Law 1, Law 8; `KFP518`, `KFP809`; `DS06H` |
| Validation | Field-level rejection with exact safe 4xx/code/field, no partial effect, corrected request succeeds; exact localized error. | Pinned 4xx/code/field per route and rendered field error; not an arbitrary 403-or-404 set (`KFP515`, `KFP609`). | DRF-generic "A valid integer is required." on `thâm niên` instead of a Vietnamese field-level message (AITIMELOG-1754). | Constitution Law 3, Law 7; `KFP609`; `DS030`, `DS042` |
| Batch / partial-failure error identity | A batch or partial-failure response identifies the exact failed row from the exact failed field, not just a count. Each per-row error carries the row/line identity AND the column/field name, a stable error code, a localized message, and a frontend-renderable key that reaches the toast. | Parsed envelope per-row assertion on row+column+code+localized message, `summary.fail` count, and a valid-row control; rendered toast shows the same row+column, never blank/generic (`KFP022`, `KFP026`, `KFP515`, `KFP609`). | HTTP `200` with `summary.fail > 0` but no line+column; HRE toast blank, HRA toast "Giá trị không hợp lệ ở dòng 4." with no column (AITIMELOG-1756). | Constitution Law 3, Law 7; `KFP022`, `KFP026`; `DS030`, `DS042` |
| Calculation | Values, units, boundaries, rounding, business date, ratios and zero cases computed from deterministic source facts. | Independently derived expected value plus membership, ordering, units and boundary assertions (`KFP504`; `SRS` calculations bullet). | API and UI agree because both replay the same wrong formula. | Constitution Law 3; `KFP504`; `DS013`, `DS030` |
| Lifecycle / state transitions | Create/edit/reset/clear/delete/restore/no-op/cancel/retry/restart, with context switching and dependent resets. | Exact state at each step plus source, effective value and dependent projections converging (`KFP503`, `KFP506`; `SRS` lifecycle bullet). | A scalar null test "certifies" a relationship reset that actually orphans dependents. | Constitution Law 3, Law 7; `KFP506`; reset-dependency closure lens |
| Persistence / readback | The mutation commits and is observable after write without manual refresh, and on fresh navigation. | Committed readback, immediate rendered convergence, fresh-navigation convergence, audit/projection/cache convergence, unchanged control (`KFP516`). | Toast-only or persistence-existence-only proof passes while the list still shows old values. | Constitution Law 4; `KFP518`, `KFP611`; `DS06A` |
| Delivery (async export/email/webhook) | Trigger routes through the real worker/provider to a terminal delivered/parsed outcome or a terminal failure. | trigger -> routing -> worker/provider -> terminal poll/read -> persisted result -> artifact parse, plus every terminal failure (`KFP612`, `KFP613`). | Task acceptance or file existence is reported as delivery; wrong recipient/destination is untested. | Constitution Law 4, Law 8; `KFP612`-`KFP614`; `DS024`, `DS02A`, `DS045` |
| Precedence / source resolution | Competing source families resolve by explicit precedence, including blank/zero clearing versus preservation. | Exact resolved value per source family with disagreeing inputs and a nearest control (`KFP505`, `KFP614`; `SRS` precedence). | Equal/agreeing fixture values hide which source actually won; a merged dict is treated as selection. | Constitution Law 2, Law 3; `KFP505`; source-family guard |
| Scope / applicable population | The exact population that receives a result and the representation for a member that lacks a required parent/master fact (department shift, assignment, contract, price book): out-of-scope is a distinct state, never a natural `0`/empty default. | Rendered/returned out-of-scope state plus a nearest in-scope control proving `0 ≠ out-of-scope` and an assigned-without-parent control; precedence against not-configured and pending (`KFP504`, `KFP610`). | An employee with no effective schedule (no department shift and no assignment) is awarded the lowest reward tier because zero deductible hours classified; the report showed T1 instead of blank (attendance-bonus FR-064, `AL-ATT-BONUS-06`). | Constitution Law 1, Law 3; `KFP504`; checklist gate `G-SCOPE-01` |

### 1.2 Non-Functional Requirement (NFR) Categories

Non-functional requirements are still falsifiable obligations with an exact
wrong behavior, nearest control, evaluator and fresh manifest (Authoring Law 4,
Law 11). "Non-functional" is not "best effort".

| Category | Definition | Required oracle / evidence | Example escape | Source ref |
|---|---|---|---|---|
| Authorization / ownership | Tenant, branch and group scope bound before feature filters; poll/status endpoints verify `task_id` ownership (IDOR). The fixture identity matrix must include mixed-role/dual-role accounts, branchless admins and superusers, not only isolated single-purpose actors. | Granted row/200 detail plus out-of-scope empty/404/403 control with a divergent-attribute actor; independent child-resource authorization (`KFP520`-`KFP524`, `DS06F`, `DS06G`). | Opaque task/poll/download ID is readable across tenants because only the parent was scoped; a dual-role/superuser account is rejected or broadened because its identity shape was never exercised (AITIMELOG-1755 root cause). | Constitution Law 6; `KFP523`; `KFP029_AUTHZ_IDENTITY_COMPOSITION_GAP`; `DS06F` |
| Temporal isolation | Future lifecycle facts must never alter historical calculation windows; event/effective time distinct from processing time. | Before/inside/after-period facts, exact start/end boundaries, overnight ownership; a later effective event leaves earlier results unchanged (scenario-derivation "Temporal applicability" lens). | Future `rejoin_date` changes a past attendance/report window. | Constitution Law 6; `DS014`; scenario-derivation temporal-applicability lens |
| Idempotency / retry / generation-safety | Replay, duplicate delivery and retry are generation-safe and do not double-apply. | Replay idempotence, duplicate/retry oracle, durable identity and fencing; retry-assisted passes are failures (`KFP506`, `KFP908`; `DS022`). | Retry succeeds by writing a second artifact/row; a "pass on retry" is counted green. | Constitution Law 3; `KFP506`; `DS022`, `DS029` |
| Concurrency / locking | Optimistic locking only; no advisory locks and no `FOR UPDATE`; lost update is detected, not silently merged. | Concurrent mutation oracle proving one writer wins with a detectable conflict and no lost update. | `SELECT ... FOR UPDATE` serializes writers and hides a lost-update bug. | `docs/harness/gate-access.md` invariant (optimistic locking only) |
| Performance / scale | Pagination is stable under mutation, ordering is `code ASC, name ASC, id ASC` (explicit status partition may precede), no unstable page. | Page-limit+1, ties, exclusions and repeated identical reads (scenario-derivation "Query semantics" lens; `KFP504`; harness "Read consistency"). | Alternating list results across identical reads after a mutation are dismissed as flake. | `docs/standards/consumer-matrix.md` ordering rule; `KFP504`; query-semantics lens |
| Observability | Correlation/run IDs expose the obligation without exposing secrets or raw authenticated payloads. | Correlation id on the run path; secret-scan/source-ledger rule keeps credentials out of evidence (`SRS` comment rule; `KFP910`). | Full auth payload or token logged/committed to a ledger. | `SRS` source-clause ledger bullet; `KFP910` |
| Compatibility / versioning | API contract, OpenAPI, migration and consumer versions stay consistent across a change. | Schema/migration validation and compatibility check; deployed revision bound to the manifest (`KFP910`, `KFP1005`). | Old frontend posts a payload the new serializer no longer accepts. | Constitution Law 3, Law 5; `KFP910`; `DS049` |
| i18n / localization | Vietnamese user-facing errors and formatted values; stored representation distinct from displayed representation. | Exact localized string plus the stored value/unit (e.g. seniority stored as integer days vs displayed `1 tháng 10 ngày`). | English/invalid-integer message leaks to the UI; the formatted `"1 tháng 10 ngày"` string is posted back and destroys the integer (`_format_seniority`, AITIMELOG-1754). | Constitution Law 3; `DS030`, `DS069` |
| Error envelope / frontend coherence | The backend error envelope shape (top-level fields vs a nested `results`/`summary` structure) is defined and matches the frontend unpacker for both 4xx and HTTP `200` per-row error lists. | An oracle asserts the rendered toast/message is non-empty and specific (row+column / field+code), never a blank or generic string; envelope shape and unpacker version are bound in the same change. | HRE toast blank, HRA toast "Giá trị không hợp lệ ở dòng 4." with no column, or generic "Đã có lỗi xảy ra!" for a 4xx (AITIMELOG-1755, AITIMELOG-1756). | Constitution Law 3, Law 9; `KFP022`, `KFP026`; `DS042`, `DS069` |
| Accessibility / UX cleanup | Spinner, modal, poll, lease, cache and local-storage state are cleaned on success, failure, timeout, cancellation and exception. | Terminal message/state, loading-indicator removal, timer/storage cleanup, no poll after terminal state (`KFP1007`; `DS041B`). | Spinner persists after timeout; a stale poll/task/local-storage key remains. | `KFP1007`; `DS041B`; `DS026` |
| Data retention / history | Historical windows include a deleted employee only while employment overlaps; current lists exclude deleted. | Deleted-employee date-window oracle with active control on each consumer; soft-deleted/historical fixture (`KFP704`; harness source-family guard). | Deleted employee appears in all-time history, or the fix globally suppresses valid rows. | `docs/standards/consumer-matrix.md` deleted-employee rule; harness source-family guard |
| Failure / timeout / partial-failure / restart | All-or-nothing vs best-effort is declared; terminal failure/unknown, rollback or structured failure set, recovery after refresh/restart/retry. | Force the named boundary; rollback or failure set + retry/reconciliation; cleanup after success, failure, timeout and interruption (`KFP517`; `DS020`-`DS029`, `KFP1007`). | An exception is logged and treated as recovery; nothing proves zero residue. | Constitution Law 3, Law 4; `KFP517`, `KFP1007`; `DS023`, `DS025` |

---

## Part 2 — Requirement Design Patterns & Data Contracts

These four architectural design patterns define how complex fields, cross-cutting scope partitions, derived calculations and applicable populations must be specified before code to eliminate historical boundary escapes. The four design patterns are owned by Stage 2 (Input contract) of [authoring-pipeline.md](authoring-pipeline.md) as that stage's designated detail document (this file), and are linked from the pipeline's Stage 2 section.

### 2.1 Design Pattern: Field Interface Contract (Wire, Units, Mutability, UI Post-Back — AITIMELOG-1754)

Every new or changed serializer/API field — not only read-only, computed or
derived ones — must declare the four things below before it is accepted
(`KFP511`, `KFP515`; Law 2, Law 3). For a read-only/computed/derived field the
mutability declaration is `read-only` or `computed/derived` and the post-back
declaration is normally "no"; that is the specific case of this general rule.
This four-declaration tuple is the requirements half of the per-mutated-field
closure contract in [consumer-matrix.md](consumer-matrix.md) and is mandatory for
CT-03/CT-05.

| Declaration | Meaning | Failure mode |
|---|---|---|
| Type | Wire type (integer, string, date, decimal) as currently serialized. | Formatted display string accepted where an integer is required. |
| Units | Stored and displayed units, and the transformation between them. | Days vs `"X năm Y tháng Z ngày"` conflated. |
| Mutability | Read-only, writable, or computed/derived server-side. | Client posts back a computed field and overwrites the source. |
| UI post-back | Whether the UI sends the field back on edit/submit. | Hidden/read-only field round-tripped and rejected or corrupted. |

Worked example (seniority, AITIMELOG-1754): `Employee.seniority` and
`HraEmployeeOverride.seniority` are stored `PositiveIntegerField` days
(`apps/branch_management/models.py:265`, `apps/audit/models.py:424`); export
renders it as `"{years} năm {months} tháng {days} ngày"`
(`_format_seniority`, `apps/branch_management/services/employees.py:1638`);
bulk import maps the `Thâm niên` column to an integer
(`apps/audit/bulk_employee_profiles.py:112`). The escape: the edit surface
round-trips the formatted display value (or an empty string) into the integer
field, then surfaces an English/obsolete-integer validation error instead of a
Vietnamese field error. The obligation is therefore one tuple per
representation: stored integer, displayed localized string, imported integer,
and the exact field-level rejection when the posted value is not an integer.

### 2.2 Design Pattern: Boolean Scope Discriminator (Cross-Cutting Attribute Parity — AITIMELOG-1753)

This design pattern uses a boolean or classification attribute on a shared entity to split business decisions, behaviors, and record visibility across different contexts or domains.

A cross-cutting attribute that changes which rows a consumer may include (an
audit-only flag, an archived flag, a tenant/branch discriminator) is a
**contract**, not an implementation detail. Introducing or changing one requires,
before code, an explicit consumer table with the include/exclude decision and the
membership set every **count and aggregate** is scoped to.

| Declaration | Meaning | Failure mode |
|---|---|---|
| Attribute semantics | The exact set of consumers that must include and exclude the flagged row. | One consumer keeps a hardcoded `is_audit_only=False` while the active group legitimately contains an audit-only member. |
| Aggregate scope | The authoritative membership set for each count (active group members, branch employees, scoped departments). | A total counts 2 of 3 group members, or a department count reports every branch department synced for configuration instead of the group's member departments. |
| Parity consumer list | Every list, picker, preview, dashboard, history, shift and export reader named by route/endpoint, **including each independent HRA report download workbook** (generic/config/tabular) and its derived columns (for example the `Chuyên cần Tháng X` tier). | The API that seeded the escape (`/dashboard/charts/overview/`) is not in the pack's `backendUrls`, so the evaluator only checked the employee list total; or the audit generic workbook is treated as covered by the CBNV-list export, leaving its `Chuyên cần` cell and audit-rule day-offs unevaluated. |

Worked example (audit-only, AITIMELOG-1753): `is_audit_only=True` employees are
created into an active HRA group and must be counted by the audit overview, the
rollcall and the scoped department count, while remaining hidden from every HRE
reader. The escape was a hardcoded `is_audit_only=False` in
`dashboard_overview`/`rollcall_department` plus a shift-list assignment count
that followed every synced branch department rather than the group's member
departments. The obligation is one row per aggregate consumer with its scoping
set and a non-member control, not a single list-total assertion.

### 2.3 Design Pattern: Derived-Value Resolution (Source Interval & Unit Contract — AITIMELOG-1757)

A derived value (tier, rate, total) that can be computed from more than one
candidate input must fix both the **unit** and the **source interval** by an
authority decision before code (`authority-ledger.md`). "Registered duration",
"schedule-clipped duration", "hours" and "công-day" are different inputs and
different units; a formula can be internally consistent yet select the wrong one.

| Declaration | Meaning | Failure mode |
|---|---|---|
| Unit | The exact unit thresholds and stored values are expressed in (hours, days, minutes). | A công-day presentation value such as `0.191` is compared against an hour threshold. |
| Source interval | Whether the registered/requested interval or the schedule-clipped interval is authoritative. | A registered 2h leave `10:00–12:00` is clipped by an `11:30–12:30` break to `1.5h` and drops below the `1.99h` tier bound. |
| Authority row | The ledger decision that resolves the ambiguity, with owner, environment, expiry and falsification check. | The implementation silently chooses one interpretation and the other is never revisited. |

Worked example (attendance bonus, AITIMELOG-1757): `AL-ATT-BONUS-02` (2026-09-14,
superseding `AL-ATT-BONUS-01`) fixes the deductible input as the registered leave
**reduced by the shift's scheduled break**: a registered 2h `10:00–12:00` leave
across an `11:30–12:30` break contributes `1.5h` and classifies T1. The evaluator
parses the exported tier cell with that break-crossing positive row and
`1.0h`/`4.0h` boundary controls, and asserts an eligible employee's cell is never
blank (an ongoing month is judged only from facts up to `min(report end, today)`).

### 2.4 Design Pattern: Applicability Scope & Missing-Parent Fallthrough (Attendance bonus FR-064 / `AL-ATT-BONUS-06`)

A value or entitlement defined over source facts must also declare the
**population in scope** and the representation for a member that lacks a required
parent/master fact. Without it, a natural default (numeric `0`, an empty
collection, or an unset relation) flows through the formula and yields a
valid-looking positive result, so a member that should have no result instead
receives the most favourable ordinary result. "Missing", "zero", "empty",
"not applicable" and "not computed yet" are five different states; a spec that
defines only the `0` case silently answers the other four.

| Declaration | Meaning | Failure mode |
|---|---|---|
| Scope predicate | The exact population and date window that receives a result, and how "effective" parent/master data is resolved. | A member with no resolvable parent is treated as a normal member with zero inputs. |
| Required parent facts | The parent/master facts a member must resolve (department shift, assignment, contract, price book, class) and their resolution precedence. | A missing parent is treated as an empty input set; `0` units classifies to the lowest/cheapest/best tier. |
| Out-of-scope state | A distinct state/rendering (for example `OUT_OF_SCOPE`) that is not `0`, not `SOURCE_PENDING` ("not computed yet") and not the "computed, no match" state. | The out-of-scope member shows the best ordinary result, or is merged with pending/unmatched. |
| Precedence | How out-of-scope ranks against not-configured (no policy) and pending (stale/missing source). | A global "not configured" branch masks or is masked by per-member scope, so the wrong state wins. |
| Oracle | An absent-parent fixture plus a nearest in-scope control proving `0 ≠ out-of-scope`, and an assigned-without-parent control proving the gate is effective-parent resolution, not a stored FK. | Unit tests only build fully-provisioned members; the zero path is asserted as success. |

**Cause-based state naming (mandatory with gate `G-INPUT-01`).** The state
dictionary is derived from the domain's *reasons* a member can have no/special
result, not from the implementation's return values. One state per cause, named
after the cause; never name a state after the user-visible effect. Run the
conformance test: **can both an applicable and a not-applicable member enter the
same state?** If yes, split it (this is the `SOURCE_PENDING` collision: a
not-applicable missing-parent member filed under a data-readiness state). Every
state must carry a rendering and an operator action, each state must map to a
requirement (or a reviewed N/A), and each state's failure case must be defined at
the same generation surface (coverage `wrong_implementation`, scenario
`forbid`/`control`). Authoring home: `.specify/templates/spec-template.md`
"Input Contract" section, before requirements.

Worked example (attendance bonus, FR-064, `AL-ATT-BONUS-06`, 2026-09-16): the
canonical spec defined eligibility only over attendance/projection/leave source
rows. `source_complete = bool(attendance_days or projection_days or
source_generation)` (`apps/reports/tasks.py:598`) therefore reported "complete"
for an employee with no department shift and no assignment; with no schedule the
deductible hours were `0`, and `classify_hours` returned the lowest bậc (T1)
because FR-014/`AL-ATT-BONUS-05` make the lowest bậc own its own lower bound. The
fix adds `_attendance_bonus_has_effective_schedule`, returns `OUT_OF_SCOPE`
(blank cell), and pins it with `apps/reports/tests/test_attendance_bonus_out_of_scope.py`
(no-department, department-without-shift, department-shift control,
assigned-without-department control). The generalized obligation is gate
`G-SCOPE-01` in [checklist-index.md](checklist-index.md).

---

## Part 3 — Quality Gates & Admission Standards

### 3.1 Requirements-Minimum Checklist (Obligation Ledger Schema)

The obligation-ledger field schema, the co-location rule
(`obligation = spec x consumer x failure case`) and the back-edge rule are owned
by [authoring-pipeline.md](authoring-pipeline.md) (Stage 6 "Obligation-ledger
schema", "Obligation co-location rule" and "Back-edge rules").

Requirement strength and coverage are read on the project **measurement scale** defined in [measurement-rubrics.md](measurement-rubrics.md);
a requirement count is not a scale, and 100% named critical-obligation coverage
is required even when changed-line coverage is the supporting signal (`KFP905`,
`KFP1106`).

### 3.2 Artifact Parity Gate (Admission)

The artifact-parity admission gate is owned by [authoring-pipeline.md](authoring-pipeline.md)
(Stage 8) and specified in [spec-tightness-parity.md](spec-tightness-parity.md):
before a spec is `Implementation-Ready`, `Implemented-Unverified` or green, the
artifact set must also pass all eight parities (status, requirement-ID
propagation, obligation↔evaluator binding, consumer families, derived-value
authority, field contract, receipt↔docs, index freshness). A row here is a
contract; parity is proof the contract survives across artifacts.

### 3.3 Detail References & Normative Standards

- [authoring-pipeline.md](authoring-pipeline.md) — the single process home: stage
  routing, obligation co-location rule, back-edge rules, obligation-ledger schema
  and gate catalog.
- [spec-tightness-parity.md](spec-tightness-parity.md) — the eight-parity
  admission gate referenced above.
- `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` — Gates 5,
  5A, 6, 7, 9; "Scenario derivation and implementation handoff"; "SRS and design
  clause conservation before implementation" (canonical; byte-identical mirror).
- `docs/agent-memory/srs-design-to-feature-pack.md` — obligation-ledger fields
  and check categories.
- `.specify/memory/constitution.md` — 11 Authoring Laws (Laws 1, 3, 4, 6, 7, 9,
  11 cited above).
- `docs/general_harness/harness.md` — Source-Family Escape Guard,
  Consumer-Family Trace Guard, Validation Domains.
- `docs/memory/feature-requirements.md` — attendance/leave/overtime/HRA business
  rules used to instantiate categories.
- `docs/harness/report-export.md` — seniority/`Ngày vào` start-date contract.
- `docs/standards/README.md` — layer model and general-vs-detail contract.
