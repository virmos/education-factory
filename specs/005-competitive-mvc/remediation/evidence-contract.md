# Remediation evidence contract

Status: planned; no implementation or readiness is certified by this document. Applies to feature 005 and the remaining local evidence gaps identified in `evidence/codex-competitive-result-review-20260913/review.md`. Existing receipts remain immutable historical evidence.

## 1. Findings and trust boundaries

Current-source inspection on 2026-09-13 establishes these design gaps:

- `verify_competitive_mvc.run_child` hashes one `implementation_path` and the generic loader. The loader imports every `_competitive_cm*.py` dynamically; CM23 also invokes `web/workspace.mjs` through Node. The actual test and dependency content is not covered by those two hashes.
- `_read_junit` reads summary counters from the first suite. `_classify_junit` does not require the expected testcase identity, and `run_child` records rather than enforces the subprocess exit code. A successful summary cannot establish that the intended assertion ran successfully.
- `ai_evidence.validate_claim` validates structure and selected supplied hashes; absent artifact bytes are not necessarily rejected. Merely supplying a hash-shaped string is not independent artifact verification. Distinct actor/verifier labels do not prove distinct verifier execution.
- `qualify_competitive_mvc.reconcile_scope` uses the catalog subset present at runtime, sets of child IDs, and one primary hash. An omitted catalog obligation, duplicate receipt, stale dependency or structurally plausible but semantically unsupported receipt needs explicit rejection.
- CM23 tests construct viewport/control/focus data for JavaScript helpers. Actual DOM wiring, CSS, browser focus and request ordering remain unverified by those tests.
- The dispatcher hard-codes external blocks for scope dispatch but single-obligation dispatch does not use that external set. Preparation-test execution must remain possible without being confused with external acceptance. `executed_ids` must not include blocked placeholders merely because they contain child arrays.

Evidence validation has four separate layers: (1) schema validity; (2) recomputed artifact and manifest integrity; (3) authenticated provenance from the controlled runner and environment; (4) obligation-specific semantic observations and rejection controls. All four are required for new qualification. A JSON boolean, filename, PID copied into a payload or passing helper assertion is insufficient by itself. Local receipts remain evidence of technical execution under AI operation; they cannot establish teacher outcomes, rights or school authorization.

## 2. Versioned contract and implementation ownership

Introduce `competitive-ai-claim-v2`, `competitive-mvc-dispatch-v2` and a versioned semantic policy. Keep the v1 schema and reader for historical inspection. Do not silently reinterpret v1 fields as full manifests. Proposed implementation ownership:

| Owner | Changes | Required verifier |
|---|---|---|
| Evidence implementer | `scripts/verify_competitive_mvc.py`, manifest capture and runner hooks | Independent evidence verifier executes receipt mutations |
| Governance implementer | `src/khtn/governance/ai_evidence.py`, v2 schemas, semantic evaluator registry | Independent qualifier verifier checks forged and omitted evidence |
| Release implementer | `scripts/qualify_competitive_mvc.py`, scoped ledger migration and qualification CLI | Independent release verifier replays scope decisions |
| Browser implementer | Actual CM23 browser scenarios, DOM and HTTP capture | Browser verifier runs unmodified application plus controlled defective variants |

Use one governed validator entry point for both dispatch and retrospective qualification. Dispatch must validate the complete persisted child receipt before marking it evidenced; qualification must reopen and revalidate receipt/artifact bytes rather than trust dispatch's status. Unit tests for the validator use explicitly synthetic records and never become product acceptance receipts.

## 3. Input, execution and release manifests

Before execution, create a canonical UTF-8 JSON manifest using sorted relative paths and object keys, SHA-256 of raw bytes, and explicit file roles. Store the manifest bytes alongside its digest. The manifest includes:

1. Evaluator selector; generic test loader; selected case module; **all** case modules imported during collection under the present eager loader; conftest files, plugins and helper modules. Include Python package initializers and generated executable code.
2. Product Python modules, SQL migrations, templates, JavaScript entry points/imports, CSS, static assets and build artifacts used by the surface. CM23 covers `workspace.js`, `workspace.mjs`, loaded HTML/CSS and actual browser-served response bytes.
3. Locked fixture inventory with each file's bytes and origin; seed recipe plus seed result identity/digest; corpus, OCR image/page and expected transcription files. New or removed fixture files change the inventory digest.
4. Obligation catalog, scenario variants, oracle/control definitions, required artifact policy, schema, interface contract and effective pytest configuration.
5. Dependency lockfiles, installed dependency inventory, Python/Node/browser versions and executable or immutable image digests. Record OCR/model artifact/tokenizer digests where executed. A lockfile alone does not prove installed software matches it.
6. Effective nonsecret configuration: feature flags, worker queue settings, scoring mode, model ID, locale/timezone and tenant/fixture namespace. Identify secrets by secret-manager version or opaque reference without exposing their value; require a runner attestation for the effective configuration digest.
7. API and worker build/image digests, database migration head and schema fingerprint, browser asset digests, startup identities and queue namespace. Local source SHA cannot qualify a different running server.

Use a sealed, read-only execution snapshot or immutable images where practical. Mutable fixture/application data resides in a separate run namespace. Capture a pre-execution manifest, a post-execution manifest and a runtime loaded-resource inventory; their declared immutable inputs must agree. Pre/post hashes alone cannot detect a change restored during execution, so execute from the sealed snapshot and verify loaded resources belong to it. Tests may mutate application state, not their source/policy snapshot.

Python import tracing must capture modules loaded with `spec_from_file_location`, ordinary imports and subprocesses. Node tracing/build metadata must capture static/dynamic module imports. Browser collection captures the resources actually served; source maps alone do not bind a deployed bundle. Trace relevant template/config/fixture file reads. Until dependency tracing proves a smaller closure, conservatively hash complete project `src`, `web`, `scripts`, `tests` and applicable configuration/lockfile trees, excluding only governed non-input paths such as evidence output and caches. Unknown executable inputs block rather than silently narrow coverage.

The run envelope binds `run_id`, unique nonce, manifest digests, process command/exit, environment identity and artifact inventory. Collector/verifier provenance is generated by separately executed orchestration, not user-provided label strings. Store verifier command, source digest and run artifact. This is not a claim of tamper resistance against an attacker controlling the entire host; document that trust limitation.

## 4. Exact child execution

Each selected child is run in a fresh output location that refuses existing XML/log paths. Collection is performed against the sealed snapshot and produces an exact node-ID inventory. The expected selector must resolve to exactly its intended testcase; a renamed or extra test is a rejection until the catalog is deliberately updated.

Parse every JUnit suite and testcase with bounded XML handling. Reconcile leaf testcase counts against suite counters; require the expected node identity using a pytest-produced sidecar with `nodeid`, obligation/child IDs and the run nonce. JUnit classname/name conventions alone are too lossy. Require process return code zero, completed collection, completed call and teardown, exactly one expected testcase, zero failure/error/skip/xfail/xpass outcomes, and no unaccounted testcases. Parameterized multi-step product scenarios remain one child but must emit their required assertions and control events.

A timeout or interrupted process is non-success even if it left a passing XML file. Nonzero exit always prevents AI_VERIFIED. A stale, empty, malformed or mismatched JUnit report never becomes a successful child. Store raw return code separately from qualification exit code. Return CLI exit 2 for invalid/rejected evidence, 3 for executed assertion/process failures, 4 for missing/blocked/inconclusive prerequisites, and 0 only for the exact selected scope's accepted evidence. Emit all diagnostics with a documented deterministic primary reason.

## 5. Boundary-specific semantic policy

Add a governed required-evidence mapping per obligation/child, separate from arbitrary `artifacts.type` labels. Validators parse formats and evaluate facts, not only presence. All events bind run nonce, child ID, release/environment, synthetic tenant/class/actor, resource IDs and revisions.

| Boundary | Mandatory observations | Unacceptable substitute |
|---|---|---|
| Browser mutation | User action on actual route; request method/path/body digest and response; follow-up GET/poll; DOM/screenshot of current revision; nearest unchanged control; console and network errors | Helper returning `rendered=true`, screenshot without matching action, HTTP 200 alone |
| Browser accessibility CM23 | Real viewport sizes and browser zoom; DOM geometry and overflow; pointer reachability; actual Tab/Shift+Tab/Enter/Escape events and activeElement; focus trap/restore; accessibility tree/live-region state | Hand-authored `controls`, `focusables` or calculated `effectiveWidth` |
| Asynchronous workflow | API job/submission IDs; durable DB readback; broker enqueue/claim/lease; separately running worker identity/build; attempt/retry/terminal events; ordinary API/UI final read | In-memory job map or direct service call labeled worker |
| Export/report | Actual download request and downloaded bytes; parser report identifying rows, totals, scopes and revisions; matched UI/API readback and control row | Filename, existence, MIME type or hash alone |
| Paper/OCR | Original synthetic image bytes/page coordinates; actual extractor invocation/model identity/output; review corrections; ordinary persisted submission and scoring job; worker-backed result readback | Pre-supplied extracted symbols or completed scores |
| External preparation | Deliberately absent authority/evidence produces expected denial; unchanged authorized local synthetic control where applicable | Invented teacher/reviewer/vendor receipt |

For CM23, retain helper tests as unit-level evidence while adding browser tests at the real application URL. Delay class-A response, switch to class B, release A and verify network plus DOM retain B. Trigger actual 403, 500 and disconnected-network paths; pending state must clear and errors must be announced without a success message. Opening a dialog must move focus, trap it through both tab directions, close with Escape and restore the actual trigger. At mobile and 200% browser zoom, record viewport/visualViewport/device scale; CSS transforms or assigning a numeric helper input do not simulate zoom. Keep screenshots and geometry output for both a correctly reachable control and a deliberately clipped control. Browser console warnings/errors are classified; unexplained runtime errors fail the relevant child.

Correlation validator checks event order and continuity: action → accepted request → persisted revision/job → worker attempt → terminal result → follow-up read → rendered or parsed observation. Use causal IDs and service event sequence rather than wall-clock ordering alone. Missing links, cross-tenant joins, stale revision or unmatched resource IDs reject. An isolated DB check supplements the public surface; it does not replace it. Negative variants run in isolated test deployments or narrowly scoped test harness fault controls, never by modifying shared production behavior.

## 6. Exact rejection codes and mutation suite

The codes below are proposed v2 evaluator requirements, not claims of implemented behavior. Every row needs a current rejection artifact and nearest passing control on the same sealed baseline.

| Code | Deliberate mutation / wrong behavior | Nearest control |
|---|---|---|
| `LEGACY_RECEIPT_UNQUALIFIED` | Use v1 receipt for new release acceptance | Newly executed v2 receipt |
| `MANIFEST_INPUT_MISSING` | Remove a dynamically loaded case or JS dependency from declared inventory | Complete inventory |
| `MANIFEST_CHANGED_DURING_RUN` | Change an immutable input during execution | Same test with sealed inputs |
| `RUNTIME_BUILD_MISMATCH` | Serve older JS or start worker from a different image | Matching API/worker/browser release |
| `UNDECLARED_RUNTIME_INPUT` | Load a module/config/fixture outside declared closure | Declared identical dependency |
| `INSTALLED_DEPENDENCY_MISMATCH` | Installed package differs from lock/runtime manifest | Matching installation |
| `CHILD_IDENTITY_MISMATCH` | XML reports another passing child | Exact nodeid plus nonce |
| `CHILD_COUNT_MISMATCH` | Extra suite/testcase or summary/leaf mismatch | One expected complete testcase |
| `PROCESS_EXIT_NONZERO` | Return nonzero after writing passing XML | Exit zero with identical assertions |
| `JUNIT_INVALID` | Malformed/truncated XML | Well-formed report plus sidecar |
| `CHILD_SKIPPED` | Skip/xfail intended case | Executed call and teardown |
| `STALE_RUN_ARTIFACT` | Reuse XML/sidecar from another run nonce | Fresh exclusive output |
| `ARTIFACT_MISSING` | Remove bytes but retain path/hash descriptor | Readable original artifact |
| `ARTIFACT_HASH_MISMATCH` | Edit screenshot/trace/download after collection | Matching immutable bytes |
| `BOUNDARY_EVIDENCE_MISSING` | Supply pytest log only for browser/worker child | Required parsed event chain |
| `BOUNDARY_EVIDENCE_INVALID` | Rename arbitrary JSON as browser or worker trace | Collector-native parsed evidence |
| `CORRELATION_MISMATCH` | Join another student's response or older revision | Same actor/resource/revision chain |
| `CONTROL_NOT_EXECUTED` | Provide wrong-behavior text without rejection run | Persisted failed mutation and passing control |
| `VERIFIER_PROVENANCE_INVALID` | Distinct labels without separate verifier execution | Recorded independent verifier run |
| `CATALOG_INCOMPLETE` | Delete CM obligation from runtime catalog | Exact locked scope catalog |
| `DUPLICATE_CHILD_RECEIPT` | Supply two receipts for the same child identity | Exactly one selected receipt |
| `SCOPE_MIX` | Promote synthetic receipt into external acceptance | Properly scoped local preparation |
| `EXTERNAL_EVIDENCE_REQUIRED` | Request actual external acceptance without approved evidence | Prepared local denial control, still externally blocked |
| `EXTERNAL_VERIFIER_REJECTED` | Present external document rejected by delegated authority verifier | Genuine evidence accepted by that verifier when available |

Add traversal, symlink-escape, duplicate artifact-path and artifact-size/parse-limit controls. Resolve artifacts under the sealed run root and recompute every claimed artifact from bytes; reject missing, extra ambiguous or colliding normalized paths. Do not use basenames as identity. Tests passing expected hash strings exercise validator logic only; release qualification opens the files itself.

## 7. Scope reconciliation and external evidence

Use one versioned canonical scope definition shared by dispatch, qualifier and ledger validation. Require complete selected catalog and exact child multiset equality, including no duplicates, missing or foreign children. Verify every selected child through the shared v2 validator and boundary evaluator before aggregate arithmetic. Derive `executed_ids` only from actual execution envelopes; keep `blocked_ids` and preparation evidence separately. Never report externally blocked placeholders as executed acceptance.

Separate `--purpose preparation` from `--purpose qualification` in the planned CLI, including single-obligation mode. A CM28 preparation child may execute and obtain LOCAL_SYNTHETIC AI_VERIFIED; that cannot mark CM28 SCHOOL acceptance complete. CM34's SCHOOL rejection control remains part of LOCAL and passes precisely when missing genuine evidence is denied.

Replace unconditional external blocking with an explicit unavailable-evidence branch plus delegation to the existing authoritative acceptance/comparison verifier when a genuine authorized evidence bundle is supplied. CM25 requires actual named comparator execution, which AI agents may operate where authorized; missing access/data remains blocked. CM28–CM33 require their documented evidence classes. No AI-created string claiming `HUMAN` or `EXTERNAL_AUTHORIZED` can satisfy them. The delegated verifier's decision must bind the exact release/use, scope, source bundle digest, authority provenance and expiry. Presence of six labels is insufficient; local qualification never independently upgrades serving authorization. Preserve `authentic_qualified=false`, `serving_authorized=false`, `superiority_claim=false` in every AI receipt.

## 8. Ledger migration and requalification sequence

1. Freeze current artifacts and record their hashes; append a review/migration index mapping previous task/obligation claims to `HISTORICAL_HELPER_EVIDENCE` or their actual previously demonstrated boundary. Do not rewrite XML, receipt result fields or historical timestamps.
2. Reopen unfulfilled route/worker/browser/evidence tasks, especially CM08/CM12/CM15/CM17/CM23 and the release/evidence obligations that accepted them. Add new tasks for validator escapes. Completed helper implementation may stay completed with explicit narrow scope; real integration/verification remains pending.
3. Implement v2 collection and validator rejection suite before accepting new product-boundary receipts. An old v1 receipt remains viewable but returns `LEGACY_RECEIPT_UNQUALIFIED` for v2 qualification. Rehashing old evidence does not migrate it into newly executed evidence.
4. Complete affected actual runtime paths and execute their focused mapped checks with synthetic fixtures. Record real failure-first mutations, fixes and independent replays. Refresh all impacted closure manifests.
5. Run full LOCAL selection against one sealed release/environment and freshly validate every mandatory child under v2. Do not stitch arbitrary historic children across builds; a deliberately supported multi-run qualification needs one identical release/manifest, explicit selected receipt identities and no conflicts.
6. Emit a new immutable qualification bundle, exact selected/executed/evidenced inventories and per-child semantic decisions. Update ledger and handoff only from that bundle. LOCAL readiness says `AI_ENGINEERING_READY_LOCAL_SYNTHETIC`; it does not say competitive superiority, teacher benefit or SCHOOL-ready.
7. Execute COMPETITIVE/SCHOOL qualification separately. Record unavailable genuine evidence as `BLOCKED_EXTERNAL` with concrete missing input/owner, while allowing all independent local engineering to finish.

Acceptance of this workstream requires fresh rejection evidence for the mutation table, actual CM23 browser receipts, full source/runtime integrity and complete LOCAL requalification after dependent product work is integrated. Planning and schema validation alone cannot close these tasks.
