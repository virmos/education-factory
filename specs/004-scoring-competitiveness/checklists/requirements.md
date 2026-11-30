# Requirements-quality checklist: scoring qualification

Purpose: review the written specification before implementation. Created 2026-09-12. Audience: implementing maintainer and independent reviewer. Reviewed on 2026-09-12 against the normative artifacts below. Checked items certify written requirement quality only; they do not certify implementation or runtime acceptance.

## Completeness and traceability

- [X] CHK001 Are all five historical dossier escape mechanisms separately specified? [Completeness, FR-001–FR-007]
- [X] CHK002 Is every obligation assigned evaluator, implementation, verification and owner? [Traceability, SC-001]
- [X] CHK003 Are offline, authentic, application and serving conclusions explicitly separated? [Clarity, D-001]
- [X] CHK004 Are the four newly inspected consumer risks identified without claiming reproduction? [Evidence quality, FR-030–FR-033]
- [X] CHK005 Are parent003 authority amendments and preserved synthetic research permissions explicit? [Consistency, D-004]

## Contract clarity

- [X] CHK006 Are path/mode identity, canonical digests and trust assumptions defined? [Clarity, CT-01–CT-04]
- [X] CHK007 Are missing metrics, valid zero-denominator N/A and complete ID sets distinguished? [Measurability, CT-06–CT-07]
- [X] CHK008 Are ticks, snapping, component credit and confidence semantics unambiguous? [Clarity, CT-11–CT-15]
- [X] CHK009 Are total-only edits and authoritative criterion reconciliation specified? [Completeness, CT-30]
- [X] CHK010 Are exit-code precedence and invalid/blocked distinctions explicit? [Clarity, contracts/interfaces.md]

## Lifecycle and consumers

- [X] CHK011 Are crashes, retries, timeouts and source drift bounded by exact outcomes? [Coverage, TL-01–TL-04]
- [X] CHK012 Are projection replay and pinned concept history included? [Coverage, TL-05, CT-32]
- [X] CHK013 Are stale browser selection and foreign identity independently specified? [Coverage, TL-06, CT-27]
- [X] CHK014 Are student pending/approved/retracted presentations distinguished? [Clarity, CT-31]
- [X] CHK015 Are score-bearing exports and unrelated imported-result exports differentiated? [Scope, CT-29]

## Evaluation and readiness

- [X] CHK016 Are family splits, source rights and human reviewer provenance required for authentic claims? [Completeness, CT-16–CT-18]
- [X] CHK017 Are effect thresholds, paired uncertainty and inconclusive outcomes fixed before confirmation? [Measurability, CT-19–CT-21]
- [X] CHK018 Are failed attempts, retries, abstention and latency/cost accounted for? [Completeness, CT-15, CT-22]
- [X] CHK019 Are monitor denominators, incident ownership and rollback criteria specified? [Measurability, CT-35]
- [X] CHK020 Is document structure validation explicitly insufficient for product acceptance? [Consistency, SC-006, CT-36]

## Review evidence (2026-09-12)

The user authorized resolving checklist blockers. Each question was assessed against these concrete written contracts; all product E/I/V tasks remain subject to fresh execution.

| Item | Supporting contract |
|---|---|
| CHK001 | FR-001–FR-007; CT-01–CT-07; O01–O07 |
| CHK002 | obligations.json: O01–O36 E/I/V chains and owners |
| CHK003 | spec.md D-001; quality-gates.md G1/G4/G5/G6 |
| CHK004 | research.md Fresh consumer investigation; FR-030–FR-033 |
| CHK005 | spec.md D-004; parent003 scope-amendment-20260912-model-assisted-scoring.md |
| CHK006 | contracts/interfaces.md Policy authority and receipt chain; CT-01–CT-04 |
| CHK007 | contracts/interfaces.md Metrics and frozen R6 policy; CT-06–CT-07 |
| CHK008 | contracts/interfaces.md Artifact and scoring semantics; CT-11–CT-15 |
| CHK009 | contracts/interfaces.md Application and authority contract; CT-30 |
| CHK010 | contracts/interfaces.md Commands and errors: priority 3,2,1,4 |
| CHK011 | spec.md TL-01–TL-04; CT-05/CT-33 |
| CHK012 | spec.md TL-05; CT-26/CT-32; O26 projection_crash child |
| CHK013 | spec.md TL-06; CT-27; FR-027 |
| CHK014 | FR-031; CT-31; consumer-research.md C31 |
| CHK015 | FR-029; CT-29; contracts/interfaces.md linked/export exclusion rules |
| CHK016 | contracts/interfaces.md Data, comparison and claim contract; CT-16–CT-18 |
| CHK017 | CT-19–CT-21; fixed partial-credit primary and 10000 clustered resamples |
| CHK018 | CT-15/CT-22; all-attempt error, coverage, retry and cost rules |
| CHK019 | CT-35; scenario-variants.json seven O35 cases |
| CHK020 | spec.md SC-006; quickstart.md authoring-only limitation; CT-36 |

Fresh structural/schema result: `evidence/scoring-v2-implementation/authoring-validation.json`. Missing Spec Kit helpers use the documented manual path: explicit feature directory, required-artifact inventory, checklist review, constitution read and agent-context synchronization. No helper success is claimed.
