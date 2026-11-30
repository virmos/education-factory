# Scenario Generation

Status: standards (2026-09-12). Owner: harness maintainer and feature/domain
owner. Authority: general document. Details and acceptance remain in the
referenced canonical sources.

## Purpose

This document states the project recipe for deriving discriminating scenarios
**before** choosing tests, the failure lenses and case families that must be
covered, the oracle type per surface, and the guards and negative controls that
make a scenario admissible. Source of the rule is the canonical authoring
checklist; this document routes and summarizes it.

## Derive scenarios before choosing tests

The derivation steps and their rejection conditions are owned by
[authoring-pipeline.md](authoring-pipeline.md) Stage 7 ("Derive scenarios before
choosing tests"). For each outcome, build the matrix from authoritative rules
**and** current implementation; keep intent in the spec and concrete
routes/queries/selectors in the plan/pack sidecar. Every selected cell has an
obligation ID, exact expected result, nearest control, owner and stage, and every
cell is `spec x consumer x failure case`.

This document remains the designated Stage 7/8 detail owner for the five failure
lenses, case families by risk, identity/fixture matrix, batch-error oracle,
oracle types per surface, source-/consumer-family guards, negative controls and
the scenario YAML corpus below.

## The 5 failure lenses

Apply all five; each is a question, not a test count.

| Lens | Concrete question to ask |
|---|---|
| Transport 4xx | Does an omitted/malformed header/body/query produce the exact safe 4xx/code/field with no partial effect, and does the corrected request succeed? |
| Temporal isolation | Does a future lifecycle fact (e.g. future `rejoin_date`, future assignment) leave every historical window unchanged unless an approved retroactive rule applies? |
| Relationship cascade resets | When a relationship becomes null/omitted, does the dependent effective value restore its default rather than orphan, and is the resolved effective target asserted (not just the stored key)? |
| Query/search DB semantics | Are scope, source resolution, predicates, ordering, aggregation and pagination proven at the real ORM/SQL/search-index/cache boundary, including ties, exclusions and page-limit+1? |
| Async IDOR ownership | Is every async child resource (task, result, progress, download, retry) authorized independently of an opaque ID, with an out-of-scope control? |

## Case families by risk

Use low-risk pairwise selection, but **exhaust** ownership, authorization,
precedence, destructive, async-terminal and historical-boundary cases
(`KFP617`). Families below come from the AGENTS.md "Non-negotiable process" Design bullet
(success, empty, malformed/boundary, cross-tenant, duplicate/retry, timeout,
worker/provider outage, partial failure, stale state, restart).

| Family | Minimum variants | Source ref |
|---|---|---|
| Success | Earliest real source action through each independent consumer; create/read/search/filter/order/count/pagination/export distinct when independently implemented. | `KFP601`, `KFP606`; `DS004` |
| Empty | Valid empty, no-data selection, unscheduled/non-employment, missing vs zero vs blank vs **required-parent-absent** (no department shift, no assignment, no contract, no price book) distinguished; an out-of-scope member must render its own state, never the best/zero-valued ordinary result. | `KFP704`; source-completeness lens; gate `G-SCOPE-01` |
| Malformed / boundary | Omitted, null, blank, false, zero, wrong type, malformed, out-of-range; one-below / exactly-at / one-above thresholds; cross-field validation and disabled-control bypass. | `KFP602`, `KFP609`; `DS013` |
| Cross-tenant / branch / group | Foreign scope, same-scope nonmember, granted scope differing from actor defaults, revoked/stale actor; divergent-attribute identity fixtures. | `KFP523`, `KFP524`, `KFP615`; `DS06F`, `DS06G` |
| Duplicate / retry / idempotency | Duplicate business key bound to stable internal ID and exact scope; replay is idempotent; retry does not double-apply. | `KFP506`, `KFP705`, `KFP908`; `DS022` |
| Timeout | Hard timeout and unknown outcome at the correct boundary; liveness deadline; no silent success. | `DS024`, `DS029`; `KFP517` |
| Worker / provider outage | Queue accepted but not consumed, worker exception/retry/crash, provider rejection/transient failure/timeout, invalid destination. | `DS027`, `DS028`; `KFP613` |
| Partial failure | All-or-nothing rollback or best-effort structured failure set with retry/reconciliation; zero residue. | `DS021`, `DS022`, `DS06J` |
| Stale state | Stale task/lease/cache/local-storage/delivery state after refresh, remount or context switch; read-source failure is not flake. | `KFP1007`, `DS041B`; harness Derived State |
| Restart | Crash before/after commit, lost acknowledgement, obsolete response; recovery after refresh/restart/retry. | `DS026`, `KFP1007` |

For any derived value or entitlement, apply gate `G-SCOPE-01` before choosing
tests: name the population in scope, the required parent/master facts, and a
distinct out-of-scope state; then derive the absent-parent fixture, the nearest
in-scope control and the assigned-without-parent control. A `0` input with a
valid-looking output is not proof that the member was in scope.

## Identity and fixture matrix (authorization scenarios)

When authorization is involved, the fixture set is itself an obligation, not
setup. The matrix must include these actors and their working controls:

| Actor / fixture | Why mandatory | Working control |
|---|---|---|
| Dual-role / mixed-role account | Real admins hold HRE and HRA roles together; a single-purpose actor hides composition bugs. | A single-purpose actor still performs the in-scope action. |
| Branchless admin | No legacy group / no branch context must not broaden or collapse authority. | A branch-scoped peer resolves the same scope. |
| Superuser / platform account | Client-containment and canonical-role normalization differ from tenant accounts. | A tenant account returns the canonical role and stays scoped. |
| Foreign tenant | Proves tenant isolation before feature filters. | Same-tenant nonmember is rejected or empty, never leaked. |

The matrix must exercise identity disagreement and additive role composition, not
only a forbidden result. This is the AITIMELOG-1755 root cause: tests used an
isolated `UserFactory(groups=[hre_group])` and never exercised a dual-role
admin/superuser; compliance id `KFP029_AUTHZ_IDENTITY_COMPOSITION_GAP`.

## Batch-error oracle (per-row envelope and rendered toast)

For a batch or partial-failure surface, assert both the parsed envelope and the
render. A `summary.fail > 0` count alone is not an oracle.

- Per-row envelope: exact row/line identity AND column/field name, a stable error
  code and the localized message.
- Summary: exact `summary.fail` count, plus a valid-row control that must succeed.
- Rendered toast: the same row+column+localized message is visible and non-empty;
  a blank or generic toast fails.

This is the AITIMELOG-1756 root cause: the nested `TaskResult(results=...,
summary=...)` was never unpacked and the per-row validation exception omitted the
column name. See [requirements-taxonomy.md](requirements-taxonomy.md) "Batch /
partial-failure error identity" and "Error envelope / frontend coherence".

## Oracle types per surface

One surface, one oracle class. A weaker substitute is blocked (`KFP810`,
`DS06C`).

| Surface | Oracle |
|---|---|
| API | Exact status + exact value/type/set/identity/ordering/units/error field, not HTTP 200 or "truthy". |
| DB | Persisted row/state read back after commit, with exact effective values (including resolved relationship target). |
| Worker / artifact | Actual trigger -> task id -> terminal poll -> download -> parsed artifact; task ID or file existence alone is insufficient. |
| Browser | Actual visible control -> network method/path/query/body -> response -> rendered state -> immediate readback -> fresh-navigation readback -> unchanged control. |
| Workbook / artifact | Named file, sheet, header row, column index/letter, header text and representative data cells; distinct columns resolve to distinct coordinates. |
| Evidence (`G`) | `browser` / `api` / `worker` / `artifact` surfaces agree with the installed contract; paths live under the final run directory. |

## Source-family and consumer-family guards

A changed transformed output (report, export, dashboard, history, projection,
upload) needs **both** guards. A single source-row fixture is never
representative (`docs/general_harness/harness.md#source-family-escape-guard`).

| Guard | Required shape | Where recorded |
|---|---|---|
| Source-family escape guard | `family`, before/valid fixture, after/invalid fixture, fail-first assertion, control assertion; built out for deleted-employee cutoffs, upload precedence, maternity/pregnancy, leave and group-scope changes. | feature-pack/harness `.assets/` evidence; see [consumer-matrix.md](consumer-matrix.md). |
| Consumer-family trace guard | `Consumer family` x `Entrypoint` x `Call chain traced?` x `Same-consumer verification` x `Evidence` x `Status`; no `pending` at closure and no promotion because a helper/serializer is shared. | `.assets/` run evidence; see [impact-matrix.md](impact-matrix.md). |

## Negative controls and fail-first

- Every bug-derived scenario includes a named fail-first assertion that **fails
  before the fix and passes after** it on the historical/minimal wrong behavior
  (`KFP1000`, `DS031`, `DS06L`).
- Every scenario states an explicit forbidden outcome matching the escaped
  behavior, not only positive expectations (`KFP604`, `DS032`).
- The negative control differs from the target by the smallest meaningful fact
  and is observed independently on the relevant consumer surface (`DS033`,
  `DS034`); correct arithmetic for the wrong subject/branch/group/date/source is
  a failure (`DS035`).
- Name the minimal wrong implementation/mutant the scenario kills; if none can
  be named, the scenario is not discriminating (`KFP605`). Ensure the fail-first
  branch is same-boundary, never an unrelated setup/import failure (`DS05B`,
  checklist "Implement" row).
- Coverage and discrimination are read on the project **measurement scale** in [measurement-rubrics.md](measurement-rubrics.md); test count is not a
  quality metric (`KFP1106`).

## Scenario YAML corpus and presentation exclusion

Backend scenario corpus: `apps/entries/tests/scenarios/` (scenario names that
must be covered, blocked, or marked not-applicable). Representative files:

| Directory | Representative YAML |
|---|---|
| `baseline/` | `01_day_shift_full_day.yaml` |
| `abnormal_flags/` | `60_late_arrival.yaml` |
| `adjustment_datetimes/` | `50_same_day_normal.yaml` |
| `edge_cases/` | `40_edge_checkin_eq_checkout.yaml` |
| `holiday/` | `20_bug1_holiday_day_shift.yaml` |
| `maternity/` | `47_maternity_target_extraction.yaml` |
| `maternity_abnormal/` | `01_maternity_late_with_relief.yaml` |
| `maternity_adjustment/` | `50_same_day_normal.yaml` |
| `overtime_employee/` | `30_oe_overnight_primary.yaml` |
| `overtime_rounding/` | `70_below_15min_threshold.yaml` |
| `pregnancy_group/` | `01_nursing.yaml` |
| `regression/` | `05_bug_early_morning_checkout_overtime.yaml` |
| `report_pipeline/abnormal/` | `f01_late_arrival_report.yaml` |
| `report_pipeline/adjustments/` | `a01_hours_adj_no_attendance.yaml` |
| `report_pipeline/interactions/` | `i01_maternity_holiday.yaml` |
| `report_pipeline/padding_rate/` | `pr01_rate1_pad_no_sl.yaml` |
| `report_pipeline/precision/` | `p01_ci_59s_before_shift.yaml` |
| `report_pipeline/presentation/` | `p01_rate_half_up_display.yaml` |
| `report_pipeline/regression/` | `r01_seconds_on_checkin.yaml` |

**Presentation sub-tree exclusion:** `report_pipeline/presentation/*.yaml` uses
the `reasonix-presentation-scenario/v1` schema and is executed by
`apps/entries/tests/integration/domain/test_presentation_scenarios.py`; the
`presentation/` sub-tree is excluded from
`test_report_pipeline_scenarios.py`'s walker
(`docs/feature-packs/README.md`). Do not add presentation cases to the
domain-walker corpus.

## Detail references

- [authoring-pipeline.md](authoring-pipeline.md) — the single process home; this
  document is its Stage 7/8 detail owner.
- `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` —
  "Scenario derivation and implementation handoff" (lenses, boundary proof,
  stage gates), `KFP600`-`KFP618`, `KFP900`-`KFP911`.
- `/home/ubuntu/.config/reasonix/docs/guides/reasonix-ai-domain-scenario-authoring-checklist.md`
  — scenario model, `DS001`-`DS06L`, failure/recovery, browser/artifact
  precision, evidence mapping.
- `.specify/memory/constitution.md` — Authoring Laws 3, 4, 6, 7, 8, 10, 11.
- `docs/general_harness/harness.md` — Feature-Structured Case Generation,
  Source-Family Escape Guard, Consumer-Family Trace Guard, Validation Domains.
- `docs/agent-memory/srs-design-to-feature-pack.md` — obligation ledger and
  scenario-derivation gate.
- `docs/feature-packs/README.md` — corpus and `presentation/` exclusion.
- `docs/memory/feature-requirements.md` — domain rules the families instantiate.
