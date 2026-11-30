# Research decisions

## D-001 — Repair evidence consumption before expanding acceptance
Decision: centralize strict validation in the final qualifier and require per-child native boundary evidence. Rationale: fresh boundary/reconciliation counterexamples in review.md. Alternative rejected: more passing tests against permissive receipt checks; this increases confidence labels without increasing assurance.

## D-002 — Keep the modular application and extend existing workflows
Decision: use the existing FastAPI/PostgreSQL/worker and vanilla browser structure. Add focused paper/review/assessment controls; avoid a framework rewrite. Rationale: backend investment is substantial, while several user entry points are missing. Alternative rejected: a separate admin prototype that bypasses normal authorization/worker routes.

## D-003 — Data quality before bulk generation
Decision: catalog existing data, compute independent families and coverage deficits, then add targeted examples. Keep synthetic mechanics, synthetic semantic stress, authentic adjudicated evaluation and field studies as separate tracks. A row count does not count independent learners or question families. Preserve consumed R6; use a genuinely new holdout for future confirmatory claims.

Fresh audit counts: scoring v6 6,136 (4,354/820/962); relation_template 3,207 (52.3%); numeric 29; symbolic 16. Benchmark v1 74 cases/87 criteria, synthetic reviewer. Retrieval v4 1,200 (616/206/378), generated. Ordinal dataset 292 dev-only rows with deterministic covered/total labels. Detailed provenance sources and caveats are recorded in data-audit.md after the bounded data review.

## D-004 — Separate labeling from operational marking
Decision: operational teacher overrides stay audit events, not automatic training gold. A candidate label set requires independent blind review, adjudication, purpose admission and versioning. Show AI suggestions only after blind review is sealed or in an explicitly AI-assisted non-independent workflow. Alternative rejected: recycling model predictions as gold and then reporting agreement with itself.

## D-005 — Freeze acceptance policy, not convenient results
Decision: retain parent004 score/error/calibration policy as governing thresholds; propose extra slice, uncertainty and usability evidence without silently loosening it. Pre-register dataset eligibility, family-clustered confidence intervals, severe-error taxonomy and exclusion rules before evaluation. Sample-size planning uses independent family counts and observed error rates; never claim certainty from tiny slices or invent teacher authority.

## D-006 — Scope OMR honestly
Decision: first support declared templates robustly or require manual correction. Test independent geometry and degraded scans before widening supported inputs. Do not claim handwritten free-response OCR from the current fixed bubble extractor. Future OCR is a separate feature with its own labeled corpus and accuracy contract.

## Resolved planning unknowns and external dependencies

Spec Kit scripts and extension hooks are absent in this checkout; use the repo's documented manual equivalent and sync feature pointer/context explicitly. Branch remains master; this plan does not create a branch or alter existing product work. Technical stack is in pyproject.toml; no new dependencies selected. Named human labelers, rights for authentic data, real usage baselines, CI p95 history and school deployment are unavailable; these are measurable future entry conditions, not fabricated research findings. Proposed owner roles and estimates are planning assumptions. No external technology or legal recommendation is made from unverified current web facts.
