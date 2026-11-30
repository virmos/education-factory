# Next implementation plan: custody and annotation audit

Date: 2026-09-12. Scope: O16–O18 / T049–T057. State: Draft; actionable local audit, with authentic qualification blocked on external evidence. Branch observed: `master`. This is an additive Spec Kit planning revision, not product implementation or a new qualification receipt.

## Outcome and review decision

The next contributor must prove that the exact data used for scoring, training and comparison were admitted for that use, remain isolated across splits, and carry independently authorized annotation evidence where authentic qualification is requested. O19 remains IMPLEMENTED_UNQUALIFIED. Preserve its authenticated worker-to-statistics chain and exact-reason tests; do not reopen normalization as missing work.

Review evidence is in `evidence/codex-o16-o18-plan-20260912/`. The supplied gauntlet results are historical evidence for their recorded manifests. This review found the following concrete next-work priorities:

| Priority / finding | Fresh evidence and limit | Required response |
|---|---|---|
| P1: O18 author/authority separation is incomplete | `review-counterexample.json`: helper returned no errors for a row authored by reviewer `a`, whose registry entry had `active=false` and `independent=false`. The unchanged annotation test completed. This is helper-level reproduction, not authentic qualification. | T055 adds separate author, inactive and non-independent rejection cases; T056 enforces independently bound authority; T057 proves the file-backed consumer. |
| P1: O16 scoring trainer handoff lacks the v2 admission path | `scripts/train_scoring_model.py::main` reads train/dev/test JSONL directly; source inspection found no `execute_admitted_scoring_data` call. `ml/train.py` and `ml/train_embedding.py` have a different existing admission system. No unauthorized training was executed in this review. | T049 traces and reproduces each applicable consumer before model loading; T050 joins the contracts without weakening legacy controls. |
| P1: O17 family identity rests on supplied labels | `validate_split_custody` compares supplied family strings and normalized question similarity; source admission binds content, but does not establish independently controlled family identity. Renamed/repackaged same-family examples remain a required challenge, not a reproduced closure claim. | T052 establishes a source-derived family counterexample; T053 binds canonical source/family provenance and use-time split receipts. |
| P2: rejection specificity is weaker than O19 | O16 and O18 mutation loops still use nonempty-error assertions. An unrelated rejection can satisfy them. O17 has some exact reasons, but its review mutations remain broad. | Assert exact reason, exit code, affected identity, forbidden side effects and nearest control for every mandatory case. Retain mutation-test evidence. |
| P2: continuation documents are inconsistent | `.agent/rules/specify-rules.md`, quickstart, research, consumer/data-model notes and the task status table still describe pre-O19 state. | Synchronize active guidance; preserve historical checkpoint paragraphs as dated history. Any changed protected document makes earlier adapter evidence historical. |

## Technical context and scope boundaries

Use the current Python 3.12 virtual environment, pytest and existing strict JSON/path/hash/atomic-publication utilities. File-backed offline CLIs are the immediate consumers. No new database, service, network provider or cryptography package is justified by this plan. Source registries, annotation records, split receipts and custody events are immutable inputs or outputs under owned directories. External trust must be anchored outside candidate write scope; a local hash proves binding, not who authorized it.

Preserve all dirty/untracked work and R6 bytes, outputs and consumed status. Reproduce repackaging with new open fixtures; never print or train on R6 item text. No model fitting is needed to reproduce pre-admission rejection. Positive training proof should use a bounded local synthetic run through the actual trainer after admission is integrated. Parent003 permits local synthetic work; authentic collection, reviewer appointment, rights grants, paid execution and serving are separate dependencies.

Work order: startup and consumer inventory → O16 E/I/V → O17 E/I/V → O18 E/I/V → O19 regression and receipt reconciliation. Fixture design may be prepared earlier, but shared files and receipt-generating execution are serialized. O20–O22 follow this audit; O23–O36 and final gates remain in the main handoff.

## Spec Kit phases and constitution check

Phase 0 uses current source inspection and the findings above. Companion `consumer-research.md` and `research.md` retain the full feature inventory. Phase 1 extends the existing data model and contracts with the receipt semantics below; no replacement feature or task renumbering is needed. Phase 2 uses the existing nine E/I/V tasks. Helper scripts and extensions.yml are absent; `.specify/feature.json` selects feature004 and context is synchronized manually.

| Laws | Application to this audit |
|---|---|
| 1–3: outcomes, consumers, exact assertions | Observable CLI decisions, exact input/result identities, reason codes, agreement numerators/denominators and zero forbidden work. |
| 4–5: real sources and transformations | Start from raw fixture files; trace registry → admitted rows → selected split → actual scoring/training operation → published receipt. In-memory helper tests supplement this chain. |
| 6–7: ownership and negative controls | External authority, author/reviewer separation, custody access and each one-field mutation paired with an otherwise identical permitted control. |
| 8–9: execution and consumer closure | Every applicable training/scoring consumer is enumerated. Offline scope does not close student/teacher UI or projection/export obligations C23–C33. |
| 10–11: escape replay and enforcement | Preserve the O19 authentication-neuter rejection; create targeted admission/split/annotation mutants and bind every required assertion to the dispatcher. |

Pre-design and post-design assessment: planned mappings cover this bounded scope; demonstrated enforcement is incomplete. G0 only validates authoring. No constitutional exception or runtime acceptance is asserted. Missing external authority blocks the authentic claim, while mechanical implementation can proceed.

## Consumer and data contracts to establish before changes

| Consumer / owner role | Inputs and handoff | Required use-time proof |
|---|---|---|
| C16 evaluation / evaluation lead | `build_scoring_evaluation.py --check provenance`, then `run_admitted_scoring.py` | Selected content equals admitted snapshots; purpose denial precedes scorer import/inference; input drift prevents publication. |
| C16 model fitting / ML maintainer | `scripts/train_scoring_model.py`; inspect `ml/train.py` and `ml/train_embedding.py` legacy admission | Record exact source-to-training pair transformation, split mapping and calibration/test uses. No tokenizer/model load, optimizer step or artifact publication before required admission. |
| C17 split builder and paired runner / evaluation lead | `build_scoring_evaluation.py --check splits`, comparison lock and worker corpus | Split/family/source identity and access-log digest persist into lock and executed corpus. A provenance-only receipt cannot substitute for split admission. |
| C18 annotation and qualified comparison / evaluation lead, external operator for authority | `--check annotation --annotations --reviewers`; source registry and eventual qualification consumer | Original two ratings, separate adjudication and agreement counts remain bound to exact admitted rows/rubrics; candidate-supplied flags/timestamps cannot establish trust. |
| C19 regression / harness maintainer | `statistical_protocol` consumes v3 lock, claim, pair, anchor and family manifest | Valid synthetic pair is authenticated and INCONCLUSIVE/INSUFFICIENT_SAMPLE; invalid custody/source bindings are INELIGIBLE for their exact reason. |

Record every reachable entrypoint, its accepted dataset format, purpose, provenance origin, relevant split and actual publication sink. An exclusion needs a source trace and rationale; do not infer that retrieval training is the same schema as scoring training. Preserve existing train/dev versus development/calibration terminology through an explicit versioned mapping.

Planned receipt additions must bind: schema version; purpose and requested qualification scope; row/source content digests; source-registry revision/digest and independently supplied authority reference; exact row inventory; canonical question/rubric/template family identities; split/admission and access-log digests; annotation/reviewer registry and rubric digests; pre-use and final input manifests. Define exact schema and new reason constants alongside tests before implementation. New codes below are proposed, not existing CLI promises.

Missing external evidence should yield BLOCKED/4; malformed schema INVALID/3; contradictory, stale or tampered evidence REJECTED/2. Preserve existing precedence 3 → 2 → 4 for these data checks. `authentic_qualified=false` and `serving_authorized=false` remain explicit in synthetic controls. Never upgrade old receipts by adding fields in place.

## O16 — T049 evaluator, T050 implementation, T051 real verification

1. Inventory consumers above and capture pre-change hashes. Extend `test_data_provenance`, `test_admission_handoff` and `test_admitted_scoring_cli`; add separately named training-boundary selectors to the same O16 adapter when needed. Preserve real file-backed controls.
2. Parameterize missing identities, unauthorized row/source purpose, unknown rights, inconsistent origin/authentic type, changed content/digest, path escape and duplicate rows. Assert the current exact reasons (`DATA_IDENTITY_INVALID`, `PURPOSE_UNAUTHORIZED`, `SOURCE_UNAUTHORIZED`, `ORIGIN_INVALID`, `SOURCE_CONTENT_MISMATCH`, `SOURCE_HASH_MISMATCH`) where applicable; map other schema failures explicitly instead of guessing their code. Synthetic authentic requests must return `AUTHENTIC_EVIDENCE_REQUIRED`, exit 4.
3. Reproduce unauthorized trainer input with an execution sentinel proving admission precedes expensive imports/model loading. Sentinel proof establishes order only. The nearest real control must subsequently run the actual bounded trainer with admitted synthetic data and retain its output lineage.
4. Trace training, development calibration and test diagnostic reads individually. Denial of training use must not accidentally deny a separately permitted diagnostic use; allowing evaluation must not grant fitting. Feed consumers validated snapshots, not newly read mutable paths.
5. Inject drift between admission/use and before publication. Require `DATA_INPUT_DRIFT`, no new published artifact/result and unchanged existing output control. Inspect consumer side effects: the wrapper's final hash check alone cannot undo a callback that already published files.
6. T050 fixes only reproduced gaps and preserves legacy dataset admission checks. Bind source authority externally; do not create AUTHORIZED records from row flags. Use staged outputs and atomic final publication when training writes are involved.
7. T051 retains raw CLI stdout/stderr, operation count, admitted/used IDs and digests, model artifact lineage, negative/control receipts, and the exact O16 dispatcher result. A deterministic-only scorer run cannot close the training consumer.

## O17 — T052 evaluator, T053 implementation, T054 real verification

1. Expand `test_split_custody` into independently visible cases for question, rubric and source-template overlap across development/calibration/confirmation; require `SPLIT_FAMILY_OVERLAP`, exit 2 and the exact field/row. Each control differs only in the conflicting canonical family.
2. Test whitespace, punctuation, case and Unicode normalization with `NORMALIZED_DUPLICATE`. Repackage an open source file, rename row/source/family IDs and retain known common provenance. Also use a paraphrase below the current similarity threshold: textual dissimilarity must not override known source-family lineage. If external lineage is missing, block independence rather than invent it.
3. Near duplicates require exact two-row digests and qualified independent authority. Changing either row, decision, registry revision or reviewer invalidates the decision; missing review yields `NEAR_DUPLICATE_REVIEW_REQUIRED`, exit 4. The nearest control is the identical pair with valid independently anchored fixture review. Fixture authority remains explicitly synthetic.
4. Bind canonical families to admitted source records or an independently pinned family registry. A renamed display label must not change canonical identity. Preserve the exact-row near-duplicate decision and original source history. Do not rely on the one hard-coded R6 byte digest as universal consumed-source detection.
5. Trace split receipt → lock → corpus actually opened by both workers. Require exact inventories and digest-bound access log. Cover access before sealing, changed receipt after lock, changed split at use and missing split admission. Extend O19 inputs only through explicit versioning if needed; preserve current one-use claims and failed-attempt consumption.
6. T054 executes the split CLI and real open paired worker path, retaining accepted disjoint control, rejected renamed/repackaged control, exact used IDs/families, lock/claim/access events and final hashes. R6 preservation uses hashes only. External custody ownership remains an external qualification dependency.

## O18 — T055 evaluator, T056 implementation, T057 real verification

1. Turn the fresh author/inactive/non-independent reproduction into three independent fail-first tests; keep their paired otherwise-valid controls. Proposed detailed reasons: `REVIEWER_AUTHOR_CONFLICT`, `REVIEWER_INACTIVE`, `REVIEWER_NOT_INDEPENDENT`. These must fail for the intended assertion on current source before repair.
2. Extend the matrix: machine reviewer; duplicate person under aliases; absent/expired/out-of-scope registry revision; same reviewer twice; reviewer also adjudicator; author as adjudicator; missing original labels; changed row/rubric/source; missing/extra criterion; bool or disallowed ticks. Establish identity from trusted registry references, not merely distinct strings.
3. Verify blind commitment against independent event receipts bound to reviewer, exact row, rubric, rating digest and registry revision. Caller-supplied `blind_commit_at < model_reveal_at` is insufficient. Test forged/reordered events, wrong rating digest, reveal before commit, stale source, and adjudication before required reviews. Do not pretend local fixture timestamps are independent real-world evidence.
4. Preserve both initial ratings even after adjudication. Require exact review/adjudication inventories and separately compute agreement before adjudication. Existing one-row disagreement control must remain rows=1, criterion_pairs=1, exact_agreements=0, rate=0.0. Add agreement and multi-criterion controls; invalid rows cannot silently shrink denominators into a qualified result.
5. T056 defines the trust-aware annotation receipt and preserves diagnostic-only behavior. Missing real authority is BLOCKED; syntactically consistent fake HUMAN entries never establish authentic qualification. The older `DataCustody.human_admission` machinery is a separate legacy path: audit whether any consumer still uses it and prevent self-generated `blind:*` strings from serving as independent evidence.
6. T057 runs actual annotation CLI with source files and fixture authority, then exercises the downstream admission/qualification read. Mutate source/registry/labels after validation and prove rejection on use. Retain exact reason/exit and original-label/readback checks. No authentic reviewer approval is claimed from this work.

## Harness escape test and closure gate

For each obligation, bypass precisely one intended validator in an isolated scratch copy or scoped test monkeypatch. The strengthened evaluator must fail at its wrong-behavior assertion, not an import/fixture error. Challenge both allow-all and reject-all behavior; the clean nearest control must fail against reject-all. For O18 also retain a selective mutant removing only author/active/independent checks so unrelated schema validation cannot mask the escape. Preserve mutant patch, source digest, command, assertion and exit.

Required evidence per O16/O17/O18: owner role, source clause, scenario ID, E/I/V task IDs, evaluator selector, pre-fix or mutant failure, nearest control, actual consumer receipt, selected/executed/evidenced identities, input/artifact hashes and external dependencies. Keep T049–T057 unchecked until their individual criteria are met; a passing current adapter is a baseline, not completion. After full local E/I/V evidence, status may become IMPLEMENTED_UNQUALIFIED; authentic and G4/G6 qualification stay separate.

Use a new run ID and persist startup → domain_impact → reproduction → fix → harness_update → mapped_checks → exact_verification. Record actual blockers. Do not run protected-source edits concurrently with tests that hash the tree. Synchronize documentation before final receipts; earlier results remain immutable history.

## Verification commands and delivery order

Run from `/home/ubuntu/Documents/education`, with a fresh `scoring_audit_dir` and structured run note created first:

```bash
scoring_audit_dir="evidence/codex-custody-audit-$(date -u +%Y%m%dT%H%M%SZ)-${RANDOM}"
mkdir -p "$scoring_audit_dir"
.venv/bin/python -m pytest -q tests/integration/test_scoring_evaluation.py tests/integration/test_execution_receipts.py --junitxml "$scoring_audit_dir/regression.xml"
.venv/bin/python specs/004-scoring-competitiveness/tools/validate_pack.py --self-test --output "$scoring_audit_dir/G0.json"
.venv/bin/python scripts/verify_scoring_contracts.py --obligation O16 --obligation O17 --obligation O18 --obligation O19 --output "$scoring_audit_dir/controls.json"
```

Add newly authored consumer/mutation selectors to O16–O18 before the final dispatcher run. Its current selector inventory is deliberately incomplete for this audit. Inspect every raw child, no skipped cases, exact equality of selected/executed/evidenced sets, all input hashes and artifact hashes. A missing runtime is a blocker, not a negative-control success.

If shared training/data modules change, inherit E14's complete current argv lists from `feature_list.json` (including the ML data/review/split/training tests and `scripts/diagnose_ranker_fit.py`) and record its acceptance limits. Do not replace E14 with only these scoring tests. Extend routing for new feature004 selectors when implementing them; preserve all existing routes. Browser/DB/export runs are outside this offline audit unless the actual change reaches those consumers; they remain mandatory for their later mapped obligations.

Final delivery: per-obligation audit matrix and new receipts; updated contracts/schema examples for any changed interface; synchronized plan/handoff/tasks/obligations/consumer/data/research/context; G0 authoring receipt; regression and mutation logs; preserved R6/artifact hashes; explicit remaining external dependencies. No commit, deployment, superiority or serving claim follows automatically.
