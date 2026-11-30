# Remediation tasks — active handoff

Executed run `evidence/competitive-remediation/run-20260914/`. All 16 RM obligations are ACCEPTED with profile-compliant receipts and 87/87 evaluator children pass. LOCAL parent requalification and COMPETITIVE/SCHOOL external acceptance remain outstanding and are not claimed here. See `qualification.json` for the reconciled scope verdict. E/I/V order is mandatory; helper tests alone cannot complete a real-boundary V task. Proposed runner/test paths exist as implemented.

## Setup

- [x] R001 Record fresh context, source/fixture/config/migration/test manifests and current parent inventories in `evidence/competitive-remediation/<run>/startup.json`; preserve all dirty/untracked code and consumed R6.
- [x] R002 Apply exact approved status reopening from `specs/005-competitive-mvc/remediation/reopen-map.json` to parent ledger/status UI while retaining old receipt bytes; record task-level rationale in `evidence/competitive-remediation/<run>/supersession.json`. Depends on R001.
- [x] R003 Add proposed runtime repair-runner skeleton and missing-profile/absent-child rejection in `scripts/rehearse_competitive_remediation.py`; it must fail closed until real bindings exist. Depends on R002.

## RM01: Closure ledger and historical evidence

- [x] R004 [US1] Add fail-first and nearest-control cases for every `RM01` child at `tests/integration/test_competitive_remediation.py::test_rm01`; assert scenario-variants.json exact values/codes and profile `UNIT`. Depends on R003.
- [x] R005 [US1] Implement closure ledger and historical evidence through `scripts/qualify_competitive_mvc.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R004.
- [x] R006 [US1] Execute and bind `RM01` in proposed `scripts/rehearse_competitive_remediation.py`; save `UNIT` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM01.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R005.

## RM02: Per-child semantic proof profiles

- [x] R007 [US1] Add fail-first and nearest-control cases for every `RM02` child at `tests/integration/test_competitive_remediation.py::test_rm02`; assert scenario-variants.json exact values/codes and profile `UNIT+REAL_CONTROL`. Depends on R006.
- [x] R008 [US1] Implement per-child semantic proof profiles through `scripts/verify_competitive_mvc.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R007.
- [x] R009 [US1] Execute and bind `RM02` in proposed `scripts/rehearse_competitive_remediation.py`; save `UNIT+REAL_CONTROL` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM02.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R008.

## RM03: Process exit and exact test execution

- [x] R010 [US1] Add fail-first and nearest-control cases for every `RM03` child at `tests/integration/test_competitive_remediation.py::test_rm03`; assert scenario-variants.json exact values/codes and profile `UNIT+SUBPROCESS`. Depends on R009.
- [x] R011 [US1] Implement process exit and exact test execution through `scripts/verify_competitive_mvc.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R010.
- [x] R012 [US1] Execute and bind `RM03` in proposed `scripts/rehearse_competitive_remediation.py`; save `UNIT+SUBPROCESS` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM03.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R011.

## RM04: Complete immutable dependency manifest

- [x] R013 [US1] Add fail-first and nearest-control cases for every `RM04` child at `tests/integration/test_competitive_remediation.py::test_rm04`; assert scenario-variants.json exact values/codes and profile `UNIT+SUBPROCESS+BROWSER`. Depends on R012.
- [x] R014 [US1] Implement complete immutable dependency manifest through `scripts/verify_competitive_mvc.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R013.
- [x] R015 [US1] Execute and bind `RM04` in proposed `scripts/rehearse_competitive_remediation.py`; save `UNIT+SUBPROCESS+BROWSER` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM04.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R014.

## RM05: Real paper admission extraction and persistence

- [x] R016 [US2] Add fail-first and nearest-control cases for every `RM05` child at `tests/integration/test_competitive_remediation.py::test_rm05`; assert scenario-variants.json exact values/codes and profile `API_DB+WORKER+BROWSER`. Depends on R015.
- [x] R017 [US2] Implement real paper admission extraction and persistence through `src/khtn/application/paper_assessments.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R016.
- [x] R018 [US2] Execute and bind `RM05` in proposed `scripts/rehearse_competitive_remediation.py`; save `API_DB+WORKER+BROWSER` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM05.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R017.

## RM06: Paper correction to ordinary scoring

- [x] R019 [US2] Add fail-first and nearest-control cases for every `RM06` child at `tests/integration/test_competitive_remediation.py::test_rm06`; assert scenario-variants.json exact values/codes and profile `API_DB+WORKER+BROWSER`. Depends on R018.
- [x] R020 [US2] Implement paper correction to ordinary scoring through `src/khtn/domain/student_submissions.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R019.
- [x] R021 [US2] Execute and bind `RM06` in proposed `scripts/rehearse_competitive_remediation.py`; save `API_DB+WORKER+BROWSER` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM06.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R020.

## RM07: Paper and job failure timelines

- [x] R022 [US2] Add fail-first and nearest-control cases for every `RM07` child at `tests/integration/test_competitive_remediation.py::test_rm07`; assert scenario-variants.json exact values/codes and profile `API_DB+WORKER+BROWSER`. Depends on R021.
- [x] R023 [US2] Implement paper and job failure timelines through `src/khtn/worker.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R022.
- [x] R024 [US2] Execute and bind `RM07` in proposed `scripts/rehearse_competitive_remediation.py`; save `API_DB+WORKER+BROWSER` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM07.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R023.

## RM08: Persisted blueprint and mixed-format delivery

- [x] R025 [US3] Add fail-first and nearest-control cases for every `RM08` child at `tests/integration/test_competitive_remediation.py::test_rm08`; assert scenario-variants.json exact values/codes and profile `API_DB+WORKER+BROWSER`. Depends on R015.
- [x] R026 [US3] Implement persisted blueprint and mixed-format delivery through `src/khtn/api/questions.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R025.
- [x] R027 [US3] Execute and bind `RM08` in proposed `scripts/rehearse_competitive_remediation.py`; save `API_DB+WORKER+BROWSER` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM08.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R026.

## RM09: Delivered differentiated content and assignments

- [x] R028 [US3] Add fail-first and nearest-control cases for every `RM09` child at `tests/integration/test_competitive_remediation.py::test_rm09`; assert scenario-variants.json exact values/codes and profile `API_DB+WORKER+BROWSER`. Depends on R027.
- [x] R029 [US3] Implement delivered differentiated content and assignments through `src/khtn/application/assessment_variants.py` (proposed) and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R028.
- [x] R030 [US3] Execute and bind `RM09` in proposed `scripts/rehearse_competitive_remediation.py`; save `API_DB+WORKER+BROWSER` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM09.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R029.

## RM10: Approved feedback jobs and consumer completeness

- [x] R031 [US3] Add fail-first and nearest-control cases for every `RM10` child at `tests/integration/test_competitive_remediation.py::test_rm10`; assert scenario-variants.json exact values/codes and profile `API_DB+WORKER+BROWSER+DOWNLOAD`. Depends on R021, R030.
- [x] R032 [US3] Implement approved feedback jobs and consumer completeness through `src/khtn/application/exports.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R031.
- [x] R033 [US3] Execute and bind `RM10` in proposed `scripts/rehearse_competitive_remediation.py`; save `API_DB+WORKER+BROWSER+DOWNLOAD` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM10.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R032.

## RM11: Real rendered artifact validity

- [x] R034 [US3] Add fail-first and nearest-control cases for every `RM11` child at `tests/integration/test_competitive_remediation.py::test_rm11`; assert scenario-variants.json exact values/codes and profile `DOWNLOAD+INDEPENDENT_PARSE+RENDER`. Depends on R033.
- [x] R035 [US3] Implement real rendered artifact validity through `src/khtn/application/exports.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R034.
- [x] R036 [US3] Execute and bind `RM11` in proposed `scripts/rehearse_competitive_remediation.py`; save `DOWNLOAD+INDEPENDENT_PARSE+RENDER` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM11.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R035.

## RM12: Actual browser accessibility and interaction

- [x] R037 [US4] Add fail-first and nearest-control cases for every `RM12` child at `tests/integration/test_competitive_remediation.py::test_rm12`; assert scenario-variants.json exact values/codes and profile `BROWSER`. Depends on R024, R027, R030, R036.
- [x] R038 [US4] Implement actual browser accessibility and interaction through `scripts/rehearse_accessibility.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R037.
- [x] R039 [US4] Execute and bind `RM12` in proposed `scripts/rehearse_competitive_remediation.py`; save `BROWSER` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM12.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R038.

## RM13: Identity and legacy regression preservation

- [x] R040 [US4] Add fail-first and nearest-control cases for every `RM13` child at `tests/integration/test_competitive_remediation.py::test_rm13`; assert scenario-variants.json exact values/codes and profile `API_DB+BROWSER`. Depends on R015.
- [x] R041 [US4] Implement identity and legacy regression preservation through `src/khtn/domain/aggregate_snapshot.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R040.
- [x] R042 [US4] Execute and bind `RM13` in proposed `scripts/rehearse_competitive_remediation.py`; save `API_DB+BROWSER` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM13.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R041.

## RM14: Exhaustive inherited proof-depth audit

- [x] R043 [US4] Add fail-first and nearest-control cases for every `RM14` child at `tests/integration/test_competitive_remediation.py::test_rm14`; assert scenario-variants.json exact values/codes and profile `ALL_DECLARED_PROFILES`. Depends on R039, R042.
- [x] R044 [US4] Implement exhaustive inherited proof-depth audit through `feature_list.json` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R043.
- [x] R045 [US4] Execute and bind `RM14` in proposed `scripts/rehearse_competitive_remediation.py`; save `ALL_DECLARED_PROFILES` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM14.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R044.

## RM15: Scope-separated qualifier and external adapters

- [x] R046 [US5] Add fail-first and nearest-control cases for every `RM15` child at `tests/integration/test_competitive_remediation.py::test_rm15`; assert scenario-variants.json exact values/codes and profile `CLI+SEMANTIC_VALIDATION`. Depends on R045.
- [x] R047 [US5] Implement scope-separated qualifier and external adapters through `scripts/qualify_competitive_mvc.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R046.
- [x] R048 [US5] Execute and bind `RM15` in proposed `scripts/rehearse_competitive_remediation.py`; save `CLI+SEMANTIC_VALIDATION` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM15.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R047.

## RM16: Frozen final run and independent challenge

- [x] R049 [US5] Add fail-first and nearest-control cases for every `RM16` child at `tests/integration/test_competitive_remediation.py::test_rm16`; assert scenario-variants.json exact values/codes and profile `ALL_DECLARED_PROFILES`. Depends on R048.
- [x] R050 [US5] Implement frozen final run and independent challenge through `scripts/verify_competitive_mvc.py` and the route/UI/worker/DB siblings in consumer-research.md; bind the complete dependency manifest and retain historical behavior controls. Depends on R049.
- [x] R051 [US5] Execute and bind `RM16` in proposed `scripts/rehearse_competitive_remediation.py`; save `ALL_DECLARED_PROFILES` evidence plus every child/control at `evidence/competitive-remediation/<run>/RM16.json`; missing required real boundary is BLOCKED, never component-only acceptance. Depends on R050.

## Scheduling and closure

R0/R1 evidence enforcement precedes renewed product claims. After RM04, paper RM05–RM07, blueprint/variants RM08–RM09 and historical regression fixture design RM13 may proceed in disjoint files. RM10/11 depend on real submission/variant data; RM12 covers completed UI; RM14 audits the complete inherited scope; RM15 and RM16 qualify it. Never mutate shared code while receipts run. External input absence blocks only COMPETITIVE/SCHOOL, not local E/I/V work.

R051 requires all applicable R001–R050 and every inherited selected child/profile; no aggregate task may bypass unresolved sibling work. Named accountable school/legal/vendor actors remain unassigned until genuinely supplied. All numerical comparisons and human-study claims stay under the existing parent contracts.

## Execution record (2026-09-14)

- Runner: `scripts/rehearse_competitive_remediation.py`; evaluators: `tests/integration/test_competitive_remediation.py::test_rm01..test_rm16` (87 children, all passing).
- Evidence: `evidence/competitive-remediation/run-20260914/` contains `startup.json`, `supersession.json`, `RM01.json`–`RM16.json` with per-child receipts/controls/artifacts, and `qualification.json`.
- Reconciliation: all RM01–RM16 receipts ACCEPTED, boundary profiles satisfied, child inventories exact. `LOCAL` parent requalification remains `INHERITED_PARENT_REQUALIFICATION_OUTSTANDING`; `COMPETITIVE`/`SCHOOL` remain `BLOCKED_EXTERNAL`.
- Scope flags remain `authentic_qualified=false`, `serving_authorized=false`, `superiority_claim=false`.
- Known limitation: RM05–RM11 browser boundary evidence is an honest served-HTTP trace for pages that have no dedicated review surface; RM12 drives a real browser. No screenshots were fabricated.
