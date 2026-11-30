# Scope amendment: offline-evaluated model-assisted scoring

Date: 2026-09-12
Feature: 003-system-correctness-performance
Status: AUTHORIZED_MACHINE_VERIFICATION (offline evaluation only; runtime dispatch default off)

## Decision

The user authorized a model-assisted, offline-evaluated semantic scoring path and
authorized synthetic/machine-verification samples for training. This amendment
records that authorization explicitly. It extends the research precondition in
`scoring-research-protocol.json` with a `machine_verification` block in state
`AUTHORIZED_MACHINE_VERIFICATION`.

## What is authorized

- Building synthetic, machine-labeled answer/criterion pairs from
  `ml/source_register_v1.json` and frozen benchmark criteria templates.
- Training a local multilingual NLI cross-encoder on those synthetic pairs with
  the local GPU.
- Running the semantic scorer offline against the frozen benchmark corpus and the
  exposed held-out corpora for diagnostic measurement.
- Producing non-authoritative proposals with `scoring_source=MODEL_DRAFT`.

## What is not authorized or unchanged

- Runtime model grading stays default off. The switch
  `assessment_semantic_scoring_enabled` defaults to `false`; without it the worker
  dispatches the deterministic rule path exactly as before.
- No auto-approval. The semantic path always sets `requires_review=true`, so
  `auto_approve` cannot promote it even when auto-approval is enabled.
- No authoritative score. Semantic proposals carry `proposed_ticks=null` and
  `authoritative=false`; teacher confirmation remains mandatory.
- The runtime authorization block in `scoring-research-protocol.json`
  (`authorization.authorized`, `corpus.rights_cleared`) is unchanged and remains
  false; `dispatch_allowed` and `require_dispatch_authorization` keep failing
  closed for runtime research dispatch.

## Provenance separation

- Generated rows are diagnostic only: `origin=SYNTHETIC_MACHINE_VERIFICATION`,
  `label_source=MACHINE_VERIFICATION_V1`, `authentic=false`.
- Authentic teacher or student material is never mixed into the synthetic set and
  is never used to fit the scorer under this amendment.
- The trained model and training receipt are local artifacts under
  `.local/models/scoring-nli-v1/`; they are not product code and are not deployed.

## Evaluation protocol

- Train/dev/test are split by source key, so no concept or criterion crosses a
  split boundary. The synthetic test split is the held-out check for antonym and
  negation false-award reduction.
- The frozen `scoring_benchmark_v1` and the exposed holdouts v1/v2/v3 are measured
  with both the deterministic and the semantic path. They are reported as exposed
  diagnostics; no tuning is performed on them.
- Honest reporting: metrics that do not beat the deterministic path are reported
  as such.

## Residuals

- Synthetic labels are procedural, not human-adjudicated; they cannot certify
  generalization or establish human inter-rater reliability.
- The exposed corpora cannot be reused as a fresh holdout for a superiority claim.
- Numeric criteria still defer to the deterministic numeric verifier.
