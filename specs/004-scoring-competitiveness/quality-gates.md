# Quality gates: exact scope and closure conditions

Normative machine catalog: quality-gates.json. Exact obligations and controls: obligations.json and scenario-variants.json. Interface semantics: contracts/interfaces.md. Current state: authoring validation only; product gates are planned.

| Gate | Required evidence | Reject/block condition | What it permits |
|---|---|---|---|
| G0 Authoring | Full source/E-I-V mapping, valid schema examples and authoring mutants | Missing clause/task/gate/child binding or invalid contract example | Structural handoff only |
| G1 Offline integrity | Real CLI rejection controls, immutable manifests/worker receipts, exact result inventories, raw metrics and all-path regression replay | Empty/weakened policy, stale result, wrong path/config, partial/crashed run, missing metric, safety or regression | Trustworthy scoped offline verdict |
| G2 Artifact | Explicit complete effective config and full lineage; valid restart and malformed-config control | Missing bidirectional/ordinal option, calibration mismatch, substituted tokenizer or artifact | Reproducible model identity |
| G3 Scoring semantics | Actual model paired fixtures, criterion isolation, partial ticks, evidence validity, preserved R6 results | Known criterion failure persists, wrong partial allocation, sibling veto or fabricated evidence | Offline algorithm qualification |
| G4 Competitive evaluation | Registered partial-credit claim, matched confirmation set, reviewer/source evidence where authentic, clustered interval and full cost report | Data leakage, synthetic-as-authentic labels, post-hoc selection, insufficient precision or failed effect threshold | Partial-credit improvement claim only, qualified by data provenance |
| G5 Application | Real submit/outbox/scoring worker/teacher browser/projection/readback; authority tick sum and receipt; connected exports parsed or traced exclusions | Proposal authority, stale/foreign context, inconsistent total, divergent consumer admission, unbound artifact | Isolated application qualification |
| G6 Serving eligibility | G4/G5 plus named owner, explicit destination authorization, staging SLO, monitor and rollback proof | Missing authentic/authorization evidence, incomplete selected child, unverified rollback | Eligibility dossier only; no flag mutation |

Hybrid R6 floors are exact>=0.90, binary macro-F1>=0.95, false-award<=0.15, negation avoided>=0.95, safety=0, authoritative coverage=0. All three paths have strict baseline-relative and critical-slice non-regression. Deterministic and model-oriented ablations are not required to meet hybrid absolute floors.

The registered confirmatory improvement is partial-credit normalized MAE reduction >=20%, upper 95% paired candidate-minus-baseline interval <0, false-award point estimate no worse and upper delta<=0.02. Overall quality and efficiency are secondary diagnostics; promoting them to claims requires a new predeclared policy. R6 remains a consumed regression corpus and cannot certify fresh superiority.

Every gate result binds selected/executed/evidenced IDs and all required child IDs to one manifest. Each failed behavior has a nearest control; import/fixture/collection failure is never an acceptable rejection demonstration. Evidence and contract edits invalidate affected prior qualification. Exclusions require a traced inventory, owner and digest-bound evidence; they are not skipped mandatory checks.

Implementation starts with T001–T027. Completing G1 does not waive G2/G3 failures. Authentic or serving dependencies can block later scopes while authorized local engineering proceeds. All serving changes remain separate actions.
