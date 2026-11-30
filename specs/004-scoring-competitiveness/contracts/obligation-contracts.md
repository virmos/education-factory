# Exact contract inventory

These clauses are normative, included by the interface contract; schemas enforce shape only and the named evaluators enforce semantics.

**CT-01 — mandatory_policy**

Required: Exactly deterministic/semantic/semantic_pure plus six hybrid thresholds and every required metric/tag are selected; empty, duplicate or unknown inventories exit 3 POLICY_INVALID.

Reject: Empty paths or thresholds yield success.

Nearest control: Complete unchanged policy selects all obligations.

Binding: O01; tests/integration/test_acceptance_v2.py::test_mandatory_policy; T006.

**CT-02 — trusted_policy_hashes**

Required: Approved policy anchor binds bytes of spec, thresholds, corpus manifest, evaluator and baseline references; one changed byte exits 2 INPUT_HASH_MISMATCH.

Reject: Embedded corpus digest masks an edited threshold document.

Nearest control: Original document bytes and externally supplied anchor match.

Binding: O02; tests/integration/test_acceptance_v2.py::test_trusted_policy_hashes; T009.

**CT-03 — execution_identity**

Required: Worker records actual import paths/hashes, full artifact/config digest, installed versions, mode, label and seed; wrong identity exits 2 RUN_IDENTITY_MISMATCH.

Reject: Metadata describes a different path or implementation.

Nearest control: Correct fresh process resolves only allowlisted frozen sources.

Binding: O03; tests/integration/test_execution_receipts.py::test_execution_identity; T012.

**CT-04 — result_binding**

Required: Run receipt binds pre-run manifest and result SHA; re-freezing code while retaining old output exits 2 STALE_RESULT.

Reject: New freeze makes old predictions acceptable.

Nearest control: Unchanged manifest and freshly generated output match.

Binding: O04; tests/integration/test_execution_receipts.py::test_result_binding; T015.

**CT-05 — worker_publication**

Required: Exclusive run directory, atomic terminal receipt and worker exit 0 required; crash, timeout at 1800 seconds or input drift publishes FAILED, never ACCEPTED.

Reject: A failed worker leaves an old success result admissible.

Nearest control: Clean worker publishes one complete terminal receipt.

Binding: O05; tests/integration/test_execution_receipts.py::test_worker_publication; T018.

**CT-06 — inventory_completeness**

Required: Case and criterion ID multisets equal the sealed inventory (R6 150/163); omitted, duplicate or extra record exits 2 INVENTORY_MISMATCH.

Reject: One nonempty per_case list substitutes for complete results.

Nearest control: All expected IDs occur once, independent of order.

Binding: O06; tests/integration/test_acceptance_v2.py::test_inventory_completeness; T021.

**CT-07 — metric_recomputation**

Required: Recompute exact counts and normalized errors from integer predicted/gold ticks; missing, bool, NaN or forged aggregates exit 2 METRIC_INVALID; N/A only with zero denominator.

Reject: Missing critical metrics in both runs compare equal.

Nearest control: Zero denominator is explicitly typed N/A; positive denominator has finite metric.

Binding: O07; tests/integration/test_acceptance_v2.py::test_metric_recomputation; T024.

**CT-08 — sealed_regression**

Required: Pinned R6 absolute floors hold on hybrid only; v1 strict relative/slice comparisons hold on all three paths; safety=0, authority=0, auto-approval=false; any regression exits 1 QUALITY_REJECTED.

Reject: Ablation regression or one safety failure is hidden by hybrid aggregate.

Nearest control: Pinned baseline replay satisfies every exact comparison.

Binding: O08; tests/integration/test_acceptance_v2.py::test_sealed_regression; T027.

**CT-09 — effective_configuration**

Required: Every DEFAULT_CONFIG, ordinal, tokenizer/truncation and mode option is explicit, finite and versioned; omitted bidirectional or malformed config rejects with CONFIG_INVALID before inference.

Reject: Silent defaults alter the evaluated artifact.

Nearest control: Complete explicit configuration reproduces all effective values.

Binding: O09; tests/integration/test_artifact_contract.py::test_effective_configuration; T030.

**CT-10 — artifact_lineage**

Required: Receipt resolves upstream revision, each weight transformation, data/calibration hashes and effective options; legacy receipt retained, never rewritten as newly calibrated.

Reject: A weights-only fingerprint represents a different tokenizer/calibration.

Nearest control: Same weights and same full artifact digest reload identically.

Binding: O10; tests/integration/test_artifact_contract.py::test_artifact_lineage; T033.

**CT-11 — criterion_isolation**

Required: Open two-criterion formula/unit case yields c1=100,c2=0 ticks; missing sibling gets zero; criterion and clause order leave identified results unchanged.

Reject: Correct formula loses all credit because a sibling is wrong.

Nearest control: Both correct criteria get 100 each; unchanged sibling keeps exact score.

Binding: O11; tests/integration/test_criterion_scoring.py::test_criterion_isolation; T036.

**CT-12 — contradiction_scope**

Required: Relevant unresolved support+contradiction cannot receive full credit; unrelated entity negation does not veto support; scope changes are detected on paired examples.

Reject: Selecting a clean clause discards relevant contrary evidence.

Nearest control: Supported uncontradicted answer retains full credit.

Binding: O12; tests/integration/test_criterion_scoring.py::test_contradiction_scope; T039.

**CT-13 — symbolic_and_evidence**

Required: Equivalent symbol/prose answers preserve ticks; evidence offsets index exact original Unicode text; fabricated quote or wrong span rejects proposal.

Reject: Lexical overlap or normalization fabricates supporting evidence.

Nearest control: Exact source span with equivalent formula is retained.

Binding: O13; tests/integration/test_criterion_scoring.py::test_symbolic_and_evidence; T042.

**CT-14 — partial_credit**

Required: Weighted rubric components determine allowed ticks; 2 of 4 equal components at max 200 gives 100; max 150 gives 75; no unsupported full-credit upgrade.

Reject: Entailment confidence directly becomes fraction of available marks.

Nearest control: All four independently supported components get full allowed ticks.

Binding: O14; tests/integration/test_criterion_scoring.py::test_partial_credit; T045.

**CT-15 — confidence_and_abstention**

Required: Uncalibrated confidence is explicitly diagnostic, not probability; abstained=true is distinct from predicted zero, included in coverage and all-attempt reporting.

Reject: Fixed 0.7 is presented as calibrated correctness or hard answers disappear.

Nearest control: Scored zero is counted as evaluated, not abstained.

Binding: O15; tests/integration/test_criterion_scoring.py::test_confidence_and_abstention; T048.

**CT-16 — data_provenance**

Required: Every row has source/family, origin, authentic flag and allowed use; synthetic rows cannot satisfy authentic gate; unauthorized data are rejected before scoring/training.

Reject: Machine labels count as human labels or permission.

Nearest control: Authorized synthetic diagnostic rows remain diagnostic-only.

Binding: O16; tests/integration/test_scoring_evaluation.py::test_data_provenance; T051.

**CT-17 — split_custody**

Required: No question/rubric/source-template family crosses development, calibration and confirmation; overlap check includes normalized and near-duplicate review; R6 retained as consumed regression corpus.

Reject: New strings from the same family become independent holdout.

Nearest control: Disjoint family manifests and locked access log qualify.

Binding: O17; tests/integration/test_scoring_evaluation.py::test_split_custody; T054.

**CT-18 — human_annotation**

Required: Authentic qualification requires two blind subject reviews, adjudication, agreement report and authorized source receipts; machine consensus never satisfies reviewer slots.

Reject: Single unreviewed synthetic label is accepted as gold.

Nearest control: Independent reviewer records and adjudication bind to exact rubric revision.

Binding: O18; tests/integration/test_scoring_evaluation.py::test_human_annotation; T057.

**CT-19 — statistical_protocol**

Required: Locked question-cluster bootstrap and matched pair IDs determine effect interval; missing pairs, post-result protocol or insufficient sample precision gives INCONCLUSIVE/INELIGIBLE, not superiority.

Reject: Point estimate alone becomes competitive claim.

Nearest control: Complete pairs with prespecified effect/margin and adequate precision qualify.

Binding: O19; tests/integration/test_scoring_evaluation.py::test_statistical_protocol; T060.

**CT-20 — controlled_ablations**

Required: Compare upstream vs shipped weights with same policy/data/budget, and algorithm changes with fixed weights; shared numeric/rule logic is disclosed for model-oriented ablation.

Reject: Pipeline advantage is attributed solely to trained weights.

Nearest control: One-factor experiment and full lineage permit scoped attribution.

Binding: O20; tests/integration/test_scoring_evaluation.py::test_controlled_ablations; T063.

**CT-21 — partial_improvement**

Required: Locked confirmation partial-credit normalized MAE reduction >=20% with paired 95% interval upper bound for candidate-minus-baseline <0; false-award point estimate not worse and upper delta <=0.02.

Reject: A binary F1 improvement substitutes for exact/ordinal marks.

Nearest control: Same held-out partial subset and valid denominators meet the objective.

Binding: O21; tests/integration/test_scoring_evaluation.py::test_partial_improvement; T066.

**CT-22 — performance_budget**

Required: On named hardware measure cold/warm p50/p95, memory, length/criteria scaling, 1000 scored attempts and failures; include retries/invalid output in cost.

Reject: Only successful short inputs contribute to cost/latency.

Nearest control: All attempts in locked load manifest reconcile to terminal outcomes.

Binding: O22; tests/integration/test_scoring_evaluation.py::test_performance_budget; T069.

**CT-23 — dispatch_containment**

Required: Default-off API and worker make zero semantic calls; model failure with enabled experimental path is visible manual review; never claims fallback equals hybrid quality.

Reject: UI flag alone controls scoring or fallback silently changes provenance.

Nearest control: Explicit isolated authorized model-on fixture records matching artifact.

Binding: O23; tests/integration/test_scoring_runtime.py::test_dispatch_containment; T072.

**CT-24 — proposal_persistence**

Required: Real submission persists MODEL_DRAFT, authoritative=false, requires_review=true and pending review; API/readback/browser show same criterion scores and source revision.

Reject: Benchmark-only result is used as proof of persisted proposal.

Nearest control: Valid synthetic submission plus untouched second submission survive reload.

Binding: O24; tests/integration/test_scoring_runtime.py::test_proposal_persistence; T075.

**CT-25 — teacher_authority**

Required: Approve/override require teacher scope; unconfirmed imports return 422 TEACHER_CONFIRMATION and zero authoritative writes; reject causes zero authority events.

Reject: Model proposal or false teacher_confirmed emits authority.

Nearest control: Authorized teacher confirmation emits exactly one new authority revision.

Binding: O25; tests/integration/test_scoring_runtime.py::test_teacher_authority; T078.

**CT-26 — correction_replay**

Required: Correction and retraction append immutable revisions with expected-revision checks; projection crash recovers to new watermark; retraction removes authority from mastery/aggregate after reload; replay emits no duplicate event.

Reject: Historical grade is overwritten or repeated correction duplicates effects.

Nearest control: Independent student and prior audit revision remain unchanged.

Binding: O26; tests/integration/test_scoring_runtime.py::test_correction_replay; T081.

**CT-27 — identity_context**

Required: Foreign tenant and same-tenant nonmember receive 403 on class-scoped mutations; late response for old selection cannot replace new student/rubric view.

Reject: Opaque IDs or client context select an unauthorized/stale proposal.

Nearest control: Scoped teacher sees selected submission and new selection remains visible.

Binding: O27; tests/integration/test_scoring_runtime.py::test_identity_context; T084.

**CT-28 — consumer_projection**

Required: Student feedback, teacher review and class diagnostics use approved revision only for authoritative mastery; pending proposal cannot alter aggregate; filtering/page boundary preserve scoped IDs.

Reject: Detail correct but student/aggregate consumer uses stale or draft score.

Nearest control: Teacher approval updates only selected learner and class watermark.

Binding: O28; tests/integration/test_scoring_runtime.py::test_consumer_projection; T087.

**CT-29 — export_consistency**

Required: Complete score-export inventory has either real worker-backed parsed CSV/XLSX proof for connected consumers or digest-bound owner-approved traced exclusion for imported-result-only consumers; linked exports match approved revision/ticks and exclude pending drafts.

Reject: HTTP 200 or task ID substitutes for parsed worker artifact.

Nearest control: Unchanged approved control row appears with exact values in both formats.

Binding: O29; tests/integration/test_scoring_runtime.py::test_export_consistency; T090.

**CT-30 — authoritative_tick_agreement**

Required: Teacher changes require total_ticks=sum(confirmed criterion ticks), total_score=total_ticks/tick_scale using Decimal and matching scale; total-only divergence rejects 422 REVIEW_VALUE without writes; custom tick regimes round-trip.

Reject: Changed total is combined with old criterion points or proposal ticks in authority event.

Nearest control: Criterion edits totaling the submitted total emit matching event ticks.

Binding: O30; tests/integration/test_scoring_runtime.py::test_authoritative_tick_agreement; T093.

**CT-31 — student_draft_label**

Required: Pending model output is labeled as a proposal awaiting teacher review; approved and retracted states are visually distinct after reload; pending never appears as final grade.

Reject: Generic score label presents an unapproved proposal as authoritative.

Nearest control: Approved score displays confirmed status and matching revision.

Binding: O31; tests/integration/test_scoring_runtime.py::test_student_draft_label; T096.

**CT-32 — projection_admission_parity**

Required: Mastery and class aggregate share approved/nonfallback/nonsuspicious admission and submission-pinned concept identity; live question edits cannot recategorize historical evidence.

Reject: Aggregate includes data excluded from mastery or follows edited live concept.

Nearest control: Eligible approved evidence affects both consumers consistently.

Binding: O32; tests/integration/test_scoring_runtime.py::test_projection_admission_parity; T099.

**CT-33 — persisted_execution_receipt**

Required: Evaluation pins full artifact/policy/input digest and execution receipt; model/config switch after submission cannot be misreported as the prior evaluated artifact; API lineage identifies actual execution.

Reject: Only MODEL_DRAFT text is persisted while actual model identity is lost.

Nearest control: Unchanged artifact and pinned input reproduce the recorded receipt.

Binding: O33; tests/integration/test_scoring_runtime.py::test_persisted_execution_receipt; T102.

**CT-34 — release_decision**

Required: Offline, application and serving verdicts are separate; absent authentic/authorization/owner evidence yields BLOCKED and exit 4, never enables flags.

Reject: Offline pass authorizes a pilot or deployment.

Nearest control: Complete separately authorized scope can produce eligible release dossier.

Binding: O34; tests/integration/test_scoring_release.py::test_release_decision; T105.

**CT-35 — monitor_and_rollback**

Required: Independent monitor cases: any unauthorized authority event stops; >1% failures or p95>2x SLO in two >=100-attempt windows pauses; false-award>5%/200 suspends; abstention drift>10pp/200 alerts; insufficient samples are INSUFFICIENT_DATA; prior artifact/manual rollback is verified.

Reject: Alert exists without routing or rollback leaves changed config active.

Nearest control: Subthreshold windows do not pause; manual route produces no model authority.

Binding: O35; tests/integration/test_scoring_release.py::test_monitor_and_rollback; T108.

**CT-36 — final_reconciliation**

Required: Selected/executed/evidenced obligation ID sets are equal, no skipped/missing children; input drift invalidates affected verdict; unresolved two known failures block technical qualification.

Reject: Task checkbox or prior count substitutes for current evidence.

Nearest control: All receipt digests and child outcomes reconcile under one frozen release manifest.

Binding: O36; tests/integration/test_scoring_release.py::test_final_reconciliation; T111.
