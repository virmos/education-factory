# Remediation obligation contracts

Exact per-child oracles live in scenario-variants.json. All bindings are proposed; none has runtime acceptance.

## CT-R01 — Closure ledger and historical evidence

Parent: CM34. Consumer: RC01. Tasks: R004 → R005 → R006. Profile: UNIT.

- **RM01.history**: Original receipt bytes/hashes remain unchanged after status supersession. Wrong behavior: Overwrite or remove original final.json. Nearest control: Original component receipt remains available with its old scope.

- **RM01.partial**: Helper implemented but route/worker absent becomes PARTIAL_IMPLEMENTATION; real-boundary V task is VERIFICATION_REQUIRED. Wrong behavior: Checked parent marks all child tasks complete. Nearest control: Actually executed helper E task remains COMPONENT_VERIFIED.

- **RM01.external**: AI-preparation completion leaves actual CM25/CM28–CM33 verification EXTERNAL_REQUIRED. Wrong behavior: Synthetic denied-dossier test completes real approval task. Nearest control: Local preparation receipt stays visible.

- **RM01.legacy**: Legacy-v1 promotion rejects LEGACY_RECEIPT_UNQUALIFIED without modifying old bytes. Wrong behavior: Rehash old receipt into accepted v2. Nearest control: Newly executed proof-v2 on matching release accepted.

## CT-R02 — Per-child semantic proof profiles

Parent: CM01, CM12, CM23, CM34. Consumer: RC02. Tasks: R007 → R008 → R009. Profile: UNIT+REAL_CONTROL.

- **RM02.helper_only**: JUnit/log-only receipt rejects BOUNDARY_EVIDENCE_MISSING for WORKER/BROWSER/DOWNLOAD profile. Wrong behavior: Any green test closes any obligation. Nearest control: Same helper qualifies only COMPONENT.

- **RM02.foreign_artifact**: Screenshot/process artifact with different run/tenant/learner rejects CORRELATION_MISMATCH. Wrong behavior: Matching file type suffices. Nearest control: Same-run identities and revisions reconcile.

- **RM02.absent_bytes**: Absent referenced artifact rejects ARTIFACT_MISSING even when digest looks valid. Wrong behavior: Metadata without bytes qualifies. Nearest control: Readable exact bytes pass integrity check.

- **RM02.self_review**: Fixed verifier_id without independently executed challenge cannot close INDEPENDENT_CHALLENGE profile. Wrong behavior: Claimed independent-suite name stands in for verification. Nearest control: Separate challenge run binds expected/observed controls.

- **RM02.artifact_integrity**: Enumerate byte tamper, invalid format, path traversal, symlink escape, duplicate normalized path and parser-size limit; every case rejected by artifact validator. Wrong behavior: File labels/hashes accepted without opening and parsing governed files. Nearest control: Valid bounded artifact inventory independently parsed.

- **RM02.control_execution**: Absent executed negative control rejects CONTROL_NOT_EXECUTED; absent separate verifier provenance rejects VERIFIER_PROVENANCE_INVALID. Wrong behavior: Text describes a mutation or independent reviewer that never executed. Nearest control: Recorded separate verifier execution plus rejected mutation and nearest passing control.

## CT-R03 — Process exit and exact test execution

Parent: CM01, CM34. Consumer: RC03. Tasks: R010 → R011 → R012. Profile: UNIT+SUBPROCESS.

- **RM03.nonzero_exit**: Nonzero process exit with passing XML yields PROCESS_EXIT_NONZERO. Wrong behavior: XML counters override failed process. Nearest control: Zero exit and correct node ID accepted.

- **RM03.wrong_node**: Wrong or duplicate collected testcase IDs reject CHILD_IDENTITY_MISMATCH. Wrong behavior: One arbitrary passing test suffices. Nearest control: Exact selected parameterized node present once.

- **RM03.multi_suite**: Failure/skip in any suite blocks result; parser checks all suites and testcase elements. Wrong behavior: Only first suite is read. Nearest control: Multiple expected valid suites reconcile.

- **RM03.stale_xml**: Pre-existing or previous-run XML rejects STALE_RUN_ARTIFACT. Wrong behavior: Fresh process reuses old XML. Nearest control: Fresh output destination has new execution-owned XML.

- **RM03.zero_skip**: Zero/absent/skipped selected children return BLOCKED exit4 and no evidenced IDs. Wrong behavior: Missing child disappears from denominator. Nearest control: Real executed failure returns failed, not skipped success.

- **RM03.junit_outcomes**: Enumerate malformed XML, truncated XML, xfail, xpass and teardown failure; none accepted; first two reject JUNIT_INVALID and remaining non-success outcomes reject CHILD_SKIPPED or CHILD_EXECUTION_FAILED. Wrong behavior: Passing summary hides non-success leaf/teardown. Nearest control: Exactly one selected complete passed call and teardown, process exit0.

## CT-R04 — Complete immutable dependency manifest

Parent: CM01, CM23, CM34. Consumer: RC04. Tasks: R013 → R014 → R015. Profile: UNIT+SUBPROCESS+BROWSER.

- **RM04.case_module**: Changing _competitive_cm12.py invalidates receipt although generic loader is unchanged. Wrong behavior: Only test_competitive_mvc.py bound. Nearest control: Unchanged complete case/support inventory remains valid.

- **RM04.browser_module**: Changing workspace.mjs/HTML/CSS invalidates CM23 though workspace.js unchanged. Wrong behavior: Primary JS hash alone qualifies. Nearest control: Served bytes match frozen asset manifest.

- **RM04.fixture_model**: Fixture/migration/model/tokenizer/device/config change invalidates affected run. Wrong behavior: Only application_path hashed. Nearest control: Exact content-addressed inputs remain valid.

- **RM04.dynamic_addition**: New dynamic import/test glob match after freeze rejects UNDECLARED_RUNTIME_INPUT. Wrong behavior: New untracked dependency absent from digest inventory. Nearest control: Declared discovered imports recorded before freeze.

- **RM04.mid_run**: Mutation before worker publication or after child exit yields MANIFEST_CHANGED_DURING_RUN. Wrong behavior: Manifest computed once only. Nearest control: Stable start/publication/end digests agree.

- **RM04.path_alias**: Symlink/relative alias cannot conceal out-of-scope dependency or duplicate inventory. Wrong behavior: String path differs but resolves to hidden changed bytes. Nearest control: Canonical declared immutable dependency accepted.

- **RM04.installed_dependency**: Installed dependency differs from locked runtime inventory and rejects INSTALLED_DEPENDENCY_MISMATCH. Wrong behavior: Lockfile hash treated as installed-package proof. Nearest control: Matching actual installed dependency inventory.

- **RM04.runtime_build**: Enumerate stale worker image and stale served browser asset; both reject RUNTIME_BUILD_MISMATCH. Wrong behavior: Current source hash qualifies old running process. Nearest control: Matching API worker browser build identities.

- **RM04.restore_attack**: Attempt immutable source change then restore during execution; sealed snapshot denies mutation or collector rejects before acceptance. Wrong behavior: Pre/post equality hides executed changed input. Nearest control: Same workload from immutable inputs without mutation.

## CT-R05 — Real paper admission extraction and persistence

Parent: CM12. Consumer: RC05. Tasks: R016 → R017 → R018. Profile: API_DB+WORKER+BROWSER.

- **RM05.raw_bytes**: Admitted PDF/image bytes produce actual extraction process receipt and persisted page regions. Wrong behavior: Supply symbols dictionary and claim image processing. Nearest control: Original two-page template extracts known OMR answers.

- **RM05.format**: Unsupported template/missing page yields review and zero submissions; malformed oversized upload returns 422. Wrong behavior: Unsupported input silently scored. Nearest control: Known supported fixture progresses.

- **RM05.uncertainty**: Blurred/double mark, uncertain unit, NaN confidence or ambiguous identity cannot auto-publish. Wrong behavior: Confidence float or guessed learner bypasses review. Nearest control: Clear known learner/item passes review readiness.

- **RM05.identity**: Foreign tenant cannot upload/read/poll protected scan; same scan in another tenant leaks no existence. Wrong behavior: Global raw hash exposes other tenant job. Nearest control: Authorized tenant read shows its own scan.

- **RM05.restart**: Restart app and extraction worker retains same persisted job/pages/corrections. Wrong behavior: In-memory jobs vanish. Nearest control: Healthy independent control job is unchanged.

## CT-R06 — Paper correction to ordinary scoring

Parent: CM12, CM11, CM13, CM14. Consumer: RC06. Tasks: R019 → R020 → R021. Profile: API_DB+WORKER+BROWSER.

- **RM06.correction**: UI correction v=t/s to v=s/t persists new transcription revision/raw hash then actual submission/outbox; scoring creates pending draft. Wrong behavior: Emulator score returns fabricated submission ID. Nearest control: Unchanged correct source uses same ordinary scoring path.

- **RM06.confirmation_conflict**: Concurrent expected revision1 confirmations produce one committed revision; stale one returns409. Wrong behavior: Two corrections silently overwrite. Nearest control: Single expected revision confirmation succeeds.

- **RM06.cross_actor_key**: Same idempotency key used by learners A/B yields distinct owned submissions; replay A returns only A. Wrong behavior: Tenant-only idempotency returns A to B. Nearest control: Same A payload replay reuses same ID.

- **RM06.authority**: Pending extraction/model output never changes trusted marks; scoped teacher approval reaches exact revision in follow-up read. Wrong behavior: Paper path auto-approves model marks. Nearest control: Valid teacher approves expected criterion ticks.

- **RM06.inventory**: Every expected page/item and authorized learner mapping reconciles; duplicate question region or wrong assignment rejects before submit. Wrong behavior: Missing/duplicate item silently dropped. Nearest control: Exact complete item inventory submitted once.

## CT-R07 — Paper and job failure timelines

Parent: CM12, CM22. Consumer: RC07. Tasks: R022 → R023 → R024. Profile: API_DB+WORKER+BROWSER.

- **RM07.claim_kill**: Kill real process after claim; lease expires and restart completes once within configured recovery bound. Wrong behavior: Direct helper retry substitutes for process death. Nearest control: Healthy job completes without lease theft.

- **RM07.commit_kill**: Kill after confirmation transaction commits; outbox survives and yields one submission/evaluation. Wrong behavior: Accepted request lost between DB and dispatch. Nearest control: Uninterrupted submission has same final result.

- **RM07.old_lease**: Expired worker publication rejected; active worker alone publishes. Wrong behavior: Old process writes after fencing. Nearest control: Current lease publishes once.

- **RM07.revoke_cancel**: Revocation/cancel while pending blocks new publication and retains audit state. Wrong behavior: Already queued work bypasses current permission. Nearest control: Unchanged authorized control completes.

- **RM07.response_loss**: Client loses confirmation response; same payload/key returns same ID; changed payload returns409. Wrong behavior: Retry duplicates submission. Nearest control: Original operation remains readable.

## CT-R08 — Persisted blueprint and mixed-format delivery

Parent: CM08, CM09, CM11. Consumer: RC08. Tasks: R025 → R026 → R027. Profile: API_DB+WORKER+BROWSER.

- **RM08.matrix**: Server-scoped bank yields 20 persisted selected questions at exact 5/5/10 cells or INCOMPLETE; no publish on shortage. Wrong behavior: Client fabricated bank or helper list treated as published assessment. Nearest control: Complete scoped bank publishes exact selection.

- **RM08.formats**: Each declared item_type has authoring fields, student renderer, answer schema, rubric and scoring path. Wrong behavior: Item type exists only as metadata. Nearest control: Supported mixed-type assessment completes all20 items.

- **RM08.revision_pin**: Edit live question/rubric after blueprint publication; actual learner submission uses pinned published revision. Wrong behavior: Resolve live rubric at submission. Nearest control: Newly published version intentionally uses changed revision.

- **RM08.query**: 41 matching rows page40+1 with identical scoped count/filter/sort identities; hidden/withdrawn source excluded. Wrong behavior: Filter after page or trust caller bank. Nearest control: Same-name foreign tenant item does not affect count.

- **RM08.copy**: Bank clone preserves source lineage but edits do not mutate original; duplicate content not silently fills cells. Wrong behavior: Alias objects share mutable source. Nearest control: Independent copies retain original ID references.

## CT-R09 — Delivered differentiated content and assignments

Parent: CM15. Consumer: RC09. Tasks: R028 → R029 → R030. Profile: API_DB+WORKER+BROWSER.

- **RM09.content**: Easy/standard/stretch preview shows actual stored instructional text/items, not only level/count labels. Wrong behavior: Scaffold metadata alone equals useful variant. Nearest control: Three variants preserve shared objective/rubric boundaries.

- **RM09.assign**: Teacher-approved selected group creates real assignments; learner fetch/submit and teacher queue retain variant revision. Wrong behavior: assign_variant returns an in-memory list only. Nearest control: One selected control learner receives correct variant.

- **RM09.bounds_reset**: Invalid accommodation bounds return422; clearing optional support restores default and persists after reload. Wrong behavior: Negative counts or stale null state accepted. Nearest control: Valid changed support rendered and submitted.

- **RM09.unknown**: Unknown mastery gives need-for-check explanation, not zero or guessed level. Wrong behavior: No evidence becomes confident failure. Nearest control: Approved evidence supports explicit bounded recommendation.

- **RM09.context**: Group switch with unsaved edits and late response cannot overwrite current group; future membership does not rewrite past assignment. Wrong behavior: Live membership changes historical distribution. Nearest control: Unchanged pinned group retains exact IDs.

- **RM09.unassigned**: Enrolled but unassigned learner GET/draft/submit each returns403 and performs zero writes. Wrong behavior: Class membership substitutes for assignment membership. Nearest control: Assigned learner completes identical operations.

- **RM09.forged_approval**: Client supplied approved_by never grants approval; unauthorized approval returns403 with zero writes and authorized server actor is recorded. Wrong behavior: Caller identity field fabricates teacher authority. Nearest control: Authenticated authorized teacher approves the same revision.

## CT-R10 — Approved feedback jobs and consumer completeness

Parent: CM17, CM16, CM14. Consumer: RC10. Tasks: R031 → R032 → R033. Profile: API_DB+WORKER+BROWSER+DOWNLOAD.

- **RM10.multi_question**: Two approved question evaluations for same learner both appear with feedback text/criterion ticks and IDs; one pending sibling excluded. Wrong behavior: Deduplicate by learner discards second question. Nearest control: Single evaluation exports once.

- **RM10.queue_readback**: Browser prepare202/status/download follows actual export process; artifact manifest matches DB approved revisions. Wrong behavior: Direct render_feedback calls close worker flow. Nearest control: Healthy control export has exact expected rows.

- **RM10.correction_race**: Correction/retraction during queueing blocks stale current-use publication; status/download returns409 EXPORT_STALE and a rebuilt current-revision bundle succeeds. Wrong behavior: Export silently uses old approved state. Nearest control: Unchanged approved row remains identical.

- **RM10.publication_crash**: Kill after file write before manifest commit; orphan not exposed and retry publishes one READY bundle. Wrong behavior: File existence alone means download ready. Nearest control: Normal commit yields one immutable artifact.

- **RM10.scope_key**: Download/status are scoped; student file excludes answer key; teacher key has separate permission. Wrong behavior: Public file URL or shared job leaks key/other learner. Nearest control: Authorized actor downloads only selected artifact.

- **RM10.ready_stale**: After READY correction or retraction, old current-use download returns409 EXPORT_STALE; rebuild contains only currently approved revisions. Wrong behavior: Previously ready file remains downloadable after correction/retraction. Nearest control: Unchanged approved bundle downloads with matching revisions.

## CT-R11 — Real rendered artifact validity

Parent: CM17. Consumer: RC11. Tasks: R034 → R035 → R036. Profile: DOWNLOAD+INDEPENDENT_PARSE+RENDER.

- **RM11.pdf_pages**: Independent PDF parser finds actual pages/text; raster render displays Vietnamese feedback and score. Wrong behavior: Header+JSON+EOF treated as usable PDF. Nearest control: Valid multi-page PDF renders all selected learners.

- **RM11.docx_visible**: Parse visible WordprocessingML and render pages; & < > and Vietnamese glyphs display correctly. Wrong behavior: Read only custom JSON part. Nearest control: Valid DOCX visible marks match approved source.

- **RM11.private_marker**: Change visible score while preserving embedded JSON; verification fails ARTIFACT_CONTENT_MISMATCH. Wrong behavior: Producer metadata used as sole oracle. Nearest control: Unchanged visible/metadata/source agree.

- **RM11.csv_xlsx**: Independent CSV parser and workbook cell reader match IDs/ticks/revisions/text; no formula injection. Wrong behavior: Own serializer/deserializer roundtrip substitutes for content oracle. Nearest control: Valid escaped values readable with correct types.

- **RM11.layout**: Long/multiline feedback across all pages has no clipped rows/missing fonts/mixed-learner key leak. Wrong behavior: First page screenshot closes whole artifact. Nearest control: Bounded normal documents retain same content.

## CT-R12 — Actual browser accessibility and interaction

Parent: CM23, CM11, CM13. Consumer: RC12. Tasks: R037 → R038 → R039. Profile: BROWSER.

- **RM12.mobile**: Actual390px viewport has document scrollWidth<=clientWidth; all critical controls visible/reachable. Wrong behavior: responsivePlan reports reachable without DOM. Nearest control: 1440px desktop controls retain function.

- **RM12.zoom**: Browser200% zoom retains required controls/readable errors on all changed pages. Wrong behavior: Pass zoom number to helper only. Nearest control: Actual100% screenshot/readback remains equivalent.

- **RM12.keyboard**: Keyboard-only route completes selected task; actual focus never trapped outside reachable controls. Wrong behavior: Focusable:true in fixture means accessible. Nearest control: Pointer performs same mutation/readback.

- **RM12.focus**: Open dialog gives expected activeElement; Tab stays within; Escape restores trigger. Wrong behavior: focusPlan return object stands in for events. Nearest control: Normal close button also restores focus.

- **RM12.negative_css**: 520px rigid control/remove tabindex/disconnect handler mutant makes real browser test fail. Wrong behavior: Helper returns expected plan despite broken UI. Nearest control: Original CSS/events pass same browser scenario.

- **RM12.context_states**: Same actor A→B dirty assignment switch and actor switch preserve correct drafts; pending/approved/retracted/error states match authoritative read. Wrong behavior: Late response or helper-only fence hides wrong DOM. Nearest control: Current selection response renders expected learner.

## CT-R13 — Identity and legacy regression preservation

Parent: CM11, CM16. Consumer: RC13. Tasks: R040 → R041 → R042. Profile: API_DB+BROWSER.

- **RM13.idempotency_migration**: Migration033 plus A/B same-key HTTP path and replay preserve separate ownership and no duplicate intents. Wrong behavior: Query fixed but unique constraint remains tenant-only. Nearest control: Same student same payload replay identical.

- **RM13.explicit_snapshot**: Non-null submitted concept stays fixed through live edit in learner/class/history/export views. Wrong behavior: Live concept recategorizes explicit snapshot. Nearest control: New submission intentionally binds new concept.

- **RM13.legacy_empty**: Absent/null legacy snapshot is explicitly LEGACY_UNBOUND/live-fallback policy; not falsely described as pinned history. Wrong behavior: COALESCE fallback claimed historical identity. Nearest control: Existing W5 fallback controls remain valid under documented scope.

- **RM13.divergent_consumers**: Different SQL/helper/report admission predicates fail exact identity/tick comparison. Wrong behavior: Only aggregate service checked. Nearest control: All sibling views agree at same watermark.

## CT-R14 — Exhaustive inherited proof-depth audit

Parent: CM01, CM03, CM04, CM19, CM20, CM21, CM22, CM24, CM27, CM34. Consumer: RC14. Tasks: R043 → R044 → R045. Profile: ALL_DECLARED_PROFILES.

- **RM14.inventory**: Every parent34/203 child and inherited004/E route has profile and fresh adequate evidence or named unresolved gap. Wrong behavior: Sample five obligations and declare all complete. Nearest control: All current catalog children classified exactly once.

- **RM14.runtime**: CM03 uses real1000 attempts/path plus actual clause/criteria/concurrency/cold-start inventory and finite costs. Wrong behavior: Two-attempt helper control closes benchmark. Nearest control: Valid controlled actual workload meets frozen budget.

- **RM14.model_transport**: Model inference and simulator/vendor adapter execute actual permitted paths; fixture authorization booleans are not external authority. Wrong behavior: Hardcoded mocked predictions/receipt qualify runtime. Nearest control: Local original synthetic execution remains properly labeled.

- **RM14.ops**: Real process/restore/deletion/alert delivery and end-to-end AI timing retain failed/retry effort. Wrong behavior: Dictionary delivered:true or synthetic time values close operations. Nearest control: Healthy process/control records reconcile.

- **RM14.escapes**: Any newly found sibling gap is added with E/I/V mapping before final selected set freezes. Wrong behavior: Scope silently shrinks to passing cases. Nearest control: Already adequate child retains justified reusable fixture design but receives fresh run.

## CT-R15 — Scope-separated qualifier and external adapters

Parent: CM25, CM28, CM29, CM30, CM31, CM32, CM33, CM34. Consumer: RC15. Tasks: R046 → R047 → R048. Profile: CLI+SEMANTIC_VALIDATION.

- **RM15.local**: LOCAL excludes actual comparator/human dependencies but requires all real local profiles; component evidence cannot promote. Wrong behavior: Local pass requires real teachers or accepts missing browser. Nearest control: Complete local synthetic runtime alone can qualify LOCAL.

- **RM15.selector_consistency**: Single-obligation and scope modes use same requested evidence level; denied external prerequisite never counts executed/evidenced. Wrong behavior: --obligation CM28 produces school acceptance from synthetic fixture. Nearest control: Explicit COMPONENT test remains permitted with narrow label.

- **RM15.external_missing**: No genuine comparator/A1–A6 input yields BLOCKED_EXTERNAL, distinct from completed AI preparation. Wrong behavior: Fabricated signature/receipt fills external blocker. Nearest control: Actual supplied adapter input is delegated to existing verifier.

- **RM15.external_rejected**: Expired/wrong-purpose/caller-declared authenticity without trusted binding rejects; genuine valid test fixture exercises decision only. Wrong behavior: Always block forever or trust boolean authenticity. Nearest control: Structurally valid authorized-fixture decision remains TEST_ONLY.

- **RM15.catalog_duplicates**: Duplicate/missing parent or child and catalog subset reject INVENTORY_MISMATCH; no set-based omission. Wrong behavior: Subset dictionary declares scope complete. Nearest control: Exact independent catalog inventory reconciles.

## CT-R16 — Frozen final run and independent challenge

Parent: CM34. Consumer: RC16. Tasks: R049 → R050 → R051. Profile: ALL_DECLARED_PROFILES.

- **RM16.exact_sets**: Selected/executed/evidenced children/profiles/source hashes equal complete required inventory; external placeholders not executed. Wrong behavior: Pass counts alone qualify release. Nearest control: Every required current local record validates.

- **RM16.challenge**: Independent process reruns negative/control and cross-checks raw DB/browser/artifacts with actual manifest. Wrong behavior: Fixed verifier name proves independence. Nearest control: Separate retained challenge result corroborates intended scope.

- **RM16.stop_restore**: Disable new dispatch/restore prior approved/manual path; historical records preserved; source change forces new run. Wrong behavior: Rollback deletes evidence or stale run reused. Nearest control: Unchanged control runtime remains available.

- **RM16.ledger_final**: Only task-specific verified work closes; unresolved integration/external tasks stay open and next action visible. Wrong behavior: All108 checked based on component receipts. Nearest control: Reconciled LOCAL status includes explicit external blockers.
