# Data Model: Subject, source, graph and evidence contracts

Status: proposed design. No database migration; persisted state is versioned files and external controller records. Exact v2 wire types are specified in contracts/; current lint-manifest.json remains v1.

## Entities and cardinality

| Entity | Required fields | Relationships and invariants |
|---|---|---|
| SubjectRef | stable subjectId, kind(spec/feature-pack/tooling), projectId, root-qualified artifact refs | Unique ID; zero or more spec aliases, exactly one owning canonical ref where product stage requires it; no basename identity. |
| SourceRef | sourceId, kind, location/root, revision, sha256, observedAt, readState, authority | Original source bytes; readState full/partial/inaccessible/superseded. Missing/partial material source blocks pre-tasks. No raw credentials/private payloads in checked-in evidence. |
| SourceClause | clauseId, sourceId, anchor, originalTextDigest, exact text or secured source reference, disposition | Every independently falsifiable source clause preserved. Accepted, unresolved, superseded, reviewed-excluded are distinct. Immutable original text; new version additive. |
| Fact | factId, sourceClauseIds, interpretation, scope, authority, state | One or more source clauses; confirmed/assumed/conflicted/unknown. Material assumed/conflicted/unknown blocks dependent transition unless explicitly allowed in authoring. |
| ScopeInventory | inventoryId, sourceDigest, policyDigest, fields, consumerInstances, profiles, reviewerRef | Expected set derived/reviewed independently of generated obligations. Superset is not automatically correct; reviewed scope defines allowed membership. |
| PolicyObligation | policyId, sourceAnchor, applicability, owner, evaluatorRef, enforcementState | Applied/manual/missing/excluded states; applicable unimplemented required check cannot advertise enforced. |
| ConsumerInstance | instanceId, familyCode, entrypointRef, writerRef/parserRef as applicable, observationIds | Family is not identity. Shared writer allowed; each independent variant has distinct binding/observation coverage. |
| FieldContract | fieldId, sourceRefs, representations | Representation key unique (stored/displayed/imported). Type, explicit units, mutability, postBack boolean, nullability and applicable error oracle. |
| Requirement | requirementId, kind, source/fact refs, owner | FR/NFR/ER and decisions maintain namespaces; text token in tutorial is not a definition or binding. |
| Obligation | obligationId, requirementIds, scenarioIds, consumerInstanceIds, sourceVariant, exactOracle, control, wrongBehavior, state | Each independently failing variant addressable; no untyped many-to-one collapse. Planned/blocked/N/A cannot masquerade as executed. |
| Scenario | scenarioId, action, preconditions, expected, control, cleanup, profiles | Exact observation/type/value/set/order and same-surface evidence type, with real versus mocked boundary. |
| TaskBinding | obligationId, scenarioId, consumerInstanceId, implementationTaskId, evaluatorTaskId, verificationTaskId | Reserved work permitted pre-tasks. At ready tasks exist and declare matching coverage/role. Task may cover multiple edges explicitly. |
| Exclusion | exclusionId, target IDs, rationale, owner, reviewerRef, approvedSourceDigest, expiresAt, supersedes | Independently authorized, scope-limited and unexpired; never a free string or implicit inheritance. |
| ReviewRecord | authorId, reviewerId, providerRef, graph/source/policy digests, findings, expiresAt | Reviewer differs from author; provider establishes identity. No unresolved material finding. Fresh challenge separately required at admission. |
| ReceiptReference | providerId, runId, attemptId, expectedSubjectId | Pointer only; subject cannot supply authoritative issuer key, final verdict or expected scope. |
| VerifiedReceipt | authenticated issuer, subject/context, run/window, exact result sets, provenance/artifact digests, cleanup | Constructed only by trusted provider and decoder. Unsupported legacy/test receipts diagnostic-only. |
| StageReport | subject/stage, accountingComplete, transitionEligible, ready/admission flags, checks and diagnostics, inputManifestDigest | Atomic, sorted, claims exact stage only. Required skipped/incomplete checks prevent eligibility. |
| DebtEntry | ruleId, entityId, sourceDigest, owner, reviewerRef, expiry, reason | Never applies to new/touched/promoted scope or required runtime evidence. Report-only and acceptance semantics separate. |

## Graph constraints

```text
SourceRef -> SourceClause -> Fact -> Requirement -> Obligation
                                                    |     \
                                              Scenario   ConsumerInstance
                                                    \     /
                                                  TaskBinding
                                                    |
                                            evaluator observation
                                                    |
                                         trusted receipt + review
```

No requirement may exist without source/fact justification or explicitly tagged derived engineering rationale. No required clause may disappear because its last requirement was deleted. All obligation-to-scenario/consumer edges resolve; a task binding's referenced obligation/scenario/consumer must describe the same variant. Task dependency graph must be acyclic; source supersession graph must be acyclic and preserve history. Scope dependencies may be traversed with visited-set protection and conflicts, rather than rejecting legitimate mutually related product packs as task cycles.

Exact evidence sets reconcile at each granularity independently: expected obligations, scenarios, evaluator assertions and artifacts. Matching scenario count cannot compensate for a replaced ID. A one-to-many scenario may cover multiple obligations only through explicit result bindings for each required assertion.

## Digest model

Root-qualified canonical key example: `canonical:source/features/audit-employee-update/feature.yaml`; never `feature.yaml` alone. Hash raw bytes for provenance, and separately hash a versioned canonical semantic projection for graph identity. Canonical JSON uses sorted keys, stable array ordering for sets, UTF-8 and a declared normalization version; preserve order where product semantics require it.

Input manifest includes source, relevant registry routing, lint declarations, schema/catalog, engine/executable dependencies, reviewer/protected trust policy, fixture/evaluator and expected runtime/environment identity. Output reports, receipts and mutable status annotations are not recursively hashed into their own input. Receipt artifact hashes belong in evidenceManifestDigest, bound to the same semanticInputDigest. Version the projection so exclusion of a field is reviewed and tested. Unknown fields cannot escape hashing through silent parsing.

Snapshot input hashes before parse and before publish/use. If bytes change, emit INPUT_CHANGED exit 2. No grant is valid across a digest mismatch, even if timestamps match. Grants address an immutable candidate snapshot; downstream actions consume the snapshot rather than checking a digest and then reopening mutable files. When proposing output back to the checkout, a changed base rejects application and requires a new candidate. The snapshot plus its grant are published atomically under the external evidence root. Fixture receipts use different authority state and cannot create real admission.

## Field representation contract

| Field | Representation | Type/units | Mutability | Post-back | Error oracle |
|---|---|---|---|---|---|
| schema | imported/stored | supported version string / dimensionless | read-only for a parsed run | false | unsupported version diagnostic |
| transitionEligible | stored/displayed | boolean / dimensionless | read-only derived output | false | exact stage and blocking rule in JSON/text |
| source sha256 | stored/displayed | lowercase 64 hex / bytes digest | immutable per revision | false | source drift path + expected/actual hash |
| stage | imported/displayed | enum / lifecycle stage | read-write request; policy constrains action | true on imported CLI request only | invalid stage or stage/action mismatch |
| expiresAt | imported/stored | RFC3339 UTC instant / seconds | immutable per authoritative receipt | false | stale/future/invalid timestamp diagnostic |
| reviewerRef | imported/stored | provider-qualified ID / dimensionless | append/supersede | false | untrusted/self/stale review diagnostic |

No browser form post-back is introduced. CLI request fields and read-only report fields remain distinct; a supplied `admission_eligible: true` is never ingested as authoritative state.

## Lifecycle and failure semantics

- Subject document state: Draft -> Implementation-Ready -> Implemented-Unverified -> Accepted only through the mapped gates. Keep this namespace distinct from registry active/blocked/pass and external descriptor lifecycle.
- Review/receipt state: unresolved -> obtained -> provenance-verified -> content-validated -> eligible; any expired/revoked/drifted/failed condition invalidates dependent grants.
- Missing mandatory input/provider/artifact -> incomplete (2). Present malformed/contradictory/untrusted evidence -> violation (1). Keep all diagnostics; incomplete dominates final exit.
- Cleanup success is required evidence for executed lanes; no leftover process, lease, temporary grant or partial report is silently ignored.
- At restart, re-read current inputs and trust state; never resume a cached eligibility boolean without validation. Migration is repeatable and additive; superseded records remain addressable.
