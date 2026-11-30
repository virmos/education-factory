# Scoring v2 interface and qualification contract

Status: normative design, not implemented. CT-01–CT-36 in obligation-contracts.md are incorporated here; no prose requirement supersedes their oracles. This is a scoring/evaluation contract, not a legal services agreement.

## Policy authority and receipt chain (CT-01–08)

Policy name `scoring-no-regression-v2`. Caller supplies an independently approved anchor containing SHA-256 of policy bytes, evaluator bytes, baseline-reference inventory, corpus manifest, threshold document, and full baseline/candidate input manifests. A checksum in an editable candidate dossier is not independent approval. Anchor approval records actor, scope, time and content digest; absent approved anchor is `POLICY_INVALID`. Do not generate an approval receipt as a side effect of freezing.

All stored JSON artifacts use UTF-8 and reject duplicate object keys and nonfinite numbers. File digests hash exact bytes; the full-artifact digest hashes the bytes of a canonical manifest (sorted keys, compact separators, UTF-8, no trailing newline). Record the canonicalization identifier `json-sort-compact-utf8-v1`. The manifest maps normalized relative paths to byte hashes; reject absolute paths, `..`, symlinks escaping root, duplicate normalized paths, and missing required files. Hashing a mutable directory later is not execution evidence.

Chain: approved policy anchor → immutable input manifest → worker receipt → output bytes → recomputed metrics → qualification verdict. Every reference uses SHA-256 and immutable ID, not a mutable filesystem path alone. Capture pre/post hashes and actual imported module `__file__` locations/digests, Python executable/version, installed dependency versions, device, dtype, seed, tokenizer, scoring configuration, ordinal configuration and code revision. Imported source must match an allowlisted frozen code/dependency inventory. Environment lock hash and installed inventory must agree; missing installed provenance rejects reproducibility qualification.

Required paths are exactly deterministic, semantic (mode hybrid) and semantic_pure (mode pure). The latter is labeled model-oriented, with shared rules/numeric handling disclosed. Run label, path, effective mode, corpus and manifest hashes, worker exit and artifact hashes must match the selected dossier. Deterministic model artifact is explicitly null. Weight fingerprint remains supplemental; full artifact digest is required on model paths.

Each attempt creates an exclusive directory. Existing run ID rejects as `RUN_EXISTS`; recovery uses a new run ID with `parent_run_id`. There is no accepted receipt until all selected paths have terminal success and complete output hashes. Partial temporary files never substitute for completion. Timeout is 1800 seconds per path; parent terminates child, captures exit/reason and publishes FAILED. Retry does not overwrite failed evidence. No cleanup or retention deletion is implicit.

## Commands and errors

Planned entrypoints, to implement under the named tasks:

```text
scripts/scoring_acceptance.py --spec POLICY --anchor APPROVED_ANCHOR --output VERDICT
scripts/freeze_scoring_candidate.py --label LABEL --model MODEL --output INPUT_MANIFEST
scripts/run_scoring_round_paths.py --input-manifest MANIFEST --anchor ANCHOR --label LABEL --output-dir NEW_DIR
scripts/verify_scoring_contracts.py --obligation Oxx --output RECEIPT
scripts/verify_scoring_contracts.py --gate G1 --output RECEIPT
scripts/qualify_scoring_release.py --dossier DOSSIER --scope offline|application|serving --output VERDICT
```

The existing CLI lacks some switches; these are future contracts. `--gate` and `--obligation` are mutually exclusive; a gate expands to the exact required parent and child scenario inventories. All paths are supplied explicitly or resolved against a recorded repository root. Execution does not enable application flags.

| Exit | Verdict/reason class | Examples |
|---|---|---|
| 0 | ACCEPTED for requested scope only | all mandatory evidence valid |
| 1 | REJECTED quality/authority | QUALITY_REJECTED, AUTHORITY_VIOLATION |
| 2 | REJECTED integrity/execution | INPUT_HASH_MISMATCH, RUN_IDENTITY_MISMATCH, STALE_RESULT, INVENTORY_MISMATCH, METRIC_INVALID, EXECUTION_FAILED |
| 3 | INVALID dossier/policy | POLICY_INVALID, CONFIG_INVALID, RUN_EXISTS, unknown obligation |
| 4 | BLOCKED prerequisite | authentic source/reviewer authorization, unavailable required runtime, missing binding |

Validation order is policy/schema → integrity/execution → quality → qualification prerequisites. Report all discovered failures; exit priority is 3 then 2 then 1 then 4, with 0 only when none exist. Missing selected metric is integrity failure, not successful N/A. Failed imports/collection are prerequisite/execution errors, never successful fail-first evidence. Error JSON includes version, scope, run_id, status, exit_code, reason codes, failed obligation IDs and receipt references. Stdout is a machine summary; detailed evidence is stored by digest. CLI signals/crashes without a verdict are failures.

## Metrics and frozen R6 policy

R6 hybrid floors remain exact>=0.90, award/no-award macro-F1>=0.95, false-award<=0.15, negation avoided>=0.95, safety violations=0, authoritative coverage=0. All three paths additionally retain the frozen v1 aggregate and critical-tag no-regression comparisons with zero tolerance. V2 pins their complete serialized inventory, not a subset selected by a candidate.

Integer `predicted_ticks`, `gold_ticks`, `max_ticks>0` and rubric `allowed_ticks` are the metric source. For each criterion: exact is equality; false award is predicted>0 when gold=0; false deduction is predicted=0 when gold>0; normalized absolute error is |predicted-gold|/max. Binary F1 must be labeled as such and computed with a fixed two-label implementation whose zero-division behavior is pinned. Preserve v1 rounded comparisons for historical compatibility and add raw count/rational comparisons so rounding cannot hide regression. Document any evaluator-version disagreement explicitly before using v2.

Case/criterion/tag inventories must reconcile to sealed IDs and counts. Raw predictions include every criterion, no extras/duplicates. Missing, bool, NaN, infinity and numeric strings reject. N/A has `value:null, denominator:0, reason:ZERO_DENOMINATOR`; no other missing representation is valid. Metric units and aggregation weights are explicit. Nonnumeric equality never passes a gate. Deterministic and model paths cannot be substituted by renaming a result file.

## Artifact and scoring semantics (CT-09–15)

`scoring-artifact-v2` binds all required weights/tokenizer files, upstream revision, transformation receipts, calibration data manifests, effective configuration and its schema. Full configuration includes each current DEFAULT_CONFIG key, every ordinal setting, max input length, truncation policy, dtype and execution mode. Required fields cannot be inferred from current defaults. Legacy migration declares inherited fixed policy separately from parameters selected by calibration; neither rewrites old receipts nor claims new training.

Evidence selection and contradiction are criterion-local. Never grant full credit merely because one clean matching sentence exists when another relevant assertion contradicts it. Scope is entity/relation aware; negate a sibling and it must not change a correctly supported criterion. Symbolic equivalents must be handled under frozen development fixtures. Retain raw answer and normalized offsets; evidence quote is an exact substring at stored raw offsets. An unresolvable quote invalidates that proposal.

Partial marks follow explicit rubric components/weights or a separately calibrated holistic ordinal contract. Weights are positive, sum to max ticks and cannot double-count evidence. Allowed ticks are sorted unique integers including zero and max. If a raw weighted value is outside allowed ticks, snap to nearest allowed tick, ties to lower, and record the pre-snap value; no independent floating-point rounding. Max 200 with four equal weights and two supported components yields 100; max 150 yields 75. The qualitative exact judgment comes from approved rubric definitions, never punctuation or NLI confidence alone.

Contradiction score aggregation is a policy feature, not necessarily a normalized distribution. Confidence is either explicitly `UNCALIBRATED_DIAGNOSTIC` or bound to a held-out calibration receipt. Abstention has its own state and denominator, never aliases a zero score. For all-attempt error accounting an abstention counts as not exact; report conditional scored error and coverage separately. Any claimed risk/coverage operating point is selected before confirmation evaluation.

## Data, comparison and claim contract (CT-16–22)

Each dataset row binds raw source, source authorization, origin/authentic flag, rubric revision, question/rubric family, split and label provenance. R6 is immutable consumed regression data. No item-level R6 text or per-case gold output is given to the implementer; reviewer logs are access-separated. The new confirmation dataset is sealed before candidate selection and used once for that registered comparison. A second tuning round requires a new confirmation set or is labeled diagnostic reuse.

Two qualified independent human reviewers label authentic responses blind to model output; adjudication preserves both original labels and disagreement. Synthetic-only qualification cannot satisfy this contract. Pilot planning floor is 600 responses, 60 families, 150 zero-credit and 150 partial responses, with question-family clustering in power analysis. If precision is insufficient, result is INCONCLUSIVE, not a lowered bar. Near-duplicate review and split-family membership prevent exact-string-only leakage checks.

This feature registers **partial-credit improvement** as its sole confirmatory primary claim (O21/G4). Other comparisons are reported as secondary diagnostics without superiority/non-inferiority labels. A future claim type requires a new prospective policy and separately mapped gate before confirmation; it cannot be chosen after these results:

- Future overall-quality design option, not admitted by this feature: primary exact-tick improvement >=0.02 absolute; paired 95% cluster-bootstrap lower bound for candidate-minus-baseline >0. False-award point estimate no worse and upper 95% delta <=0.02. Safety/authority zero and frozen R6 guardrails remain mandatory.
- Partial-credit improvement: normalized MAE reduction >=20%; upper 95% paired delta <0; same false-award guardrail. This narrower claim cannot be advertised as overall superiority.
- Future efficiency design option, not admitted by this feature: exact-tick lower 95% delta >=-0.01; false-award upper delta<=0.02 and point estimate no worse; warm p95 latency or measured all-attempt cost improves >=20% on matched hardware/workload.

Compute 10,000 bootstrap resamples of whole question families with seed 20260912; use 2.5/97.5 percentile intervals. Equal case weighting and per-criterion weighting are both reported; the registered primary uses criterion weighting. Multiple primary claims require prospectively adjusted error control; no post-hoc choice of the winning metric. Prototype thresholds are engineering decisions for this feature, not validated educational standards.

Compare upstream and shipped weights under identical heuristic policy and calibration budget. Compare policy changes under fixed weights. One multilingual challenger and one authorized generative reference are sufficient initial alternatives. Invalid outputs, retries, timeouts and abstentions remain in full-run accounting. Optional future local synthetic training preserves existing authorization; authentic or external processing has its own preconditions. Configuration changes after selection invalidate the confirmation submission.

## Application and authority contract (CT-23–33)

Use the existing submission API and transactional scoring outbox. Snapshot raw answer/rubric identity; worker records actual execution artifact before inference and fences publication. Do not mislabel post-submission artifact changes as the earlier artifact; qualify explicit frozen execution identity and persist it. Existing queue retry cannot emit a second evaluation/authority event for the same idempotent action.

Proposal state remains `PENDING_REVIEW`, source `MODEL_DRAFT`, authoritative=false and requires_review=true. A benchmark predicted tick record is not the product authority field: the model package keeps `proposed_ticks=null` under the existing parent contract until the application validates it; authoritative ticks are calculated only from teacher-confirmed criterion decisions. Student UI must label pending versus approved/retracted, and teacher UI must edit allowed per-criterion ticks rather than a fixed 0.5 total step. Contradiction approval requires the existing explicit reason. Total-only override that disagrees with criterion decisions rejects 422 `REVIEW_VALUE`; compatibility caller sends full decisions to proceed.

Authority units are explicit: `tick_scale` is the positive integer number of ticks per point, `total_ticks = sum(confirmed criterion ticks)`, and existing `total_score` in points equals `Decimal(total_ticks) / Decimal(tick_scale)`. Never compare a point total directly to tick sum. R6 uses scale 100; a custom-scale control uses scale 20 and criterion ticks 10+20, yielding total_ticks=30 and total_score=1.5. Reject mixed scales, nonrepresentable point edits and invalid allowed ticks with 422 REVIEW_VALUE before writes. All event/API/projection/export conversions preserve the same scale identity. Confirmed decisions, never stale model ticks, populate authority events.

Approve/override/correct/retract preserve revision and actor, and emit exactly the required event/projection intent in one transaction. Imported-result confirmation controls remain a distinct surface and cannot substitute for this scoring flow. Pending data cannot enter authoritative mastery, aggregates or exports. Both mastery and aggregates use the submission-pinned concept and the same approved/nonfallback/nonsuspicious admission predicates.

Foreign class mutation denies 403 under existing class authorization; student resource reads preserve their existing non-disclosure 404 where applicable. Verify both rather than broad '403 or 404'. Browser selection epochs bind responses to class/student/submission/rubric revision. Correction/retraction propagate through actual projection worker to student/teacher/mastery/aggregate; parsed score-bearing CSV and XLSX must match the approved revision where that export is connected. For imported-result-only exports, record a traced exclusion instead of inventing a grading bridge.

## Release and operational contract (CT-34–36)

Offline acceptance cannot modify runtime flags. Application qualification uses isolated synthetic runtime. Serving eligibility requires separately authorized destination, named operator/incident owner, authentic quality evidence, measured staging SLO and verified rollback. Full feature Accepted requires all selected children; authentic blockers cannot be converted to passed synthetic evidence.

Any unauthorized authority event immediately stops model dispatch. Failure rate>1% or p95>2× recorded staging SLO in two consecutive windows each containing >=100 attempts pauses dispatch. Adjudicated false-award>5% across 200 zero-credit criteria suspends pending review. Abstention/low-confidence share drift>10 percentage points across >=200 matched responses alerts the owner; it is not by itself proof of model degradation. Threshold denominators, timestamps and cohort fingerprints are stored; insufficient samples are INSUFFICIENT_DATA, never a healthy pass.

Rollback restores prior full artifact/config or manual review, preserves immutable events, and produces a real readback receipt. G6 also verifies threshold-below controls so a monitor that always trips cannot qualify. Cleanup is owner-controlled and never deletes failed evidence to improve a dossier. Input or evaluator change invalidates affected evidence immediately; accepted reports stay historical and are not edited in place.

Implementation clarification (2026-09-12): a FAILED receipt may have an empty import inventory when input drift prevented worker launch. SUCCEEDED still requires at least one actual import record. Absence of worker execution is recorded with worker_exit=-1 and failure codes; no import provenance is fabricated.

Metric implementation clarification (2026-09-12): v2 preserves historical present-class, per-class-rounded macro-F1 under the legacy field for R6 comparisons. `binary_macro_f1` separately uses two fixed labels with zero-division=0. Both are reconstructed from counts; the declared metric policies prevent conflation. An abstention has null predicted_ticks, reduces coverage and exact accuracy, and receives worst-case normalized error 1 in `all_attempt_normalized_mae`; conditional normalized MAE excludes it and is reported alongside coverage. Count-valued metrics use unit=count rather than implying a rate or mark.

### Implemented v2 artifact and scoring boundaries

`effective_configuration.json` uses schema `scoring-effective-config-v2` and exactly two model paths (`semantic`, `semantic_pure`). Each path supplies schema_version, mode, seed, device, dtype, max_length, truncation, scoring and ordinal. The installed executor supports CPU, torch.float32, longest_first and input lengths 1–512. Every scoring and ordinal key is required. Legacy loaders remain historical; v2 freeze and workers use the strict loader and compare the complete effective object. Missing options are never supplied from current defaults on this path.

`artifact_lineage.json` uses schema `scoring-artifact-v2`. It binds an exact file inventory, upstream repository/revision/weights, connected transformation input/output digests and receipts, calibration receipts and source data, preserved historical receipts, the effective-configuration digest, and the origin of each scoring/ordinal parameter. Embedded historical data digests must agree with the declared files. Migration declares inherited fixed policy separately from calibration-selected parameters. `freeze_scoring_candidate.py --format artifact-v2` validates and freezes this inventory without modifying the source artifact or creating approval. The local legacy migration preserves all original receipt bytes and records a fresh exact tensor reconstruction; it does not assert newly executed training or calibration.

An explicitly component-scored criterion carries `components: [{id, target, weight}]`. Weights are positive finite tick weights that sum to the criterion maximum; IDs are unique. The scorer uses supported normalized component phrases and rejects a component denial. It sums supported tick weights using exact arithmetic and snaps to the nearest allowed tick, ties to lower; the pre-snap numerator/denominator is recorded and model confidence cannot upgrade that result. Unannotated legacy rubrics retain their existing scoring path. Component proposals remain subject to teacher review.

Model confidence is labeled `diagnostic_not_probability`, with `confidence_calibrated=false`. An explicit policy-requested abstention carries `abstained=true` and a nonempty `abstention_reason`; compatibility point fields are zero and never authoritative. Raw v2 prediction ticks are null for abstentions, coverage includes every attempt, and all-attempt normalized error assigns an abstention error of one. A genuine proposed zero retains `abstained=false`. No confidence-threshold abstention policy is inferred from the diagnostic score.
