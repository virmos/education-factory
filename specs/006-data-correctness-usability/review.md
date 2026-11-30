# Current implementation review — 14 September 2026

This is a source, saved-artifact and bounded counterexample review of the current dirty checkout on `master`. It is not a rerun of the reported application suites or an acceptance decision. Review run: `evidence/codex-system-improvement-review-20260914/`. Product files, existing receipts and sealed datasets were not modified.

## Overall assessment

The system has substantial working infrastructure: scoped PostgreSQL persistence, rubric/evaluation workflows, durable jobs, immutable revisions, synthetic data admission and evaluation tooling, and real document generators. The next investment should be trustworthy end-to-end workflows and independent data quality, before more feature breadth or larger training runs. The reported 87 remediation passes and 51 checked tasks do not establish browser completeness or real educational scoring quality.

| Area | What the current checkout supports | Current status and practical limit |
|---|---|---|
| Evidence enforcement | JUnit identities/nonces, artifact hashing, dependency manifests, boundary profiles | Implemented with material enforcement gaps reproduced below; renewed acceptance needs repair |
| Paper | Migration 034, raw image/PDF admission, fixed-template Pillow OMR, persistence, transcription, submission/scoring integration | Backend implementation exists; TestClient proof and same-geometry scans do not establish a teacher scan-review journey or scan robustness |
| Blueprint and differentiation | Persisted blueprint publication and variant assignment APIs with real assignment IDs | Backend available; dedicated authoring/preview/assign controls absent from inspected browser clients |
| Feedback | Worker/export code and PDF/DOCX/CSV/XLSX tooling; stale-export checks | Implementation present; complete teacher creation/poll/download and learner-view proof still needs actual browser execution |
| Teacher review | Criterion edits, approval, evidence highlights, authority labels, response fence | Useful foundation; only first API page reachable from current refresh flow; backend total is page length |
| Test and label data | Generated corpora, custody checks, split sealing, reviewer registry checks, paired evaluation scripts | Stronger mechanical governance than demonstrated independent semantic validity; synthetic labels are not teacher labels |
| Full system | Parent/remediation specs, E01–E30 and CM routing | Qualification file explicitly has `local_readiness=false`; external scopes remain blocked |

## Prioritized findings

**F01 — P0: Browser profiles do not prove browser execution.** `scripts/competitive_evidence.py:395–413` accepts an intersection with allowed artifact types, rather than all mandatory browser evidence. It accepts a `browser-trace` label without native browser metadata; enforcement mode permits an evidence-manifest bypass. `ALL_DECLARED_PROFILES` accepts empty evidence. This turn directly reproduced all three and an empty-BROWSER rejecting control in `boundary-probes.json`. These are function-level counterexamples, not a claim that every upstream artifact validator is bypassed. The practical gap is independently corroborated by `_remediation_rm05.py:29–32,177–178`: its browser-named file explicitly records TestClient calls. Fix profiles, evidence schemas and per-child provenance before requalification; keep useful API/DB proof classified as such.

**F02 — P0: The final remediation reconciler trusts verdict fields.** `scripts/qualify_competitive_mvc.py:418–451` checks parent result, child ID inventory and `boundary.ok`; it does not itself reopen/hash artifacts or verify child outcomes, nonce or current dependencies. Fresh disposable-directory probe created 16 minimal JSON receipts with these fields and no actual artifacts; `reconcile_remediation` returned `AI_ENGINEERING_READY_LOCAL_SYNTHETIC`. See `qualifier-probe.json`. Authenticate evidence at final consumption, even when a stronger producer normally writes it. Also separate each child's artifact directory: `rehearse_competitive_remediation.py:123–178` collects all files from one obligation directory, which creates a sibling-evidence borrowing risk requiring a fail-first test.

**F03 — P1: Status records conflict.** Remediation `tasks.md` checks 51 tasks; `obligations.json` still says `scope=planning_only` and each entry `PLANNED`; `.agent/rules/specify-rules.md` describes 87 planned children. Saved qualification accepts the remediation subset but sets LOCAL blocked for inherited parent requalification. This is not one coherent completion status. Preserve history and publish an additive current-status overlay with implementation, verification and acceptance separated. Parent tasks: 005 has 108 checked; 001 has 36 unchecked and 002 has 66 unchecked despite implementation files. Checkbox counts alone cannot determine those features' status.

**F04 — P1: New backend capabilities are not complete user journeys.** `main.py:142–168` serves existing assessment pages; inspected `web/question_studio.js`, `teacher_review.js`, `student_exam.js` and broader web searches do not wire paper-import, blueprint, variant or feedback bundle routes. Existing backend paths include `api/paper_imports.py`, `api/questions.py`, `api/assessment_variants.py` and `api/exports.py`. Deliver controls, empty/error/recovery states and ordinary navigation, then verify them from persisted fixtures. Do not describe an API-only paper review as easy for teachers to use.

**F05 — P1: Review queue truncation is a concrete completeness risk.** `web/teacher_review.js:121–139` requests only `class_id` and renders returned items, with no pagination. `api/evaluations.py:49` defaults to 50; `domain/evaluation_review.py:134–167` limits the query and returns `total=len(items)`. Teachers cannot navigate beyond that first page through the inspected page. Seed 51/101 evaluations and verify IDs, total, ordering and filter changes in the browser before claiming a fix. This turn establishes the source mismatch, not a runtime reproduction.

**F06 — P1: Synthetic quantity is not independent label quality.** Fresh data audit found 74 benchmark cases / 87 criterion judgments, all `synthetic-teacher-v1`; v6 scoring corpus has 6,136 machine-verification rows (4,354 train / 820 dev / 962 test). `relation_template` accounts for 3,207 rows (52.3%), with only 29 numeric and 16 symbolic rows. The v6 scope excludes open free text. Retrieval v4 has 1,200 generated examples (616/206/378). These figures describe distinct artifacts, not a combined sample size. Label/slice/source-family coverage, independent adjudication and leakage-free evaluation should precede volume expansion. See `research.md` for source references and next decisions.

**F07 — P1: Current paper fixtures share production geometry.** `_remediation_rm05.py:63–83` generates marks using `paper.OMR_TEMPLATES` and `paper.bubble_center`; `paper_assessments.py:183–239` reads fixed pixel crops. This tests bytes-to-marks mechanics but can miss shared coordinate errors, shifted/cropped/rotated scans or confidently wrong choices. Add independently specified original scans, malformed and degraded images, exact page/item association and safe review fallback. A fill ratio must not be presented as a calibrated correctness probability.

**F08 — P1: Agreement and calibration evidence need independent oracles.** `build_scoring_evaluation.py:273–287` preserves raw reviewer ratings but emits exact agreement only. The inspected 292-row ordinal corpus is dev-only and uses deterministic covered/total gold. Add weighted agreement, disagreement/error slices, cluster-aware uncertainty and independently labeled evaluation; do not treat training-generated targets as independent calibration truth.

## Recorded results versus fresh evidence

The supplied report records 87 remediation children, 384 unit, 203 inherited MVC and 97 curated integration passes. This review did not rerun those suites. Saved `qualification.json` confirms 16 accepted remediation obligations, overall LOCAL blocked, and COMPETITIVE/SCHOOL blocked externally. Actual current hashes and runtime outcomes must be verified in a new frozen run. No school readiness, human label authenticity, superiority, legal compliance or serving authorization is inferred.

Fresh evidence consists of current source reads, metadata/count inspection, the four boundary probes, the minimal-receipt reconciler probe and planning consistency checks. None of these closes the application's mapped harness gates.

## Implementation resolution — machine verified 2026-09-14

Additive resolution of the findings above. This does not rewrite the historical review; the original findings and their pre-implementation evidence remain. Full run: `evidence/data-correctness-usability/final-006-r2/`; overlay: `implementation-status.md`.

| Finding | Resolution | Fail-first evidence |
|---|---|---|
| F01 browser profiles do not prove browser execution | `evaluate_boundary` now requires every mandatory artifact type with explicit `native: true`; the manifest bypass is removed; empty/unknown profiles reject | `Q02.label_only`, `Q02.manifest_bypass`, `Q02.empty_all`, `Q02.unknown_profile` |
| F02 final reconciler trusts verdict fields | `reconcile_remediation` reopens/hashes artifacts, verifies child outcomes, nonce and sibling reuse | `Q02.forged_receipts`, `Q02.missing_child`, `Q02.skipped_child`, `Q02.failed_child`, `Q02.stale_hash`, `Q02.wrong_nonce`, `Q02.sibling_artifact` |
| F03 status records conflict | Additive status overlay separates implementation, verification and acceptance; historical subset and blocked parent render separately | `Q01.subset_parent`, `Q01.historical_overlay`, `Q01.scope_selection`, `Q01.valid_complete` |
| F04 backend capabilities are not complete journeys | Served paper review, blueprint, variant and feedback controls plus review workbench wired and browser-verified | `Q12`, `Q13`, `Q14`, `Q15`, `Q04` |
| F05 review queue truncation | `total` is the full scoped population; 50/50/1 paging, filters, reset and post-mutation refresh | `Q11.pages_50_50_1`, `Q11.total_filter`, `Q11.class_reset`, `Q11.post_mutation` |
| F06 synthetic quantity is not label quality | Independent coverage/oracle matrix and pre-adjudication agreement metrics; insufficient sparse slices stay inconclusive | `Q05`, `Q06` |
| F07 paper fixtures share production geometry | Independently specified scan corpus with rotations/translations/scales and safe `NEEDS_REVIEW` fallback | `Q07.independent_clean`, `Q07.rotation`, `Q07.translation`, `Q07.scale_crop`, `Q07.unsupported_format` |
| F08 agreement and calibration need independent oracles | Exact, ordinal-weighted and normalized agreement on initial votes; chance-adjusted undefined when its denominator vanishes | `Q06.exact_agreement`, `Q06.weighted_agreement`, `Q06.normalized_error`, `Q06.sparse_undefined` |

Machine-executed only. No authentic labels, human usability sessions, competitive superiority or school approval is claimed.
