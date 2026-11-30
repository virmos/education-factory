# Consumer Research: Spec-lint enforcement

**Date:** 2026-09-15. **Status:** planning inventory; no product runtime changed.
**Feature Directory:** `/home/ubuntu/web-server/specs/006-spec-lint-enforcement`.

## 1. Mutated / Created Entity Attributes

| Entity | Fields | Mutation | Storage and ownership |
|---|---|---|---|
| Manifest | schema, artifacts, consumers, fields, lenses, authority | Validate existing v1; explicit v2 extension | Repo schemas and per-subject declarations; executable engine external |
| Source snapshot | source ID, revision, body digest, read state, clauses | New independent intake model | Proposed versioned sidecar and reviewed source snapshot |
| Policy coverage | applicable rules/profiles, source refs, exclusions | New expected coverage set | Protected policy plus subject inventory |
| Subject registry | kind, ID, spec refs, canonical refs, aliases, dependencies | Explicit selection instead of suffix inference | Schema-admitted registry or versioned sidecar |
| Graph binding | clause/fact/requirement/obligation/scenario/consumer/task role | Typed relationship instead of keyword match | External graph plus source sidecars |
| Review | author/reviewer identity, source/graph digest, findings, expiry | Separate trusted review handoff | Review-provider artifact; subject may only reference it |
| Receipt | issuer, subject, run/attempt/window, results, digests, cleanup | Positive trusted evidence validation | Read-only controller provider; no inline trust authority |
| Report / grant | selected/completed checks, stage, eligibility, digests, blockers | Scope-bound output and transition checks | Atomic JSON report, CI evidence |
| Bundle / debt | executable dependency digests; exception rule/entity/expiry | Reproducible install and migration ratchet | Protected lock and narrow reviewed baseline |

No Django model, SQL query or frontend field changes. The raw persisted source for this tool is a file/registry/controller record. Product field contracts remain source inputs, not runtime mutations performed by lint.

## 2. Consumer Surface & Interactive Control Inventory

| ID | Consumer and controls | Existing entrypoint -> transformation | Output and gap | Planned same-consumer proof |
|---|---|---|---|---|
| C01 | Local author CLI; --spec, --stage, --format | scripts/lint_spec.py:main -> cli.main -> graph.build_graph -> rule dispatch | JSON/text report; malformed structures currently accepted | Raw fixture files -> real launcher subprocess -> exact diagnostics, exit and stage flags |
| C02 | Intake and independent review; scope/source/reviewer selection | Current source ledger/manifest declarations -> graph.extract_clauses; no independent inventory validator today | Reviewed source/policy inventory; author currently controls denominator | Source revision/body mutation -> inventory regeneration -> dependent graph/review invalidation |
| C03 | Spec/pack artifact consumer; canonical pointer and field/consumer declarations | graph.load_artifacts/load_canonical_feature -> P2/P4/P6 | Requirement/consumer/field parity; missing canonical and omitted details can pass | Concrete missing pointer/variant/field -> exact rejection; valid matching files remain accepted |
| C04 | Task author and analyzer; obligation/evaluator references | graph.extract_tasks -> p3_ready_binding -> s2_task_handoff | Typed handoff; currently task existence and words only | Existing unrelated task rejects; explicitly multi-variant task succeeds |
| C05 | Registry scans and change selector; --all, --changed-since | cli._all_specs/_changed_specs/_registry_match/_feature_spec_dir | Selected subject set; standalone packs omitted | Git fixture with rename/delete/shared policy -> exact subject sets and exclusions |
| C06 | Admission reviewer; receipt/run/environment reference | cli._load_evidence_manifest -> p3_admission_evidence/p7_receipt_binding | Admission report; submitted JSON currently stands for execution | Trusted read-only provider -> actual bytes/provenance -> typed results -> admission flag; wrong scope/key/date rejects |
| C07 | Spec Kit workflow; plan/tasks/analyze/implement transition | .specify/scripts/bash/check-prerequisites.sh -> path output; setup-plan.sh -> template copy | Stage transition; current discovery does not gate | Wrapper subprocess attempts invalid/stale transition -> no advance; required adapters cannot be skipped |
| C08 | CI/merge maintainer; PR/push/scheduled trigger and promotion | .github/workflows/spec-lint.yml -> expected preinstalled engine -> CLI | Required check/artifact; no provisioning today | Fresh runner downloads verified bundle -> valid control; tamper/invalid candidate prevents merge in authorized test repo |
| C09 | Docs and downstream report readers; README rule/stage tables | report.SpecResult/Report -> README and catalog/manual docs | Coverage/claim scope; docs currently overstate guarantees | Schema/report/generation parity test -> missing evaluator evidence cannot advertise enforced status |

These C IDs are local tooling instance identifiers, not additions to product family taxonomy in consumer-matrix.md. Preserve canonical family codes for product inventories. Two consumers may share implementation; each still requires an independent observation path.

### Six surface categories

| Category | Applicability |
|---|---|
| Discovery/query | C01/C05: CLI selection, registry filtering, reverse dependencies, deterministic ordering. |
| Selection/picker | C01/C05/C06: CLI subject/stage/provider parameters; no browser dropdown. |
| Mutation/readback | C02/C07: source refresh, grant creation/use, migration dry-run and atomic context/report readback. |
| Calculation/processing | C03/C04: set difference, graph relationship validation, digest/freshness calculations. |
| Reports/artifact export | C01/C08/C09: JSON/text/report artifacts; parse exact content. No workbook export generated by this feature. |
| Audit/supervision | C06/C08: controller evidence, independent review and CI checks. |

No product browser UI is added. Real product browser/worker/artifact evidence remains an obligation of the subjects selected by applicable profiles. Provider integration cannot claim that product evidence from fixture payloads.

## 3. Transformation Boundaries & Data Flow

1. Original user/source doc/comment bytes -> captured SourceRef and clause ledger, before author interpretation.
2. Protected policy/registry + reviewed intake -> expected subject, field, consumer and mechanism sets.
3. Raw declared JSON/YAML/Markdown -> safe parser -> schema validation -> typed graph; exact paths/JSON pointers survive normalization.
4. Expected graph minus generated projections -> stage-specific diagnostics; unrelated task names/keywords cannot create edges.
5. Trusted provider + expected current context -> normalized signed/authoritative receipt and referenced artifacts -> full admission conjunction.
6. Deterministic report -> atomic write -> workflow transition digest check -> required CI result; stale file cannot authorize changed inputs.

Query semantics are filesystem/graph selection here: scope before filtering, immutable subject ID before alias resolution, union overlapping routes, follow both sides of a rename, preserve foreign-subject controls. No ORM is involved. Canonical references currently conflict with spec-relative path containment; W02 introduces explicit root aliases rather than allowing arbitrary absolute paths.

## 4. Invariants & Negative Controls

- Identity: same issuer key is insufficient when subject/environment/run/attempt differ. Trusted key IDs come from protected configuration, never evidence content. Foreign-subject artifact remains unavailable to that subject's admission.
- Temporal: stale review/receipt and at-expiry values cannot grant current advancement; repeated run with identical current source is stable. Proposed clocks are injected only in tests.
- Cascade: removal/supersession of source or field invalidates all dependent graph/review/receipt nodes. Omitting an override does not silently restore a smaller expected set.
- Transport: omitted/null/blank/false/zero/empty/list/string are distinct. Missing required dependency yields exit 2; malformed existing declaration yields exit 1.
- Ownership: lint never mutates external pack admission status, runs commands embedded in documents or imports Django. Migration changes are dry-run until explicitly applied in later implementation work.
- Recovery: timeout/cancel/crash leaves a terminal incomplete record, reaps children, and prevents partial output from granting a transition.

## 5. Test-boundary ledger

| Lane | Real components | Substituted components | Complementary proof |
|---|---|---|---|
| Schema/graph | Persisted raw files, schema loader, parser, graph, rules | No product DB required | Actual launcher subprocess |
| CLI | Repo wrapper + external engine + JSON/text/report writer | Isolated temporary repository fixture | Relocated clean-checkout command |
| Workflow | Bash entrypoints, stage gate, digest reread, subprocess lifecycle | Fake adapter for timeout/crash injection | Real registered authoring adapter with actual output schema |
| Admission unit | Provider contract decoder and exact conjunction | Synthetic provider and fixture signatures | Trusted provider identity/artifact integration; fixture mode permanently admission-ineligible |
| CI | Bundle install/verify and required job | Offline tar fixture for tampering tests | Clean hosted/managed runner and authorized required-check test |
| Product acceptance | Selected product's own mapped live harness | None permitted as substitute | Browser/worker/parsed artifact evidence remains outside static fixture certification |
