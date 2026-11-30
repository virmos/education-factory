# Implementation Plan: Spec-lint enforcement

**Working branch**: `develop` — unchanged.
**Feature identifier**: `006-spec-lint-enforcement` (Spec Kit's `BRANCH` output is a feature identifier here, not a Git checkout).
**Date**: 2026-09-15
**Readiness State**: Draft — detailed design and reserved task handoff; implementation, task generation and admission are not claimed.
**Input**: [spec.md](spec.md), [review findings](evidence/review.md), and the existing [machine-linter architecture plan](../../docs/architecture/machine-spec-linters-implementation-plan.md).

## Summary

An author can currently obtain ready eligibility by deleting required material, supplying malformed declarations, mentioning five keywords or binding obligations to unrelated tasks. Admission can also accept failed, stale, zero-scenario evidence. Repair these demonstrable escapes, then make source completeness and mandatory stage enforcement first-class contracts.

Deliver one deterministic validator pipeline with two independent inputs: an owned source/scope baseline and the author's generated projections. Validate their correspondence, then evaluate trusted runtime evidence only for admission. The author cannot choose the expected denominator by editing their output. Independent review remains responsible for interpretation and hidden-consumer discovery; a deterministic check verifies that this review exists, is authorized, covers the current digest, and has no unresolved material findings.

The feature is the existing lint system's enforcement extension. Do not create a duplicate HR product pack for the validator. All product registry entries are validation subjects; a tooling subject is explicitly classified in the new subject model.

## Four-axis contract

| Axis | Resolved plan obligation |
|---|---|
| Domain | Cross-cutting governance; engine, CLI, Spec Kit lifecycle, pack selection, review and receipt consumers C01–C09. Inventory every registered pack from feature_list.json; do not hardcode the observed count. |
| Change | Planning is CT-10. Implementation is CT-11 plus CT-04 regression treatment for the nine escaping review cases. No HR database, API or frontend behavior changes. |
| Checklist | Constitution's 11 laws, knowledge-first source/variant handoff, P1–P8 parity, document-writing, external source ownership, canonical schema compatibility, and actual applicable adapter gates. |
| Measurement | Exact CLI rule/exit/ID/eligibility outputs from persisted fixture files; process lifecycle/clean-checkout evidence; trusted-provider integration and independent review before admission claims. Product browser/worker checks remain separate mapped obligations. |

## Technical Context

| Item | Design |
|---|---|
| Language/platform | Python 3.12 on Linux for the external engine; Bash for existing thin Spec Kit entrypoints; Node only for registered existing CJS adapters. No Django initialization. |
| Dependencies | Existing Python standard library and PyYAML; add JSON Schema Draft 2020-12 validation through `jsonschema`, pin exact compatible versions and hashes during W02/W08. Cryptographic verification is isolated in the trusted receipt provider; do not invent a new signature format. |
| Storage | UTF-8 source files, versioned JSON/YAML sidecars, immutable bundle manifest and atomic JSON reports. No new product database or queue. |
| Interfaces | Existing launcher preserved. Proposed v2 subject/schema/report/provider contracts under contracts/. New CLI flags listed there are not available yet. |
| Testing | External pytest pure-rule tests, persisted file graph tests, actual CLI subprocess tests, sandboxed workflow/adapter lifecycle tests, clean CI provisioning, provider integration. Mandatory mutation/nearest-control matrix in scenario-catalog.json. |
| Performance | Existing proposal's unmeasured targets: static per-spec p95 <5s, all registered subjects <60s excluding external execution. Measure against a pinned corpus and record hardware/dependency versions. No coverage reduction to meet targets. |
| Constraints | External executable ownership; no document-controlled shell execution; no remote schema fetch; no author-selected trust root; no stack startup or deployment as a side effect of lint. |
| Scale | Current review observed 20 registered product features and only two selected spec directories. `routing-inventory.json` records the current snapshot; implementation derives selection dynamically. |
| Compatibility | Read v1 through a validating compatibility adapter. New v2 graph sidecars require explicit migration. Never silently treat a legacy partial graph as complete v2. |

## Constitution Check — before research and after design

| Law | Design application | Current disposition |
|---|---|---|
| 1 Outcome | Author receives exact omissions and cannot falsely advance; reviewer distinguishes evidence from prose. | Spec stories and exact CLI outcomes authored. |
| 2 Inventory | C01–C09 enumerate every independent tool/workflow/report consumer and each mutated governance field. Product UI categories evaluated in consumer-research.md. | Planning inventory authored; full per-pack migration review remains W09. |
| 3 Exact assertions | Rule IDs, exits, digest/ID sets, stage flags, timeout and expiry boundaries; no truthy/count-only tests. | 64 planned variants, unexecuted future evaluators. |
| 4 Real source | Tests write actual source files and invoke actual parsers/launcher; actual provider integration complements fixture fault injection. | Persisted review inputs preserved; production controller dependency open. |
| 5 Boundaries | File -> schema -> inventory -> graph -> rules -> receipt adapter -> report -> workflow transition -> CI. | Data-model and contract boundaries specified. |
| 6 Identity | Bind subject/project/environment, actor/reviewer/trusted issuer and current window independently of evidence. | Protected trust-provider contract designed; provisioning remains an operational dependency. |
| 7 Fail-first | Replay all escaping cases and narrower controls before repairs; unrelated import/setup errors never count. | W01 required before product-engine edits. |
| 8 Execution | Reconcile selected/collected/completed/evidenced/receipted sets; cancellation and process cleanup are mandatory. | Admission conjunction designed; not executed. |
| 9 Consumer closure | Shared family/helper/task does not establish variant coverage; C01–C09 receive independent checks. | Handoff matrix preserves per-variant IDs. |
| 10 Escapes | Immutable review summary plus each prior escape mapped to planned scenarios. | See evidence/review-probe-summary.json and scenario-catalog.json. |
| 11 Enforcement | Existing 100-test success is baseline only. New selectors, ownership/public audit interfaces and current receipts must be demonstrated before acceptance. | Not implementation-ready: tasks.md and implemented evaluators intentionally absent. |

**Post-design gate:** planning artifacts are reviewable; dependent implementation gates remain explicit in research.md. No source policy is relaxed to force a green planning result. Spec Kit plan ends before task generation. Its missing context updater is recorded, with a manual handoff, rather than described as executed successfully.

## Project Structure and ownership

```text
/home/ubuntu/web-server/
  scripts/lint_spec.py                       existing thin launcher
  docs/standards/spec-lint*.{md,json}         repo policy/schema/lock
  docs/spec-lint/                            actual enforcement documentation
  .specify/scripts/bash/                     thin workflow integration
  .specify/templates/                        structured authoring templates
  .github/workflows/spec-lint.yml            provisioned verification workflow
  specs/006-spec-lint-enforcement/            this plan and design contracts

/home/ubuntu/.config/reasonix/workspaces/web-server/scripts/harness/
  validators/spec_lint/
    graph.py, parsing.py, paths.py            repair existing parsing/binding
    rules/parity.py, rules/structural.py      repair existing rule semantics
    stages.py, cli.py, report.py, bundle.py   stage/selection/report/bundle changes
    schema_validation.py                     proposed schema dispatch
    subjects.py, source_inventory.py          proposed scope/intake adapters
    workflow.py                              proposed transition checks
    receipt_providers.py                      proposed trusted read-only providers
    tests/                                   regressions, fixtures, workflow tests
```

Proposed module names express responsibility, not a mandate to split trivial helpers. Keep executable runner/fixture/provider source external. Repository .specify wrappers must delegate validation to the pinned engine. Retain existing CJS validators as bounded registered adapters, with their own schemas and digests.

## Architecture and trust boundaries

```text
Owned source snapshots + protected routing/policy + independent review
                              |
                   expected scope/inventory
                              |
Author spec/plan/tasks -> schema validation -> normalized subject graph
                                              |
                    expected-minus-observed + edge consistency
                                              |
                            stage-specific static checks
                                              |
       admission only: trusted ReceiptProvider + expected run context
                                              |
                           exact evidence conjunction
                                              |
                    immutable-input JSON report / diagnostics
                                              |
                 workflow transition checks + required CI gate
```

A source baseline is independent through provenance and review, not merely because it lives in another JSON file. For existing material, read its reviewed base revision and original content. For new intake, require a separately reviewed snapshot bound to original source revisions and the complete extracted clause inventory. Store approved supersessions/exclusions additively. The same author changing baseline and projection without independent source review must be rejected.

Trust roots, enforced policy selection and bundle digests must come from the reviewed base/CI control plane for untrusted PRs. A PR may propose updates to them, but its own proposed weaker policy is not the authority that approves the same PR. Direct filesystem edits cannot be physically prevented by a linter; the enforceable boundary is workflow-generated grants and protected acceptance/merge transitions.

## Stage and eligibility design

| Stage | Required inputs | Can be planned | Must block |
|---|---|---|---|
| authoring | Available files validate; source read states and known conflicts recorded; requested subject resolved. | Unresolved interpretation, downstream task/evaluator work. | Malformed existing input; unsupported required schema/dependency. No ready/admission eligibility. |
| pre-tasks | Source/fact/requirement/scenario/consumer/profile/field inventories; plan and acceptance; stage-applicable authority/exclusions. | Task IDs may be reserved, executable evaluators need not exist. | Missing source/consumer/profile mapping; unresolved material intent. No task-generation cycle. |
| ready | All pre-tasks inputs; tasks exist; correct implementation/evaluator/verification bindings; independent source/scope/oracle review; required canonical product pack. | Executable test implementation can remain planned where policy permits. | Required blocked obligations, unreviewed exclusions, unresolved task variants, mandatory parity warnings. No runtime acceptance. |
| admission | Ready plus actual registered evaluator collection/results, trusted current controller evidence, same-surface artifacts, cleanup and independent challenge. | Nothing required for admission. | Any failed/skipped/blocked/unknown/stale/foreign/untrusted evidence or set mismatch. |

Return `0` only when the requested stage is complete and eligible within its declared boundary; `1` for completed evaluation with violations; `2` for incomplete evaluation/dependency failure. Preserve every diagnostic when both 1 and 2 conditions occur; 2 takes precedence. Separate `accounting_complete` from `transition_eligible`: an honest blocked row can complete accounting without granting advancement. Preserve existing readiness flags for clients and add explicit claim scope.

A routing-only not-applicable result is a separate scope-check result, not a zero-subject lint success. Every stage gate must inspect its subject, stage, current input digest and policy/engine identity. A boolean copied from an old report cannot authorize a transition.

## Work packages and dependency order

```text
W01 baseline + scope
  -> W02 strict inputs + mandatory parity
       -> W03 admission trust/sets/time
       -> W04 source baseline + policy/review inventory
            -> W05 consumers/fields/graph/lenses
                 -> W06 registry and reverse selection
                      -> W07 stage/workflow and mandatory adapters
                           -> W08 clean CI/protected enforcement
                                -> W09 migration and ratchet
                                     -> W10 docs, measurement, final challenge
```

W03 and W04 can be implemented independently after W02. W08 bundle packaging can begin after W01, but enforcement cannot be enabled before W06/W07 are verified. W09 migration discovery can begin early; no automatic status promotions. Each package owns implementation, fail-first and same-boundary verification work. Reserved task IDs are in [handoff-matrix.md](handoff-matrix.md), not yet tasks.md.

### W01 — Establish authoritative baseline and regression corpus

**Owner:** harness maintainer. **Requirements:** NFR-003; prerequisite for all others.

1. Record fresh run ID, source digests, full startup reads and relevant external guides; preserve the current dirty worktree and engine lock.
2. Re-run the original real CLI probe corpus. Split the compound admission escape into independent failed-verdict, stale-date, zero-scenario and untrusted-evidence tests. Record which assertions currently fail to reject.
3. Port sanitized fixture builders/tests into the external engine test tree; no executable harness copy under repo scripts/harness. Remove hardcoded author paths from fixtures and schema-invalid positive controls.
4. Establish policy-to-evaluator coverage ledger for existing P1–P8/S1–S4 plus new obligations, with implemented/partial/missing/manual state, owner, nearest control and current rejection evidence.
5. Inventory all registry and canonical subjects, aliases and actual controller commands. Resolve operational dependencies D-01/D-02 in research.md before related integration.

**Verify:** existing suite baseline, actual launcher subprocess, corpus exact exit/eligibility outputs, ownership boundaries. Existing 100-test pass is not acceptance of the new gate. GitNexus upstream analysis is mandatory before editing each existing engine/launcher symbol; if external symbols are not indexed, record that gap and establish equivalent call-site scope before edits rather than claim an indexed result.

### W02 — Enforce schemas, paths and stage-required parity

**Owner:** engine/schema maintainer. **Requirements:** FR-001, FR-002, FR-009, ER-004.

1. Validate manifests against local pinned schemas before graph extraction. Version dispatch must distinguish unsupported version (2) from schema violation (1). Reject unknown properties; explicitly reconcile currently consumed undocumented keys rather than dropping them.
2. Apply schemas to v1 list-shaped ledgers and proposed v2 sidecars. Reject duplicate JSON/YAML keys before parser overwrite, wrong root type, duplicate IDs and invalid nested enums/booleans.
3. Model references by root alias plus relative path (`repo`, `canonical`, `evidence`). Resolve real paths under approved roots, reject traversal/escape and unknown roots. Repair the existing absolute canonicalFeature versus spec-relative loader mismatch through an explicit compatibility adapter.
4. Set mandatory artifacts by subject kind, change type and stage. A declared required pointer that cannot resolve is incomplete. Tooling subjects do not require a fabricated HR feature.yaml; product subjects do require canonical artifacts at the specified gate.
5. Upgrade missing mandatory acceptance/plan/canonical requirement mappings to errors at ready. Detect placeholders in schema-required cells and owned sections independently of optional patterns; tutorials/code examples remain controls.
6. Validate rule catalog applicability and blocking semantics. A rule must not mark itself completed if it silently skipped malformed mandatory input. Record applied/not-applicable/incomplete distinctly.

**Fail-first:** SCN-001–003, SCN-016–017, SCN-037. **Verify:** exact rule IDs and JSON pointers, corrected controls, no parser traceback/unsafe IO; pin schema digest in report and lock. Compatibility costs an explicit adapter, avoiding accidental v1 acceptance under v2 rules.

### W03 — Bind admission to trusted current execution

**Owner:** verification platform and harness maintainer. **Requirements:** FR-010, FR-011, ER-002, ER-003.

1. Implement the read-only ReceiptProvider contract in contracts/receipt-provider.md. Resolve expected subject/scope/versions from current inputs independently of the receipt. Do not call a provider's mutable admit/promote function while linting.
2. Obtain provenance from a configured provider and trusted issuer/key rooted outside submitted content. If reusing optional local supervisor signature verification, reject receipt-supplied trust roots before invoking it. Diagnostic/HMAC/test receipts cannot silently become production authority.
3. Require positive typed predicates: terminal completed, product verdict pass, closure eligible true, complete required source facts, exact assertion/scenario/obligation sets, successful cleanup and same-surface proof. No truthiness or count-only substitute; duplicate or unexpected IDs are violations.
4. Bind receipt to full source/scope/schema/catalog/engine/evaluator/fixture/runtime/environment and required registry declarations. Include lint manifest and semantic routing fields currently excluded from binding. Exclude output receipt/status annotations from input digest cycles through documented canonical projections.
5. Freshness is tied to the controller acceptance window and current source revisions. Verify aware UTC timestamps, `started <= completed <= expires`, `now < expires`, and protected policy future-skew bounds. Never accept a caller-controlled `--clock` for production admission; expose test clocks only through internal dependency injection.
6. Collect actual evaluator results and wrong-behavior rejection artifacts with assertion IDs. Import/setup failures do not count. Required blocked/N/A rows need approved applicability; blocked rows remain admission-ineligible.
7. Bound provider timeout, terminate child process group, reap children and publish incomplete diagnostics. A retry creates a distinct attempt; no stitched evidence or retry-assisted product success.

**Fail-first:** SCN-018–022, SCN-034–036. **Verify:** offline provider contract fixtures for logic; separate trusted-provider integration before admission support is enabled. Missing provider/trust/window configuration returns 2. This slice can ship conservative rejection without waiting for deployment of a provider.

### W04 — Establish independent source, policy and review scope

**Owner:** documentation/domain maintainer and harness maintainer. **Requirements:** FR-003, FR-004, FR-012.

1. Capture immutable source references, exact clause text/body digests, source kinds and full/partial/inaccessible/superseded read states before generating requirements. Keep interpretation in a separate fact ledger.
2. Read the prior reviewed baseline for existing sources. New source/changed body/removed clause requires an independently reviewed disposition bound to that exact source digest. Reusing a comment ID with changed text invalidates dependent facts.
3. Build a policy coverage inventory from change taxonomy, domain routing, baseline profiles, registry overlap and relevant harness documents. Every applicable policy obligation must map to graph requirements/scenarios or a reviewed exclusion; every unimplemented policy check remains explicitly missing/manual.
4. Create mechanism profiles for browser, API contract, worker/provider, artifact, cache, bulk/destructive, scope/authority and temporal/query dependencies. Inventory selects them; author omission does not disable them. Preserve mandatory startup rules: context packaging never truncates required reads.
5. Implement the read-only ReviewProvider contract in contracts/review-provider.md (OP-06), then require reviewer identity/provenance independent of the author and current digest binding. Parse known unresolved material findings; do not claim semantic truth from a reviewer name or a checklist tick.
6. Invalidate source, review and context grants transitively when source/routing/policy changes. Protect policy/trust files via controlled review so an author cannot redefine required checks in the same acceptance run.

**Fail-first:** SCN-004–007, SCN-023. **Verify:** coherent deletion from all generated files rejected against prior intake; new clause and stale-comment controls; valid explicit supersession; independently reviewed no-change baseline. Tradeoff: independent intake review costs time, but a second author-editable denominator would preserve the original escape.

### W05 — Validate consumer variants, fields and typed handoff edges

**Owner:** engine maintainer with domain inventory reviewers. **Requirements:** FR-005, FR-006, FR-007, FR-008.

1. Separate canonical consumer family from unique instance ID. Same family may contain multiple exports/routes. Multiple consumers may share a file/writer only if each has distinct verified observation coverage; different artifact strings alone do not prove independence.
2. Compare inventoried expected instances and fields with observed declarations; never populate the expected set from the obligations being checked. Resolve applicable writer/parser/representation fields; permit surface-specific N/A with reviewed rationale.
3. Build explicit graph edges carrying requirement, obligation, scenario, consumer, source variant and task role. Shared evaluator tasks need explicit coverage of each edge, not substring association.
4. For pre-tasks allow typed reserved binding work; at ready resolve actual task nodes and implementation/evaluator/verification roles; at admission resolve executable selectors and observed results. Declare graph cardinality/cycle constraints in data-model.md.
5. Replace global keyword lenses with structured question/applicability/scenario links and reviewed exclusions. Exact oracles include expected types/values/set/order and minimal wrong behavior; independent review challenges their meaning.
6. Reconcile current Markdown views with sidecars using stable IDs in owned sections; do not create competing copies of the same authoritative mapping.

**Fail-first:** SCN-008–015. **Verify:** all HRA independent variants remain visible; field removal cannot bypass P6; same task can legally cover several variants only with explicit edges and matching verification. No arbitrary ban on shared helpers or artifact filenames.

### W06 — Select subjects from registry and reverse dependencies

**Owner:** harness routing maintainer. **Requirements:** FR-013, NFR-001.

1. Define `SubjectRef` for spec, registered feature pack and tooling subject. Migrate explicit `specRefs`, canonical roots and aliases through a registry sidecar if the installed schema does not admit new fields. Do not invent unsupported canonical fields.
2. `--all` selects the union of registered packs and discovered specs/tooling subjects, with resolved aliases deduplicated by ID. A pack without spec.md still receives its canonical graph checks.
3. Changed selection reads merge-base diff with rename/deletion statuses, uncommitted tracked changes for local mode and both old/new routes. Treat global policy/schema/engine changes as dependency expansion. Unclassified paths yield an explicit routing blocker; no empty lint success.
4. Deterministically sort subjects/diagnostics. Normalize stable root aliases for digest keys; do not collapse different `feature.yaml` basenames. Detect conflicting subjects and cycles in routing.
5. Report selected, evaluated, excluded-with-reason and blocked subjects as reconciled sets. Discovery filesystem/read failures are incomplete, not empty discovery.

**Fail-first:** SCN-024–025, SCN-038. **Verify:** fixture with standalone pack, shared policy and renamed source; exact expected selection; clean and dirty tree semantics. A versioned routing-only not-applicable report permits an unrelated change without fabricating lint success.

### W07 — Enforce workflow transitions and mandatory adapters

**Owner:** Spec Kit integration/harness maintainer. **Requirements:** FR-014, FR-015, ER-001.

1. Keep path discovery read-only. Add a separate thin gate wrapper invoking external workflow validation. Check installed command configuration and extensions instead of assuming an SKILL.md edit controls execution.
2. Map actual actions: plan completion -> pre-tasks; task generation output -> ready; analyze -> read-only independent check; implementation -> requires ready; promotion -> admission. Draft authoring stays possible. No ready gate before tasks exist.
3. A stage grant binds subject, requested transition, source/graph/policy/engine digests and review state. On use recompute/verify current inputs; clients cannot choose a weaker required stage. CI checks manual status changes independently of local hooks.
4. Derive adapter applicability from protected policy. Existing `--run-adapters` may request extra diagnostics but may not disable required checks. Validate adapter output against its schema, exact selected/completed IDs and nonzero/timeout semantics.
5. Snapshot input digests before evaluation and before publishing. Bind the grant to an immutable candidate snapshot and make the downstream action consume that exact snapshot; a hash comparison followed by reading the mutable worktree is insufficient. CI consumes the checked-out immutable commit/tree plus explicitly captured untracked authoring inputs. Local workflow captures a content-addressed snapshot in the external evidence workspace, atomically publishes its manifest, and passes its digest/root to the action. Re-read mutable worktree state only to decide whether the action result may be proposed for the current checkout; changed state requires a new candidate. Interrupted publication never grants advancement. Revalidate stored reports after restart/context switch.
6. Repair/check executable bits, common.sh dependencies, required tracked workflow scripts and context-updater integration. Preserve manual agent-context content. Test with no personal skill installation.

**Fail-first:** SCN-026–028, SCN-032–033. **Verify:** actual wrapper subprocess, invalid/stale report refusal, cancellation cleanup and direct-status-edit CI rejection. Hooks guide agent behavior; required CI protects acceptance even if hooks are bypassed.

### W08 — Reproducible engine provisioning and protected CI

**Owner:** CI/platform maintainer. **Requirements:** FR-016, NFR-004.

1. Publish the externally owned engine as an immutable bundle at a controlled release/artifact location; D-02 is the release endpoint/credential dependency, not a reason to vendor executable harness logic in the repo.
2. Pin bundle content, schemas, rules, all executed adapters/verifier dependencies, Python package hashes and Node runtime. Verify digest before importing/executing downloaded code; reject unsafe archive members.
3. Provision on a fresh runner and use the same CLI/entrypoint as local execution. Use read-only minimal permissions; never run untrusted PR code with admission credentials. Untrusted PRs get static checks; trusted post-merge/admission lane gets provider access.
4. Evaluate candidate output against the protected base's enforced policy. Candidate policy changes receive their own review/compatibility checks and cannot approve themselves. Do not rely on a lockfile change authored in the same PR as the sole trust decision.
5. Upload reports on failure, including bootstrap/dependency failures before lint creates its report. Pin supported runtime/dependencies; record engine and policy identity in artifacts.
6. Verify required-check configuration through the repository's authorized settings workflow before claiming merge enforcement. Fork PRs without private bundle access must report a precise blocked lane, never silently succeed; provide a non-secret static bundle path or maintainer-triggered trusted validation.

**Fail-first:** SCN-029, SCN-041. **Verify:** clean runner provisions valid bundle, rejects altered adapter/schema/dependency/archive, preserves exits 1/2; observe required-check refusal on a deliberately invalid PR in an authorized test repository. No remote configuration change is part of this planning turn.

### W09 — Migrate pilots and deploy a bounded debt policy

**Owner:** documentation/domain maintainers and harness maintainer. **Requirements:** FR-017.

1. Dry-run migration for a complete small synchronous tooling fixture, standalone product fixture, 004 and 005. Preserve source IDs, original clauses, status namespaces and reviewed decisions. Produce a diff and unresolved-source report; no auto-fabricated consumer/reviewer/evaluator data.
2. Fix mapping debt only when supported by source reads. Materialize missing 004 sources through its owning source workflow; do not convert a pointer into guessed content. 005's planned bindings remain unexecuted until implementation verification.
3. Define narrow baseline entries keyed by rule/entity/digest with owner, reviewer, expiry and reason. New/worsened/touched findings block; complete readiness/admission promotions cannot consume debt waivers. Missing runtime evidence is never baselineable.
4. Baseline authoring/report-only drift separately from stage eligibility. Expiry uses trusted time. No directory-level disable and no CI auto-refresh. Deleting a baseline reveals the underlying finding; null does not mean indefinite approval.
5. Expand migration to every registry subject dynamically. Unmigrated mandatory subjects stay explicit blockers. Track coverage by obligation rejection evidence, not number of tests or migrated files.

**Fail-first:** SCN-030 plus prior omission mutants. **Verify:** dry-run no writes, deterministic patch, repeated migration no diff, precise legacy debt behavior and full promotion rejection. Report pilot results without rewriting historical controller receipts.

### W10 — Truthful docs, performance and independent challenge

**Owner:** documentation and verification maintainers. **Requirements:** FR-018, NFR-002.

1. Update docs/spec-lint/README and 01–04, owning standard/schema/catalog, templates, command help and coverage ledger in one reviewed change. Generate rule inventory/stage tables where possible; retain historical evidence explicitly dated.
2. Explain advisory versus required checks, fixture versus real evidence, v1/v2 migration, standalone selection, grants, source supersession, baseline expiry and provider/CI recovery. Every advertised guarantee links to a named evaluator and rejection evidence.
3. Benchmark pinned representative corpus and pathological bounds. Record wall-clock distribution and RSS; cache only by complete semantic/input/provider policy digest after profiling. Avoid cache implementation until correctness is established.
4. Independent reviewer receives original sources and same manifest and attempts omitted consumer, weak oracle, unrelated evaluator, stale/untrusted receipt, skipped adapter and self-modified policy. Persist findings and repairs; no unresolved high/medium enforcement escape at release.
5. Run all affected contract/ownership/public-authoring checks through discovered supported interfaces. A missing optional tool is recorded separately; a missing required acceptance mechanism blocks the relevant claim.

**Fail-first:** SCN-031, SCN-039 and complete escape replay. **Verify:** docs/schema/catalog/engine parity; all mandatory rule IDs have valid and rejecting controls; fresh end-to-end CLI/workflow/CI/provider evidence. Completion report names exact remaining exclusions and never converts static success into product acceptance.

## Obligation Ledger & Executable Handoff

The complete independent mapping is [handoff-matrix.md](handoff-matrix.md), generated from [scenario-catalog.json](scenario-catalog.json). Every scenario has an implementation task, fail-first evaluator task and same-consumer verification task reserved for the subsequent tasks command. [enforcement-ledger.json](enforcement-ledger.json) truthfully stores null executable evaluators with written-only disposition; readiness remains Draft.

Source-to-requirement mappings are in [source-clause-ledger.json](source-clause-ledger.json). Those rows are explicitly interpreted planning requirements, not fabricated verbatim original SRS clauses. Original review text and result summary are preserved separately under evidence/. W04 will implement independent source capture for the system being designed; this package does not claim that capability already exists.

## Failure timelines and operational recovery

| Timeline | Failure | Required outcome and recovery |
|---|---|---|
| TL-01 parse -> graph | Malformed file or missing mandatory source | Exit 1 or 2 respectively; no graph-derived eligibility; repair source and rerun same stage. |
| TL-02 snapshot -> report | File changes after initial read | Exit 2 INPUT_CHANGED; discard candidate eligibility; reread full impacted snapshot. |
| TL-03 provider -> receipt | Timeout, nonterminal response, revoked trust | Dependency timeout -> 2; authenticated invalid/nonterminal evidence -> 1; no cached grant. Restore dependency or obtain new completed run. |
| TL-04 report -> transition | Author changes scope or reuses earlier-stage report | Refuse transition; required stage re-evaluated against new digests. |
| TL-05 CI -> artifact install | Missing/corrupt bundle or schema | Fail before execution, retain bootstrap report; install reviewed compatible bundle. |
| TL-06 migration -> promotion | Valid baseline but touched obligation/promotion | Full rule blocks; repair underlying graph, do not renew waiver automatically. |

No polling loop is unbounded. Proposed default adapter deadline is 60 seconds, configurable by protected policy within a bounded budget; CLI cancellation terminates/reaps child processes. Input limits begin at 10 MiB/file and 100 MiB/subject with schema/graph cardinality ceilings established by W01 corpus measurements; these are proposed safety limits, not measured product capacity. Test one-below/exact/one-above and provide actionable incomplete diagnostics when legitimate inputs exceed configured capacity.

## Validation strategy and commands

Existing commands are in [quickstart.md](quickstart.md); proposed commands are separately labeled in [contracts/cli.md](contracts/cli.md). Do not run future test selectors and interpret “not found” as successful rejection.

Validation layers:

1. Strict schema/parser controls over raw files, including duplicate keys, path bounds and version dispatch.
2. Graph/control tests for expected-minus-observed completeness and typed edges; each prior escaping case plus nearest control.
3. Actual launcher subprocess; exact diagnostic IDs, selection, stage flags and exits, Unicode/relocated checkout and multi-subject ordering.
4. Workflow/adapter subprocesses with deadline, crash, interrupted write, stale report and manual promotion bypass cases.
5. Clean CI bundle plus independently trusted provider integration. Offline fixture receipts never certify product admission.
6. Independent semantic challenge and current policy/ownership/public audit evidence where mapped. Product runtime checks only when certifying a product subject.

Do not require an arbitrary unit/integration percentage or treat a test count as correctness. Acceptance is the conjunction of covered obligations, intended wrong-behavior rejection, nearest controls, same-boundary evidence and trusted current manifests.

## Migration, rollout and rollback

- Land W01 regression expectations first; clearly mark current false passes without weakening their eventual assertion.
- Ship conservative admission rejection and strict input corrections early. Version behavior and preserve diagnostic compatibility; affected callers must handle exit 2.
- Run v2 report-only discovery on legacy subjects; enable complete gates for new/migrated subjects after controls pass. Report-only output cannot grant readiness or admission.
- Provision and verify CI before making it required. Required-check settings and trusted provider credentials are operational gates, not optional documentation tasks.
- Expand registry coverage and ratchet debt with owner/expiry. Never blanket-ignore 004/005 to achieve a green pipeline.
- Rollback to the last reviewed compatible engine/schema bundle, retaining reports/migrations. If a rollback reintroduces an admission escape, disable admission with explicit blocked status rather than weaken validation. Do not roll back source clauses or erase audit evidence.

## Risks and tradeoffs

| Risk / alternative | Decision and consequence |
|---|---|
| Author changes inventory and projection together | Independent baseline/review plus protected policy; adds review latency but prevents self-defined denominator. |
| Full semantic automation | Deterministic graph and evidence checks plus independent review; no claim that regex/LLM judgment proves meaning. |
| v2-only cutover | Validate v1 with explicit migration; avoid silent partial support and unblock drafting without claiming acceptance. |
| Mandatory workers for every change | Mechanism-driven applicability; synchronous tooling fixture has no product worker obligation. |
| Ban shared tasks/files | Permit explicit per-variant coverage and observations; independence is semantic coverage, not filename uniqueness. |
| Local hooks as security boundary | Hooks guide workflow; protected CI enforces acceptance. Users can still edit files directly. |
| Reuse mutable controller admission | Read-only adapter only; preserve external ownership and avoid status changes during lint. |
| CI secrets on fork PRs | Static lane without admission secrets; trusted admission lane separately. Missing source access stays blocked. |
| Caching early | Defer until measured bottleneck; incomplete cache keys can reintroduce stale evidence. |

## Complexity Tracking

No product-layer exception requested. Two extra boundaries are justified: independent source inventory (cannot derive expected scope from generated outputs) and trusted evidence provider (cannot trust author-supplied receipts). Keep all other changes inside the existing engine and adapters. New schemas are versioned sidecars rather than unsupported additions to canonical feature.yaml.

## Lint manifest declarations

Current [lint-manifest.json](lint-manifest.json) uses supported v1 only to check the planning package at pre-tasks. Consumer instances are C01–C09; typed report fields and failure lenses are documented in consumer-research.md/data-model.md. Source digests cover stable planning sources. There is no `canonicalFeature` for a new HR pack; W06 designs explicit tooling subject classification.

This manifest cannot validate proposed v2 semantics; W01's independent controls and the later implementation tests do that. `ready` is expected to remain blocked until tasks exist and all required gates resolve. Do not rewrite the manifest to hide those gaps.
