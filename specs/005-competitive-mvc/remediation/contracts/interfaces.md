# Remediation interface contracts

The evidence-contract.md document is normative for proof-v2 and rejection semantics. Current routes are enumerated in consumer-research.md; new paths below are proposed, not implemented by this plan.

## Paper
POST /api/v1/paper-imports receives private raw object references, class/assignment and supported template version plus idempotency key; returns202 with persisted job ID. GET detail/status verifies actor+tenant+class. PATCH /api/v1/paper-imports/{id}/transcription persists reviewed mappings/text with expected_revision; POST /api/v1/paper-imports/{id}/submit binds that exact revision and creates ordinary submission plus outbox intent atomically; stale409, malformed/uncertain422, unauthorized403. Source identity never comes solely from caller-provided SHA strings: compute bytes from the admitted private object.

```json
{"expected_revision":1,"learner_id":"fictional-learner-A","items":[{"question_id":"q1","source_region_id":"p1-r1","corrected_text":"v = s / t"}],"idempotency_key":"paper-confirm-A-v1"}
```

Schema examples are illustrative synthetic identities. Actual API uses existing UUID and error-envelope conventions. Review UI must show raw crop/text/revision and verify authoritative read after save; the corrected text is not a direct approved mark.

## Blueprint and variants
Proposed persisted blueprint create/read/edit/publish under /api/v1/assessment-blueprints. Query allowed bank on server, never accept an arbitrary caller bank as authority. expected_revision on edits/publish; item_type must have corresponding authoring/learner/grading contracts. Published assignment contains immutable question/rubric/source revisions, not live IDs alone.

Proposed variants preview/edit/assign use new api/assessment_variants.py and application/assessment_variants.py as specified below. Existing pedagogical recommendation reads supply context only. Return actual content, objective/rubric bindings, accommodation limits and membership snapshot. Assignment action creates real assignment IDs visible in learner workflow. Existing team handoff route remains distinct.

## Feedback exports
Proposed feedback bundle prepare/status/download extends current export architecture. Request explicit evaluation revisions/selection and format; server derives eligible current approved rows. Return202/job ID then exact READY/FAILED/STALE status. Worker publishes immutable content and manifest atomically. Student files and teacher answer keys require separate selectors/authorization. No public unscoped object URL. PDF/DOCX are ordinary renderable documents, not JSON containers masquerading as them.

## Proof-v2 and qualification
Proposed --evidence-level COMPONENT|INTEGRATED clarifies test scope; existing --scope LOCAL|COMPETITIVE|SCHOOL defines readiness prerequisites. --obligation never bypasses that scope policy. COMPONENT can test external-denial fixtures but emits no external acceptance. LOCAL requires all current local parent-child profiles. COMPETITIVE additionally requires authentic comparator execution. SCHOOL delegates genuine A1–A6 to existing acceptance verifier. Missing/rejected external inputs remain blocked; blocked placeholders do not enter executed_ids.

Return0 only for the selected valid evidence level/scope; invalid input/evidence2, failed execution3, missing/insufficient prerequisite4. Neither evaluator flips model serving flags. Exact test IDs, return codes, all suite results, profile artifacts, independent catalog and dependency manifests must reconcile before completion.

## Concrete export/evidence negative examples
A 201/202 response alone is insufficient without downstream readback. A PDF header and embedded JSON with no page tree rejects ARTIFACT_NOT_RENDERABLE. Visible DOCX score changed while custom JSON is unchanged rejects ARTIFACT_CONTENT_MISMATCH. JUnit passed but process exit1 rejects PROCESS_EXIT_NONZERO. Missing/surplus/duplicate child IDs reject INVENTORY_MISMATCH. Serving workspace.mjs bytes different from manifest reject RUNTIME_BUILD_MISMATCH. Missing screenshot/worker correlation rejects BOUNDARY_EVIDENCE_MISSING/CORRELATION_MISMATCH as appropriate.


## Canonical proposed routes and evidence vocabulary

These definitions resolve research alternatives. Add `src/khtn/api/paper_imports.py`: `POST /api/v1/paper-imports/uploads` accepts authenticated multipart raw scan bytes, verifies size/type and stores tenant-private immutable objects; returns 201 with object ID and digest. `POST /api/v1/paper-imports` admits only those server-owned object IDs and returns 202. GET `/api/v1/paper-imports/{id}` reads durable status, PATCH `/{id}/transcription` uses expected_revision, and POST `/{id}/submit` enters ordinary scoring. Foreign object IDs return 403 without creating a job. Caller-extracted symbols cannot replace raw-byte extraction. `/assessment/paper-imports` mentioned in research is an alternative, not the selected route.

Add `src/khtn/api/assessment_variants.py` and `src/khtn/application/assessment_variants.py`: POST `/api/v1/assessment-variants` previews persisted actual material; PATCH `/{id}` updates with expected_revision; POST `/{id}/assign` requires authorized teacher and selected membership, returning ordinary assignment IDs. Existing analytics recommendation reads do not supply these write routes. Authoring and generated materials both use the actual scoring worker after submission.

Current-only exports return 409 EXPORT_STALE after any correction/retraction during or after publication. No historical-download alternative is included.

`--purpose preparation|qualification`, `--evidence-level COMPONENT|INTEGRATED`, and `--scope LOCAL|COMPETITIVE|SCHOOL` are separate dimensions. Preparation can exercise actual integrated synthetic denial controls; its receipt cannot satisfy external qualification. Qualification of LOCAL requires INTEGRATED and all governed child profiles. SCHOOL = LOCAL + CM28–CM33; COMPETITIVE = LOCAL + CM25. COMPONENT requests only component test outcomes, never a readiness claim. Invalid dimension combinations return2; missing genuine evidence returns4. A single obligation retains the same rules.

Structured `profile` uses execution-requirement tokens joined by `+`. UNIT maps to semantic COMPONENT; SUBPROCESS and CLI require actual subprocess envelopes; API_DB, WORKER and BROWSER require their named boundaries; DOWNLOAD and INDEPENDENT_PARSE jointly require DOWNLOAD_RENDER; RENDER additionally requires independent page rendering and visual/content inspection. REAL_CONTROL adds one actual governed consumer control to validator unit checks. ALL_DECLARED_PROFILES and INDEPENDENT_CHALLENGE expand to the complete frozen selected child profiles and separately executed verifier. These tokens never loosen the child-specific oracle. evidence-contract.md §6 is the canonical detailed code taxonomy; INVENTORY_MISMATCH is aggregate inventory rejection and its diagnostics distinguish missing catalogs/children and duplicates. CHILD_EXECUTION_FAILED covers failed call/teardown, CHILD_SKIPPED covers skip/xfail/xpass; a nonzero process has primary reason PROCESS_EXIT_NONZERO. ARTIFACT_INVALID covers invalid format/path/limit and ARTIFACT_HASH_MISMATCH covers changed bytes.
