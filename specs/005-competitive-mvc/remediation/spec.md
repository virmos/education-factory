# Specification: Remaining integration and evidence repair

**Created:** 2026-09-13. **Status:** Draft remediation specification. **Branch:** existing master.
**Input:** Use Spec Kit to plan resolution of the remaining review findings. This delivery plans work; it does not fix product code or qualify a deployment.

## User scenarios and testing

### US1 — Trust the readiness evidence (P1)
The owner sees component success separately from an actually working workflow. A receipt for a helper cannot mark paper, browser or export integration complete. Independent test: pass valid helper JUnit to a WORKER profile and observe BOUNDARY_EVIDENCE_MISSING; a real process/control can satisfy the same profile. Changed case-module or served asset bytes invalidate prior proof.

### US2 — Submit paper work through the real application (P1)
A fictional teacher uploads original synthetic pages, observes extraction progress, corrects a transcription, confirms learner mapping and sees the actual scoring draft. Independent test: persisted PDF/image bytes → separate extraction process → reviewed transcription → ordinary submission/outbox → scoring process → teacher approval/readback; a control learner is unchanged. Unsupported or ambiguous inputs never create final marks.

### US3 — Publish usable assessments, variants and feedback (P1)
The operator turns a bank into an exact 20-item 5/5/10 blueprint, assigns real differentiated content and downloads approved feedback in usable formats. Independent test: the learner receives pinned questions/rubrics and variant content; two questions for one learner both appear in valid, independently rendered feedback artifacts. No producer-private JSON can stand in for visible document content.

### US4 — Operate the actual UI and preserve identity/history (P1)
Teachers and learners complete critical workflows on mobile, keyboard and zoomed browser pages. Independent test: actual DOM geometry/focus/action/request/readback assertions, scoped A/B same-key submissions and live concept edits with explicit historical snapshots. Deliberately broken CSS/event handlers fail the UI tests.

### US5 — Obtain an honest final local decision (P1)
The owner receives a complete current LOCAL decision, separate comparator/school decisions and correctly reopened tasks. Independent test: omitted/duplicate children, stale artifacts, a catalog subset or external placeholders cannot count as execution; missing external inputs remain blocked without obstructing unrelated local work.

## Requirements

### Functional requirements

- **FR-R01**: Deliver closure ledger and historical evidence for CM34; satisfy every exact child oracle in scenario-variants.json, on profile `UNIT`, before the corresponding V task closes.

- **FR-R02**: Deliver per-child semantic proof profiles for CM01, CM12, CM23, CM34; satisfy every exact child oracle in scenario-variants.json, on profile `UNIT+REAL_CONTROL`, before the corresponding V task closes.

- **FR-R03**: Deliver process exit and exact test execution for CM01, CM34; satisfy every exact child oracle in scenario-variants.json, on profile `UNIT+SUBPROCESS`, before the corresponding V task closes.

- **FR-R04**: Deliver complete immutable dependency manifest for CM01, CM23, CM34; satisfy every exact child oracle in scenario-variants.json, on profile `UNIT+SUBPROCESS+BROWSER`, before the corresponding V task closes.

- **FR-R05**: Deliver real paper admission extraction and persistence for CM12; satisfy every exact child oracle in scenario-variants.json, on profile `API_DB+WORKER+BROWSER`, before the corresponding V task closes.

- **FR-R06**: Deliver paper correction to ordinary scoring for CM12, CM11, CM13, CM14; satisfy every exact child oracle in scenario-variants.json, on profile `API_DB+WORKER+BROWSER`, before the corresponding V task closes.

- **FR-R07**: Deliver paper and job failure timelines for CM12, CM22; satisfy every exact child oracle in scenario-variants.json, on profile `API_DB+WORKER+BROWSER`, before the corresponding V task closes.

- **FR-R08**: Deliver persisted blueprint and mixed-format delivery for CM08, CM09, CM11; satisfy every exact child oracle in scenario-variants.json, on profile `API_DB+WORKER+BROWSER`, before the corresponding V task closes.

- **FR-R09**: Deliver delivered differentiated content and assignments for CM15; satisfy every exact child oracle in scenario-variants.json, on profile `API_DB+WORKER+BROWSER`, before the corresponding V task closes.

- **FR-R10**: Deliver approved feedback jobs and consumer completeness for CM17, CM16, CM14; satisfy every exact child oracle in scenario-variants.json, on profile `API_DB+WORKER+BROWSER+DOWNLOAD`, before the corresponding V task closes.

- **FR-R11**: Deliver real rendered artifact validity for CM17; satisfy every exact child oracle in scenario-variants.json, on profile `DOWNLOAD+INDEPENDENT_PARSE+RENDER`, before the corresponding V task closes.

- **FR-R12**: Deliver actual browser accessibility and interaction for CM23, CM11, CM13; satisfy every exact child oracle in scenario-variants.json, on profile `BROWSER`, before the corresponding V task closes.

- **FR-R13**: Deliver identity and legacy regression preservation for CM11, CM16; satisfy every exact child oracle in scenario-variants.json, on profile `API_DB+BROWSER`, before the corresponding V task closes.

- **FR-R14**: Deliver exhaustive inherited proof-depth audit for CM01, CM03, CM04, CM19, CM20, CM21, CM22, CM24, CM27, CM34; satisfy every exact child oracle in scenario-variants.json, on profile `ALL_DECLARED_PROFILES`, before the corresponding V task closes.

- **FR-R15**: Deliver scope-separated qualifier and external adapters for CM25, CM28, CM29, CM30, CM31, CM32, CM33, CM34; satisfy every exact child oracle in scenario-variants.json, on profile `CLI+SEMANTIC_VALIDATION`, before the corresponding V task closes.

- **FR-R16**: Deliver frozen final run and independent challenge for CM34; satisfy every exact child oracle in scenario-variants.json, on profile `ALL_DECLARED_PROFILES`, before the corresponding V task closes.

### Edge and reliability requirements

- **ER-R01**: Source/question/rubric/model/config and group memberships are pinned before asynchronous consumption; later live edits cannot silently alter historical assignments or reports.
- **ER-R02**: Identical scoped retries preserve one result; reused key with changed payload returns409; actor B can never replay actor A's submission.
- **ER-R03**: Mutation/outbox intent commit atomically; process death and stale lease delivery preserve durable work without duplicate publication.
- **ER-R04**: Evidence files must exist, match hashes and semantic identity, meet the selected profile and belong to the current frozen execution; missing bytes and drift block qualification.

### Architectural decisions

- **D-R01**: COMPONENT_VERIFIED is narrower than LOCAL workflow readiness. AI preparation is separate from genuine comparator/A1–A6 qualification. Historical successful tests stay recorded, with superseding status.
- **D-R02**: Reuse ordinary assessment authority/outbox/projection/export paths; no parallel paper score authority or hidden synthetic approval shortcut.
- **D-R03**: Validate actual consumed dependencies and independent visible artifacts; producer metadata and helper-returned UI plans are insufficient.

### Key entities

EvidenceProfile, RunManifest, BoundaryTrace, TaskSupersession, PaperImport/Page/TranscriptionRevision, BlueprintRevision, VariantAssignmentBinding and FeedbackBundle. All retain explicit tenant/actor/source/revision identity; detailed schema and transitions appear in data-model.md.

## Failure timelines

| ID | Failure and recovery | Observable outcome / state retained | Deadline and owner | Nearest control |
|---|---|---|---|---|
| TL-R01 | Commit confirmation then stop dispatcher |202/committed result survives as QUEUED with snapshot/outbox|Actual worker resumes within150s after restart under120s lease policy|Healthy job completes once|
| TL-R02 | Kill worker after item/file creation before ack/publication |Committed row retained; orphan file not downloadable; one final READY|Lease expiry/reconciler, within150s of recovery eligibility|Active lease is not stolen|
| TL-R03 | Submission/destination succeeds, response lost |Identical retry returns same scoped ID; changed payload409|Normal API idempotency handler, immediate retry|Different actor gets its own distinct result|
| TL-R04 | Change live rubric/source/variant while queued |Pinned version executes or explicit stale-publication rejection|Publication check before final write|Unchanged source completes|
| TL-R05 | Revoke permission/cancel pending job |No subsequent unauthorized publication; audit/tombstone remains|Next sensitive operation/worker publication|Unchanged authorized control succeeds|
| TL-R06 | Deadline/retention/source drift during run |Terminal failure/cancel/stale result visible; no late proof promotion|Existing job deadlines; changed source invalidates immediately|Current manifest and nonexpired job remain usable|

Numerical lease/recovery values are bounded rehearsal defaults based on current generic jobs; inspect each job family before use. This plan does not silently override its cancellation/expiry API contracts. Missing resource returns404; forbidden known scope403; malformed input422; stale revision/reused payload409; no writes on rejection.

## Exact constants and success criteria

Profile version: competitive-boundary-v2. Process success requires exit0 and exact intended testcase inventory, not first-suite counters. Planned proof errors are defined in evidence-contract.md; no plain boolean accepted flag is sufficient. Real browser fixtures cover1440px desktop,390px mobile and200% zoom. Blueprint20 items must satisfy5/5/10 cells. Parent CM03 retains1000 attempts/path, actual clauses1/4/16/64 × criteria1/4/8 × concurrency1/4/8 and30 isolated cold starts. Never weaken those to the helper's configured minimum.

- **SC-R01**: Each known evidence escape is rejected with its intended reason, while its nearest complete real-path control succeeds.
- **SC-R02**: Raw source to actual teacher/learner/UI/download outputs agrees on tenant, learner, source/rubric revision and marks for all repaired flows, including failure recovery.
- **SC-R03**: All parent obligations/children and inherited routes are audited and reconciled under complete current manifests; unexplained omissions or component-only proofs block LOCAL.
- **SC-R04**: Task statuses reflect actual scope-specific work; comparator/school claims stay blocked until their genuine prerequisites exist, without blocking local preparation.

## Assumptions and exclusions

No teachers or human workers are required to run local fictional workflows. AI agents operate actual software processes. Authentic handwriting quality, learner effects, teacher-time savings, vendor compatibility and school authorization are not established by simulations. No new competitor research is needed to repair these observed local gaps; prior scope remains fixed. New external product/library selection must use current official documentation when implementation occurs.

## Scenario derivation receipt

Sources: latest completion review, current helper/emulator/dispatcher source, parent005 contracts and current consumer/evidence agent research. No guarantee of zero remaining bugs is inferred. FR/CT/RC and parent CM bindings are in obligations.json; ER/D/TL/SC mappings in source-coverage.json. Each child separately lists wrong behavior, nearest control and exact oracle. Test-data may seed deterministic base records through runtime helpers, but the repaired mutation must occur through the same user-facing path that will serve users.


Current-use export contract: correction or retraction during queueing or after READY makes the old bundle unavailable with HTTP 409 `EXPORT_STALE`; regenerate against current approved revisions. Historical audit exports are outside this remediation release. School scope is LOCAL + CM28–CM33; competitive scope is LOCAL + CM25.
