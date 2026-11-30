# Research and design decisions

**Status:** planning research recorded; operational integrations below require verification before their work-package gates. No unresolved product intent is hidden as a default.

## Phase 0 evidence

The preceding review ran the real external engine with an isolated fixture corpus. Its preserved reports show nine escaping cases and four rejecting controls, while the existing 100 tests passed. Those are historical input to this planning turn, not new proof that fixes exist. The source files, constitution, templates, stage and path functions were inspected for this plan. Reading status and digests are recorded in knowledge-manifest.json; partial broad reads remain explicit preimplementation work.

Spec Kit active state initially selected 005-audit-employee-update. A separate 006 tooling feature was selected through `SPECIFY_FEATURE_DIRECTORY`; `bash .specify/scripts/bash/setup-plan.sh --json` copied the existing plan template. Direct execution first failed because setup-plan.sh lacks executable permission. The JSON BRANCH field is the feature basename; actual Git branch remains develop. No extension hook file was present. The context updater script is absent; a manual marked addition and feature-specific agent-context.md are used without claiming automated refresh.

## D-01 — Trusted receipt integration

**Decision:** implement provider-neutral read-only ReceiptProvider with protected provenance and expected-context verification. Keep `--evidence-manifest` as a reference/diagnostic import; it cannot assert trust.

**Rationale:** current CLI loads arbitrary JSON. Optional local supervisor functions offer useful verification primitives, but their Ed25519 path reads the public-key location from receipt content. Signature consistency is not independent issuer trust.

**Inspected references:** external spec_lint cli.py, adapters.py, bundle.py, rules/parity.py; `/home/ubuntu/.config/reasonix/supervisor/core/receipts.py`, `signer.py`, `feature_admission.py` through delegated read-only research. `strict_verify_receipt` and `resolve_closure` are available references. `admit_feature_pack` mutates descriptors and must not be called by lint.

**Alternatives:** trusting author JSON is rejected; invoking mutable admission is rejected; hard-depending on one controller CLI is rejected. The installed `/home/ubuntu/.local/bin/reasonix` does not support `status --run-id` as some docs suggest. Discover the supported controller interface instead of writing an assumed command.

**Operational dependency OP-01:** verification-platform owner must provide the read-only controller transport, issuer trust root and authoritative run/window lookup. Resolve in W03 integration; offline contract and rejection logic can proceed independently. Until configured, real admission returns exit 2. No fallback to historical/local fixture receipts.

## D-02 — CI engine distribution

**Decision:** publish external executable source as an immutable controlled artifact, verify a protected bundle digest before execution, and install hash-pinned Python dependencies plus Node only when adapters need it.

**Rationale:** current ubuntu-latest job has no provisioning and the lock omits CJS adapters, schemas and dependencies. Local availability is not a clean-CI contract.

**Alternatives:** a managed immutable runner image is an acceptable operational fallback if its owner/image digest/refresh contract are explicit. Copying executable harness source into the product repository conflicts with ownership. Running PR content with controller secrets is rejected.

**Operational dependency OP-02:** CI owner supplies approved artifact endpoint, access method, runtime/dependency versions and required-check configuration. Bundle format/static install tests can be implemented first. Admission credentials are unavailable to fork PR code. No endpoint or successful remote protection check is claimed by this plan.

## D-03 — Independent source denominator

**Decision:** capture source bytes/revision, clauses and read states separately from interpretations; compare generated artifacts against reviewed base intake plus explicit current supersessions. Policy/subject/profile selection uses protected routing and reviewed scope.

**Rationale:** coherent deletion from every author-generated artifact currently passes. A second JSON file editable by the same author without separate review would not fix the problem.

**Alternatives:** infer everything from code (misses unimplemented intent); use LLM correctness scores as deterministic pass (not reproducible); require full human re-review of unchanged files every run (unnecessary if current source/policy dependency digests are unchanged). Selective reuse needs exact digest binding and no incomplete prior review.

## D-04 — Versioned typed graph

**Decision:** retain validating v1 readers, add explicit v2 sidecars for inventory/bindings/subject context, and migrate with dry-run diffs. JSON Schema Draft 2020-12 is executed before graph normalization; unknown or unsupported shapes cannot be silently ignored.

**Rationale:** current schema and parser differ, and canonical feature YAML has its own installed schema. Additions go in schema-admitted fields or sidecars until canonical compatibility is supported.

**Alternatives:** regex-only tables are insufficient; duplicate authoritative content in every file creates drift; an immediate v2-only cutover would block all legacy drafts without a repair path. Stable IDs join readable views to one owning sidecar.

## D-05 — Stage semantics and grant boundary

**Decision:** distinguish accounted-for from eligible. Pre-tasks allows planned evaluator work; ready resolves task nodes and independent review; admission requires actual evidence. Local workflow grants are recomputed against current inputs and enforced again by protected CI.

**Rationale:** requiring ready before tasks creates a generation cycle; allowing blocked rows to count as eligible hides gaps. Agents with filesystem access can bypass local prompts, so merge/admission controls must verify artifacts independently.

**Alternatives:** prompt-only instruction is advisory; trust a report boolean is replayable; sign every local report does not help if the author owns the signer. Prefer digest comparison, rerun and independently trusted review/admission provenance.

## D-06 — Freshness and operational bounds

**Decision:** freshness uses authoritative acceptance window and current digest equality, not a guessed “recent date” threshold. Require aware UTC timestamps and strict expiry (`now < expires`). Provider policy supplies maximum window/future skew; absent values block admission. Test clocks are internal-only.

Adapter default timeout 60s and input limits 10 MiB/file, 100 MiB/subject are proposed engineering defaults, validated against corpus measurements before rollout. They are not claims about product throughput. Over-budget evaluation produces a terminal incomplete result; optimize without skipping checks.

**Alternatives:** arbitrary universal receipt TTL would conflict with existing controller windows; unlimited providers/parsers threaten liveness; permissive “best effort” evidence would reopen admission escapes.

## D-07 — Registry coverage and migration

**Decision:** explicit subject kinds and root-qualified references, union registry packs with spec discovery, and reverse dependency selection. Baselines waive eligible legacy diagnostic debt only in report/debt lanes, never readiness/admission promotion or missing runtime evidence.

**Rationale:** all-mode currently sees two spec dirs rather than all registered features. Suffix matching cannot represent standalone packs and aliases reliably.

**Alternatives:** force every product pack to invent a spec.md (unnecessary representation change); ignore unclassified changes (missed scope); fail every unrelated PR on zero specs (unusable). A separate explicit routing-only not-applicable result resolves the latter without fake lint success.

## D-08 — Coverage claims and tests

**Decision:** keep one enforcement ledger mapping each policy to evaluator, wrong-behavior assertion, nearest control, owner and current evidence. Separate manual/missing from implemented. Use the original false passes as regression obligations.

**Rationale:** the test suite currently proves its authored examples, not semantic completeness. Semantic review tries wrong-but-plausible expectations and omitted consumers. No model-generated expected answer is accepted as an independently computed oracle merely because it is in a fixture.

## Open dependencies and implementation gates

| ID | Owner | Needed by | Exact resolution evidence |
|---|---|---|---|
| OP-01 | Verification platform | W03 trusted integration/admission | Read-only provider contract, pinned issuer, valid current control, foreign/self-signed/revoked controls, terminal window and artifacts. |
| OP-02 | CI/platform | W08 required rollout | Immutable bundle source, pinned install from fresh runner, fork behavior and observable required-check enforcement. |
| OP-03 | Harness/domain maintainers | W01 and each W09 subject migration | Complete remaining applicable startup/external guides and canonical/harness source reads; resolve routing conflicts by source, never by stale counts. |
| OP-04 | Spec Kit maintainer | W07 clean workflow | Restore/track actual update-agent-context and supporting scripts, executable mode or documented Bash invocation, preserve manual sections, clean checkout test. |
| OP-05 | Implementation reviewer | Before implementation-ready claim | Generate tasks.md from reserved IDs, full ready lint plus independent analyze against original sources. Current engine false passes cannot self-certify this change. |
| OP-06 | Documentation governance / platform | W04 independent review integration | Read-only ReviewProvider, authorized reviewer lookup, immutable revision/digest binding, findings and revocation/expiry proof. Missing provider returns 2; fixture identities never certify real readiness. |

These dependencies do not prevent writing or reviewing this plan. They block the named implementation/rollout claims until resolved. No user approval, trusted reviewer or receipt has been fabricated.
