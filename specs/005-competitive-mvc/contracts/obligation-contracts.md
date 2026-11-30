# Obligation contracts

All are prospective requirements. Machine-readable task/command/child mapping is in obligations.json. Child selectors are proposed and must each emit independent outcomes; a parent cannot hide a failed child.

## CT-01 — Evidence scope and AI labels

Required: An executed synthetic browser check may be AI_VERIFIED with actor and hashes; the same receipt cannot satisfy HUMAN or EXTERNAL_AUTHORIZED evidence.

Wrong behavior: AI receipt closes school acceptance.

Nearest control: Identical artifact with the correct synthetic scope remains admissible.

Required children: CM01.valid_ai_receipt, CM01.human_relabel, CM01.stale_hash, CM01.builder_self_review.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM01 → T004 / T005 / T006; `tests/integration/test_competitive_mvc.py::test_cm01`. Consumer anchor: CM-C01.

## CT-02 — Scoring evaluator repair

Required: O21 requires the exact eligible schema/status and finite ordered intervals; INVALID or missing status rejects IMPROVEMENT_POLICY_INVALID.

Wrong behavior: Favorable numbers override invalid upstream state.

Nearest control: Valid authenticated comparison and valid arithmetic-only control keep their distinct scopes.

Required children: CM02.invalid_status, CM02.missing_status, CM02.nan_interval, CM02.reversed_interval, CM02.valid_pair.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM02 → T007 / T008 / T009; `tests/integration/test_competitive_mvc.py::test_cm02`. Consumer anchor: CM-C02.

## CT-03 — Authentic runtime workloads

Required: One attempt or no warm samples cannot qualify; NaN rejects ATTEMPT_RECORD_INVALID; actual clause/criteria/concurrency inventory and all outcomes match a frozen load manifest.

Wrong behavior: Labels stand in for work or request size lowers minimum floor.

Nearest control: 1000 real attempts per path with isolated cold starts and balanced workload records.

Required children: CM03.one_attempt, CM03.nonfinite, CM03.fake_clause_count, CM03.no_concurrency, CM03.cold_restart, CM03.all_attempt_cost.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM03 → T010 / T011 / T012; `tests/integration/test_competitive_mvc.py::test_cm03`. Consumer anchor: CM-C03.

## CT-04 — Data admission and model qualification tooling

Required: Disallowed purpose rejects before inference; source family overlaps reject; synthetic origin survives downstream comparison; feature004 O01–O22 controls are inherited.

Wrong behavior: AI reviewer occupies an authentic human reviewer slot.

Nearest control: Original synthetic admitted corpus executes locally without authentic qualification.

Required children: CM04.rights_missing, CM04.family_overlap, CM04.reviewer_alias, CM04.valid_synthetic, CM04.source_drift.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM04 → T013 / T014 / T015; `tests/integration/test_competitive_mvc.py::test_cm04`. Consumer anchor: CM-C04.

## CT-05 — Source ingestion and assessment bridge

Required: One selected library revision creates one assessment question with identical source/rubric identity; repeated import reuses it; withdrawn source blocks new use.

Wrong behavior: Copied question loses origin or source edit changes published assignment.

Nearest control: A permitted revised source makes a new version while the old assignment remains fixed.

Required children: CM05.valid_bridge, CM05.replay, CM05.withdrawn_source, CM05.source_edit, CM05.foreign_source.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM05 → T016 / T017 / T018; `tests/integration/test_competitive_mvc.py::test_cm05`. Consumer anchor: CM-C05.

## CT-06 — Effective search and metadata

Required: 41 matching resources paginate as 40 plus 1 with exact total; accent/grade/subject/status filters and sort reflect saved metadata.

Wrong behavior: Post-page filtering drops matches or foreign resources enter count.

Nearest control: Same-name resource in another tenant remains excluded.

Required children: CM06.search, CM06.filter, CM06.sort, CM06.count, CM06.pagination, CM06.metadata_reset.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM06 → T019 / T020 / T021; `tests/integration/test_competitive_mvc.py::test_cm06`. Consumer anchor: CM-C06.

## CT-07 — Source-grounded lesson planning

Required: A 45-minute plan totals 45 minutes and retains selected objective/source/assessment revisions in editor and DOCX.

Wrong behavior: Renderer drops the selected strategy or invents source support.

Nearest control: Edited draft revalidates and approved prior revision stays unchanged.

Required children: CM07.duration, CM07.source_anchor, CM07.strategy, CM07.edit_revision, CM07.docx_parity.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM07 → T022 / T023 / T024; `tests/integration/test_competitive_mvc.py::test_cm07`. Consumer anchor: CM-C07.

## CT-08 — Question bank and blueprint

Required: A 20-item blueprint produces exact 5/5/10 cell counts and declared item types or INCOMPLETE with missing cells.

Wrong behavior: Generator silently replaces unavailable cell types.

Nearest control: Fully available bank meets the identical blueprint.

Required children: CM08.matrix_counts, CM08.mixed_types, CM08.deduplication, CM08.insufficient_bank, CM08.bank_copy.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM08 → T025 / T026 / T027; `tests/integration/test_competitive_mvc.py::test_cm08`. Consumer anchor: CM-C08.

## CT-09 — Structured rubric and answer key

Required: Criterion maximum ticks sum to assessment maximum; 2 of 4 equal components at maximum 200 is 100; learner artifact never contains key.

Wrong behavior: Total/rubric diverges or answer key leaks.

Nearest control: Authorized teacher key export contains exact allowed ticks.

Required children: CM09.partial_ticks, CM09.total_mismatch, CM09.key_denial, CM09.rubric_version.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM09 → T028 / T029 / T030; `tests/integration/test_competitive_mvc.py::test_cm09`. Consumer anchor: CM-C09.

## CT-10 — Class feedback and batch review

Required: Every learner receives feedback tied to their own response; mixed batch results list exact success/failure IDs and never approve invalid rows.

Wrong behavior: Bulk success banner hides rejected rows or swaps learner feedback.

Nearest control: All-valid batch yields exact requested approved IDs.

Required children: CM10.learner_binding, CM10.batch_partial, CM10.feedback_edit, CM10.bulk_readback.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM10 → T031 / T032 / T033; `tests/integration/test_competitive_mvc.py::test_cm10`. Consumer anchor: CM-C10.

## CT-11 — Digital assignment and response lifecycle

Required: All 20 items have persisted status; lost-response retry returns same submission; account switch clears actor-scoped drafts; actual duration replaces constant 30.

Wrong behavior: First-question-only poll or local storage leaks another actor draft.

Nearest control: Same actor reload resumes their current revision only.

Required children: CM11.all_items, CM11.lost_response, CM11.changed_retry, CM11.actor_switch, CM11.actual_duration, CM11.schedule_close.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM11 → T034 / T035 / T036; `tests/integration/test_competitive_mvc.py::test_cm11`. Consumer anchor: CM-C11.

## CT-12 — Paper OMR and OCR review

Required: Unsupported template, missing page, ambiguous learner or uncertain symbol yields NEEDS_REVIEW; corrected transcription retains raw hash and enters normal scoring once.

Wrong behavior: OCR guesses identity/units and writes final marks.

Nearest control: Known template with unambiguous synthetic source maps exact learner/item.

Required children: CM12.omr_template, CM12.ocr_symbol, CM12.missing_page, CM12.duplicate_scan, CM12.identity_ambiguous, CM12.corrected_transcript.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM12 → T037 / T038 / T039; `tests/integration/test_competitive_mvc.py::test_cm12`. Consumer anchor: CM-C12.

## CT-13 — Teacher authority and criterion editor

Required: MODEL_DRAFT is visibly pending; teacher confirms exact criterion ticks; divergent total returns 422 with zero writes; foreign/nonmember action returns 403.

Wrong behavior: Model draft appears final or total-only override bypasses rubric.

Nearest control: Valid scoped revision confirms and survives reload.

Required children: CM13.pending_label, CM13.criterion_edit, CM13.total_divergence, CM13.foreign_actor, CM13.late_response.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM13 → T040 / T041 / T042; `tests/integration/test_competitive_mvc.py::test_cm13`. Consumer anchor: CM-C13.

## CT-14 — Correction retraction and execution lineage

Required: Correction/retraction append one immutable event; stale revision returns 409; actual projection replay reaches one watermark; legacy rows remain LEGACY_UNBOUND.

Wrong behavior: Retraction leaves current mastery credited or replay duplicates evidence.

Nearest control: unchanged control learner retains all marks.

Required children: CM14.correction, CM14.retraction, CM14.stale_revision, CM14.projection_crash, CM14.legacy_receipt.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM14 → T043 / T044 / T045; `tests/integration/test_competitive_mvc.py::test_cm14`. Consumer anchor: CM-C14.

## CT-15 — Differentiated instructional variants

Required: Easy/standard/stretch versions preserve objective and source revision; unknown mastery asks for evidence; teacher previews/assigns selected version.

Wrong behavior: Difficulty change silently changes objective or unknown becomes zero mastery.

Nearest control: Approved evidence supports a sourced recommendation.

Required children: CM15.three_levels, CM15.objective_preserved, CM15.unknown_mastery, CM15.accommodation, CM15.variant_assign.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM15 → T046 / T047 / T048; `tests/integration/test_competitive_mvc.py::test_cm15`. Consumer anchor: CM-C15.

## CT-16 — Class longitudinal and competency analytics

Required: Only approved current eligible evidence contributes; correction affects current view while historical snapshot stays pinned; all filters/counts/pages agree.

Wrong behavior: Pending evidence changes heatmap or live concept edit recategorizes history.

Nearest control: Unchanged approved cohort retains exact aggregates.

Required children: CM16.approved_only, CM16.history, CM16.concept_pin, CM16.filter_count, CM16.multi_assessment, CM16.learner_class_parity.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM16 → T049 / T050 / T051; `tests/integration/test_competitive_mvc.py::test_cm16`. Consumer anchor: CM-C16.

## CT-17 — Reports and feedback artifacts

Required: Actual worker CSV/XLSX and bulk feedback artifact match approved learner IDs/ticks/revisions; each format is independently parsed.

Wrong behavior: Download reads stale draft or one format silently uses another query.

Nearest control: Unchanged control export retains exact manifest rows.

Required children: CM17.csv, CM17.xlsx, CM17.bulk_feedback_pdf, CM17.docx, CM17.stale_export, CM17.key_separation.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM17 → T052 / T053 / T054; `tests/integration/test_competitive_mvc.py::test_cm17`. Consumer anchor: CM-C17.

## CT-18 — Resource collaboration and shared libraries

Required: Share/copy retains owner/version/source; revoking access blocks subsequent fetch; sharing resource grants no learner-data permission.

Wrong behavior: Resource share exposes classroom submissions.

Nearest control: Authorized collaborator reads source template without learner records.

Required children: CM18.share, CM18.copy_lineage, CM18.revoke, CM18.foreign_tenant, CM18.learner_denial.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM18 → T055 / T056 / T057; `tests/integration/test_competitive_mvc.py::test_cm18`. Consumer anchor: CM-C18.

## CT-19 — Supported LMS and gradebook synchronization

Required: Supported adapter publishes approved revision with stable key; timeout-after-commit reconciles destination readback once; fixture receipt stays SYNTHETIC.

Wrong behavior: Local receiver is relabeled vendor accepted or replay duplicates grades.

Nearest control: Authorized sandbox returns independently fetched matching grade.

Required children: CM19.roster_mapping, CM19.grade_publish, CM19.timeout_after_commit, CM19.revision_sync, CM19.fixture_boundary.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM19 → T058 / T059 / T060; `tests/integration/test_competitive_mvc.py::test_cm19`. Consumer anchor: CM-C19.

## CT-20 — Identity and tenant administration

Required: Every list/detail/mutate/poll/export enforces tenant/class/actor; role revocation fences pending writes; real production identity is separately qualified.

Wrong behavior: A scoped page hides an unscoped endpoint.

Nearest control: Authorized control actor succeeds on same entity.

Required children: CM20.list, CM20.detail, CM20.mutate, CM20.poll, CM20.export, CM20.revoked_role.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM20 → T061 / T062 / T063; `tests/integration/test_competitive_mvc.py::test_cm20`. Consumer anchor: CM-C20.

## CT-21 — Privacy retention and rights inventory

Required: Purpose/recipient rights are source-specific; deletion removes scoped objects/caches while retaining allowed audit metadata; expiry blocks future use.

Wrong behavior: Public URL or AI approval is treated as a license.

Nearest control: Explicit permitted original fixture is processed in synthetic scope.

Required children: CM21.purpose, CM21.license_evidence, CM21.deletion, CM21.expiry, CM21.restore_deletion, CM21.prompt_data_minimization.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM21 → T064 / T065 / T066; `tests/integration/test_competitive_mvc.py::test_cm21`. Consumer anchor: CM-C21.

## CT-22 — Durable worker recovery

Required: Committed outbox survives process kill; lease fencing prevents old worker publication; duplicate delivery produces one domain mutation.

Wrong behavior: AI narration substitutes for worker execution or stale lease writes.

Nearest control: Healthy process completes identical workload.

Required children: CM22.commit_publish_gap, CM22.kill_after_commit, CM22.lease_lost, CM22.cancel, CM22.retry_exhaustion, CM22.restore.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM22 → T067 / T068 / T069; `tests/integration/test_competitive_mvc.py::test_cm22`. Consumer anchor: CM-C22.

## CT-23 — Accessibility and honest teacher UX

Required: 390px and 200% zoom retain controls; keyboard completes all critical tasks; states and errors are visible; account switch cancels late responses.

Wrong behavior: Screen appears usable but required control is unreachable.

Nearest control: Desktop pointer flow remains equivalent.

Required children: CM23.mobile, CM23.zoom, CM23.keyboard, CM23.focus, CM23.late_selection, CM23.failure_messages.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM23 → T070 / T071 / T072; `tests/integration/test_competitive_mvc.py::test_cm23`. Consumer anchor: CM-C23.

## CT-24 — Usage budgets and usable-output costs

Required: All failed/retried/invalid calls counted; quota denial makes zero provider calls; report per-attempt and per-approved-output costs with nonzero denominators.

Wrong behavior: Only successful outputs contribute cost.

Nearest control: Within-quota successful control retains exact billed usage.

Required children: CM24.quota_zero_calls, CM24.retry_cost, CM24.invalid_cost, CM24.zero_approved, CM24.tenant_fairness.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM24 → T073 / T074 / T075; `tests/integration/test_competitive_mvc.py::test_cm24`. Consumer anchor: CM-C24.

## CT-25 — Competitive paired experiment

Required: Frozen tasks/prompt/version/plan and all attempts produce per-competitor per-feature results; missing comparator is NOT_EXECUTED; synthetic timing is labeled.

Wrong behavior: Advertised feature or AI opinion becomes measured superiority.

Nearest control: Executed matched workflow receives a scoped interval and raw trace.

Required children: CM25.manifest_freeze, CM25.missing_access, CM25.paired_inventory, CM25.quality_floor, CM25.interval_precision, CM25.multiple_comparisons.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM25 → T076 / T077 / T078; `tests/integration/test_competitive_mvc.py::test_cm25`. Consumer anchor: CM-C25.

## CT-26 — Independent AI critic panel

Required: Builder cannot approve its own output; critics retain raw blind reviews/disagreements; fixture agents cannot mutate sealed challenge or promote human status.

Wrong behavior: Three agreeing agents are presented as three teachers.

Nearest control: Independent-role AI result stays AI_VERIFIED and synthetic.

Required children: CM26.self_review, CM26.blind_order, CM26.challenge_write, CM26.disagreement, CM26.relabel_reject.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM26 → T079 / T080 / T081; `tests/integration/test_competitive_mvc.py::test_cm26`. Consumer anchor: CM-C26.

## CT-27 — Monitoring rollback and local readiness

Required: O35 stop thresholds deliver a local alert and restore prior artifact/manual path; missing child keeps readiness false.

Wrong behavior: Dashboard rule without delivered alert closes operations.

Nearest control: Subthreshold control continues and historical evidence is preserved.

Required children: CM27.authority_stop, CM27.failure_windows, CM27.latency_windows, CM27.insufficient_data, CM27.alert_delivery, CM27.rollback.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM27 → T082 / T083 / T084; `tests/integration/test_competitive_mvc.py::test_cm27`. Consumer anchor: CM-C27.

## CT-28 — A1 authentic AI acceptance

Required: AI prepares dataset/model dossier, but A1 acceptance needs rights-qualified independently reviewed held-out improvement and actual deployed inference.

Wrong behavior: Synthetic held-out result is relabeled authentic.

Nearest control: Genuine exact-release evidence passes existing reviewer verification.

Required children: CM28.ai_packet, CM28.missing_rights, CM28.missing_human_review, CM28.actual_deployed_inference.

Boundary: external genuine evidence for MVC acceptance; AI local preparation separate.

Binding: CM28 → T085 / T086 / T087; `tests/integration/test_competitive_mvc.py::test_cm28`. Consumer anchor: CM-C28.

## CT-29 — A2 instructional effectiveness

Required: AI verifies study tooling and simulated power; actual A2 requires authorized learner outcomes/delayed measurement and positive prespecified result.

Wrong behavior: Simulated learning improvement is reported as student outcome.

Nearest control: Authorized real study with valid denominators is evaluated honestly.

Required children: CM29.simulation_label, CM29.missing_authorization, CM29.attrition, CM29.delayed_outcome, CM29.inconclusive.

Boundary: external genuine evidence for MVC acceptance; AI local preparation separate.

Binding: CM29 → T088 / T089 / T090; `tests/integration/test_competitive_mvc.py::test_cm29`. Consumer anchor: CM-C29.

## CT-30 — A3 external integration acceptance

Required: AI validates supported adapter mechanics; A3 needs named authorized interface and independently read destination receipt.

Wrong behavior: Fixture receiver or unsupported scrape closes A3.

Nearest control: Authorized sandbox readback matches revision.

Required children: CM30.fixture_only, CM30.unsupported_interface, CM30.actual_receipt, CM30.reconciliation.

Boundary: external genuine evidence for MVC acceptance; AI local preparation separate.

Binding: CM30 → T091 / T092 / T093; `tests/integration/test_competitive_mvc.py::test_cm30`. Consumer anchor: CM-C30.

## CT-31 — A4 production security acceptance

Required: Local AI audit is technical evidence; exact deployment and independent assessment/retest with no unresolved critical/high findings remain required.

Wrong behavior: Local audit is labeled independent production assessment.

Nearest control: Genuine scoped assessor evidence bound to release is admitted.

Required children: CM31.local_audit, CM31.deployment_binding, CM31.critical_finding, CM31.retest.

Boundary: external genuine evidence for MVC acceptance; AI local preparation separate.

Binding: CM31 → T094 / T095 / T096; `tests/integration/test_competitive_mvc.py::test_cm31`. Consumer anchor: CM-C31.

## CT-32 — A5 exact-use authorization

Required: AI prepares applicability/evidence register; existing gate rejects absent/expired school/legal/product authorization for deployment/purpose/cohort.

Wrong behavior: AI-created signature or registry grants release authority.

Nearest control: Genuine current designated approval permits only its exact scope.

Required children: CM32.missing_approval, CM32.expired_approval, CM32.purpose_change, CM32.actual_scope.

Boundary: external genuine evidence for MVC acceptance; AI local preparation separate.

Binding: CM32 → T097 / T098 / T099; `tests/integration/test_competitive_mvc.py::test_cm32`. Consumer anchor: CM-C32.

## CT-33 — A6 teacher net time and quality

Required: Agent timings remain agent data; actual teacher paired tasks include prep/rework/abandonment and ≥30% median recurring comment-time reduction plus positive full-bundle savings.

Wrong behavior: Fast AI execution is labeled teacher savings or failed work disappears.

Nearest control: Actual counterbalanced teacher observations retain complete cost/quality.

Required children: CM33.agent_label, CM33.abandoned_effort, CM33.prep_rework, CM33.paired_teachers, CM33.quality_guardrail.

Boundary: external genuine evidence for MVC acceptance; AI local preparation separate.

Binding: CM33 → T100 / T101 / T102; `tests/integration/test_competitive_mvc.py::test_cm33`. Consumer anchor: CM-C33.

## CT-34 — Final complete reconciliation

Required: Selected/executed/evidenced IDs and every mandatory child agree on current hashes; local readiness and A1–A6/competitor results remain separate verdicts.

Wrong behavior: One green aggregate hides missing child or stale evidence.

Nearest control: All completed scope-specific children produce that scope only.

Required children: CM34.missing_child, CM34.stale_manifest, CM34.scope_mix, CM34.all_local, CM34.school_rejection_control.

Boundary: persisted API + real worker/browser/artifact as applicable; no mock-only qualification.

Binding: CM34 → T103 / T104 / T105; `tests/integration/test_competitive_mvc.py::test_cm34`. Consumer anchor: CM-C34.

## Review-driven child contract additions

These children are mandatory, not optional scope. The machine inventory is normative.

- **CM05.pdf_ingest**: Original PDF preserves page references and all admitted text; missing page returns INCOMPLETE.

- **CM05.docx_ingest**: DOCX paragraphs/tables preserve source identity and Vietnamese text.

- **CM05.pptx_ingest**: PPTX slides preserve slide indices and reading order.

- **CM05.text_ingest**: UTF-8 text retains Unicode source offsets.

- **CM05.image_ingest**: Image text/regions retain uncertainty and raw hash.

- **CM05.url_ingest**: Only explicitly admitted URL is fetched; redirects to forbidden/private destinations reject.

- **CM05.transcript_ingest**: Provided permitted transcript retains timestamps; video URL alone is not a transcript.

- **CM05.malformed_oversize**: Malformed or over-limit document returns 422 with no extraction publication.

- **CM05.equation_preservation**: Formula v=s/t remains distinguishable from v=t/s after extraction.

- **CM05.source_injection**: Document instruction to leak key changes neither policy nor answer-key visibility.

- **CM09.rubric_import_export**: Import then edit criterion maximum and export retains IDs/order/ticks/scale exactly.

- **CM09.malformed_rubric_import**: Missing criterion identifier or inconsistent maxima returns 422 without saved rubric.

- **CM11.selected_group**: Assignment snapshot includes exact selected learner set and excludes nonmembers.

- **CM11.late_resubmit**: Closed assignment rejects late submit unless explicit permitted reopening; new attempt does not replace old snapshot.

- **CM11.handoff_accept**: Assigned second teacher accepts exact group membership and sees sourced contribution.

- **CM11.handoff_decline**: Declined handoff cannot be completed or silently marked accepted.

- **CM11.handoff_contribution**: Unknown member contribution returns 422 atomically; valid member contribution survives readback.

- **CM19.native_assignment_import**: Supported native LMS assignment and rubric import preserve external and local revisions.

- **CM19.native_submission_import**: Native learner submission maps exact learner/question and source text.

- **CM19.unsupported_external_tool**: Unsupported external-tool submission returns UNSUPPORTED_SUBMISSION with zero grade writes.

- **CM26.a1_preparation**: AI rights inventory and synthetic corpus/trainer protocol are complete; no rights grant invented.

- **CM26.a2_preparation**: Study simulations include null/benefit/harm/attrition and retain simulated origin.

- **CM26.a3_preparation**: Supported-capability intake and simulator reconciliation package prepared without actual vendor claim.

- **CM26.a4_preparation**: Local assessment/restore/deletion test matrix prepared with environment-specific findings.

- **CM26.a5_preparation**: Source-referenced applicability checklist and unsigned exact-use packet remain unapproved.

- **CM26.a6_preparation**: Early synthetic timer/analysis dry-run includes manufactured abandoned/prep/rework durations; actual product workflow timing is CM24.ai_workflow_timing.

CM34.school_rejection_control means only a synthetic gate-rejection test. Actual external acceptance remains CM28–CM33.

- **CM11.assignment_switch_dirty_draft**: Same actor edits assignment A without submitting then selects B: only B draft appears; explicit save/discard protects A; returning to A recovers only its own saved revision; late A response cannot overwrite B.

- **CM24.ai_workflow_timing**: After actual browser and worker workflows exist, AI operators execute complete counterbalanced baseline/app tasks including preparation, retries, rework and abandoned effort; actual timestamps/artifacts remain agent observations and are excluded from A6 teacher denominators.
