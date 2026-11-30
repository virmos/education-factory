# Open Blockers Ledger

Status: gauntlet working ledger, 2026-09-12. Owner: documentation maintainer.
This ledger is the authoritative list of open blockers for the documentation
system and the stop condition for the gauntlet loop. A blocker is resolved only
with a checked-in artifact and evidence; documented environmental blockers carry
an exact rerun command.

## Definition of done

The gauntlet stops when an independent review round reports zero blockers at
severity HIGH or above and zero undocumented blocker, and every row below is
`resolved` or `accepted-environmental` (with a rerun command). Human/authority
blockers are resolved by a recorded decision with owner, rationale, expiry and a
falsification check in [authority-ledger.md](authority-ledger.md); they are never
left open as a question.

## Round 1 blockers

| ID | Blocker | Evidence | Resolution artifact | Status |
|---|---|---|---|---|
| B1 | The global router's Gate Access section pointed to `tmp/docs/gate_access_ai_checklist.md`, which does not exist. | `test -e tmp/docs` fails; canonical forcing functions exist at `/home/ubuntu/.config/reasonix/docs/legacy/gate_access_forcing_functions.md`. | `docs/harness/gate-access.md` + AGENTS.md repoint | resolved |
| B2 | AGENTS.md cites `docs/ddd/01..06`; `03` and `04` do not exist. | `ls docs/ddd` = `01`..`08` + `README` after the 2026-09-16 restore; `03/04/07/08` had been archived by the 2026-09-09 cleanup while `01`, `02` and `05` still linked `03`. | Restored `docs/ddd/03,04,07,08` + `README.md` into the repo and corrected the pointer | resolved |
| B3 | Two `feature_list.json` features are `blocked` with no feature-pack doc: `attendance-bonus`, `audit-employee-update`. | `ls docs/feature-packs/*.md`; `feature_list.json`. | `docs/feature-packs/attendance-bonus.md`, `docs/feature-packs/audit-employee-update.md` | resolved |
| B4 | Six `harness.doc` targets are absent from the active tree: `early-checkout-guard`, `dashboard-rollcall`, `aitimelog-1578-1586-regressions`, `entry-ingestion-pipeline`, `attendance-bonus`, `audit-employee-update`. | python check of `feature_list.json` `harness.doc`. | `docs/harness/<name>.md` playbooks (status + scenarios + fixtures + commands + rerun) | resolved |
| B5 | Pack `aitimelog-1542-1577` points at external `aitimelog-1542-1586-human-e2e.md`, which is absent. | python check; external workspace. | Repoint to checked-in docs or document external-missing with rerun | accepted-environmental |
| B6 | `specs/004-attendance-bonus/` absent although the feature says source remediation is authored. | `ls specs/` = 005 only; external `.reasonix/source/features/attendance-bonus` exists. | `specs/004-attendance-bonus/` pointer/spec | resolved |
| B7 | Escape register rows are all `open` with no checked-in fail-first evaluator. | `docs/standards/escape-register.md`. | Evaluator definitions per escape + documented runtime blocker with rerun | accepted-environmental |
| B8 | Human/authority ambiguities: attendance-bonus leave clipping (nominal vs schedule-clipped), seniority mutability, dual-role policy, bulk error format. | escape-register rows 1754-1757. | `docs/standards/authority-ledger.md` decisions | resolved |
| B9 | Status vocabulary divergence: external `feature.yaml` `status: active` vs `feature_list.json` statuses. | `grep status` on external feature.yaml. | Documented field distinction (partly done) | resolved |
| B10 | Repo-relative `.reasonix/docs/` referenced but absent (external only). | `test -e .reasonix/docs` fails. | Qualify as external or mark missing | resolved |

## Round log

- Round 0 (2026-09-12): layer created and reviewed; defects fixed. Blockers B1-B10 recorded.
- Round 1 (2026-09-12): implementers created the gate-access checklist, corrected AGENTS pointers, added the two blocked-pack docs, added six harness playbooks, the authority ledger, the specs/004 pointer, and evaluator definitions; `.gitignore` unignores the new standards/harness docs; pack index counts/status vocabulary reconciled. B5 and B7 are accepted-environmental (runtime/external execution) with rerun commands. Independent review follows.
- Round 2 (2026-09-12): independent review of Round 1 found HIGH gaps: pervasive stale `(missing)` labels for now-existing files (domains.md, impact-matrix.md, glossary.md, both pack docs, both harness docs), residual `tmp/docs` pointers, orphaned authority-ledger/open-blockers docs, a git-ignored `specs/004` artifact, and a dual-role oracle contradiction.
- Round 3 (2026-09-12): fixers removed the stale labels, repointed gate-access, added the new docs to the hub/AGENTS, unignored `specs/004`, added the missing audit-harness sections, aligned the dual-role oracle, and reconciled the pack-index status columns (pack-doc status/maturity vs registry). Independent verification follows.
- Round 4 (2026-09-12): independent verification found residual HIGH gaps: stale 17/18 pack counts in `impact-matrix.md` and `domains.md`, an `accept-and-ignore` alternative in the audit harness, and the 1754 replay wording. Fixed directly: counts normalized to 19+1=20, seniority criterion reduced to read-only/no-post-back, 1754 replay reworded, audit harness gained a scenario-families section, pack index gained a `closure-ready` disclaimer, and the factory plan doc gained a `Maturity` line.
- Round 5 (2026-09-12): final independent verification returned **ZERO HIGH+ GAPS**; two MEDIUM residuals (stale dashboard-rollcall cross-references) were fixed directly. Gauntlet stop condition met: every ledger row is `resolved` or `accepted-environmental` with a rerun command, no HIGH+ gap remains, and no human/authority blocker is left open (all four are recorded decisions in `authority-ledger.md`). Remaining LOW items are pre-existing link rot in unmodified legacy harness docs, tracked separately and out of this change's scope.

## Open feature-pack coverage gaps (P1)

These are obligation-coverage gaps inside registered packs, discovered while
auditing the pack docs. They are distinct from the documentation-system blockers
above: the doc gauntlet can be green while a pack still lacks an executable
oracle for a named requirement. A row closes only when the missing corpus/scenario
lands and its fail-first evaluator runs, or when it is reclassified `blocked`
with an owner and exact rerun command. Owners below were **confirmed by user
authorization on 2026-09-12** (proposed from the pack header). Every row can be
checked with `reasonix feature audit --workspace /home/ubuntu/web-server --feature
<pack>` and rerun with `reasonix run --workspace /home/ubuntu/web-server --feature
<pack> --environment <env>`.

| ID | Pack | Gap | Proposed owner | Target artifact | Rerun / closure command |
|---|---|---|---|---|---|
| CG-01 | `aitimelog-1542-1577` | AITIMELOG-1565 documented in the triage brief but not implemented or tested anywhere. | reports-domain | scenario + evaluator covering the 1565 path | `apps/reports/tests/test_aitimelog_regressions.py`, `apps/branch_management/tests/test_aitimelog_regressions.py`, `/home/ubuntu/.config/reasonix/workspaces/web-server/.reasonix/tools/validate-aitimelog-knowledge-routing.cjs`; `reasonix feature audit ... --feature aitimelog-1542-1577` |
| CG-02 | `report-export` | 8 of 10 requirements have no corpus yaml (pytest-only); `report_export_bridge` is orphan metadata. | reports-domain | corpus yaml per requirement + remove/resolve orphan block | `apps/entries/tests/test_scenario_runner.py`; `reasonix feature audit ... --feature report-export` |
| CG-03 | `overtime-registration-window` | OT-WARN-002/003, OT-REPORT-001/002, OT-HRE-*/OT-HRA-* have no corpus yaml. | aitimelog-platform | corpus yaml per obligation | `scripts/harness/overtime_registration_backend.cjs`; `reasonix feature audit ... --feature overtime-registration-window` |
| CG-04 | `short-leave-calculation` | Hourly-leave UI/API surface absent from the corpus (compute-level only). | aitimelog-platform | hourly-leave scenario + browser/API oracle | `apps/short_leave/tests/models/test_short_leaves.py`; `reasonix feature audit ... --feature short-leave-calculation` |
| CG-05 | `shift-default-overtime-direction` | Monthly-limit warning/highlight absent; 1587/1598 deferred. | aitimelog-platform | warning/highlight scenario + deferred-case decision | `apps/entries/tests/unit/test_shift_default_overtime_direction.py`; `reasonix feature audit ... --feature shift-default-overtime-direction` |
| CG-06 | `maternity-projection` | Contract-1 GET/POST bodies + hra-shift-settings / system-export journeys corpus-less. | aitimelog-platform | journey corpus + API contract oracles | `scripts/harness/hra_maternity_e2e.cjs`; `reasonix feature audit ... --feature maternity-projection` |
| CG-07 | `early-checkout-guard` | Positive "second punch becomes checkout" control corpus-less. | aitimelog-platform | positive-control scenario | `apps/entries/tests/integration/pipeline/test_services_attendance.py`; `reasonix feature audit ... --feature early-checkout-guard` |
| CG-08 | `shift-and-assignment-model` | Multi-shift / approval-boundary snapshots corpus-less. | aitimelog-platform | snapshot-boundary scenarios | `apps/branch_management/tests/services/test_shifts.py`; `reasonix feature audit ... --feature shift-and-assignment-model` |
| CG-09 | `partner-sync` | Harness doc added 2026-09-12 (`docs/harness/partner-sync.md`); still no corpus yaml, empty `runWhenChanged`/`frontendUrls`/`backendUrls` (pack never selected by file-change routing), and one node runner. | attendance-platform | scenario corpus + routing entry | `scripts/harness/feature-runners/partner-sync.cjs`; `reasonix feature audit ... --feature partner-sync` |
| CG-10 | `attendance-bonus` | **Reopened 2026-09-16:** controller run `run-1789361804399-6a766ec1b13c` (2026-09-14) passed 63/63 scenarios (`closure_eligible=true`), `feature admit` approved; the 2026-09-16 addition of FR-064/`AL-ATT-BONUS-06` (no-effective-schedule employee is `OUT_OF_SCOPE`, blank reward cell) is authored in the external `feature.yaml`/`scenarios/attendance-bonus-s34` and implemented (`apps/reports/tasks.py`) with fail-first evaluator `apps/reports/tests/test_attendance_bonus_out_of_scope.py`, but the scenario did not execute, so the 63/63 receipt no longer covers the 64-requirement set. Residual: `AL-ATT-BONUS-03` audit-lane/column and audit routes not yet in external `feature.yaml`/registry `backendUrls` (P2, non-blocking). | codex-feature-owner | browser/worker evidence per `docs/harness/attendance-bonus.md` (63 rows done; FR-064 scenario pending) | `reasonix run ... --feature attendance-bonus --environment box13` |
| CG-11 | `audit-employee-update` | **Resolved 2026-09-14:** controller run `run-1789353862728-485455dc152b` passed 17/17 scenarios (`closure_eligible=true`), `feature admit` approved. Residual: post-receipt `FR-016` audit-consumer delta (P2 external sync, P3 obligation↔evaluator, P7 status surfaces) and the separate `AITIMELOG-1753` dashboard/shift consumer parity. | codex-feature-owner | HRA workbook consumer trace (done) + `FR-016` P2/P3/P7 closure | `reasonix run ... --feature audit-employee-update --environment box13`; `specs/005-audit-employee-update/README.md` parity status |
| CG-12 | `dashboard-rollcall` | Doc/pack pytest-target mismatch resolved 2026-09-12; repeated-read/active-scope corpus still thin. | aitimelog-platform | repeated-read + scope-isolation scenarios | `apps/dashboard/tests/services/test_dashboard.py`; `reasonix feature audit ... --feature dashboard-rollcall` |

Status: as of 2026-09-14, `CG-11` (`audit-employee-update`) is resolved by
`run-1789353862728-485455dc152b` (17/17, `closure_eligible=true`) with the
`FR-016` delta noted in the row, and `CG-10` (`attendance-bonus`) is resolved by
`run-1789361804399-6a766ec1b13c` (63/63, `closure_eligible=true`, admission
`approved`) with the `AL-ATT-BONUS-03` external-sync delta noted in the row; the
other rows remain `open` as of 2026-09-12 unless individually closed. Closing a
row requires the fail-first evaluator to execute and the pack's
`feature_list.json` status to be updated in the same change. The external
`.reasonix/source/features/<pack>/feature.yaml` `status: active` label is not
evidence and does not close a row.

## P2 audit snapshot and reconciliation (2026-09-12)

Ran `reasonix feature audit --workspace /home/ubuntu/web-server --feature <id>`
for all 20 registered features. Result: **all 20 are `blocked`**; no pack is
admissibly green. Full JSON: `.assets/reasonix-feature-audit-20260912/audit-all.json`
(summary `summary.md`).

> Historical snapshot (2026-09-12). It predates the 2026-09-14
> `audit-employee-update` certification (`run-1789353862728-485455dc152b`); that
> pack is now `runtime-certified` in `feature_list.json`. Re-run the audit rather
> than reading this table as current.

Blocker-code tally across the 20 audits:

| Code | Count | Meaning |
|---|---|---|
| `SEMANTIC_REVIEW_STALE` | 80 | Scenario semantic reviews are stale relative to the current source. |
| `CURRENT_PLAN_REQUIRED` | 20 | No current plan for the current source digest. |
| `CURRENT_RECEIPT_REQUIRED` | 20 | No current same-surface admission receipt. |
| `KNOWLEDGE_REQUIRED` | 17 | Native knowledge not reviewed/recorded. |
| `STALE_PACK_ADMISSION` | 10 | Prior admission predates the current digest. |
| `LIFECYCLE_CONTRADICTION` | 10 | Registry lifecycle contradicts the descriptor lifecycle. |
| `REGISTERED_STATUS_CONTRADICTION` | 10 | Registry status contradicts the audited descriptor. |
| `KNOWLEDGE_SOURCE_UNAVAILABLE` | 4 | Source needed for knowledge intake is unavailable (`attendance-bonus`). |
| `SEMANTIC_REVIEW_REQUIRED` | 3 | Scenario review never done. |

Reconciliation of the four status fields (observed 2026-09-12):

| Source | Field | Values |
|---|---|---|
| `feature_list.json` | `status` | `pass` 4, `active` 7, `review-required` 8, `runtime-certified` 1, `blocked` 2 |
| `docs/feature-packs/*.md` | status header | now carries the registry value + non-registered maturity |
| `source/features/<id>/feature.yaml` | `status` | `active` for all 20 |
| `feature-packs/<id>/feature.json` | `status` (descriptor) | `closure-ready` 10, `review-required` 10 |
| `reasonix feature audit` | `status` | `blocked` for all 20 |

Consequences and actions taken:

- `closure-ready` is an external pack-descriptor token (audit `descriptor_status`),
  not registry acceptance. The repo pack docs no longer duplicate it; the four
  vocabularies and their owners are documented in
  `docs/feature-packs/README.md` and `docs/standards/measurement-rubrics.md`.
- Registry `REGISTERED_STATUS_CONTRADICTION`/`LIFECYCLE_CONTRADICTION` confirms the
  registry `pass`/`runtime-certified` values are not backed by a current audit.
  Do not treat `pass` as accepted until the audit is unblocked.
- Missing/stale registry references repaired or recorded: `aitimelog-1542-1577`
  `harness.doc` repointed from the absent external human-e2e doc to the new
  checked-in `docs/harness/aitimelog-1542-1577.md`; `partner-sync` gained
  `docs/harness/partner-sync.md`; the registry `automatedTests` entry
  `/home/ubuntu/.config/reasonix/workspaces/web-server/.reasonix/tools/validate-aitimelog-knowledge-routing.cjs`
  is absent (last copy quarantined at
  `/home/ubuntu/.config/reasonix/quarantine/web-server-live-consumer-cleanup-20260722T102258Z/.reasonix/tools/`).
- `partner-sync` `runWhenChanged` and `frontendUrls`/`backendUrls` are empty even
  though its runner exercises `/history/`, `/attendance-adjustments/` and
  `/organization-settings/`; the pack is never selected by a file-change routing
  pass. Tracked as CG-09.

Reconciliation is not closure. Each pack still needs `CURRENT_PLAN_REQUIRED`,
`CURRENT_RECEIPT_REQUIRED` and stale semantic reviews resolved under the
`reasonix scenario review` -> `reasonix plan` -> authorized full verification
path before any status claim.

## Semantic-review refresh and residual gates (2026-09-12)

User-authorized review refresh run (reviewer `Ha Dong Giang`). For every active
compiled scenario, `reasonix scenario review --diff` was used to separate
*unchanged* content from *changed* content. Only unchanged scenarios were
re-approved; changed scenarios were deliberately **not** approved.

**Refreshed (content unchanged, `changes=0`) - 97 scenarios, 7 packs:**

| Pack | Re-approved |
|---|---|
| `group-rule-isolation` | 1 |
| `overtime-registration-window` | 1 |
| `attendance-recompute-pipeline` | 3 |
| `shift-default-overtime-direction` | 13 |
| `aitimelog-1578-1586` | 2 |
| `attendance-bonus` | 63 |
| `audit-employee-update` | 14 |

`SEMANTIC_REVIEW_STALE` cleared for those scenarios. The first six packs above
now have 0 stale reviews; `audit-employee-update` retains 3 from its changed
scenarios.

**Added after the refresh (2026-09-16), not yet reviewed or executed:**
`attendance-bonus` scenario `attendance-bonus-s34` (FR-064/`AL-ATT-BONUS-06`,
no-effective-schedule `OUT_OF_SCOPE`) has no semantic review receipt, so
`attendance-bonus` is `review-required` and the earlier `63` refreshed count
does not include it.

**Changed content - requires genuine semantic review, not approved (79
scenarios, 14 packs):**

| Pack | Count | Scenarios (first 6) |
|---|---|---|
| `maternity-projection` | 1 | `maternity-projection-maternity-projection-scenario` |
| `upload-override-precedence` | 2 | `audit.system-artifact.holdout`, `upload-override-precedence-upload-override-precedence-scenario` |
| `shift-and-assignment-model` | 1 | `shift-assignment-settings` |
| `short-leave-calculation` | 2 | `short-leave-calculation-primary`, `short-leave.report.consumer.holdout` |
| `early-checkout-guard` | 2 | `early-checkout-guard-generation-fenced-recompute`, `early-checkout-history` |
| `api-payload-conventions` | 1 | `api-payload-conventions-GOLDEN-001` |
| `dashboard-rollcall` | 2 | `dashboard-rollcall-raw-freshness-performance`, `dashboard.rollcall.totals.trusted` |
| `hra-audit-group` | 3 | `hra-audit-group-generation-fenced-freshness`, `hra-audit-group-primary`, `hra.history.entries.holdout` |
| `report-export` | 3 | `report-export-artifact-isolation`, `report-export-primary`, `report.normal-export.holdout` |
| `aitimelog-1542-1577` | 11 | `aitimelog-1542-1577-report-preview`, `aitimelog-1542-customization-consistency`, ... +5 |
| `entry-ingestion-pipeline` | 6 | `entry-ingestion-attendance-holdout`, `entry-ingestion-pipeline-device-connectivity`, ... |
| `factory-scoped-authorization` | 40 | `account-administration-lifecycle-isolation`, `account-delete-list-row-convergence`, ... +34 |
| `partner-sync` | 2 | `partner-sync-attendance-and-audit`, `partner-sync-crud-matrix` |
| `audit-employee-update` | 3 | `e02-cross-branch-denied`, `fr011-camera-kafka-suppression`, `fr015-bulk-upload-quarantine` |

**Residual gates after the refresh.** A `reasonix plan` for a refreshed pack
returns, besides the review gate: `KNOWLEDGE_REQUIRED` +
`KNOWLEDGE_EPOCH_REQUIRED` (reviewed native knowledge must be admitted through
`reasonix knowledge admit` / `reasonix feature edit`), `CAPABILITY_MISSING`
(capability/adapter bindings), `CURRENT_PLAN_REQUIRED`, `CURRENT_RECEIPT_REQUIRED`,
`STALE_PACK_ADMISSION`, and `LIFECYCLE_CONTRADICTION` /
`REGISTERED_STATUS_CONTRADICTION`.

These are artifacts, not approvals: native knowledge and capability bindings must
be authored from product sources, and a receipt requires an authorized full
verification against a live environment. They are **not** machine-fabricable, so
no pack was admitted and all 20 remain `blocked`. The correct next owner action
per pack is: complete the changed-scenario semantic review, admit native
knowledge, bind missing capabilities, run `reasonix plan`, then run the
authorized verification for a current receipt before `reasonix feature admit`.

## box13 live run attempt (2026-09-12)

User authorized the `box13` environment. Preflight
(`reasonix product environment-preflight --workspace web-server --environment box13`)
passed: frontend `http://192.168.6.128:3004` and backend
`http://192.168.6.128:8004` reachable, DB/queue/browser/worker containers up
(faust, celery, email, beats on `aitimelog-web-server:box13-develop-384a3eb4-...`).
Host identity verified (`box13` = `192.168.6.128`; runner host `192.168.6.111`).
Credentials loaded from `/home/ubuntu/.config/reasonix/credentials.env`.

Pilot run:

```
reasonix run --workspace /home/ubuntu/web-server --feature group-rule-isolation \
  --environment box13 --mode unattended --max-runtime 1200
```

Result: `status: blocked`, `stage: plan`, `reason: KNOWLEDGE_REQUIRED`,
`closure_eligible: false`. The plan artifact was written, then the run stopped at
the native-knowledge gate (`KNOWLEDGE_REQUIRED` x2, `KNOWLEDGE_EPOCH_REQUIRED`,
owner `knowledge-owner`). A `reasonix knowledge admit` probe prepared a
reconciliation proposal but returned `FEATURE_KNOWLEDGE_SCOPE_MIXED`: the
group-rule-isolation knowledge scope contains 11 differences in unrelated packs
(`attendance-bonus`, `audit-employee-update`), so a blanket accept is refused by
the tool itself.

This is a genuine product-knowledge reconciliation decision (which knowledge
epoch is canonical and how to dispose of the 11 cross-feature differences), not
something to auto-accept. Proposal:
`/mnt/data/.config/reasonix/workspaces/web-server/.reasonix/knowledge-admissions/group-rule-isolation/proposal.json`.
Owner direction chosen: **B - current workspace copy is authoritative**; a signed
decision was produced and validated, and **knowledge epoch 114 was promoted**
(`sha256:de8b3a71…`) after the two blocked packs' contract artifacts were
completed. `KNOWLEDGE_EPOCH_REQUIRED` is cleared. Full register and status:
[knowledge-updates.md](knowledge-updates.md).

**Per-feature outcome (2026-09-12).**

- `group-rule-isolation`: **admitted** (`reasonix feature admit` returned
  `approved`; audit `passed`, 0 blockers, current receipt bound to knowledge
  epoch 114). Full pipeline proven: knowledge -> review -> box13 run `passed` ->
  receipt -> admit.
- `overtime-registration-window`: native knowledge added (6 facts, 36 coverage
  rows) and scenario re-reviewed; the box13 run is now blocked at `plan` on
  `CAPABILITY_MISSING` (adapters/bindings not generated for this pack).
- An adapter defect was fixed: `group_rule_isolation_box13_surface_command.cjs`
  read stdin with a non-blocking `fs.readFileSync(0)` that throws `EAGAIN` under
  a pipe; replaced with a retry-safe reader.

**Remaining work is per feature**: author native knowledge (recipe in
[knowledge-updates.md](knowledge-updates.md)), re-review changed scenarios (76
across 13 packs), generate missing capabilities/adapters, then run box13 and
admit. It is not a uniform batch: each pack's readiness differs.

**No execution, browser, worker or artifact verification ran; no receipt was
produced; nothing was admitted.** To proceed, the knowledge owner must scope and
admit native knowledge per feature, bind missing capabilities, re-run
`reasonix plan`, then re-run this command for the receipt.
